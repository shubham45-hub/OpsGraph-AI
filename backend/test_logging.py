from observability.logger import setup_logging

logger = setup_logging()

logger.info(
    "Agent execution completed",
    extra={
        "agent": "root_cause",
        "duration_ms": 8420,
        "status": "SUCCESS"
    }
)