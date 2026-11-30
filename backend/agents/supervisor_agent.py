
from graph.advanced_state import (
    AdvancedIncidentState
)


def supervisor_agent(
    state: AdvancedIncidentState
):

    attempts = state.get(
        "investigation_attempt", 0
    )

    max_attempts = state.get(
        "max_attempts", 2
    )

    monitoring_round = state.get(
        "monitoring_round", 0
    )

    if state.get("validation_passed", False):

        return {
            "next_action": "report"
        }

    if attempts >= max_attempts:

        return {
            "next_action": "escalate",

            "escalation_reason":
                "Investigation limit reached "
                "without successful validation."
        }

    if monitoring_round <= attempts:

        return {
            "next_action": "monitor"
        }

    return {
        "next_action": "analyze"
    }


def route_supervisor(
    state: AdvancedIncidentState
):

    return state["next_action"]
