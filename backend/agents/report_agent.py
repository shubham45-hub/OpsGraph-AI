
from datetime import datetime, timezone

from graph.state import IncidentState


def report_agent(state: IncidentState):

    report = {
        "incident_id": state["incident_id"],

        "service_name": state["service_name"],

        "priority": state["priority"],

        "error_count": state["error_count"],

        "warning_count": state["warning_count"],

        "log_analysis": state["log_analysis"],

        "root_cause": state["root_cause"],

        "status": "AWAITING_REVIEW",

        "generated_at": datetime.now(
            timezone.utc
        ).isoformat()
    }

    return {
        "report": report,
        "status": "AWAITING_REVIEW"
    }


def no_incident_agent(state: IncidentState):

    return {
        "status": "NORMAL",

        "report": {
            "incident_id": state["incident_id"],
            "service_name": state["service_name"],
            "priority": "NONE",
            "status": "NORMAL",
            "message": "No incident detected."
        }
    }
