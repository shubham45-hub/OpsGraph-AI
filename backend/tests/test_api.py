import pytest
from fastapi import FastAPI

from .conftest import ADMIN_EMAIL, add_test_security
from routes import job_routes


def create_test_client(tmp_path):

    app = FastAPI()

    app.include_router(
        job_routes.router
    )

    return add_test_security(app, tmp_path / "auth.db").client(ADMIN_EMAIL)


def test_missing_job(monkeypatch, tmp_path):

    monkeypatch.setattr(
        job_routes,
        "get_job",
        lambda job_id: None
    )

    client = create_test_client(tmp_path)

    response = client.get(
        "/api/jobs/missing"
    )

    assert response.status_code == 404


def test_invalid_job_request(tmp_path):

    client = create_test_client(tmp_path)

    response = client.post(
        "/api/jobs",
        json={"incident_id": ""}
    )

    assert response.status_code == 422


def test_submit_job(monkeypatch, tmp_path):

    monkeypatch.setattr(
        job_routes.incident_repository,
        "get_incident",
        lambda incident_id: {"status": "NEW"}
    )

    monkeypatch.setattr(
        job_routes,
        "create_job",
        lambda incident_id: {
            "job_id": "test-job",
            "incident_id": incident_id,
            "status": "QUEUED"
        }
    )

    client = create_test_client(tmp_path)

    response = client.post(
        "/api/jobs",
        json={"incident_id": "INC-001"}
    )

    assert response.status_code == 202

    assert response.json()["status"] == "QUEUED"

@pytest.mark.parametrize("path", ["/api/jobs", "/api/jobs/failed-job/retry"])
def test_awaiting_review_cannot_queue_an_investigation(monkeypatch, tmp_path, path):
    monkeypatch.setattr(job_routes.incident_repository, "get_incident",
                        lambda incident_id: {"status": "AWAITING_REVIEW"})
    monkeypatch.setattr(job_routes, "get_job",
                        lambda job_id: {"status": "FAILED", "attempt": 1, "incident_id": "INC-001"})

    def unexpected_job(*args, **kwargs):
        pytest.fail("Incident awaiting review should never be queued")

    monkeypatch.setattr(job_routes, "create_job", unexpected_job)
    client = create_test_client(tmp_path)

    response = client.post(path, json={"incident_id": "INC-001"})

    assert response.status_code == 409
    assert "awaiting review" in response.json()["detail"]


def test_active_jobs_list_only_queued_and_running(monkeypatch, tmp_path):
    from jobs import job_database, job_repository

    monkeypatch.setattr(job_database, "JOB_DB", tmp_path / "jobs.db")
    job_database.initialize_job_database()
    finished = job_repository.create_job("INC-FINISHED")
    job_repository.claim_next_job()
    job_repository.finish_job(finished["job_id"], "SUCCEEDED")
    running = job_repository.create_job("INC-RUNNING")
    job_repository.claim_next_job()
    queued = job_repository.create_job("INC-QUEUED")

    client = create_test_client(tmp_path)
    response = client.get("/api/jobs/active")
    assert response.status_code == 200
    assert {job["job_id"]: job["status"] for job in response.json()} == {
        running["job_id"]: "RUNNING", queued["job_id"]: "QUEUED",
    }
    first = client.get("/api/jobs/active", params={"limit": 1}).json()
    second = client.get("/api/jobs/active", params={"limit": 1, "offset": 1}).json()
    assert len(first) == len(second) == 1
    assert first[0]["job_id"] != second[0]["job_id"]
