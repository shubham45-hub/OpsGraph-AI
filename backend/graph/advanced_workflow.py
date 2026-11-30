
from langgraph.graph import (
    StateGraph,
    START,
    END
)

from graph.advanced_state import (
    AdvancedIncidentState
)

from graph.routing import route_incident
from agents.rag_agent import rag_agent

from agents.detection_agent import (
    detection_agent
)

from agents.triage_agent import (
    triage_agent
)

from agents.report_agent import (
    no_incident_agent
)

from agents.supervisor_agent import (
    supervisor_agent,
    route_supervisor
)

from agents.monitoring_agent import (
    monitoring_agent
)

from agents.structured_rca import (
    collect_log_evidence,
    structured_rca_agent
)

from agents.validation_agent import (
    validation_agent
)

from agents.escalation_agent import (
    escalation_agent,
    advanced_report_agent
)


builder = StateGraph(
    AdvancedIncidentState
)


builder.add_node(
    "detection", detection_agent
)

builder.add_node(
    "triage", triage_agent
)

builder.add_node(
    "collect_evidence", collect_log_evidence
)

builder.add_node(
    "supervisor", supervisor_agent
)

builder.add_node(
    "monitoring", monitoring_agent
)

builder.add_node(
    "rca", structured_rca_agent
)

builder.add_node(
    "validation", validation_agent
)

builder.add_node(
    "report", advanced_report_agent
)

builder.add_node(
    "escalation", escalation_agent
)

builder.add_node(
    "no_incident", no_incident_agent
)

builder.add_node(
    "rag",
    rag_agent
)


builder.add_edge(
    START, "detection"
)

builder.add_edge(
    "detection", "triage"
)


builder.add_conditional_edges(
    "triage",

    route_incident,

    {
        "investigate": "collect_evidence",

        "normal": "no_incident"
    }
)


builder.add_edge(
    "collect_evidence", "supervisor"
)


builder.add_conditional_edges(
    "supervisor",

    route_supervisor,

    {
        "monitor": "monitoring",

        "analyze": "rca",

        "report": "report",

        "escalate": "escalation"
    }
)


builder.add_edge("monitoring", "rag")
builder.add_edge("rag", "rca")

builder.add_edge(
    "rca", "validation"
)

builder.add_edge(
    "validation", "supervisor"
)


builder.add_edge(
    "report", END
)

builder.add_edge(
    "escalation", END
)

builder.add_edge(
    "no_incident", END
)


advanced_graph = builder.compile()
