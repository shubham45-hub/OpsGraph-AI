
import json

from uuid import uuid4
from pathlib import Path

from graph.workflow import incident_graph


BASE_DIR = Path(__file__).resolve().parent.parent

log_file = (
    BASE_DIR
    / "sample_logs"
    / "payment_error.log"
)

logs = log_file.read_text(
    encoding="utf-8"
)


initial_state = {
    "incident_id": f"INC-{uuid4().hex}",
    "service_name": "Payment Service",
    "logs": logs,
    "status": "NEW"
}


result = incident_graph.invoke(
    initial_state
)


print("\n===== INCIDENT REPORT =====\n")

print(
    json.dumps(
        result["report"],
        indent=4,
        ensure_ascii=False
    )
)
