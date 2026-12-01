import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path
from time import time
from uuid import uuid4

from database.connection import DATA_DIR
from cloud import database as postgres
from auth.permissions import Role
from auth.schemas import UserPatch
from auth.security import Ticket


AUTH_DB = DATA_DIR / "security.db"
_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('VIEWER', 'L1', 'L2', 'ADMIN')),
    enabled INTEGER NOT NULL CHECK (enabled IN (0, 1))
);
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id),
    expires_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS sessions_by_user ON sessions(user_id);
CREATE INDEX IF NOT EXISTS sessions_by_expiry ON sessions(expires_at);
CREATE TABLE IF NOT EXISTS security_audit (
    id INTEGER PRIMARY KEY,
    at INTEGER NOT NULL,
    event TEXT NOT NULL,
    actor_id TEXT,
    target_id TEXT,
    action TEXT
);
"""
_PUBLIC = "id, email, role, enabled"


class BootstrapConflict(Exception):
    """An admin or an account with the requested email already exists."""


class AuthStore:
    def __init__(self, path: Path = AUTH_DB):
        self.path = path

    @contextmanager
    def connect(self):
        if postgres.enabled():
            with postgres.connection(postgres.AUTH) as db:
                yield db
            return
        with closing(sqlite3.connect(self.path, timeout=5)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys = ON")
            with db:
                yield db

    def initialize(self):
        if postgres.enabled():
            return
        with self.connect() as db:
            db.execute("PRAGMA journal_mode = WAL")
            db.executescript(_SCHEMA)

    @staticmethod
    def record(db, event, actor_id=None, target_id=None, action=None):
        db.execute(
            "INSERT INTO security_audit(at, event, actor_id, target_id, action) VALUES (?, ?, ?, ?, ?)",
            (int(time()), event, actor_id, target_id, action),
        )

    def audit(self, event, actor_id=None, target_id=None, action=None):
        with self.connect() as db:
            self.record(db, event, actor_id, target_id, action)

    def create(self, email: str, encoded: str, *, bootstrap: bool = False) -> str | None:
        user_id = str(uuid4())
        role = Role.ADMIN if bootstrap else Role.VIEWER
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if bootstrap and db.execute("SELECT 1 FROM users WHERE role = 'ADMIN'").fetchone():
                raise BootstrapConflict
            result = db.execute(
                "INSERT INTO users VALUES (?, ?, ?, ?, ?) ON CONFLICT(email) DO NOTHING",
                (user_id, email, encoded, role, int(bootstrap)),
            )
            if not result.rowcount:
                if bootstrap:
                    raise BootstrapConflict
                self.record(db, "registration_received")
                return None
            self.record(
                db, "admin_bootstrapped" if bootstrap else "registration_pending",
                user_id if bootstrap else None, user_id,
            )
        return user_id

    def credential(self, email: str):
        with self.connect() as db:
            return db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()

    def start_session(self, ticket: Ticket, original_hash: str, rehash: str | None,
                      previous: Ticket | None):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            user = db.execute("SELECT * FROM users WHERE id = ?", (ticket.user_id,)).fetchone()
            if not user or not user["enabled"] or user["password_hash"] != original_hash:
                return None
            db.execute("DELETE FROM sessions WHERE expires_at <= ?", (int(time()),))
            db.execute("INSERT INTO sessions VALUES (?, ?, ?)", (ticket.session_id, ticket.user_id, ticket.expires_at))
            if rehash:
                db.execute("UPDATE users SET password_hash = ? WHERE id = ?", (rehash, ticket.user_id))
            if previous:
                self.delete_session(db, previous)
            self.record(db, "login_succeeded", ticket.user_id)
            return {name: user[name] for name in ("id", "email", "role", "enabled")}

    def session_user(self, ticket: Ticket):
        with self.connect() as db:
            scope_filter = """
              AND (users.role <> 'DEMO' OR EXISTS (
                  SELECT 1 FROM demo_workspaces d WHERE d.user_id = users.id AND d.expires_at > now()
              ))""" if postgres.enabled() else ""
            return db.execute(
                """
                SELECT users.id, users.email, users.role, users.enabled
                FROM sessions JOIN users ON sessions.user_id = users.id
                WHERE sessions.id = ? AND users.id = ? AND users.enabled = 1
                  AND sessions.expires_at >= ? AND sessions.expires_at > ?
                """ + scope_filter,
                (ticket.session_id, ticket.user_id, ticket.expires_at, time()),
            ).fetchone()

    def extend_session(self, previous: Ticket, renewed: Ticket) -> bool:
        with self.connect() as db:
            maximum = "GREATEST" if postgres.enabled() else "max"
            result = db.execute(
                f"""
                UPDATE sessions SET expires_at = {maximum}(expires_at, ?)
                WHERE id = ? AND user_id = ? AND expires_at > ? AND expires_at >= ?
                  AND EXISTS (SELECT 1 FROM users WHERE id = sessions.user_id AND enabled = 1)
                """,
                (renewed.expires_at, previous.session_id, previous.user_id, time(), previous.expires_at),
            )
            return bool(result.rowcount)

    def delete_session(self, db, ticket: Ticket):
        result = db.execute("DELETE FROM sessions WHERE id = ? AND user_id = ?", (ticket.session_id, ticket.user_id))
        if result.rowcount:
            self.record(db, "session_revoked", ticket.user_id)

    def revoke(self, ticket: Ticket):
        with self.connect() as db:
            self.delete_session(db, ticket)

    def users(self, limit: int, offset: int):
        with self.connect() as db:
            return [dict(row) for row in db.execute(
                f"SELECT {_PUBLIC} FROM users ORDER BY email LIMIT ? OFFSET ?", (limit, offset),
            )]

    def update(self, actor: str, target: str, change: UserPatch):
        with self.connect() as db:
            result = db.execute(
                """
                UPDATE users SET role = ?, enabled = ?
                WHERE id = ? AND role NOT IN ('ADMIN', 'DEMO')
                RETURNING id, email, role, enabled
                """,
                (change.role, change.enabled, target),
            ).fetchone()
            if result:
                if not change.enabled:
                    db.execute("DELETE FROM sessions WHERE user_id = ?", (target,))
                self.record(db, "account_updated", actor, target,
                            f"{change.role}:{'enabled' if change.enabled else 'disabled'}")
                return dict(result)
            return None

    def audit_entries(self, limit: int, before_id: int | None):
        with self.connect() as db:
            return [dict(row) for row in db.execute(
                """
                SELECT id, at, event, actor_id, target_id, action FROM security_audit
                WHERE (CAST(? AS BIGINT) IS NULL OR id < ?) ORDER BY id DESC LIMIT ?
                """,
                (before_id, before_id, limit),
            )]
