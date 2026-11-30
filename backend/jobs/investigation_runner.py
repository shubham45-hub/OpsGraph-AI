from jobs.job_repository import (
    record_node_completed
)


NODE_PROGRESS = {
    "detection": 10,
    "triage": 20,
    "supervisor": 25,
    "monitoring": 40,
    "rag": 60,
    "rca": 80,
    "validation": 90,
    "escalation": 95
}


def stream_investigation(
    graph,
    initial_state: dict,
    job: dict
):

    config = {
        "configurable": {
            "thread_id": job["thread_id"]
        },
        "recursion_limit": 30
    }

    progress = 0

    for update in graph.stream(
        initial_state,
        config=config,
        stream_mode="updates"
    ):

        for node, changes in update.items():

            if node.startswith("__"):
                continue

            progress = max(
                progress,
                NODE_PROGRESS.get(node, 0)
            )

            record_node_completed(
                job_id=job["job_id"],
                node=node,
                progress=progress
            )

    snapshot = graph.get_state(config)

    if snapshot.next:
        raise RuntimeError(
            "Graph stopped before completion"
        )

    return dict(snapshot.values)