import sqlite3

from contextlib import contextmanager

from database.connection import DATA_DIR
from cloud import database as postgres


JOB_DB = DATA_DIR / "jobs.db"


@contextmanager
def job_connection():
    if postgres.enabled():
        with postgres.connection() as conn:
            yield conn
        return

    DATA_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    conn = sqlite3.connect(
        JOB_DB,
        timeout=10
    )

    conn.row_factory = sqlite3.Row

    conn.execute("PRAGMA foreign_keys = ON")

    try:
        yield conn
        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()
def initialize_job_database():

    with job_connection() as conn:

        conn.execute("PRAGMA journal_mode = WAL")

        conn.executescript("""
            CREATE TABLE IF NOT EXISTS jobs (

                job_id TEXT PRIMARY KEY,

                incident_id TEXT NOT NULL,

                thread_id TEXT NOT NULL UNIQUE,

                status TEXT NOT NULL
                    CHECK(status IN (
                        'QUEUED',
                        'RUNNING',
                        'SUCCEEDED',
                        'FAILED',
                        'INTERRUPTED'
                    )),

                progress INTEGER DEFAULT 0
                    CHECK(progress BETWEEN 0 AND 100),

                attempt INTEGER DEFAULT 1,

                result_json TEXT,

                error TEXT,

                created_at TEXT NOT NULL,

                started_at TEXT,

                finished_at TEXT
            );

            CREATE TABLE IF NOT EXISTS job_events (

                event_id INTEGER PRIMARY KEY
                    AUTOINCREMENT,

                job_id TEXT NOT NULL,

                event_type TEXT NOT NULL,

                node TEXT,

                payload_json TEXT NOT NULL,

                created_at TEXT NOT NULL,

                FOREIGN KEY(job_id)
                    REFERENCES jobs(job_id)
                    ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS
                idx_jobs_status
            ON jobs(status, created_at);

            CREATE INDEX IF NOT EXISTS
                idx_events_job
            ON job_events(job_id, event_id);

            CREATE UNIQUE INDEX IF NOT EXISTS
                idx_active_incident_job
            ON jobs(incident_id)
            WHERE status IN ('QUEUED', 'RUNNING');
        """)