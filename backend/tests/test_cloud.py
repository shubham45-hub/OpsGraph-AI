from contextlib import closing
import os
from pathlib import Path
import sqlite3
from time import monotonic, sleep
from uuid import uuid4

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo
import pytest
from fastapi.testclient import TestClient

from cloud import provider
from cloud.catalog import seed
from cloud.database import MAIN, open_direct, saver, workspace
from cloud.fixtures import BY_KEY
from cloud.import_sqlite import import_data
from cloud.migrate import create_demo, migrate, purge_expired
from database import incident_repository as incidents
from graph.advanced_workflow import builder
from jobs.job_repository import claim_next_job, create_job
from main import app


ORIGIN = "https://portfolio.example.com"
PASSWORD = "a synthetic test passphrase"


@pytest.fixture
def cloud(monkeypatch):
    owner = os.getenv("OPSGRAPH_TEST_ADMIN_URL")
    runtime = os.getenv("OPSGRAPH_TEST_RUNTIME_URL")
    if not owner or not runtime:
        pytest.skip("Set both OPSGRAPH_TEST_*_URL values for the PostgreSQL integration tests.")
    name = "phase13b_" + uuid4().hex
    role = conninfo_to_dict(runtime)["user"]
    with open_direct(owner) as control:
        control.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        try:
            monkeypatch.setenv("OPSGRAPH_CLOUD", "1")
            monkeypatch.setenv("OPSGRAPH_PROVIDER", "fixture")
            monkeypatch.setenv("OPSGRAPH_ORIGIN", ORIGIN)
            monkeypatch.setenv("OPSGRAPH_JWT_KEY", "1f" * 32)
            monkeypatch.setenv("DATABASE_URL", make_conninfo(runtime, dbname=name))
            monkeypatch.setenv("DATABASE_DIRECT_URL", make_conninfo(runtime, dbname=name))
            owner_db = make_conninfo(owner, dbname=name)
            with open_direct(owner_db) as conn:
                migrate(conn, role)
                migrate(conn, role)
                seed(conn)
            yield owner_db, role
        finally:
            control.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))


def login(client, email):
    response = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    assert "HttpOnly" in response.headers["set-cookie"]
    assert "Secure" in response.headers["set-cookie"]
    assert "SameSite=strict" in response.headers["set-cookie"]
    return response.json()


def wait_for(client, path, target):
    limit = monotonic() + 18
    while monotonic() < limit:
        response = client.get(path)
        assert response.status_code == 200, response.text
        result = response.json()
        if result["status"] == target:
            return result
        if result["status"] in {"FAILED", "INTERRUPTED"}:
            pytest.fail(f"Unexpected terminal state: {result}")
        sleep(0.25)
    pytest.fail(f"Expected {target} at {path}. Last response: {result}")


def test_fixture_provider_keeps_unapproved_input_local(monkeypatch):
    calls = []
    monkeypatch.setenv("OPSGRAPH_PROVIDER", "gemini")

    def record(model, method, payload):
        calls.append((model, method, payload))
        raise provider.ProviderUnavailable("mock quota")

    monkeypatch.setattr(provider, "gemini", record)
    with pytest.raises(ValueError):
        provider.analyze("private", "token-from-real-environment", [])
    with pytest.raises(ValueError):
        provider.embedding("personal-data@example.com")
    assert calls == []
    case = BY_KEY["pool"]
    report, provenance = provider.analyze(case.service_name, case.logs, [{
        "chunk_id": "arbitrary", "source": "fixture:pool", "text": "private DB text",
    }])
    assert "private DB text" not in str(calls)
    assert provenance == "fixture-fallback"
    assert report.requires_human_review
    assert calls[0][0:2] == (provider.CHAT_MODEL, "generateContent")


