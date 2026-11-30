import pytest

from jobs import job_database

from jobs.job_repository import (
    create_job,
    claim_next_job,
    get_job,
    get_events,
    record_node_completed,
    finish_job,
    recover_interrupted_jobs
)


@pytest.fixture
def isolated_database(
    tmp_path,
    monkeypatch
):

    monkeypatch.setattr(
        job_database,
        "JOB_DB",
        tmp_path / "test_jobs.db"
    )

    job_database.initialize_job_database()


def test_job_creation(isolated_database):

    job = create_job("INC-001")

    assert job["status"] == "QUEUED"

    assert job["progress"] == 0


def test_claim_job(isolated_database):

    job = create_job("INC-001")

    claimed = claim_next_job()

    assert claimed["job_id"] == job["job_id"]

    assert claimed["status"] == "RUNNING"

    assert claim_next_job() is None


def test_job_completion(isolated_database):

    job = create_job("INC-001")

    claim_next_job()

    record_node_completed(
        job["job_id"],
        "rag",
        60
    )

    finish_job(
        job["job_id"],
        "SUCCEEDED",
        result={"report": "Test report"}
    )

    saved = get_job(job["job_id"])

    assert saved["progress"] == 100

    assert saved["status"] == "SUCCEEDED"


def test_crash_recovery(isolated_database):

    job = create_job("INC-001")

    claim_next_job()

    assert recover_interrupted_jobs() == 1

    saved = get_job(job["job_id"])

    assert saved["status"] == "INTERRUPTED"


def test_event_replay(isolated_database):

    job = create_job("INC-001")

    claim_next_job()

    events = get_events(job["job_id"])

    remaining = get_events(
        job["job_id"],
        events[0]["event_id"]
    )

    assert len(remaining) == 1

    assert remaining[0]["event_type"] == "job_started"