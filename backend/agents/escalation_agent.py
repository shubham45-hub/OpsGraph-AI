
from datetime import datetime, timezone

from graph.advanced_state import (
    AdvancedIncidentState
)


def escalation_agent(
    state: AdvancedIncidentState
):

    priority = state["priority"]

    assigned_team = (
        "Major Incident Management"
        if priority == "P1"
        else "L2 Production Support"
    )

    report = {
        "incident_id": state["incident_id"],

        "service_name": state["service_name"],

        "priority": priority,

        "status": "ESCALATED",

        "assigned_team": assigned_team,

        "reason": state.get(
            "escalation_reason",
            "Automated investigation unsuccessful."
        ),

        "analysis_provider": state.get("analysis_provider"),

        "attempts": state.get(
            "investigation_attempt", 0
        ),

        "validation_errors": state.get(
            "validation_errors", []
        ),

        "latest_analysis": state.get(
            "structured_rca", {}
        ),

        "evidence": state.get(
            "evidence", []
        ),

        "generated_at": datetime.now(
            timezone.utc
        ).isoformat()
    }

    return {
        "status": "ESCALATED",

        "report": report
    }


def advanced_report_agent(
    state: AdvancedIncidentState
):

    report = {
        "incident_id": state["incident_id"],

        "service_name": state["service_name"],

        "priority": state["priority"],

        "status": "AWAITING_REVIEW",

        "attempts": state[
            "investigation_attempt"
        ],

        "analysis": state["structured_rca"],

        "analysis_provider": state.get("analysis_provider"),

        "retrieved_knowledge": state.get("retrieved_knowledge", []),

        "metrics": state.get("metrics", {}),

        "evidence": state.get("evidence", []),

        "validation_passed": state[
            "validation_passed"
        ],

        "generated_at": datetime.now(
            timezone.utc
        ).isoformat()
    }

    return {
        "status": "AWAITING_REVIEW",

        "report": report
    }
