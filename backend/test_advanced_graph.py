
import json

from pathlib import Path
from uuid import uuid4

from graph.advanced_workflow import (
    advanced_graph
)


BASE_DIR = Path(
    __file__
).resolve().parent.parent


logs = (
    BASE_DIR
    / "sample_logs"
    / "payment_error.log"
).read_text(encoding="utf-8")


initial_state = {
    "incident_id": f"INC-{uuid4().hex}",

    "service_name": "Payment Service",

    "logs": logs,

    "max_attempts": 2,

    "status": "NEW"
}


config = {
    "recursion_limit": 30
}


for update in advanced_graph.stream(
    initial_state,

    config=config,

    stream_mode="updates"
):

    for node_name, output in update.items():

        print(
            f"\n===== {node_name.upper()} ====="
        )

        print(
            json.dumps(
                output,
                indent=2,
                ensure_ascii=False
            )
        )
