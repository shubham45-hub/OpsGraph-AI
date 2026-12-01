"""A demand-driven background loop inside the single free web service."""
import logging
from threading import Event, Thread
from time import monotonic

from cloud.accounts import active_workspaces
from cloud.database import open_direct, workspace
from jobs.job_repository import claim_next_job


logger = logging.getLogger(__name__)
WORKER_LOCK = 13002


class CloudWorker:
    def __init__(self, investigations, remediation):
        self.investigations = investigations
        self.remediation = remediation
        self.ready = Event()
        self.stopping = Event()
        self.thread = Thread(target=self.run, daemon=True, name="cloud-queue")
        self.offset = 0

    def start(self):
        self.ready.set()
        self.thread.start()

    def wake(self):
        self.ready.set()

    def stop(self):
        self.stopping.set()
        self.ready.set()
        self.thread.join(timeout=5)

    def tick(self):
        # Session-level ownership survives each handler's independent commits. A second
        # Render process during deployment cannot advance the same graphs.
        with open_direct() as lock:
            if not lock.execute("SELECT pg_try_advisory_lock(%s) AS acquired", (WORKER_LOCK,)).fetchone()["acquired"]:
                return None
            scopes = active_workspaces()
            for position in range(len(scopes)):
                index = (self.offset + position) % len(scopes)
                with workspace(scopes[index]):
                    run = self.remediation.store.next_ready()
                    if run:
                        self.remediation.process(run)
                    else:
                        job = claim_next_job()
                        if job:
                            self.investigations.process(job)
                    if run or job:
                        self.offset = index + 1
                        return True
        return False

    def run(self):
        while not self.stopping.is_set():
            self.ready.wait()
            self.ready.clear()
            deadline = monotonic() + 60
            delay = 2
            while not self.stopping.is_set():
                try:
                    outcome = self.tick()
                    if outcome is False:
                        break
                    if outcome is True:
                        deadline = monotonic() + 60
                        delay = 2
                        continue
                except Exception:
                    logger.exception("Cloud queue iteration failed")
                if monotonic() >= deadline or self.stopping.wait(delay):
                    break
                delay = min(delay * 2, 12)
