"""Synthetic inputs used by the portfolio deployment and its offline provider."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Case:
    key: str
    label: str
    service_name: str
    logs: str
    query: str
    cause: str


CASES = (
    Case(
        "pool", "Checkout connection pool", "demo-checkout",
        "ERROR database connection pool exhausted\nWARN checkout retries increased\nERROR HTTP 503 from checkout",
        "Connection pool exhaustion and checkout retries",
        "The synthetic checkout connection pool appears exhausted.",
    ),
    Case(
        "network", "Catalog upstream timeout", "demo-catalog",
        "ERROR HTTP 504 calling upstream catalog\nWARN catalog retry budget exhausted",
        "Upstream HTTP 504 and network timeout investigation",
        "The synthetic catalog upstream appears to exceed its latency budget.",
    ),
    Case(
        "healthy", "Healthy deployment", "demo-status",
        "INFO synthetic deployment completed\nINFO health check passed",
        "Healthy service status and recovery check",
        "The fixture contains no failure signal.",
    ),
)
BY_KEY = {item.key: item for item in CASES}

DOCUMENTS = (
    ("fixture:pool", "runbooks", "Synthetic checkout pool",
     "Connection pool exhaustion surfaces as checkout retries and HTTP 503. Compare synthetic pool utilization and request errors before reviewing a pool-reset simulation."),
    ("fixture:network", "runbooks", "Synthetic catalog timeout",
     "Upstream HTTP 504 and network timeouts indicate delayed dependency responses. Compare simulated latency and retry counts during review."),
    ("fixture:healthy", "sops", "Synthetic recovery review",
     "A successful health check and stable error rates support fixture recovery. A reviewer checks the observations before closing the exercise."),
)


def matched_case(service, logs):
    return next((case for case in CASES if (service, logs) == (case.service_name, case.logs)), None)
