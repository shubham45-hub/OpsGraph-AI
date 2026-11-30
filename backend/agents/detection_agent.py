
import re

from graph.state import IncidentState
from observability.agent_tracer import trace_agent


@trace_agent("detection")
def detection_agent(state: IncidentState):

    logs = state["logs"]

    error_count = 0
    warning_count = 0

    for line in logs.splitlines():

        if re.search(
            r"\b(ERROR|CRITICAL|FATAL)\b",
            line,
            re.IGNORECASE
        ):
            error_count += 1

        elif re.search(
            r"\b(WARN|WARNING)\b",
            line,
            re.IGNORECASE
        ):
            warning_count += 1

    incident_detected = (
        error_count > 0 or warning_count > 0
    )

    return {
        "error_count": error_count,
        "warning_count": warning_count,
        "incident_detected": incident_detected,
        "status": "DETECTED" if incident_detected else "NORMAL"
    }