def test_cloud_isolation_approval_restart_and_sse(cloud):
    owner, role = cloud
    with open_direct(owner) as conn:
        create_demo(conn, "alice@example.com", PASSWORD, 7, role)
        create_demo(conn, "bob@example.com", PASSWORD, 7, role)
    with pytest.raises(psycopg.errors.InsufficientPrivilege), open_direct() as runtime:
        runtime.execute("CREATE TABLE ops_main.forbidden (id int)")

    with TestClient(app, base_url=ORIGIN, headers={"Origin": ORIGIN}) as alice:
        assert alice.get("/api/incidents").status_code == 401
        identity = login(alice, "alice@example.com")
        assert identity["user"]["role"] == "DEMO"
        assert "remediation:review" in identity["permissions"]
        assert alice.get("/api/auth/users").status_code == 403
        assert alice.get("/api/monitoring/summary").status_code == 403
        assert alice.post("/api/incidents", json={"service_name": "real", "logs": "ERROR private"}).status_code == 422
        cases = alice.get("/api/incidents/demo-scenarios").json()
        selected = cases[0]
        assert alice.post("/api/knowledge/search", json={"query": selected["query"], "top_k": 3}).json()[0]["source"] == "fixture:pool"
        body = {key: selected[key] for key in ("service_name", "logs")}
        assert alice.post("/api/incidents", json=body, headers={"Origin": "https://wrong.example"}).status_code == 403
        incident = alice.post("/api/incidents", json=body)
        assert incident.status_code == 201, incident.text
        incident_id = incident.json()["incident_id"]
        job = alice.post("/api/jobs", json={"incident_id": incident_id})
        assert job.status_code == 202, job.text
        job_id = job.json()["job_id"]
        finished = wait_for(alice, f"/api/jobs/{job_id}", "SUCCEEDED")
        assert finished["result"]["report"]["analysis_provider"] == "fixture"
        assert alice.get(f"/api/incidents/{incident_id}/checkpoints").json()
        timeline = alice.get(f"/api/jobs/{job_id}/timeline").json()
        with alice.stream("GET", f"/api/jobs/{job_id}/events",
                          headers={"Last-Event-ID": str(timeline[-2]["event_id"])}) as stream:
            content = stream.read().decode()
            assert stream.headers["content-type"].startswith("text/event-stream")
            assert "event: job_finished" in content
            assert f"id: {timeline[-2]['event_id']}\n" not in content

        started = alice.post("/api/remediations", json={"job_id": job_id})
        assert started.status_code == 202, started.text
        run_id = started.json()["id"]
        run = wait_for(alice, f"/api/remediations/{run_id}", "AWAITING_APPROVAL")

        with TestClient(app, base_url=ORIGIN, headers={"Origin": ORIGIN}) as bob:
            login(bob, "bob@example.com")
            assert bob.get(f"/api/incidents/{incident_id}").status_code == 404
            assert bob.get(f"/api/jobs/{job_id}").status_code == 404
            assert bob.get(f"/api/jobs/{job_id}/events").status_code == 404
            assert bob.get(f"/api/remediations/{run_id}/audit").status_code == 404

    with TestClient(app, base_url=ORIGIN, headers={"Origin": ORIGIN}) as restarted:
        login(restarted, "alice@example.com")
        decision = {key: run["review"][key] for key in ("review_id", "plan_version")}
        body = {**decision, "decision": "approve", "reason": "Reviewed synthetic observations."}
        path = f"/api/remediations/{run_id}"
        approved = restarted.post(f"{path}/decisions", json=body)
        assert approved.status_code == 202, approved.text
        repeat = restarted.post(f"{path}/decisions", json=body)
        assert repeat.status_code == 202, repeat.text
        wait_for(restarted, path, "RECOVERED")
        events = restarted.get(f"{path}/audit").json()
        assert sum(item["event_type"] == "decision_recorded" for item in events) == 1
        assert sum(item["event_type"] == "action_applied" for item in events) == 1


def test_cloud_recovers_partial_graph_and_projects_once(cloud):
    owner, role = cloud
    with open_direct(owner) as conn:
        scope = create_demo(conn, "recover@example.com", PASSWORD, 7, role)
    case = BY_KEY["pool"]
    with workspace(scope):
        incident_id = incidents.create_incident(case.service_name, case.logs)["incident_id"]
        job = create_job(incident_id)
        claim_next_job()
        incidents.update_status(incident_id, "INVESTIGATING", "Testing restart")
        with saver() as checkpointer:
            partial = builder.compile(checkpointer=checkpointer, interrupt_after=["triage"])
            config = {"configurable": {"thread_id": job["thread_id"]}}
            partial.invoke({"incident_id": incident_id, "service_name": case.service_name, "logs": case.logs,
                            "max_attempts": 2, "status": "NEW"}, config, durability="sync")
            assert partial.get_state(config).next == ("collect_evidence",)
    with TestClient(app, base_url=ORIGIN, headers={"Origin": ORIGIN}) as client:
        login(client, "recover@example.com")
        finished = wait_for(client, f"/api/jobs/{job['job_id']}", "SUCCEEDED")
        assert finished["result"]["status"] == "AWAITING_REVIEW"
        events = client.get(f"/api/jobs/{job['job_id']}/timeline").json()
        assert sum(item["event_type"] == "job_resumed" for item in events) == 1
        assert not any(item["node"] == "triage" for item in events)
        reports = client.get(f"/api/incidents/{incident_id}/investigations").json()
        assert len(reports) == 1


def test_expired_demo_loses_session_and_purge_leaves_owner_schema(cloud):
    owner, role = cloud
    with open_direct(owner) as conn:
        scope = create_demo(conn, "expires@example.com", PASSWORD, 7, role)
    with TestClient(app, base_url=ORIGIN, headers={"Origin": ORIGIN}) as browser:
        login(browser, "expires@example.com")
        with open_direct(owner) as conn:
            conn.execute("UPDATE ops_auth.demo_workspaces SET expires_at = now() WHERE schema_name = %s", (scope,))
        assert browser.get("/api/auth/me").status_code == 401
        assert browser.get("/api/incidents").status_code == 401
        with open_direct(owner) as conn:
            assert purge_expired(conn) == 1
            assert conn.execute("SELECT to_regnamespace(%s) AS name", (scope,)).fetchone()["name"] is None
            assert conn.execute("SELECT to_regnamespace('ops_main') AS name").fetchone()["name"] == MAIN


def test_sqlite_import_dry_run_and_rerun(cloud, tmp_path):
    owner, _ = cloud
    with closing(sqlite3.connect(tmp_path / "incidents.db")) as source, source:
        source.executescript(Path("database/schema.sql").read_text(encoding="utf-8"))
        source.execute("INSERT INTO incidents VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                       ("INC-source", "thread-source", "synthetic", "INFO fixture", "NONE", "NEW", "t", "t", None))
        source.execute("INSERT INTO incident_history VALUES (42, 'INC-source', NULL, 'NEW', 't')")
    with open_direct(owner) as conn, workspace(MAIN):
        assert import_data(conn, tmp_path)["incident_history"] == (1, 1)
        assert incidents.get_incident("INC-source") is None
        assert import_data(conn, tmp_path, apply=True)["incident_history"] == (1, 1)
        assert import_data(conn, tmp_path, apply=True)["incident_history"] == (1, 0)
        new_id = incidents.create_incident("synthetic", "INFO new fixture")["incident_id"]
        assert incidents.get_history(new_id)[0]["id"] == 43
