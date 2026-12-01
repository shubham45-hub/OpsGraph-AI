import asyncio
from collections import Counter
from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request, Security
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.security import APIKeyCookie

from auth.permissions import GRANTS, Permission
from auth.rate_limit import RateLimits
from auth.schemas import PublicUser
from auth.security import Ticket, read_ticket
from auth.settings import COOKIE, AuthSettings
from auth.store import AuthStore
from cloud.database import enabled


@dataclass(frozen=True)
class Session:
    ticket: Ticket
    user: PublicUser


class AuthService:
    def __init__(self, settings: AuthSettings, store: AuthStore, dummy: str):
        self.settings = settings
        self.store = store
        self.dummy = dummy
        self.limits = RateLimits()
        self.streams = Counter()

    def ticket(self, cookie: str | None):
        return read_ticket(self.settings, cookie)

    def user(self, ticket: Ticket):
        row = self.store.session_user(ticket)
        return PublicUser.model_validate(dict(row)) if row else None


_cookie = APIKeyCookie(name=COOKIE, auto_error=False, scheme_name="SessionCookie")


def auth_service(request: Request) -> AuthService:
    return request.app.state.auth


def current_session(
    request: Request,
    cookie: str | None = Security(_cookie),
    auth: AuthService = Depends(auth_service),
) -> Session:
    ticket = auth.ticket(cookie)
    user = auth.user(ticket) if ticket else None
    if user is None:
        if cookie and not auth.limits.take("invalid_session_audit", request.client.host if request.client else "", 5, 60):
            auth.store.audit("session_denied")
        raise HTTPException(401, "Sign in to continue.")

    retry = auth.limits.take("active_user", ticket.user_id, 240, 60)
    if retry:
        raise HTTPException(429, "Too many requests. Try again shortly.", headers={"Retry-After": str(retry)})
    return Session(ticket, user)


def require(permission: Permission):
    def check(session: Session = Depends(current_session), auth: AuthService = Depends(auth_service)):
        actor = session.ticket.user_id
        if permission not in GRANTS[session.user.role]:
            if not auth.limits.take(f"denial:{permission}", actor, 4, 60):
                auth.store.audit("permission_denied", actor, action=permission)
            raise HTTPException(403, "Your role does not permit this action.")
        return session

    return check


class AuthorizedStream(StreamingResponse):
    def __init__(self, content, auth: AuthService, session: Session):
        super().__init__(content, media_type="text/event-stream", headers={
            "Cache-Control": "no-store", "X-Accel-Buffering": "no",
        })
        self.auth = auth
        self.actor = session.ticket.user_id

    async def __call__(self, scope, receive, send):
        streams = self.auth.streams
        limit = 8 if enabled() else 32
        if streams[self.actor] >= (2 if enabled() else 4) or streams.total() >= limit:
            response = JSONResponse(
                {"detail": "Too many live streams."}, status_code=429,
                headers={"Retry-After": "5", "Cache-Control": "no-store"},
            )
            await response(scope, receive, send)
            return

        streams[self.actor] += 1
        try:
            await super().__call__(scope, receive, send)
        finally:
            streams[self.actor] -= 1
            if streams[self.actor] == 0:
                del streams[self.actor]


async def stream_allowed(request: Request, session: Session):
    auth = auth_service(request)
    user = await asyncio.to_thread(auth.user, session.ticket)
    return user is not None and Permission.READ in GRANTS[user.role]


SESSION_CLOSED = "event: session_closed\ndata: {}\n\n"
