from concurrent.futures import ThreadPoolExecutor
from threading import Lock

import pytest
from fastapi import FastAPI
from langgraph.types import Command

from auth.permissions import Role
from auth.schemas import UserPatch
from .conftest import ADMIN_EMAIL, add_test_security
from database import connection, incident_repository
from database.initialize import initialize_database
from graph import persistent_graph
from jobs import job_database, job_repository
from remediation import planner
from remediation.policy import Draft
from remediation.runner import RemediationRunner
from remediation.simulation import BASELINE
from remediation.workflow import open_graph
from routes.remediation_routes import router


def fixture_plan(context, feedback, _previous_plan):
    return Draft.model_validate({
        "summary": feedback or "Try the fixture connection pool and worker.",
        "steps": [
            {"action": "reset_connection_pool", "rationale": "Reduce fixture pool usage."},
            {"action": "restart_worker", "rationale": "Exercise independent worker recovery."},
        ],
        "evidence_ids": ["LOG-1", "KB-fixture"],
    }), "test_fixture"


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(connection, "DB_PATH", tmp_path / "incidents.db")
    monkeypatch.setattr(job_database, "JOB_DB", tmp_path / "jobs.db")
    monkeypatch.setattr(persistent_graph, "CHECKPOINT_PATH", tmp_path / "checkpoints.db")
    initialize_database()
    job_database.initialize_job_database()
    incident_id = incident_repository.create_incident("Payment API", "Pool exhausted")["incident_id"]
    incident_repository.update_status(incident_id, "INVESTIGATING", "Test investigation")
    investigation_id = incident_repository.save_investigation(
        incident_id, "P2", "AWAITING_REVIEW", {
            "validation_passed": True,
            "analysis": {
                "probable_root_cause": "Pool exhausted",
                "supporting_claims": [{"claim": "Pool exhausted", "evidence_ids": ["LOG-1"]}],
                "recommended_resolution": ["Inspect pool"],
            },
            "evidence": [{"evidence_id": "LOG-1", "source": "log", "description": "Pool exhausted"}],
        },
    )
    job = job_repository.create_job(incident_id)
    job_repository.claim_next_job()
    job_repository.finish_job(job["job_id"], "SUCCEEDED", {
        "status": "AWAITING_REVIEW", "investigation_id": investigation_id,
    })
    with persistent_graph.get_persistent_graph() as graph:
        graph.update_state({"configurable": {"thread_id": job["thread_id"]}}, {
            "retrieved_knowledge": [{
                "chunk_id": "fixture", "source": "pool.md", "text": "Pool runbook.",
            }],
        }, as_node="rag")

    runner = RemediationRunner(tmp_path, Lock(), fixture_plan)
    runner.store.initialize()
    app = FastAPI()
    app.include_router(router)
    app.state.remediation = runner
    security = add_test_security(app, tmp_path / "auth.db")
    app.state.security_fixture = security
    with security.client(ADMIN_EMAIL) as client:
        yield client, runner, job


def start(env, scenario="recoverable"):
    client, runner, job = env
    response = client.post("/api/remediations", json={"job_id": job["job_id"], "scenario": scenario})
    assert response.status_code == 202, response.text
    run_id = response.json()["id"]
    runner.tick()
    return f"/api/remediations/{run_id}"


def decision(client, url, action="approve"):
    review = client.get(url).json()["review"]
    return {
        "review_id": review["review_id"], "plan_version": review["plan_version"],
        "decision": action, "reason": "Test decision.",
    }


