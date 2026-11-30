from dataclasses import dataclass
from math import ceil
from secrets import token_urlsafe
from threading import BoundedSemaphore
from time import time
from uuid import UUID, uuid4

import jwt
from argon2 import PasswordHasher, Type, exceptions
from fastapi import HTTPException

from auth.settings import AuthSettings


_HASHER = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1, type=Type.ID)
_HASH_SLOTS = BoundedSemaphore(2)
ALGORITHM = "HS256"
ISSUER = "opsgraph-ai"
AUDIENCE = "opsgraph-console"


@dataclass(frozen=True)
class Ticket:
    user_id: str
    session_id: str
    expires_at: int


def hash_password(password: str) -> str:
    if not _HASH_SLOTS.acquire(blocking=False):
        raise HTTPException(429, "Password service is busy. Try again shortly.", headers={"Retry-After": "2"})
    try:
        return _HASHER.hash(password)
    finally:
        _HASH_SLOTS.release()


def verified_hash(encoded: str, password: str) -> tuple[bool, str | None]:
    if not _HASH_SLOTS.acquire(blocking=False):
        raise HTTPException(429, "Password service is busy. Try again shortly.", headers={"Retry-After": "2"})
    try:
        _HASHER.verify(encoded, password)
        replacement = _HASHER.hash(password) if _HASHER.check_needs_rehash(encoded) else None
        return True, replacement
    except (exceptions.VerificationError, exceptions.InvalidHashError):
        return False, None
    finally:
        _HASH_SLOTS.release()


def dummy_hash() -> str:
    return hash_password(token_urlsafe(32))


def issue(settings: AuthSettings, user_id: str, session_id: str | None = None) -> tuple[str, Ticket]:
    now = time()
    ticket = Ticket(user_id, session_id or str(uuid4()), ceil(now + settings.ttl))
    encoded = jwt.encode({
        "sub": ticket.user_id,
        "jti": ticket.session_id,
        "iat": int(now),
        "nbf": int(now),
        "exp": ticket.expires_at,
        "iss": ISSUER,
        "aud": AUDIENCE,
    }, settings.key, algorithm=ALGORITHM)
    return encoded, ticket


def read_ticket(settings: AuthSettings, encoded: str | None) -> Ticket | None:
    if not encoded or len(encoded) > 2048:
        return None
    try:
        claims = jwt.decode(
            encoded, settings.key, algorithms=[ALGORITHM], issuer=ISSUER, audience=AUDIENCE,
            options={"require": ["sub", "jti", "iat", "nbf", "exp", "iss", "aud"], "strict_aud": True},
        )
        if type(claims["exp"]) is int:
            return Ticket(str(UUID(claims["sub"])), str(UUID(claims["jti"])), claims["exp"])
    except (jwt.InvalidTokenError, ValueError, TypeError, OverflowError):
        pass
    return None
