"""Cloud account registry and workspace selection."""
from uuid import UUID

from cloud.database import AUTH, MAIN, connection


def demo_scope(user_id):
    return "demo_" + UUID(user_id).hex


def account_scope(user_id):
    with connection(AUTH) as conn:
        row = conn.execute(
            """SELECT u.role, d.schema_name, d.expires_at > now() AS active
               FROM users u LEFT JOIN demo_workspaces d ON d.user_id = u.id
               WHERE u.id = ? AND u.enabled = 1""",
            (user_id,),
        ).fetchone()
    if not row:
        return None
    if row["role"] == "DEMO" or row["schema_name"]:
        return row["schema_name"] if row["active"] and row["schema_name"] == demo_scope(user_id) else None
    return MAIN


def active_workspaces():
    with connection(AUTH) as conn:
        rows = conn.execute(
            """SELECT d.schema_name FROM demo_workspaces d
               JOIN users u ON d.user_id = u.id
               WHERE u.enabled = 1 AND d.expires_at > now()
               ORDER BY d.expires_at, d.user_id"""
        ).fetchall()
    return [MAIN, *(row["schema_name"] for row in rows)]
