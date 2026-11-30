
from graph.advanced_state import (
    AdvancedIncidentState
)

from schemas.grounded_rca_schema import GroundedRCA
from schemas.incident_schema import RootCauseAnalysis

from pydantic import ValidationError

from observability.agent_tracer import trace_agent


@trace_agent("validation")
def validation_agent(
    state: AdvancedIncidentState
):

    errors = list(
        state.get("validation_errors", [])
    )

    raw_analysis = state.get(
        "structured_rca", {}
    )

    if not raw_analysis:

        errors.append(
            "No structured analysis available."
        )

        return {
            "validation_passed": False,

            "validation_errors": errors
        }

    is_grounded = (
        "supporting_claims" in raw_analysis
        or "knowledge_evidence_ids" in raw_analysis
    )
    schema = GroundedRCA if is_grounded else RootCauseAnalysis
    try:
        analysis = schema.model_validate(raw_analysis)
    except ValidationError:

        return {
            "validation_passed": False,

            "validation_errors": [
                "RCA schema validation failed."
            ]
        }

    if isinstance(analysis, GroundedRCA):
        evidence_ids = sorted({
            evidence_id
            for claim in analysis.supporting_claims
            for evidence_id in claim.evidence_ids
            if not evidence_id.startswith("KB-")
        })
        knowledge_check = validate_knowledge_references(
            raw_analysis,
            state.get("retrieved_knowledge", [])
        )
        errors.extend(
            f"Unknown knowledge evidence ID: {evidence_id}"
            for evidence_id in knowledge_check["invalid_ids"]
        )
        if not analysis.probable_root_cause:
            errors.append("No probable root cause supplied.")
        if not analysis.requires_human_review:
            errors.append("Remediation requires human review.")
    else:
        evidence_ids = analysis.evidence_ids

    evidence_map = {
        item["evidence_id"]: item

        for item in state.get("evidence", [])
    }

    if not evidence_ids:

        errors.append(
            "No evidence references supplied."
        )

    for evidence_id in evidence_ids:

        if evidence_id not in evidence_map:

            errors.append(
                f"Unknown evidence ID: {evidence_id}"
            )

    has_log_evidence = any(
        evidence_map.get(
            evidence_id, {}
        ).get("source") == "log"

        for evidence_id in evidence_ids
    )

    if not has_log_evidence:

        errors.append(
            "Diagnosis must reference log evidence."
        )

    if analysis.confidence < 0.6:

        errors.append(
            "Model-reported confidence is low."
        )

    if not analysis.diagnostic_steps:

        errors.append(
            "No diagnostic steps supplied."
        )

    return {
        "validation_passed": len(errors) == 0,

        "validation_errors": errors,

        "status": (
            "AWAITING_REVIEW"
            if not errors
            else "NEEDS_INVESTIGATION"
        )
    }

def validate_knowledge_references(
    report: dict,
    retrieved_knowledge: list
):

    valid_ids = {
        f"KB-{item['chunk_id']}"
        for item in retrieved_knowledge
    }

    cited_ids = set(
        report.get(
            "knowledge_evidence_ids",
            []
        )
    )

    for claim in report.get(
        "supporting_claims",
        []
    ):

        cited_ids.update(
            evidence_id
            for evidence_id
            in claim.get("evidence_ids", [])
            if evidence_id.startswith("KB-")
        )

    invalid_ids = cited_ids - valid_ids

    return {
        "valid": not invalid_ids,

        "invalid_ids":
            sorted(invalid_ids),

        "cited_knowledge_count":
            len(cited_ids)
    }
