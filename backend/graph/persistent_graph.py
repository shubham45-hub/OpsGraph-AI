
import sqlite3

from contextlib import contextmanager
from cloud import database as postgres

from langgraph.checkpoint.sqlite import (
    SqliteSaver
)

from database.connection import (
    CHECKPOINT_PATH
)

from graph.advanced_workflow import (
    builder
)


@contextmanager
def get_persistent_graph():
    if postgres.enabled():
        with postgres.saver() as checkpointer:
            yield builder.compile(checkpointer=checkpointer)
        return


    connection = sqlite3.connect(
        CHECKPOINT_PATH,

        check_same_thread=False,

        timeout=10
    )

    try:

        checkpointer = SqliteSaver(
            connection
        )

        checkpointer.setup()

        graph = builder.compile(
            checkpointer=checkpointer
        )

        yield graph

    finally:

        connection.close()
