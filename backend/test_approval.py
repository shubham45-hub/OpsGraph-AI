
from typing import TypedDict

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import interrupt, Command


class ApprovalState(TypedDict, total=False):
    proposal: str
    approved: bool


def approval_node(state: ApprovalState):

    decision = interrupt({
        "proposal": state["proposal"],
        "message": "Approve this diagnostic plan?"
    })

    return {
        "approved": decision is True
    }


builder = StateGraph(ApprovalState)

builder.add_node("approval", approval_node)

builder.add_edge(START, "approval")
builder.add_edge("approval", END)


graph = builder.compile(
    checkpointer=InMemorySaver()
)


config = {
    "configurable": {
        "thread_id": "approval-demo-001"
    }
}


paused_result = graph.invoke(
    {
        "proposal": "Inspect database connections"
    },
    config=config
)

print("Paused:", paused_result)


resumed_result = graph.invoke(
    Command(resume=True),
    config=config
)

print("Resumed:", resumed_result)
