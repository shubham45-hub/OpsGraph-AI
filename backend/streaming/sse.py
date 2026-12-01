import asyncio
import json
from time import monotonic

from cloud.database import enabled

from auth.dependencies import SESSION_CLOSED, Session, stream_allowed
from jobs.job_repository import (
    get_job,
    get_events,
    TERMINAL_STATUSES
)


def encode_event(event: dict):

    return (
        f"id: {event['event_id']}\n"
        f"event: {event['event_type']}\n"
        f"data: {json.dumps(event)}\n\n"
    )


async def stream_job_events(
    request,
    job_id: str,
    after_id: int,
    session: Session,
):

    cursor = after_id

    idle_cycles = 0
    deadline = monotonic() + 25 if enabled() else float('inf')
    yield 'retry: 2000\n: connected\n\n'

    while monotonic() < deadline:

        if await request.is_disconnected():
            break

        if not await stream_allowed(request, session):
            yield SESSION_CLOSED
            return

        job = await asyncio.to_thread(
            get_job,
            job_id
        )

        if job is None:
            break

        events = await asyncio.to_thread(
            get_events,
            job_id,
            cursor
        )

        for event in events:
            if not await stream_allowed(request, session):
                yield SESSION_CLOSED
                return

            cursor = event["event_id"]

            yield encode_event(event)

        if events:
            idle_cycles = 0

        elif job["status"] in TERMINAL_STATUSES:
            yield 'event: stream_end\ndata: {}\n\n'
            return

        else:

            idle_cycles += 1

            if idle_cycles >= 15:

                yield ": heartbeat\n\n"

                idle_cycles = 0

        await asyncio.sleep(1)