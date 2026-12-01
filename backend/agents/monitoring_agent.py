
from datetime import datetime, timezone

from cloud.database import enabled

from graph.advanced_state import (
    AdvancedIncidentState
)

from tools.monitoring_tools import (
    MONITORING_TOOLS
)

from schemas.incident_schema import Evidence


def monitoring_agent(
    state: AdvancedIncidentState
):

    current_round = state.get(
        "monitoring_round", 0
    ) + 1

    evidence = list(
        state.get("evidence", [])
    )

    metrics = {}

    timestamp = datetime.now(
        timezone.utc
    ).isoformat()

    for diagnostic_tool in (() if enabled() else MONITORING_TOOLS):

        try:

            result = diagnostic_tool.invoke({})

            metrics[diagnostic_tool.name] = result

            observation = Evidence(
                evidence_id=(
                    f"METRIC-{current_round}-"
                    f"{diagnostic_tool.name}"
                ),

                source="monitoring",

                description=(
                    f"Local development host at "
                    f"{timestamp}: {result}"
                )
            )

            evidence.append(
                observation.model_dump()
            )

        except Exception as exc:

            metrics[diagnostic_tool.name] = {
                "error": type(exc).__name__
            }

    return {
        "metrics": metrics,

        "evidence": evidence,

        "monitoring_round": current_round,

        "status": "COLLECTING_EVIDENCE"
    }
