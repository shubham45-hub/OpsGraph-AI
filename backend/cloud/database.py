"""Postgres connection boundaries for cloud mode."""
import os
import re
from contextlib import contextmanager
from contextvars import ContextVar

import psycopg
from psycopg.rows import dict_row


AUTH = "ops_auth"
MAIN = "ops_main"
CATALOG = "ops_catalog"
WORKSPACE = ContextVar("workspace", default=None)
_SCOPE = re.compile(r"(?:ops_auth|ops_main|ops_catalog|demo_[a-f0-9]{32})\Z")


def enabled():
    return os.getenv("OPSGRAPH_CLOUD") == "1"


def scope_name(scope=None):
    value = scope or WORKSPACE.get()
    if not value or not _SCOPE.fullmatch(value):
        raise RuntimeError("A valid database workspace is required.")
    return value


@contextmanager
def workspace(scope):
    token = WORKSPACE.set(scope_name(scope))
    try:
        yield
    finally:
        WORKSPACE.reset(token)


def open_direct(url=None):
    return psycopg.connect(
        url or os.environ["DATABASE_DIRECT_URL"], autocommit=True,
        prepare_threshold=None, row_factory=dict_row, connect_timeout=6,
    )


def set_path(connection, scope, *, local):
    connection.execute(
        "SELECT set_config('search_path', %s, %s)",
        (f"pg_catalog, {scope_name(scope)}, public", local),
    )


class RepositoryConnection:
    """Keep the shared repositories' SQLite parameter format."""

    def __init__(self, connection, scope):
        self.connection = connection
        self.scope = scope

    def execute(self, sql, params=()):
        if sql.strip() == "BEGIN IMMEDIATE":
            # Existing SQLite write transactions serialize read/check/write sequences.
            return self.connection.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s, 13))",
                (self.scope,),
            )
        return self.connection.execute(sql.replace("?", "%s"), params or None)


@contextmanager
def connection(scope=None):
    scope = scope_name(scope)
    with psycopg.connect(
        os.environ["DATABASE_URL"], row_factory=dict_row, prepare_threshold=None,
        connect_timeout=6,
    ) as conn:
        set_path(conn, scope, local=True)
        conn.execute("SET LOCAL statement_timeout = '8s'")
        conn.execute("SET LOCAL lock_timeout = '4s'")
        yield RepositoryConnection(conn, scope)


@contextmanager
def saver():
    from langgraph.checkpoint.postgres import PostgresSaver

    with open_direct() as conn:
        set_path(conn, scope_name(), local=False)
        conn.execute("SET statement_timeout = '8s'")
        yield PostgresSaver(conn)
