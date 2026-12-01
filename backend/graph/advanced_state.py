
from typing import Literal

from graph.state import IncidentState
from typing import NotRequired


class AdvancedIncidentState(
    IncidentState,
    total=False
):

    evidence: list[dict]

    metrics: dict

    monitoring_round: int

    investigation_attempt: int

    max_attempts: int

    analysis_provider: str
    structured_rca: dict

    validation_passed: bool

    validation_errors: list[str]

    next_action: Literal[
        "monitor",
        "analyze",
        "report",
        "escalate"
    ]

    escalation_reason: str
    retrieved_knowledge: NotRequired[list[dict]]

    rag_context: NotRequired[str]

    rag_query: NotRequired[str]

    rag_status: NotRequired[str]
