
from graph.state import IncidentState


def triage_agent(state: IncidentState):

    logs = state["logs"].lower()

    if not state["incident_detected"]:

        priority = "NONE"

    elif any(
        keyword in logs
        for keyword in [
            "complete service outage",
            "all services unavailable",
            "total system failure"
        ]
    ):

        priority = "P1"

    elif any(
        keyword in logs
        for keyword in [
            "http 503",
            "connection pool exhausted",
            "database connection timeout",
            "http 504"
        ]
    ):

        priority = "P2"

    elif state["error_count"] > 0:

        priority = "P3"

    else:

        priority = "P4"

    return {
        "priority": priority
    }
