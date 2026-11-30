
from typing import Literal

from graph.state import IncidentState


def route_incident(
    state: IncidentState
) -> Literal["investigate", "normal"]:

    if state["incident_detected"]:

        return "investigate"

    return "normal"
