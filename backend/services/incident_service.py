
import logging

import psycopg

from cloud.database import enabled
from cloud.fixtures import matched_case

from database import (
    incident_repository as repository
)

from graph.persistent_graph import (
    get_persistent_graph
)


logger = logging.getLogger(__name__)


def execute_graph(graph, initial_state, config, job=None):
    if job is not None:
        from jobs.investigation_runner import stream_investigation

        return stream_investigation(graph, initial_state, job)

    return graph.invoke(initial_state, config=config)


def investigate_incident(
    incident_id: str,
    job: dict | None = None
):
    incident = repository.get_incident(
        incident_id
    )

    if incident is None:

        raise KeyError("Incident not found")

    thread_id = incident["thread_id"] if job is None else job["thread_id"]
    durable_id = f"INV-{job['job_id']}" if enabled() and job else None
    if enabled() and matched_case(incident["service_name"], incident["logs"]) is None:
        raise repository.InvalidIncidentTransition("Start cloud investigations with a synthetic exercise.")
    if durable_id and job.get("recovered"):
        for saved in repository.get_investigations(incident_id):
            if saved["investigation_id"] == durable_id:
                return {"incident_id": incident_id, "thread_id": thread_id, "investigation_id": durable_id,
                        "status": saved["status"], "priority": saved["report"].get("priority", incident["priority"]),
                        "report": saved["report"]}

    retrying_interrupted_incident = (
        job is not None
        and (job.get("attempt", 1) > 1 or job.get("recovered"))
        and incident["status"] == "INVESTIGATING"
    )
    if not retrying_interrupted_incident:
        repository.update_status(
            incident_id,

            "INVESTIGATING",

            "AI investigation started"
        )

    config = {
        "configurable": {
            "thread_id": thread_id
        },

        "recursion_limit": 30
    }

    initial_state = {
        "incident_id": incident_id,

        "service_name":
            incident["service_name"],

        "logs": incident["logs"],

        "max_attempts": 2,

        "status": "NEW"
    }

    try:

        with get_persistent_graph() as graph:

            result = execute_graph(
                graph,
                initial_state,
                config,
                job=job
            )

        if not result.get(
            "incident_detected", False
        ):

            status = "NO_INCIDENT"

            priority = "NONE"

        else:

            status = result["status"]

            priority = result["priority"]

        report = result["report"]

        projection = {"investigation_id": durable_id} if durable_id else {}
        investigation_id = repository.save_investigation(incident_id, priority, status, report, **projection)

    except psycopg.OperationalError:
        raise

    except Exception:

        logger.exception(
            "Investigation failed: %s",
            incident_id
        )

        try:

            repository.update_status(
                incident_id,
                "FAILED",
                "Investigation execution failed"
            )

        except Exception:

            logger.exception(
                "Could not record failure status"
            )

        raise RuntimeError(
            "AI investigation failed"
        )

    return {
        "incident_id": incident_id,

        "thread_id": thread_id,

        "investigation_id": investigation_id,

        "status": status,

        "priority": priority,

        "report": report
    }


def get_checkpoint_history(
    incident_id: str
):

    incident = repository.get_incident(
        incident_id
    )

    if incident is None:

        raise KeyError("Incident not found")

    thread_id = incident["thread_id"]
    if enabled():
        from jobs.job_repository import latest_thread

        thread_id = latest_thread(incident_id) or thread_id
    config = {
        "configurable": {
            "thread_id": thread_id
        }
    }

    results = []

    with get_persistent_graph() as graph:

        for snapshot in graph.get_state_history(
            config,
            limit=50
        ):

            checkpoint_config = (
                snapshot.config["configurable"]
            )

            results.append({
                "checkpoint_id":
                    checkpoint_config.get(
                        "checkpoint_id"
                    ),

                "created_at":
                    snapshot.created_at,

                "next_nodes":
                    list(snapshot.next),

                "status":
                    snapshot.values.get(
                        "status"
                    ),

                "investigation_attempt":
                    snapshot.values.get(
                        "investigation_attempt",
                        0
                    )
            })

    return results

def execute_background_job(job):

    from services.incident_service import (
        investigate_incident
    )

    return investigate_incident(
        incident_id=job["incident_id"],
        job=job
    )