def test_checkpoint_restart_approval_and_sse_replay(env):
    client, runner, job = env
    url = start(env)
    run = client.get(url).json()
    assert run["status"] == "AWAITING_APPROVAL"
    assert run["plan"]["risk"] == "high"
    assert {"LOG-1", "KB-fixture"} == {item["id"] for item in run["evidence"]}
    assert "fingerprint" not in run["review"]
    first = client.get(f"{url}/audit").json()
    assert first[-1]["event_type"] == "approval_requested"
    assert first[-1]["payload"]["plan"] == run["plan"]
    assert not any(event["event_type"] == "simulation_started" for event in first)

    payload = decision(client, url)
    assert client.post(f"{url}/decisions", json=payload).status_code == 202
    restarted = RemediationRunner(runner.store.path.parent, Lock(), fixture_plan)
    restarted.tick()
    final = client.get(url).json()
    assert final["status"] == "RECOVERED"
    assert final["verification"]["passed"] is True
    assert incident_repository.get_incident(job["incident_id"])["status"] == "AWAITING_REVIEW"
    assert client.post(f"{url}/decisions", json=payload).status_code == 202

    after = first[-1]["event_id"]
    reply = client.get(f"{url}/events", headers={"Last-Event-ID": str(after)})
    assert reply.status_code == 200
    assert "text/event-stream" in reply.headers["content-type"]
    assert f"id: {after}\n" not in reply.text
    assert "event: decision_recorded" in reply.text
    assert f"user:{client.app.state.security_fixture.admin_id}" in reply.text
    assert "event: workflow_finished" in reply.text
    assert "event: stream_end" in reply.text
    assert client.get(f"{url}/events", headers={"Last-Event-ID": "-1"}).status_code == 400
    assert [event["event_type"] for event in client.get(f"{url}/audit").json()].count("decision_recorded") == 1


def test_two_revisions_stale_replay_and_rejection(env):
    client, runner, _job = env
    url = start(env)
    first = decision(client, url, "revise")
    assert client.post(f"{url}/decisions", json=first).status_code == 202
    runner.tick()
    current = client.get(url).json()
    assert current["plan"]["summary"] == first["reason"]
    assert current["review"]["plan_version"] == 2
    assert current["review"]["review_id"] != first["review_id"]
    assert client.post(f"{url}/decisions", json={**first, "decision": "approve"}).status_code == 409
    assert client.post(f"{url}/decisions", json=decision(client, url, "revise")).status_code == 202
    runner.tick()
    assert client.get(url).json()["review"]["revisions_remaining"] == 0
    assert client.post(f"{url}/decisions", json=decision(client, url, "revise")).status_code == 409
    assert client.post(f"{url}/decisions", json=decision(client, url, "reject")).status_code == 202
    runner.tick()
    final = client.get(url).json()
    assert final["status"] == "REJECTED"
    assert final["needs_escalation"] is True
    assert "simulation_started" not in {e["event_type"] for e in client.get(f"{url}/audit").json()}


@pytest.mark.parametrize(("scenario", "reverted"), [
    ("verification_failure", ["restart_worker", "reset_connection_pool"]),
    ("action_failure", ["reset_connection_pool"]),
])
def test_failed_check_or_action_rolls_back_in_reverse(env, scenario, reverted):
    client, runner, _job = env
    url = start(env, scenario)
    client.post(f"{url}/decisions", json=decision(client, url))
    runner.tick()
    run = client.get(url).json()
    assert run["status"] == "ROLLED_BACK"
    assert run["metrics"] == BASELINE
    assert run["rollback_result"]["reverted_actions"] == reverted
    assert run["needs_escalation"] is True
    if scenario == "verification_failure":
        assert run["verification"]["passed"] is False
    else:
        assert "verification" not in run


def test_concurrent_decisions_and_forged_input(env):
    client, _runner, job = env
    url = start(env)
    approve = decision(client, url)
    assert client.post(f"{url}/decisions", json={**approve, "reason": " "}).status_code == 422
    assert client.post(f"{url}/decisions", json={**approve, "action": "unlisted"}).status_code == 422
    assert client.post(f"{url}/decisions", json={**approve, "plan_version": 2}).status_code == 409
    assert client.post("/api/remediations", json={
        "job_id": job["job_id"], "scenario": "action_failure",
    }).status_code == 409
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(
            lambda payload: client.post(f"{url}/decisions", json=payload).status_code,
            [approve, {**approve, "decision": "reject"}],
        ))
    assert sorted(results) == [202, 409]


