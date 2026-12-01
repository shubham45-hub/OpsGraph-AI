import asyncio
import sqlite3
import psycopg

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    Query
)

from auth.dependencies import AuthorizedStream, Session, auth_service, current_session, require
from auth.permissions import Permission
from cloud.database import enabled
from cloud.fixtures import matched_case

from database import incident_repository

from schemas.job_schema import JobCreate

from jobs.job_repository import (
    create_job,
    get_job,
    get_events,
    list_active_jobs,
)

from streaming.sse import stream_job_events


router = APIRouter(
    prefix="/api/jobs",
    tags=["Investigation Jobs"],
    dependencies=[Depends(require(Permission.READ))]
)


def require_investigable_incident(incident_id: str, *, retry: bool = False):
    incident = incident_repository.get_incident(incident_id)
    if incident is None:
        raise HTTPException(404, "Incident not found")

    if enabled() and matched_case(incident["service_name"], incident["logs"]) is None:
        raise HTTPException(409, "Cloud investigations require a bundled synthetic exercise.")
    status = incident["status"]
    if not incident_repository.can_start_investigation(status, retry=retry):
        label = status.lower().replace("_", " ")
        raise HTTPException(409, f"An investigation cannot start while the incident is {label}.")


@router.post("", status_code=202, dependencies=[Depends(require(Permission.INVESTIGATE))])
def submit_job(body: JobCreate):

    require_investigable_incident(body.incident_id)

    try:

        return create_job(
            body.incident_id
        )

    except (sqlite3.IntegrityError, psycopg.IntegrityError):

        raise HTTPException(
            status_code=409,
            detail="Unable to create job; check active jobs"
        )


@router.get("/active")
def active_jobs(
    limit: int = Query(21, ge=1, le=100),
    offset: int = Query(0, ge=0, le=2**63 - 1),
):
    return list_active_jobs(limit, offset)


@router.get("/{job_id}")
def job_status(job_id: str):

    job = get_job(job_id)

    if job is None:
        raise HTTPException(
            status_code=404,
            detail="Job not found"
        )

    return job


@router.get("/{job_id}/timeline")
def job_timeline(
    job_id: str,
    after_id: int = Query(0, ge=0, le=2**63 - 1)
):

    job_status(job_id)

    return get_events(
        job_id,
        after_id
    )
@router.get("/{job_id}/events")
async def job_events(
    job_id: str,
    request: Request,
    after_id: int = Query(0, ge=0, le=2**63 - 1),
    session: Session = Depends(current_session),
):

    job = await asyncio.to_thread(
        get_job,
        job_id
    )

    if job is None:
        raise HTTPException(
            status_code=404,
            detail="Job not found"
        )

    last_event_id = request.headers.get(
        "last-event-id"
    )

    if last_event_id is not None:

        try:
            last_id = int(last_event_id)
            if not 0 <= last_id <= 2**63 - 1:
                raise ValueError
            after_id = max(after_id, last_id)

        except ValueError:

            raise HTTPException(
                status_code=400,
                detail="Invalid Last-Event-ID"
            )

    return AuthorizedStream(stream_job_events(request, job_id, after_id, session), auth_service(request), session)
@router.post(
    "/{job_id}/retry",
    status_code=202,
    dependencies=[Depends(require(Permission.INVESTIGATE))]
)
def retry_job(job_id: str):

    previous = job_status(job_id)

    if previous["status"] not in {
        "FAILED",
        "INTERRUPTED"
    }:

        raise HTTPException(
            status_code=409,
            detail="Job is not eligible for retry"
        )

    if previous["attempt"] >= 3:

        raise HTTPException(
            status_code=409,
            detail="Maximum retry attempts reached"
        )

    require_investigable_incident(previous["incident_id"], retry=True)

    try:

        return create_job(
            incident_id=previous["incident_id"],
            attempt=previous["attempt"] + 1
        )

    except (sqlite3.IntegrityError, psycopg.IntegrityError):

        raise HTTPException(
            status_code=409,
            detail="An active job already exists"
        )