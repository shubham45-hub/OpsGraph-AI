from typing import TypedDict

from remediation.policy import Action, Scenario


class Metrics(TypedDict):
    pool_percent: int
    error_percent: int
    pool_generation: int
    worker_generation: int


BASELINE: Metrics = {
    "pool_percent": 95, "error_percent": 12,
    "pool_generation": 1, "worker_generation": 1,
}


def apply_action(action: Action, before: Metrics, scenario: Scenario) -> Metrics:
    after = before.copy()
    if action == "inspect_health":
        return after
    if action == "reset_connection_pool":
        after.update(
            pool_percent=35,
            error_percent=8 if scenario == "verification_failure" else 1,
            pool_generation=before["pool_generation"] + 1,
        )
    elif action == "restart_worker":
        after.update(
            error_percent=8 if scenario == "verification_failure" else 1,
            worker_generation=before["worker_generation"] + 1,
        )
    else:
        raise ValueError("Action is outside the simulation allowlist")
    return after


def verify_health(metrics: Metrics) -> dict:
    checks = {
        "pool_usage_at_most_75_percent": metrics["pool_percent"] <= 75,
        "error_rate_at_most_2_percent": metrics["error_percent"] <= 2,
    }
    return {"passed": all(checks.values()), "checks": checks, "metrics": metrics}