def test_current_review_permission_and_server_assigned_reviewer(env):
    admin, runner, job = env
    security = admin.app.state.security_fixture
    viewer = security.client("viewer@example.com", Role.VIEWER)
    l1 = security.client("l1@example.com", Role.L1)
    l2 = security.client("l2@example.com", Role.L2)
    assert viewer.post("/api/remediations", json={"job_id": job["job_id"]}).status_code == 403
    url = start((l1, runner, job))

    assert viewer.get(url).status_code == 200
    assert security.client().get(f"{url}/events").status_code == 401
    for choice in ("approve", "revise", "reject"):
        assert l1.post(f"{url}/decisions", json=decision(l1, url, choice)).status_code == 403
    payload = decision(l2, url)
    assert l2.post(f"{url}/decisions", json={**payload, "reviewer": "Forged reviewer"}).status_code == 422

    account = l2.get("/api/auth/me").json()["user"]
    path = f"/api/auth/users/{account['id']}"
    assert admin.patch(path, json=UserPatch(role=Role.L1, enabled=True).model_dump()).status_code == 200
    assert l2.post(f"{url}/decisions", json=payload).status_code == 403
    assert admin.patch(path, json=UserPatch(role=Role.L2, enabled=True).model_dump()).status_code == 200
    assert l2.post(f"{url}/decisions", json=payload).status_code == 202
    event = next(row for row in l2.get(f"{url}/audit").json() if row["event_type"] == "decision_recorded")
    assert event["payload"]["reviewer"] == f"user:{account['id']}"
    assert any(row["event"] == "permission_denied" and row["action"] == "remediation:review"
               for row in admin.get("/api/auth/audit").json())


def test_stream_stops_without_reading_events_when_session_disappears(env, monkeypatch):
    client, runner, _job = env
    url = start(env)
    auth = client.app.state.security_fixture.auth
    original = auth.store.session_user
    authenticated = False

    def only_at_connection(ticket):
        nonlocal authenticated
        if authenticated:
            return None
        authenticated = True
        return original(ticket)

    def unexpected_read(*_args):
        pytest.fail("Revoked stream must never read workflow events.")

    monkeypatch.setattr(auth.store, "session_user", only_at_connection)
    monkeypatch.setattr(runner.store, "events", unexpected_read)
    reply = client.get(f"{url}/events")
    assert reply.status_code == 200
    assert "event: session_closed" in reply.text
    assert "approval_requested" not in reply.text
    assert not auth.streams


def test_approval_rechecks_current_incident(env):
    client, runner, job = env
    url = start(env)
    incident_repository.update_status(job["incident_id"], "RESOLVED", "Manual resolution.")
    assert client.post(f"{url}/decisions", json=decision(client, url)).status_code == 409
    assert client.post(f"{url}/decisions", json=decision(client, url, "reject")).status_code == 202
    runner.tick()
    assert client.get(url).json()["status"] == "REJECTED"


def test_recovers_after_decision_checkpoint_before_execution(env):
    client, runner, _job = env
    url = start(env)
    payload = decision(client, url)
    assert client.post(f"{url}/decisions", json=payload).status_code == 202
    run = runner.store.next_ready()
    config = {"configurable": {"thread_id": f"remediation-{run['id']}"}}
    with open_graph(runner.checkpoint_path, fixture_plan) as graph:
        graph.invoke(Command(resume={payload["review_id"]: run["pending"]}), config,
                     interrupt_after=["review"], durability="sync")
        assert graph.get_state(config).next == ("execute",)

    RemediationRunner(runner.store.path.parent, Lock(), fixture_plan).tick()
    assert client.get(url).json()["status"] == "RECOVERED"
    events = client.get(f"{url}/audit").json()
    assert [event["event_type"] for event in events].count("simulation_started") == 1


def test_recovers_new_interrupt_before_projection(env, monkeypatch):
    client, runner, _job = env
    url = start(env)
    payload = decision(client, url, "revise")
    assert client.post(f"{url}/decisions", json=payload).status_code == 202

    def crash(*_args):
        raise KeyboardInterrupt

    monkeypatch.setattr(runner, "finish_slice", crash)
    with pytest.raises(KeyboardInterrupt):
        runner.tick()
    RemediationRunner(runner.store.path.parent, Lock(), fixture_plan).tick()
    review = client.get(url).json()["review"]
    assert review["review_id"] != payload["review_id"]
    assert review["plan_version"] == 2


def test_model_cannot_introduce_an_unlisted_action(monkeypatch):
    class UnlistedPlanner:
        def with_structured_output(self, *_args, **_kwargs):
            return self

        def invoke(self, _messages):
            return {
                "summary": "Unlisted action", "evidence_ids": ["LOG-1"],
                "steps": [{"action": "arbitrary", "rationale": "Unlisted."}],
            }

    monkeypatch.setattr(planner, "planning_model", UnlistedPlanner())
    draft, source = planner.propose({"evidence": [{"id": "LOG-1"}]}, "", {})
    assert source == "read_only_fallback"
    assert [step.action for step in draft.steps] == ["inspect_health"]
