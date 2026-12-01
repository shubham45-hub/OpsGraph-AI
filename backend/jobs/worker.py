import logging

import psycopg

from threading import Thread, Event

from database.incident_repository import InvalidIncidentTransition
from jobs.job_repository import (
    claim_next_job,
    finish_job
)


logger = logging.getLogger(__name__)


class InvestigationWorker:

    def __init__(
        self,
        execute_investigation,
        inference_lock
    ):

        self.execute_investigation = (
            execute_investigation
        )

        self.inference_lock = inference_lock

        self.stop_event = Event()

        self.thread = None


    def start(self):

        if self.thread and self.thread.is_alive():
            return

        self.stop_event.clear()

        self.thread = Thread(
            target=self.run,
            name="investigation-worker",
            daemon=True
        )

        self.thread.start()


    def stop(self):

        self.stop_event.set()

        if self.thread:
            self.thread.join(timeout=5)


    def run(self):

        while not self.stop_event.is_set():

            if not self.inference_lock.acquire(
                blocking=False
            ):
                self.stop_event.wait(1)
                continue

            try:

                job = claim_next_job()

                if job is not None:
                    self.process(job)

            except Exception:

                logger.exception(
                    "Worker iteration failed"
                )

            finally:

                self.inference_lock.release()

            self.stop_event.wait(1)


    def process(self, job):
        if job.get("exhausted"):
            return

        try:

            result = self.execute_investigation(
                job
            )

            finish_job(
                job_id=job["job_id"],
                status="SUCCEEDED",
                result=result
            )

        except psycopg.OperationalError:
            raise

        except InvalidIncidentTransition as exc:
            finish_job(job_id=job["job_id"], status="FAILED", error=str(exc))

        except Exception:

            logger.exception(
                "Investigation failed: %s",
                job["job_id"]
            )

            finish_job(
                job_id=job["job_id"],
                status="FAILED",
                error="Investigation execution failed"
            )