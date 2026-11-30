from typing import TypedDict
from langgraph.graph import StateGraph, START, END


class TestState(TypedDict):
    errors: int
    priority: str


def classify_incident(state):
    if state["errors"] > 0:
        return {"priority": "P2"}

    return {"priority": "NONE"}


def test_graph_execution():

    builder = StateGraph(TestState)

    builder.add_node("classify", classify_incident)

    builder.add_edge(START, "classify")
    builder.add_edge("classify", END)

    graph = builder.compile()

    result = graph.invoke({
        "errors": 5,
        "priority": ""
    })

    assert result["priority"] == "P2"