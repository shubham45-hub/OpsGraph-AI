import json
import logging
import sys

from datetime import datetime, timezone
from contextvars import ContextVar


request_id_var = ContextVar(
    "request_id",
    default="-"
)


class JSONFormatter(logging.Formatter):

    def format(self, record):

        log_data = {
            "timestamp": datetime.fromtimestamp(
                record.created,
                timezone.utc
            ).isoformat(),

            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": request_id_var.get()
        }

        for field in (
            "agent",
            "duration_ms",
            "incident_id",
            "status"
        ):
            if hasattr(record, field):
                log_data[field] = getattr(
                    record,
                    field
                )

        if record.exc_info:
            log_data["error_type"] = (
                record.exc_info[0].__name__
            )

        return json.dumps(
            log_data,
            default=str
        )


def setup_logging():

    handler = logging.StreamHandler(sys.stdout)

    handler.setFormatter(JSONFormatter())

    logger = logging.getLogger("opsgraph")

    logger.setLevel(logging.INFO)

    logger.handlers.clear()

    logger.addHandler(handler)

    logger.propagate = False

    return logger