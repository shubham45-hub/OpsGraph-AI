"""Import the Phase 11 SQLite application data into the owner workspace."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3

from psycopg import sql

from cloud.database import AUTH, MAIN, open_direct


# Keep explicit column names. The PostgreSQL schema adds defaults such as recoveries.
TABLES = (
    ("incidents.db", "incidents", "incident_id thread_id service_name logs priority status created_at updated_at deleted_at", None),
    ("incidents.db", "incident_history", "id incident_id old_status new_status changed_at", "id"),
    ("incidents.db", "investigations", "investigation_id incident_id report_json status created_at", None),
    ("incidents.db", "audit_logs", "id incident_id action details created_at", "id"),
    ("jobs.db", "jobs", "job_id incident_id thread_id status progress attempt result_json error created_at started_at finished_at", None),
    ("jobs.db", "job_events", "event_id job_id event_type node payload_json created_at", "event_id"),
    ("remediation.db", "remediation_runs", "id job_id incident_id investigation_id service_name scenario status context_json view_json pending_json created_at", None),
    ("remediation.db", "remediation_events", "event_id run_id event_key event_type payload_json created_at", "event_id"),
    ("observability.db", "agent_traces", "id incident_id agent_name duration_ms status created_at", "id"),
)
ACCOUNTS = (
    ("security.db", "users", "id email password_hash role enabled", None),
    ("security.db", "security_audit", "id at event actor_id target_id action", "id"),
)


def normalize(table, row):
    row = dict(row)
    if table == "jobs" and row["status"] in {"QUEUED", "RUNNING"}:
        row.update(status="INTERRUPTED", error="Imported for history; start a fresh cloud investigation.")
    if table == "remediation_runs" and row["status"] in {"QUEUED", "RUNNING", "AWAITING_APPROVAL"}:
        view = json.loads(row["view_json"])
        view.pop("review", None)
        view["needs_escalation"] = True
        row.update(status="FAILED", view_json=json.dumps(view), pending_json=None)
    return row


def copy_table(conn, directory, spec):
    filename, table, raw_columns, identity = spec
    columns = raw_columns.split()
    path = directory / filename
    if not path.is_file():
        return 0, 0
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as source:
        source.row_factory = sqlite3.Row
        exists = source.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (table,),
        ).fetchone()
        if not exists:
            return 0, 0
        cursor = source.execute(f"SELECT {', '.join(columns)} FROM {table}")
        target = sql.Identifier(table)
        insert = sql.SQL("INSERT INTO {} ({}) VALUES ({}) ON CONFLICT DO NOTHING").format(
            target, sql.SQL(", ").join(map(sql.Identifier, columns)),
            sql.SQL(", ").join(sql.Placeholder() for _ in columns),
        )
        seen = inserted = 0
        for old_row in cursor:
            values = normalize(table, old_row)
            inserted += conn.execute(insert, [values[name] for name in columns]).rowcount
            seen += 1
    if identity:
        # ALTER SEQUENCE is transactional, unlike setval. Do not reset an identity below
        # its current counter if an earlier deployment allocated and removed higher IDs.
        qualified = f"{conn.execute('SELECT current_schema() AS namespace').fetchone()['namespace']}.{table}"
        sequence = conn.execute("SELECT pg_get_serial_sequence(%s, %s) AS name", (qualified, identity)).fetchone()["name"]
        next_id = conn.execute(sql.SQL("SELECT COALESCE(max({}), 0) + 1 AS next_id FROM {}").format(
            sql.Identifier(identity), target,
        )).fetchone()["next_id"]
        schema, name = sequence.split(".")
        sequence_sql = sql.Identifier(schema, name)
        state = conn.execute(sql.SQL("SELECT last_value, is_called FROM {}").format(sequence_sql)).fetchone()
        restart = max(next_id, state["last_value"] + int(state["is_called"]))
        conn.execute(sql.SQL("ALTER SEQUENCE {} RESTART WITH {}").format(sequence_sql, sql.Literal(restart)))
    return seen, inserted


def import_data(conn, directory, *, apply=False, include_accounts=False):
    if not (directory / "incidents.db").is_file():
        raise ValueError("The source directory must contain incidents.db.")
    report = {}
    with conn.transaction(force_rollback=not apply):
        conn.execute("SELECT pg_advisory_xact_lock(13002)")
        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 13))", (MAIN,))
        # Put the destination first so current_schema identifies the identity sequences.
        conn.execute("SELECT set_config('search_path', %s, true)", (f"{MAIN}, pg_catalog, public",))
        for spec in TABLES:
            report[spec[1]] = copy_table(conn, directory, spec)
        if include_accounts:
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 13))", (AUTH,))
            conn.execute("SELECT set_config('search_path', %s, true)", (f"{AUTH}, pg_catalog, public",))
            for spec in ACCOUNTS:
                report[spec[1]] = copy_table(conn, directory, spec)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--apply", action="store_true", help="Commit the import. The default validates and rolls back.")
    parser.add_argument("--include-accounts", action="store_true", help="Also import approved account hashes and audit records.")
    args = parser.parse_args()
    with open_direct(os.environ["MIGRATION_DATABASE_URL"]) as conn:
        counts = import_data(conn, args.directory, apply=args.apply, include_accounts=args.include_accounts)
    for table, (seen, inserted) in counts.items():
        print(f"{table}: {seen} read, {inserted} {'committed' if args.apply else 'would insert'}")
    if not args.apply:
        print("Dry run rolled back.")


if __name__ == "__main__":
    main()
