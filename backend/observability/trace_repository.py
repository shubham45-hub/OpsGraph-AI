import os
import sqlite3

from pathlib import Path
from cloud import database as postgres


DATA_DIR = Path(
    os.getenv(
        "DATA_DIR",
        str(
            Path(__file__).resolve().parents[2]
            / "data"
        )
    )
)

TRACE_DB = DATA_DIR / "observability.db"


def initialize_trace_db():

    DATA_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    with sqlite3.connect(
        TRACE_DB,
        timeout=5
    ) as connection:

        connection.execute(
            "PRAGMA journal_mode=WAL"
        )

        connection.execute("""
            CREATE TABLE IF NOT EXISTS agent_traces (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                incident_id TEXT,
                agent_name TEXT NOT NULL,
                duration_ms REAL NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_traces_incident
            ON agent_traces(incident_id, id)
        """)


def save_trace(
    incident_id,
    agent_name,
    duration_ms,
    status,
    created_at
):

    connect = postgres.connection if postgres.enabled() else lambda: sqlite3.connect(TRACE_DB, timeout=5)
    with connect() as connection:
        connection.execute("""
            INSERT INTO agent_traces (
                incident_id,
                agent_name,
                duration_ms,
                status,
                created_at
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            incident_id,
            agent_name,
            duration_ms,
            status,
            created_at
        ))


def get_recent_traces(limit=100):

    limit = max(1, min(limit, 500))

    connect = postgres.connection if postgres.enabled() else lambda: sqlite3.connect(TRACE_DB, timeout=5)
    with connect() as connection:
        if not postgres.enabled():
            connection.row_factory = sqlite3.Row

        rows = connection.execute("""
            SELECT *
            FROM agent_traces
            ORDER BY id DESC
            LIMIT ?
        """, (limit,)).fetchall()

        return [dict(row) for row in rows]