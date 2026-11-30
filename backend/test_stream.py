
from uuid import uuid4

from graph.workflow import incident_graph


initial_state = {
    "incident_id": f"INC-{uuid4().hex}",

    "service_name": "Payment Service",

    "logs": """
    WARN: Connection pool usage 95%
    ERROR: Connection pool exhausted
    ERROR: Payment API returned HTTP 503
    """,

    "status": "NEW"
}


for update in incident_graph.stream(
    initial_state,
    stream_mode="updates"
):

    for node_name, node_output in update.items():

        print(f"\nAgent completed: {node_name}")

        print(node_output)
