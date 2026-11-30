from typing import TypedDict

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import interrupt, Command


class ApprovalState(TypedDict):
    decision: str


def approval_node(state):

    decision = interrupt({
        "message": "Approve simulated remediation?"
    })

    return {"decision": decision}


def test_human_approval():

    builder = StateGraph(ApprovalState)

    builder.add_node("approval", approval_node)

    builder.add_edge(START, "approval")
    builder.add_edge("approval", END)

    graph = builder.compile(
        checkpointer=InMemorySaver()
    )

    config = {
        "configurable": {
            "thread_id": "test-approval-001"
        }
    }

    paused = graph.invoke(
        {"decision": ""},
        config=config
    )

    assert "__interrupt__" in paused

    result = graph.invoke(
        Command(resume="APPROVED"),
        config=config
    )

    assert result["decision"] == "APPROVED"