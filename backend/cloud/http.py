"""Bind repository access to the signed-in account's workspace."""
import asyncio

import psycopg

from fastapi.responses import JSONResponse

from auth.settings import COOKIE
from cloud.accounts import account_scope
from cloud.database import workspace


async def dispatch(request, call_next):
    path = request.url.path
    if path in {"/", "/health"}:
        return await call_next(request)
    if path.startswith("/api/auth/"):
        response = await call_next(request)
        if path in {"/api/auth/login", "/api/auth/me"} and response.status_code == 200:
            request.app.state.worker.wake()
        return response
    if not path.startswith("/api/"):
        return JSONResponse({"detail": "This endpoint is unavailable in cloud mode."}, status_code=404)

    auth = request.app.state.auth
    ticket = auth.ticket(request.cookies.get(COOKIE))
    try:
        scope = await asyncio.to_thread(account_scope, ticket.user_id) if ticket else None
    except psycopg.OperationalError:
        return JSONResponse({"detail": "Database temporarily unavailable."}, status_code=503,
                            headers={"Cache-Control": "no-store"})
    if not scope:
        return JSONResponse({"detail": "Sign in to continue."}, status_code=401,
                            headers={"Cache-Control": "no-store"})
    with workspace(scope):
        # The API dependencies verify the active server-side session and RBAC.
        # Setting a scope here also carries it into thread offloads and SSE generators.
        response = await call_next(request)
    if response.status_code < 400 and request.method in {"POST", "PATCH", "DELETE"}:
        request.app.state.worker.wake()
    return response
