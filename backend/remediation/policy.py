import json
from dataclasses import dataclass
from hashlib import sha256
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator


Scenario = Literal["recoverable", "verification_failure", "action_failure"]
Action = Literal["inspect_health", "reset_connection_pool", "restart_worker"]
Choice = Literal["approve", "reject", "revise"]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=600)]
Identifier = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
MAX_REVISIONS = 2


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class StartReview(StrictModel):
    job_id: Identifier
    scenario: Scenario = "recoverable"


class DecisionRequest(StrictModel):
    review_id: Identifier
    plan_version: int = Field(ge=1, le=MAX_REVISIONS + 1, strict=True)
    decision: Choice
    reason: ShortText


class Decision(DecisionRequest):
    reviewer: Annotated[Identifier, StringConstraints(max_length=80)]


class AcceptedDecision(Decision):
    fingerprint: str


class ProposedStep(StrictModel):
    action: Action
    rationale: ShortText


class Draft(StrictModel):
    summary: ShortText
    steps: list[ProposedStep] = Field(min_length=1, max_length=3)
    evidence_ids: list[Identifier] = Field(min_length=1, max_length=6)

    @model_validator(mode="after")
    def unique_actions(self):
        if len({step.action for step in self.steps}) != len(self.steps):
            raise ValueError("Each simulated action can appear once per plan")
        return self


@dataclass(frozen=True)
class ActionPolicy:
    label: str
    risk: Literal["low", "medium", "high"]
    impact: str
    rollback: str


ACTIONS: dict[Action, ActionPolicy] = {
    "inspect_health": ActionPolicy(
        "Inspect simulated health", "low", "Read fixture metrics.",
        "No simulated state changes.",
    ),
    "reset_connection_pool": ActionPolicy(
        "Reset simulated connection pool", "medium",
        "Update fixture pool usage, error rate and pool generation.",
        "Restore the previous fixture pool usage, error rate and pool generation.",
    ),
    "restart_worker": ActionPolicy(
        "Restart simulated worker", "high",
        "Update fixture worker generation and error rate.",
        "Restore the previous fixture worker generation and error rate.",
    ),
}
RISK_RANK = {"low": 0, "medium": 1, "high": 2}


def assess_risk(draft: Draft, source: str) -> dict:
    steps = [
        {
            **step.model_dump(),
            "label": ACTIONS[step.action].label,
            "risk": ACTIONS[step.action].risk,
            "impact": ACTIONS[step.action].impact,
            "rollback": ACTIONS[step.action].rollback,
        }
        for step in draft.steps
    ]
    return {
        "summary": draft.summary,
        "evidence_ids": draft.evidence_ids,
        "source": source,
        "risk": max((step["risk"] for step in steps), key=RISK_RANK.__getitem__),
        "steps": steps,
    }


def fingerprint(plan: dict, scenario: Scenario, version: int) -> str:
    approved_content = {"plan": plan, "scenario": scenario, "version": version}
    return sha256(json.dumps(approved_content, sort_keys=True).encode()).hexdigest()
