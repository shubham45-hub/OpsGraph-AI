
from langgraph.graph import (
    StateGraph,
    START,
    END
)

from graph.state import IncidentState
from graph.routing import route_incident

from agents.detection_agent import detection_agent
from agents.triage_agent import triage_agent
from agents.log_agent import log_analysis_agent
from agents.root_cause_agent import root_cause_agent

from agents.report_agent import (
    report_agent,
    no_incident_agent
)


builder = StateGraph(IncidentState)


builder.add_node(
    "detection",
    detection_agent
)

builder.add_node(
    "triage",
    triage_agent
)

builder.add_node(
    "log_analysis",
    log_analysis_agent
)

builder.add_node(
    "root_cause",
    root_cause_agent
)

builder.add_node(
    "report",
    report_agent
)

builder.add_node(
    "no_incident",
    no_incident_agent
)


builder.add_edge(
    START,
    "detection"
)

builder.add_edge(
    "detection",
    "triage"
)


builder.add_conditional_edges(
    "triage",
    route_incident,
    {
        "investigate": "log_analysis",
        "normal": "no_incident"
    }
)


builder.add_edge(
    "log_analysis",
    "root_cause"
)

builder.add_edge(
    "root_cause",
    "report"
)

builder.add_edge(
    "report",
    END
)

builder.add_edge(
    "no_incident",
    END
)


incident_graph = builder.compile()
