import argparse
import sqlite3

from pathlib import Path


parser = argparse.ArgumentParser()

parser.add_argument("database")

args = parser.parse_args()

database = Path(args.database)

if not database.is_file():

    raise FileNotFoundError(database)


indexes = [
    (
        "incidents",
        "idx_incidents_status_created",
        ["status", "created_at"]
    ),
    (
        "incidents",
        "idx_incidents_priority_created",
        ["priority", "created_at"]
    ),
    (
        "investigations",
        "idx_investigations_incident",
        ["incident_id"]
    ),
    (
        "jobs",
        "idx_jobs_status_created",
        ["status", "created_at"]
    ),
    (
        "audit_logs",
        "idx_audit_created",
        ["created_at"]
    )
]


with sqlite3.connect(
    database,
    timeout=10
) as connection:

    connection.execute(
        "PRAGMA journal_mode=WAL"
    )

    for table, index, columns in indexes:

        existing_columns = {
            row[1]
            for row in connection.execute(
                f"PRAGMA table_info({table})"
            )
        }

        if not set(columns).issubset(
            existing_columns
        ):

            print(
                f"Skipped {index}: schema mismatch"
            )

            continue

        column_sql = ", ".join(columns)

        connection.execute(
            f"""
            CREATE INDEX IF NOT EXISTS
            {index}
            ON {table}({column_sql})
            """
        )

        print(f"Created or verified: {index}")

    connection.execute("PRAGMA optimize")

print("Database optimization completed.")