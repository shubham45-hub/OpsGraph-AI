"""Run as the database owner, outside the web process."""
import argparse
import getpass
from contextlib import contextmanager
import os
import sys
from pathlib import Path
from uuid import uuid4

from langgraph.checkpoint.postgres import PostgresSaver
from psycopg import sql
from pydantic import EmailStr, TypeAdapter

from auth.security import hash_password
from cloud.accounts import demo_scope
from cloud.database import AUTH, CATALOG, MAIN, open_direct, scope_name, set_path


SQL_DIR = Path(__file__).with_name("sql")
MAX_DEMOS = 12


def initialize_schema(conn, schema, filename):
    conn.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(scope_name(schema))))
    # DDL creates objects in the first entry. Runtime connections use pg_catalog first.
    conn.execute("SELECT set_config('search_path', %s, false)", (f"{schema}, pg_catalog, public",))
    conn.execute((SQL_DIR / filename).read_text(encoding="utf-8"))
    if filename == "workspace.sql":
        PostgresSaver(conn).setup()


def grant_runtime(conn, schema, role):
    if not role:
        return
    namespace, account = sql.Identifier(schema), sql.Identifier(role)
    conn.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(namespace, account))
    grants = sql.SQL("SELECT") if schema == CATALOG else sql.SQL("SELECT, INSERT, UPDATE, DELETE")
    conn.execute(sql.SQL("GRANT {} ON ALL TABLES IN SCHEMA {} TO {}").format(grants, namespace, account))
    if schema != CATALOG:
        conn.execute(sql.SQL("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA {} TO {}").format(namespace, account))


@contextmanager
def schema_lock(conn):
    conn.execute("SELECT pg_advisory_lock(13001)")
    try:
        yield
    finally:
        conn.execute("SELECT pg_advisory_unlock(13001)")


def migrate(conn, runtime_role=None):
    with schema_lock(conn):
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public")
        conn.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        for schema, filename in ((AUTH, "auth.sql"), (CATALOG, "catalog.sql"), (MAIN, "workspace.sql")):
            initialize_schema(conn, schema, filename)
            grant_runtime(conn, schema, runtime_role)
        set_path(conn, AUTH, local=False)
        demos = conn.execute("SELECT schema_name FROM demo_workspaces").fetchall()
        for demo in demos:
            schema = demo["schema_name"]
            initialize_schema(conn, schema, "workspace.sql")
            grant_runtime(conn, schema, runtime_role)


def create_demo(conn, email, password, days, runtime_role=None):
    if not 1 <= days <= 30 or not 16 <= len(password) <= 128:
        raise ValueError("Use a 16–128 character password and a 1–30 day lifetime.")
    email = TypeAdapter(EmailStr).validate_python(email).lower()
    user_id = str(uuid4())
    schema = demo_scope(user_id)
    encoded = hash_password(password)
    with schema_lock(conn):
        set_path(conn, AUTH, local=False)
        if conn.execute("SELECT count(*) AS total FROM demo_workspaces").fetchone()["total"] >= MAX_DEMOS:
            raise ValueError("Demo workspace limit reached. Purge expired demos first.")
        if conn.execute("SELECT 1 FROM users WHERE email = %s", (email,)).fetchone():
            raise ValueError("An account with that email already exists.")

        try:
            initialize_schema(conn, schema, "workspace.sql")
            grant_runtime(conn, schema, runtime_role)
            with conn.transaction():
                set_path(conn, AUTH, local=True)
                conn.execute("INSERT INTO users VALUES (%s, %s, %s, 'DEMO', 1)", (user_id, email, encoded))
                conn.execute(
                    "INSERT INTO demo_workspaces VALUES (%s, %s, now() + make_interval(days => %s))",
                    (user_id, schema, days),
                )
        except Exception:
            conn.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(schema)))
            raise
    return schema


def purge_expired(conn):
    with conn.transaction():
        # Coordinate teardown with both the worker and schema provisioning.
        conn.execute("SELECT pg_advisory_xact_lock(13002)")
        conn.execute("SELECT pg_advisory_xact_lock(13001)")
        set_path(conn, AUTH, local=True)
        rows = conn.execute("SELECT user_id, schema_name FROM demo_workspaces WHERE expires_at <= now()").fetchall()
        for row in rows:
            schema = scope_name(row["schema_name"])
            if schema != demo_scope(row["user_id"]):
                raise RuntimeError("Demo registry mismatch.")
            conn.execute("DELETE FROM sessions WHERE user_id = %s", (row["user_id"],))
            conn.execute("DELETE FROM demo_workspaces WHERE user_id = %s", (row["user_id"],))
            conn.execute("DELETE FROM users WHERE id = %s AND role = 'DEMO'", (row["user_id"],))
            conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))
    return len(rows)


def main():
    parser = argparse.ArgumentParser()
    subcommands = parser.add_subparsers(dest="command", required=True)
    subcommands.add_parser("upgrade")
    demo = subcommands.add_parser("demo")
    demo.add_argument("email")
    demo.add_argument("--days", type=int, default=7)
    subcommands.add_parser("purge-expired")
    args = parser.parse_args()
    role = os.getenv("OPSGRAPH_RUNTIME_ROLE")
    with open_direct(os.environ["MIGRATION_DATABASE_URL"]) as conn:
        if args.command == "upgrade":
            migrate(conn, role)
            print("PostgreSQL schema is ready.")
        elif args.command == "demo":
            if not sys.stdin.isatty():
                raise SystemExit("Run demo provisioning in an interactive terminal.")
            password = getpass.getpass("Demo password: ")
            if password != getpass.getpass("Confirm demo password: "):
                raise SystemExit("Passwords differ.")
            create_demo(conn, args.email, password, args.days, role)
            print("Demo account created.")
        else:
            print(f"Purged {purge_expired(conn)} expired workspace(s).")


if __name__ == "__main__":
    main()
