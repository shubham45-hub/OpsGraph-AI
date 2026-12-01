import asyncio
from time import monotonic

from cloud.database import enabled

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from auth.dependencies import AuthorizedStream, SESSION_CLOSED, Session, auth_service, current_session, require, stream_allowed
from auth.permissions import Permission

from remediation.evidence import current_investigation, load_case
from remediation.policy import Decision, DecisionRequest, StartReview
from remediation.store import TERMINAL, Conflict, ReviewStore
from streaming.sse import encode_event


router = APIRouter(prefix="/api/remediations", tags=["Remediation"],
                   dependencies=[Depends(require(Permission.READ))])


def store(request: Request) -> ReviewStore:
    return request.app.state.remediation.store


def require_run(request: Request, run_id: str) -> dict:
    try:
        return store(request).get(run_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Remediation workflow not found.") from exc


@router.post("", status_code=202, dependencies=[Depends(require(Permission.PROPOSE))])
def start(body: StartReview, request: Request):
    try:
        return store(request).create(body, load_case(body.job_id))
    except Conflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("")
def list_runs(request: Request, job_id: str | None = None,
              limit: int = Query(30, ge=1, le=100), offset: int = Query(0, ge=0)):
    return store(request).list_runs(job_id, limit, offset)


@router.get("/{run_id}")
def get(run_id: str, request: Request):
    return require_run(request, run_id)


@router.post("/{run_id}/decisions", status_code=202)
def decide(run_id: str, body: DecisionRequest, request: Request,
           session: Session = Depends(require(Permission.REVIEW))):
    require_run(request, run_id)
    decision = Decision(**body.model_dump(), reviewer=f"user:{session.ticket.user_id}")
    try:
        return store(request).decide(run_id, decision, current_investigation)
    except Conflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/{run_id}/audit")
def audit(run_id: str, request: Request, after_id: int = Query(0, ge=0, le=2**63 - 1)):
    require_run(request, run_id)
    return store(request).events(run_id, after_id)


@router.get("/{run_id}/events")
async def events(run_id: str, request: Request, after_id: int = Query(0, ge=0, le=2**63 - 1),
                 session: Session = Depends(current_session)):
    await asyncio.to_thread(require_run, request, run_id)
    try:
        last_id = int(request.headers.get("Last-Event-ID", "0"))
        if not 0 <= last_id <= 2**63 - 1:
            raise ValueError
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid event cursor.") from exc
    cursor = max(after_id, last_id)

    async def stream():
        nonlocal cursor
        idle = 0
        deadline = monotonic() + 25 if enabled() else float('inf')
        yield 'retry: 2000\n: connected\n\n'
        while monotonic() < deadline and not await request.is_disconnected():
            if not await stream_allowed(request, session):
                yield SESSION_CLOSED
                return
            run = await asyncio.to_thread(store(request).get, run_id)
            batch = await asyncio.to_thread(store(request).events, run_id, cursor)
            for event in batch:
                cursor = event["event_id"]
                yield encode_event(event)
            if run["status"] in TERMINAL and len(batch) < 100:
                yield 'event: stream_end\ndata: {}\n\n'
                return
            idle = 0 if batch else idle + 1
            if idle == 10:
                yield ": heartbeat\n\n"
                idle = 0
            await asyncio.sleep(1)

    return AuthorizedStream(stream(), auth_service(request), session)
