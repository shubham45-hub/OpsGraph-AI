
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TypedDict

from langgraph.graph import (
    StateGraph,
    START,
    END
)

from langgraph.checkpoint.sqlite import (
    SqliteSaver
)


class TestState(TypedDict):

    counter: int


def increment(state: TestState):

    return {
        "counter": state["counter"] + 1
    }


builder = StateGraph(TestState)

builder.add_node(
    "increment",
    increment
)

builder.add_edge(
    START,
    "increment"
)

builder.add_edge(
    "increment",
    END
)


config = {
    "configurable": {
        "thread_id": "test-thread-001"
    }
}


with TemporaryDirectory() as directory:

    db_path = str(
        Path(directory) / "test.db"
    )

    with SqliteSaver.from_conn_string(
        db_path
    ) as saver:

        graph = builder.compile(
            checkpointer=saver
        )

        result = graph.invoke(
            {"counter": 10},
            config
        )

        print("First execution:", result)

    with SqliteSaver.from_conn_string(
        db_path
    ) as saver:

        graph = builder.compile(
            checkpointer=saver
        )

        snapshot = graph.get_state(config)

        print(
            "Recovered state:",
            snapshot.values
        )

        assert snapshot.values["counter"] == 11

        for item in graph.get_state_history(
            config
        ):

            print(
                "Checkpoint:",
                item.values
            )
