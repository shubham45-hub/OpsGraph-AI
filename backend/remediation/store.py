import json
import sqlite3
from collections.abc import Callable
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from database.connection import utc_now
from cloud import database as postgres
from remediation.policy import MAX_REVISIONS, AcceptedDecision, Decision, StartReview


TERMINAL = {"RECOVERED", "REJECTED", "ROLLED_BACK", "ROLLBACK_FAILED", "FAILED"}


class Conflict(ValueError):
    pass


class ReviewStore:
    def __init__(self, directory: Path):
        self.path = directory / "remediation.db"

    @contextmanager
    def connect(self):
        if postgres.enabled():
            with postgres.connection() as conn:
                yield conn
            return
        connection = sqlite3.connect(self.path, timeout=5)
        connection.row_factory = sqlite3.Row
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def initialize(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS remediation_runs (
                    id TEXT PRIMARY KEY,
                    job_id TEXT NOT NULL,
                    incident_id TEXT NOT NULL,
                    investigation_id TEXT NOT NULL,
                    service_name TEXT NOT NULL,
                    scenario TEXT NOT NULL,
                    status TEXT NOT NULL,
                    context_json TEXT NOT NULL,
                    view_json TEXT NOT NULL DEFAULT '{}',
                    pending_json TEXT,
                    created_at TEXT NOT NULL,
                    UNIQUE (investigation_id, scenario)
                );
                CREATE UNIQUE INDEX IF NOT EXISTS one_active_remediation
                    ON remediation_runs(incident_id)
                    WHERE status IN ('QUEUED', 'RUNNING', 'AWAITING_APPROVAL');
                CREATE TABLE IF NOT EXISTS remediation_events (
                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    event_key TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    UNIQUE (run_id, event_key)
                );
            """)

    @staticmethod
    def add_event(conn, run_id: str, key: str, kind: str, payload: dict):
        conn.execute(
            """INSERT INTO remediation_events
               (run_id, event_key, event_type, payload_json, created_at)
               VALUES (?, ?, ?, ?, ?) ON CONFLICT(run_id, event_key) DO NOTHING""",
            (run_id, key, kind, json.dumps(payload), utc_now()),
        )

    @staticmethod
    def public(row) -> dict:
        result = dict(row)
        for key in ("context_json", "pending_json"):
            result.pop(key)
        view = json.loads(result.pop("view_json"))
        review = view.get("review")
        if review:
            review.pop("fingerprint")
        if result["status"] != "AWAITING_APPROVAL":
            view["review"] = None
        return {**result, **view}

    @staticmethod
    def read_row(conn, run_id: str):
        row = conn.execute("SELECT * FROM remediation_runs WHERE id = ?", (run_id,)).fetchone()
        if row is None:
            raise KeyError(run_id)
        return row

    def create(self, body: StartReview, case: dict) -> dict:
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            existing = conn.execute(
                """SELECT * FROM remediation_runs WHERE investigation_id = ? AND scenario = ?""",
                (case["investigation_id"], body.scenario),
            ).fetchone()
            if existing is not None:
                return self.public(existing)
            active = conn.execute(
                """SELECT 1 FROM remediation_runs WHERE incident_id = ?
                   AND status IN ('QUEUED', 'RUNNING', 'AWAITING_APPROVAL')""",
                (case["incident_id"],),
            ).fetchone()
            if active:
                raise Conflict("Finish the active remediation review for this incident first.")
            run_id = str(uuid4())
            conn.execute(
                """INSERT INTO remediation_runs
                   (id, job_id, incident_id, investigation_id, service_name, scenario,
                    status, context_json, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, 'QUEUED', ?, ?)""",
                (run_id, body.job_id, case["incident_id"], case["investigation_id"],
                 case["service_name"], body.scenario, json.dumps(case["context"]), utc_now()),
            )
            self.add_event(conn, run_id, "queued", "workflow_queued", {"scenario": body.scenario})
            return self.public(self.read_row(conn, run_id))

    def get(self, run_id: str) -> dict:
        with self.connect() as conn:
            return self.public(self.read_row(conn, run_id))

    def list_runs(self, job_id: str | None, limit: int, offset: int) -> list[dict]:
        with self.connect() as conn:
            rows = conn.execute(
                """SELECT * FROM remediation_runs WHERE (CAST(? AS TEXT) IS NULL OR job_id = ?)
                   ORDER BY (status = 'AWAITING_APPROVAL') DESC, created_at DESC, id
                   LIMIT ? OFFSET ?""",
                (job_id, job_id, limit, offset),
            )
            return [self.public(row) for row in rows]

    def decide(self, run_id: str, body: Decision, check_current: Callable) -> dict:
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = self.read_row(conn, run_id)
            key = f"{body.review_id}:decision"
            known = conn.execute(
                "SELECT payload_json FROM remediation_events WHERE run_id = ? AND event_key = ?",
                (run_id, key),
            ).fetchone()
            if known and json.loads(known["payload_json"]) == body.model_dump():
                return self.public(row)
            review = json.loads(row["view_json"]).get("review")
            if row["status"] != "AWAITING_APPROVAL" or not review or (
                body.review_id != review["review_id"] or body.plan_version != review["plan_version"]
            ):
                raise Conflict("This review is stale or already decided. Refresh the workflow.")
            if body.decision == "revise" and body.plan_version > MAX_REVISIONS:
                raise Conflict("All revisions have been used. Approve or reject this version.")
            if body.decision == "approve":
                check_current(row["incident_id"], row["investigation_id"])
            decision = AcceptedDecision(**body.model_dump(), fingerprint=review["fingerprint"])
            conn.execute(
                "UPDATE remediation_runs SET status = 'QUEUED', pending_json = ? WHERE id = ?",
                (decision.model_dump_json(), run_id),
            )
            self.add_event(conn, run_id, key, "decision_recorded", body.model_dump())
            return self.public(self.read_row(conn, run_id))

    def next_ready(self):
        with self.connect() as conn:
            row = conn.execute(
                """SELECT * FROM remediation_runs WHERE status IN ('QUEUED', 'RUNNING')
                   ORDER BY created_at, id LIMIT 1"""
            ).fetchone()
            if row is None:
                return None
            run = dict(row)
            run["context"] = json.loads(run.pop("context_json"))
            run["pending"] = json.loads(run.pop("pending_json") or "null")
            return run

    def project(self, run_id: str, status: str, view: dict, journal: list[dict]):
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            for event in journal:
                self.add_event(conn, run_id, event["key"], event["event_type"], event["payload"])
            conn.execute(
                """UPDATE remediation_runs SET status = ?, view_json = ?,
                   pending_json = CASE WHEN ? = 'RUNNING' THEN pending_json ELSE NULL END
                   WHERE id = ?""",
                (status, json.dumps(view), status, run_id),
            )

    def events(self, run_id: str, after_id: int) -> list[dict]:
        with self.connect() as conn:
            rows = conn.execute(
                """SELECT event_id, event_type, payload_json, created_at
                   FROM remediation_events WHERE run_id = ? AND event_id > ?
                   ORDER BY event_id LIMIT 100""",
                (run_id, after_id),
            )
            return [
                {"event_id": row["event_id"], "event_type": row["event_type"],
                 "payload": json.loads(row["payload_json"]), "created_at": row["created_at"]}
                for row in rows
            ]
