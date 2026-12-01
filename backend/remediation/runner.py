import logging
import sqlite3

import psycopg
from collections.abc import Callable
from contextlib import closing
from pathlib import Path
from threading import Event, Lock, Thread

from langgraph.types import Command

from remediation.planner import propose
from remediation.policy import MAX_REVISIONS
from remediation.store import TERMINAL, ReviewStore
from remediation.workflow import open_graph


logger = logging.getLogger(__name__)


class RemediationRunner:
    def __init__(self, directory: Path, inference_lock: Lock, planner: Callable = propose):
        self.store = ReviewStore(directory)
        self.checkpoint_path = directory / "remediation_checkpoints.db"
        self.worker_lock_path = directory / "remediation_worker.db"
        self.inference_lock = inference_lock
        self.planner = planner
        self.stop_event = Event()
        self.thread = Thread(target=self.run, name="remediation-worker", daemon=True)

    def start(self):
        self.store.initialize()
        self.thread.start()

    def stop(self):
        self.stop_event.set()
        self.thread.join()

    def run(self):
        while not self.stop_event.is_set():
            try:
                self.tick()
            except Exception:
                logger.exception("Remediation worker iteration failed")
            self.stop_event.wait(0.5)

    def tick(self):
        with closing(sqlite3.connect(self.worker_lock_path, timeout=0)) as lock_db:
            try:
                lock_db.execute("BEGIN IMMEDIATE")
            except sqlite3.OperationalError as exc:
                if exc.sqlite_errorcode == sqlite3.SQLITE_BUSY:
                    return
                raise
            run = self.store.next_ready()
            if run is None or not self.inference_lock.acquire(blocking=False):
                return
            try:
                self.process(run)
            finally:
                self.inference_lock.release()

    def process(self, run):
        try:
            self.advance(run)
        except (sqlite3.OperationalError, psycopg.OperationalError):
            raise
        except Exception:
            logger.exception("Remediation execution failed for %s", run["id"])
            self.store.project(run["id"], "FAILED", {"needs_escalation": True}, [{
                "key": "failed", "event_type": "workflow_finished",
                "payload": {"status": "FAILED", "needs_escalation": True},
            }])

    def advance(self, run: dict):
        run_id = run["id"]
        pending = run["pending"]
        operation = pending["review_id"] if pending else "initial"
        config = {"configurable": {"thread_id": f"remediation-{run_id}"}, "recursion_limit": 24}
        with open_graph(self.checkpoint_path, self.planner) as graph:
            snapshot = graph.get_state(config)
            self.store.project(run_id, "RUNNING", self.view(snapshot.values), [{
                "key": f"{operation}:started", "event_type": "workflow_running", "payload": {},
            }])
            if not snapshot.created_at:
                if pending:
                    raise RuntimeError("An approved workflow is missing its checkpoint")
                graph_input = {
                    "context": run["context"], "scenario": run["scenario"], "version": 1,
                }
            elif snapshot.interrupts:
                current_id = snapshot.interrupts[0].id
                if not pending or pending["review_id"] != current_id:
                    self.finish_slice(run_id, snapshot)
                    return
                graph_input = Command(resume={current_id: pending})
            elif snapshot.next:
                graph_input = None
            else:
                self.finish_slice(run_id, snapshot)
                return

            for _ in graph.stream(graph_input, config, stream_mode="values", durability="sync"):
                saved = graph.get_state(config)
                self.store.project(run_id, "RUNNING", self.view(saved.values),
                                   saved.values.get("journal", []))
            self.finish_slice(run_id, graph.get_state(config))

    @staticmethod
    def view(values: dict) -> dict:
        keys = ("version", "plan", "verification", "rollback_result", "metrics")
        view = {key: values[key] for key in keys if key in values}
        view["probable_root_cause"] = values.get("context", {}).get("probable_root_cause")
        view["evidence"] = [
            {"id": item["id"], "source": item["source"]}
            for item in values.get("context", {}).get("evidence", [])
        ]
        return view

    def finish_slice(self, run_id: str, snapshot):
        values = snapshot.values
        view = self.view(values)
        journal = list(values.get("journal", []))
        if snapshot.interrupts:
            pause, = snapshot.interrupts
            review = {
                "review_id": pause.id,
                "plan_version": pause.value["plan_version"],
                "fingerprint": pause.value["fingerprint"],
                "revisions_remaining": MAX_REVISIONS - (pause.value["plan_version"] - 1),
            }
            view["review"] = review
            status = "AWAITING_APPROVAL"
            journal.append({
                "key": f"{pause.id}:review", "event_type": "approval_requested",
                "payload": {
                    "plan_version": review["plan_version"], "review_id": pause.id,
                    "scenario": pause.value["scenario"], "plan": pause.value["plan"],
                },
            })
        else:
            status = values.get("status")
            if snapshot.next or status not in TERMINAL:
                raise RuntimeError("Remediation stopped without a decision or outcome")
            view["needs_escalation"] = status != "RECOVERED"
            journal.append({
                "key": "finished", "event_type": "workflow_finished",
                "payload": {"status": status, "needs_escalation": view["needs_escalation"]},
            })
        self.store.project(run_id, status, view, journal)
