import operator
import sqlite3

from cloud import database as postgres
from collections.abc import Callable
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated, TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from remediation.planner import propose
from remediation.policy import (
    ACTIONS, MAX_REVISIONS, AcceptedDecision, Draft, Scenario, assess_risk, fingerprint,
)
from remediation.simulation import BASELINE, Metrics, apply_action, verify_health


class RemediationState(TypedDict, total=False):
    context: dict
    scenario: Scenario
    version: int
    feedback: str
    draft: dict
    planner_source: str
    plan: dict
    decision: dict
    baseline: Metrics
    metrics: Metrics
    applied: list[dict]
    execution_failed: bool
    verification: dict
    rollback_result: dict
    status: str
    journal: Annotated[list[dict], operator.add]


def note(state: RemediationState, event_type: str, **payload) -> dict:
    suffix = f":{payload['step_number']}" if "step_number" in payload else ""
    return {
        "key": f"{state['version']}:{event_type}{suffix}",
        "event_type": event_type,
        "payload": {"plan_version": state["version"], **payload},
    }


def assess(state: RemediationState) -> dict:
    plan = assess_risk(Draft.model_validate(state["draft"]), state["planner_source"])
    plan["version"] = state["version"]
    return {"plan": plan, "journal": [note(state, "risk_assessed", risk=plan["risk"])]}


def review(state: RemediationState) -> dict:
    plan_hash = fingerprint(state["plan"], state["scenario"], state["version"])
    answer = interrupt({
        "plan_version": state["version"],
        "scenario": state["scenario"],
        "plan": state["plan"],
        "fingerprint": plan_hash,
    })
    decision = AcceptedDecision.model_validate(answer)
    if decision.plan_version != state["version"] or decision.fingerprint != plan_hash:
        raise ValueError("The decision does not match this plan")
    if decision.decision == "revise" and state["version"] > MAX_REVISIONS:
        raise ValueError("Revision limit reached")
    return {"decision": decision.model_dump()}


def revise(state: RemediationState) -> dict:
    return {"version": state["version"] + 1, "feedback": state["decision"]["reason"]}


def reject(state: RemediationState) -> dict:
    return {
        "status": "REJECTED",
        "journal": [note(state, "escalation_required", reason=state["decision"]["reason"])],
    }


def execute(state: RemediationState) -> dict:
    decision = AcceptedDecision.model_validate(state["decision"])
    plan_hash = fingerprint(state["plan"], state["scenario"], state["version"])
    if decision.decision != "approve" or (
        decision.plan_version != state["version"] or decision.fingerprint != plan_hash
    ):
        raise ValueError("Simulation requires approval for the exact plan")

    metrics = BASELINE.copy()
    applied = []
    events = [note(state, "simulation_started", metrics=metrics)]
    steps = state["plan"]["steps"]
    failed = False
    for index, step in enumerate(steps, start=1):
        action = step["action"]
        if action not in ACTIONS:
            raise ValueError("Unrecognized simulated action")
        if state["scenario"] == "action_failure" and index == len(steps):
            events.append(note(state, "action_failed", action=action, step_number=index))
            failed = True
            break
        before = metrics
        metrics = apply_action(action, before, state["scenario"])
        applied.append({"action": action, "before": before})
        events.append(note(state, "action_applied", action=action, step_number=index, metrics=metrics))
    return {
        "baseline": BASELINE.copy(), "metrics": metrics, "applied": applied,
        "execution_failed": failed, "journal": events,
    }


def verify(state: RemediationState) -> dict:
    result = verify_health(state["metrics"])
    return {
        "verification": result,
        "status": "RECOVERED" if result["passed"] else "VERIFY_FAILED",
        "journal": [note(state, "recovery_checked", **result)],
    }


def rollback(state: RemediationState) -> dict:
    metrics = state["metrics"]
    reverted = []
    for entry in reversed(state["applied"]):
        metrics = entry["before"]
        reverted.append(entry["action"])
    result = {
        "reason": "action_failed" if state["execution_failed"] else "verification_failed",
        "reverted_actions": reverted,
        "baseline_restored": metrics == state["baseline"],
        "metrics": metrics,
    }
    return {
        "metrics": metrics, "rollback_result": result,
        "status": "ROLLED_BACK" if result["baseline_restored"] else "ROLLBACK_FAILED",
        "journal": [
            note(state, "rollback_checked", **result),
            note(state, "escalation_required", reason=result["reason"]),
        ],
    }


def build_graph(checkpointer, planner: Callable = propose):
    def plan(state: RemediationState) -> dict:
        draft, source = planner(
            state["context"], state.get("feedback", ""), state.get("plan", {})
        )
        return {
            "draft": draft.model_dump(), "planner_source": source,
            "journal": [note(state, "plan_proposed", source=source)],
        }

    graph = StateGraph(RemediationState)
    graph.add_node("plan", plan)
    graph.add_node("risk", assess)
    graph.add_node("review", review)
    graph.add_node("revise", revise)
    graph.add_node("reject", reject)
    graph.add_node("execute", execute)
    graph.add_node("verify", verify)
    graph.add_node("rollback", rollback)
    graph.add_edge(START, "plan")
    graph.add_edge("plan", "risk")
    graph.add_edge("risk", "review")
    graph.add_conditional_edges(
        "review", lambda state: state["decision"]["decision"],
        {"approve": "execute", "revise": "revise", "reject": "reject"},
    )
    graph.add_edge("revise", "plan")
    graph.add_conditional_edges(
        "execute", lambda state: "rollback" if state["execution_failed"] else "verify",
        {"rollback": "rollback", "verify": "verify"},
    )
    graph.add_conditional_edges(
        "verify", lambda state: "recovered" if state["verification"]["passed"] else "rollback",
        {"recovered": END, "rollback": "rollback"},
    )
    graph.add_edge("rollback", END)
    graph.add_edge("reject", END)
    return graph.compile(checkpointer=checkpointer)


@contextmanager
def open_graph(path: Path, planner: Callable):
    if postgres.enabled():
        with postgres.saver() as saver:
            yield build_graph(saver, planner)
        return

    connection = sqlite3.connect(path, timeout=10, check_same_thread=False)
    try:
        saver = SqliteSaver(connection)
        saver.setup()
        yield build_graph(saver, planner)
    finally:
        connection.close()
