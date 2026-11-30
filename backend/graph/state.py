from typing import TypedDict, Literal


class IncidentState(TypedDict, total=False):

    incident_id: str

    service_name: str

    logs: str

    incident_detected: bool

    error_count: int

    warning_count: int

    priority: Literal[
        "P1", "P2", "P3", "P4", "NONE"
    ]

    log_analysis: str

    root_cause: str

    report: dict

    status: str
