from fastapi import HTTPException

from database import incident_repository
from graph.persistent_graph import get_persistent_graph
from jobs.job_repository import get_job
from remediation.store import Conflict


def current_investigation(incident_id: str, investigation_id: str) -> tuple[dict, dict]:
    incident = incident_repository.get_incident(incident_id)
    if incident is None or incident["status"] != "AWAITING_REVIEW":
        raise Conflict("This incident needs a validated investigation awaiting review.")
    reports = incident_repository.get_investigations(incident_id)
    if not reports or reports[0]["investigation_id"] != investigation_id:
        raise Conflict("Open the latest investigation for this incident.")
    report = reports[0]["report"]
    if report.get("validation_passed") is not True:
        raise Conflict("The latest investigation did not pass evidence validation.")
    return incident, report


def load_case(job_id: str) -> dict:
    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Investigation job not found.")
    result = job.get("result") or {}
    if job["status"] != "SUCCEEDED" or result.get("status") != "AWAITING_REVIEW":
        raise Conflict("Remediation requires a completed, validated investigation.")

    incident_id = job["incident_id"]
    investigation_id = result["investigation_id"]
    incident, report = current_investigation(incident_id, investigation_id)
    analysis = report["analysis"]
    observed = [
        {"id": item["evidence_id"], "source": item["source"],
         "text": item["description"][:220]}
        for item in report["evidence"]
    ]
    if not observed:
        raise Conflict("The investigation report has no observed evidence.")
    cited = {
        ref for claim in analysis.get("supporting_claims", []) for ref in claim["evidence_ids"]
    }
    observed.sort(key=lambda item: (item["id"] not in cited, item["source"] != "log"))

    with get_persistent_graph() as graph:
        snapshot = graph.get_state({"configurable": {"thread_id": job["thread_id"]}})
    references = [
        {"id": f"KB-{item['chunk_id']}", "source": str(item["source"])[:120],
         "text": item["text"][:320]}
        for item in snapshot.values.get("retrieved_knowledge", [])[:3]
    ]
    return {
        "incident_id": incident_id,
        "investigation_id": investigation_id,
        "service_name": incident["service_name"],
        "context": {
            "service_name": incident["service_name"],
            "probable_root_cause": analysis["probable_root_cause"][:400],
            "recommended_resolution": [step[:180] for step in analysis["recommended_resolution"][:3]],
            "evidence": observed[:6] + references,
        },
    }
