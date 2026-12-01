
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request
)

from auth.dependencies import require
from cloud.database import enabled
from cloud.fixtures import CASES, matched_case
from auth.permissions import Permission
from schemas.database_schema import (
    IncidentCreate,
    IncidentUpdate
)

from database import (
    incident_repository as repository
)

from services.incident_service import (
    investigate_incident,
    get_checkpoint_history
)


router = APIRouter(
    prefix="/api/incidents",

    tags=["Incident Management"],
    dependencies=[Depends(require(Permission.READ))]
)


def require_incident(incident_id: str):

    incident = repository.get_incident(
        incident_id
    )

    if incident is None:

        raise HTTPException(
            status_code=404,

            detail="Incident not found"
        )

    return incident


@router.get("/demo-scenarios")
def demo_scenarios():
    return [
        {"key": item.key, "label": item.label, "service_name": item.service_name, "logs": item.logs,
         "query": item.query}
        for item in CASES
    ] if enabled() else []


@router.post("", status_code=201, dependencies=[Depends(require(Permission.CREATE))])
def create(request: IncidentCreate):

    if enabled() and matched_case(request.service_name, request.logs) is None:
        raise HTTPException(422, "Select a bundled synthetic exercise.")
    try:
        return repository.create_incident(request.service_name, request.logs)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.get("")
def get_all(
    limit: int = Query(
        default=20,
        ge=1,
        le=100
    ),

    offset: int = Query(
        default=0,
        ge=0
    )
):

    return repository.list_incidents(
        limit,
        offset
    )


@router.get("/{incident_id}")
def get_one(incident_id: str):
    incident = require_incident(incident_id)
    return {
        **incident,
        "can_start_investigation": repository.can_start_investigation(incident["status"]),
    }


@router.patch("/{incident_id}/status", dependencies=[Depends(require(Permission.UPDATE))])
def change_status(
    incident_id: str,
    request: IncidentUpdate
):

    try:

        return repository.update_status(
            incident_id,

            request.status,

            request.reason
        )

    except KeyError:

        raise HTTPException(
            status_code=404,
            detail="Incident not found"
        )

    except ValueError as exc:

        raise HTTPException(
            status_code=409,
            detail=str(exc)
        )


@router.delete("/{incident_id}", dependencies=[Depends(require(Permission.DELETE))])
def delete(incident_id: str):

    try:

        return repository.delete_incident(
            incident_id
        )

    except KeyError:

        raise HTTPException(
            status_code=404,
            detail="Incident not found"
        )

    except ValueError as exc:

        raise HTTPException(
            status_code=409,
            detail=str(exc)
        )

@router.post("/{incident_id}/investigate", dependencies=[Depends(require(Permission.INVESTIGATE))])
def investigate(
    incident_id: str,
    request: Request
):

    if enabled():
        raise HTTPException(405, "Queue investigations through /api/jobs in cloud mode.")
    require_incident(incident_id)

    lock = request.app.state.inference_lock

    if not lock.acquire(blocking=False):

        raise HTTPException(
            status_code=429,

            detail="AI engine is busy"
        )

    try:

        return investigate_incident(
            incident_id
        )

    except KeyError:

        raise HTTPException(
            status_code=404,

            detail="Incident not found"
        )

    except ValueError as exc:

        raise HTTPException(
            status_code=409,

            detail=str(exc)
        )

    except RuntimeError:

        raise HTTPException(
            status_code=503,

            detail="AI investigation failed"
        )

    finally:

        lock.release()


@router.get("/{incident_id}/history")
def history(incident_id: str):

    require_incident(incident_id)

    return repository.get_history(
        incident_id
    )


@router.get("/{incident_id}/investigations")
def investigations(incident_id: str):

    require_incident(incident_id)

    return repository.get_investigations(
        incident_id
    )


@router.get("/{incident_id}/audit")
def audit(incident_id: str):

    require_incident(incident_id)

    return repository.get_audit_logs(
        incident_id
    )


@router.get("/{incident_id}/checkpoints")
def checkpoints(incident_id: str):

    require_incident(incident_id)

    return get_checkpoint_history(
        incident_id
    )
