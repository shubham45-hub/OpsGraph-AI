import json
import uuid

from database.connection import utc_now
from cloud.database import enabled

from jobs.job_database import job_connection


TERMINAL_STATUSES = {
    "SUCCEEDED",
    "FAILED",
    "INTERRUPTED"
}


def insert_event(
    conn,
    job_id,
    event_type,
    payload,
    node=None
):
    conn.execute(
        """
        INSERT INTO job_events (
            job_id,
            event_type,
            node,
            payload_json,
            created_at
        )
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            job_id,
            event_type,
            node,
            json.dumps(payload, default=str),
            utc_now()
        )
    )


def create_job(incident_id: str, attempt: int = 1):

    job_id = str(uuid.uuid4())

    thread_id = f"investigation-{job_id}"

    with job_connection() as conn:

        conn.execute(
            """
            INSERT INTO jobs (
                job_id,
                incident_id,
                thread_id,
                status,
                attempt,
                created_at
            )
            VALUES (?, ?, ?, 'QUEUED', ?, ?)
            """,
            (
                job_id,
                incident_id,
                thread_id,
                attempt,
                utc_now()
            )
        )

        insert_event(
            conn,
            job_id,
            "job_queued",
            {"status": "QUEUED", "progress": 0}
        )

    return get_job(job_id)


def latest_thread(incident_id: str):
    with job_connection() as conn:
        row = conn.execute(
            "SELECT thread_id FROM jobs WHERE incident_id = ? ORDER BY created_at DESC, job_id DESC LIMIT 1",
            (incident_id,),
        ).fetchone()
        return row["thread_id"] if row else None


def list_active_jobs(limit: int, offset: int):
    with job_connection() as conn:
        rows = conn.execute(
            """
            SELECT job_id, incident_id, status, progress, created_at
            FROM jobs
            WHERE status IN ('QUEUED', 'RUNNING')
            ORDER BY created_at DESC, job_id DESC
            LIMIT ? OFFSET ?
            """,
            (limit, offset),
        ).fetchall()
    return [dict(row) for row in rows]


def get_job(job_id: str):

    with job_connection() as conn:

        row = conn.execute(
            "SELECT * FROM jobs WHERE job_id = ?",
            (job_id,)
        ).fetchone()

        if row is None:
            return None

        result = dict(row)

        raw = result.pop("result_json")

        result["result"] = (
            json.loads(raw) if raw else None
        )

        return result
def claim_next_job():

    with job_connection() as conn:

        conn.execute("BEGIN IMMEDIATE")

        candidates = "('QUEUED', 'RUNNING')" if enabled() else "('QUEUED')"
        row = conn.execute(
            f"""
            SELECT *
            FROM jobs
            WHERE status IN {candidates}
            ORDER BY created_at, job_id
            LIMIT 1
            """
        ).fetchone()

        if row is None:
            return None

        job = dict(row)
        if job["status"] == "RUNNING":
            if job["recoveries"] >= 2:
                message = "The background process restarted repeatedly during this investigation."
                conn.execute(
                    "UPDATE jobs SET status = 'INTERRUPTED', error = ?, finished_at = ? WHERE job_id = ?",
                    (message, utc_now(), job["job_id"]),
                )
                insert_event(conn, job["job_id"], "job_interrupted", {"status": "INTERRUPTED"})
                return {"exhausted": True}
            conn.execute("UPDATE jobs SET recoveries = recoveries + 1 WHERE job_id = ?", (job["job_id"],))
            insert_event(conn, job["job_id"], "job_resumed", {"status": "RUNNING", "progress": job["progress"]})
            job["recovered"] = True
            return job

        conn.execute(
            """
            UPDATE jobs
            SET status = 'RUNNING',
                started_at = ?
            WHERE job_id = ?
            """,
            (
                utc_now(),
                job["job_id"]
            )
        )

        insert_event(
            conn,
            job["job_id"],
            "job_started",
            {"status": "RUNNING"}
        )

        job["status"] = "RUNNING"

        return job
def record_node_completed(
    job_id: str,
    node: str,
    progress: int
):

    with job_connection() as conn:

        maximum = "GREATEST" if enabled() else "MAX"
        updated = conn.execute(
            f"""
            UPDATE jobs
            SET progress = {maximum}(progress, ?)
            WHERE job_id = ?
              AND status = 'RUNNING'
            """,
            (progress, job_id)
        )

        if updated.rowcount != 1:
            return
        insert_event(
            conn,
            job_id,
            "node_completed",
            {"progress": progress},
            node=node
        )


def finish_job(
    job_id: str,
    status: str,
    result=None,
    error=None
):

    if status not in TERMINAL_STATUSES:
        raise ValueError("Invalid terminal status")

    with job_connection() as conn:

        cursor = conn.execute(
            """
            UPDATE jobs
            SET status = ?,
                progress = CASE
                    WHEN ? = 'SUCCEEDED' THEN 100
                    ELSE progress
                END,
                result_json = ?,
                error = ?,
                finished_at = ?
            WHERE job_id = ?
              AND status = 'RUNNING'
            """,
            (
                status,
                status,
                json.dumps(result, default=str)
                    if result is not None else None,
                error,
                utc_now(),
                job_id
            )
        )

        if cursor.rowcount != 1:
            raise RuntimeError(
                "Job is not running"
            )

        insert_event(
            conn,
            job_id,
            "job_finished",
            {"status": status, "error": error}
        )
def get_events(
    job_id: str,
    after_id: int = 0
):

    with job_connection() as conn:

        rows = conn.execute(
            """
            SELECT *
            FROM job_events
            WHERE job_id = ?
              AND event_id > ?
            ORDER BY event_id
            LIMIT 100
            """,
            (job_id, after_id)
        ).fetchall()

        events = []

        for row in rows:

            event = dict(row)

            event["payload"] = json.loads(
                event.pop("payload_json")
            )

            events.append(event)

        return events
def recover_interrupted_jobs():

    with job_connection() as conn:

        conn.execute("BEGIN IMMEDIATE")

        rows = conn.execute(
            """
            SELECT job_id
            FROM jobs
            WHERE status = 'RUNNING'
            """
        ).fetchall()

        for row in rows:

            job_id = row["job_id"]

            conn.execute(
                """
                UPDATE jobs
                SET status = 'INTERRUPTED',
                    error = ?,
                    finished_at = ?
                WHERE job_id = ?
                """,
                (
                    "Backend restarted during investigation",
                    utc_now(),
                    job_id
                )
            )

            insert_event(
                conn,
                job_id,
                "job_interrupted",
                {"status": "INTERRUPTED"}
            )

        return len(rows)