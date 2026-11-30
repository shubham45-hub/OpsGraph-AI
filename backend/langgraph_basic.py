
from typing import TypedDict
from langgraph.graph import StateGraph, START, END


class LearningState(TypedDict):
    message: str


def first_node(state: LearningState):
    return {
        "message": state["message"] + " LangGraph"
    }


def second_node(state: LearningState):
    return {
        "message": state["message"] + " is working!"
    }


builder = StateGraph(LearningState)

builder.add_node("first", first_node)
builder.add_node("second", second_node)

builder.add_edge(START, "first")
builder.add_edge("first", "second")
builder.add_edge("second", END)

graph = builder.compile()

result = graph.invoke({
    "message": "Hello,"
})

print(result)
