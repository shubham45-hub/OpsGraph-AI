from time import time
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute

from auth.dependencies import AuthService, Session, auth_service, current_session, require
from auth.permissions import GRANTS, Permission
from auth.rate_limit import throttle
from auth.schemas import AuditEntry, Credentials, PublicUser, Registration, SessionView, UserPatch
from auth.security import hash_password, issue, verified_hash
from auth.settings import COOKIE
from cloud import database as postgres
from cloud.accounts import account_scope


class PrivateInputRoute(APIRoute):
    def get_route_handler(self):
        handle = super().get_route_handler()

        async def safe_validation(request: Request):
            try:
                return await handle(request)
            except RequestValidationError:
                return JSONResponse({"detail": "Check the account fields and try again."}, status_code=422)

        return safe_validation


router = APIRouter(prefix="/api/auth", tags=["Accounts and security"], route_class=PrivateInputRoute)
Auth = Annotated[AuthService, Depends(auth_service)]


def set_session_cookie(response: Response, auth: AuthService, token: str):
    response.set_cookie(
        COOKIE, token, max_age=auth.settings.ttl, httponly=True,
        secure=auth.settings.secure_cookie, samesite="strict", path="/",
    )


def session_view(session: Session) -> SessionView:
    return SessionView(
        user=session.user, permissions=sorted(GRANTS[session.user.role]),
        expires_at=session.ticket.expires_at,
        cloud_demo=postgres.enabled(),
        expires_in=max(0, session.ticket.expires_at - time()),
    )


@router.post("/register", status_code=202, dependencies=[Depends(throttle("register", 8, 60))])
def register(body: Registration, auth: Auth):
    if postgres.enabled():
        raise HTTPException(403, "Ask the project owner for a demo account.")
    auth.store.create(body.email, hash_password(body.password.get_secret_value()))
    return {"message": "Request received. An administrator must activate new accounts."}


@router.post("/login", response_model=SessionView, dependencies=[Depends(throttle("login", 20, 60))])
def login(body: Credentials, request: Request, response: Response, auth: Auth):
    key = auth.limits.identity(body.email)
    retry = auth.limits.take("login_account", key, 8, 60)
    if retry:
        raise HTTPException(429, "Too many sign-in attempts. Try again shortly.", headers={"Retry-After": str(retry)})

    row = auth.store.credential(body.email)
    encoded = row["password_hash"] if row else auth.dummy
    verified, replacement = verified_hash(encoded, body.password.get_secret_value())
    if verified and row and row["enabled"] and (not postgres.enabled() or account_scope(row["id"])):
        token, ticket = issue(auth.settings, row["id"])
        previous = auth.ticket(request.cookies.get(COOKIE))
        if user := auth.store.start_session(ticket, encoded, replacement, previous):
            set_session_cookie(response, auth, token)
            return session_view(Session(ticket, PublicUser.model_validate(user)))

    auth.store.audit("login_failed", row["id"] if row else None)
    raise HTTPException(401, "Invalid credentials or account unavailable.")


@router.get("/me", response_model=SessionView)
def me(session: Annotated[Session, Depends(current_session)]):
    return session_view(session)


@router.post("/activity", response_model=SessionView)
def record_activity(response: Response, auth: Auth,
                    session: Annotated[Session, Depends(current_session)]):
    token, renewed = issue(auth.settings, session.ticket.user_id, session.ticket.session_id)
    if not auth.store.extend_session(session.ticket, renewed):
        raise HTTPException(401, "Sign in to continue.")
    set_session_cookie(response, auth, token)
    return session_view(Session(renewed, session.user))


@router.post("/logout", status_code=204, dependencies=[Depends(throttle("logout", 30, 60))])
def logout(request: Request, response: Response, auth: Auth):
    if ticket := auth.ticket(request.cookies.get(COOKIE)):
        auth.store.revoke(ticket)
    response.delete_cookie(COOKIE, path="/", httponly=True, secure=auth.settings.secure_cookie, samesite="strict")


@router.get("/users", response_model=list[PublicUser], dependencies=[Depends(require(Permission.USERS))])
def users(auth: Auth, limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0, le=2**63 - 1)):
    return auth.store.users(limit, offset)


@router.patch("/users/{user_id}", response_model=PublicUser)
def update_user(user_id: UUID, body: UserPatch, auth: Auth,
                session: Annotated[Session, Depends(require(Permission.USERS))]):
    result = auth.store.update(session.ticket.user_id, str(user_id), body)
    if result is None:
        raise HTTPException(404, "Editable account not found.")
    return result


@router.get("/audit", response_model=list[AuditEntry])
def audit(auth: Auth, session: Annotated[Session, Depends(require(Permission.AUDIT))],
          limit: int = Query(50, ge=1, le=100), before_id: int | None = Query(None, ge=1, le=2**63 - 1)):
    return auth.store.audit_entries(limit, before_id)
