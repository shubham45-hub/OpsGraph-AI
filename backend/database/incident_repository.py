
import json

from uuid import uuid4

from cloud import database as postgres

from database.connection import (
    get_connection,
    utc_now
)


def write_audit(
    connection,
    incident_id,
    action,
    details
):

    connection.execute(
        """
        INSERT INTO audit_logs (
            incident_id,
            action,
            details,
            created_at
        )
        VALUES (?, ?, ?, ?)
        """,
        (
            incident_id,
            action,
            json.dumps(details),
            utc_now()
        )
    )


def write_history(
    connection,
    incident_id,
    old_status,
    new_status
):

    connection.execute(
        """
        INSERT INTO incident_history (
            incident_id,
            old_status,
            new_status,
            changed_at
        )
        VALUES (?, ?, ?, ?)
        """,
        (
            incident_id,
            old_status,
            new_status,
            utc_now()
        )
    )



def get_incident(incident_id: str):

    with get_connection() as connection:

        row = connection.execute(
            """
            SELECT *
            FROM incidents
            WHERE incident_id = ?
              AND deleted_at IS NULL
            """,
            (incident_id,)
        ).fetchone()

        return dict(row) if row else None


def list_incidents(
    limit: int = 20,
    offset: int = 0
):

    with get_connection() as connection:

        rows = connection.execute(
            """
            SELECT
                incident_id,
                thread_id,
                service_name,
                priority,
                status,
                created_at,
                updated_at
            FROM incidents
            WHERE deleted_at IS NULL
            ORDER BY created_at DESC
            LIMIT ? OFFSET ?
            """,
            (limit, offset)
        ).fetchall()

        return [
            dict(row) for row in rows
        ]



def create_incident(
    service_name: str,
    logs: str
):

    incident_id = f"INC-{uuid4().hex}"

    thread_id = f"THREAD-{uuid4().hex}"

    timestamp = utc_now()

    with get_connection() as connection:
        if postgres.enabled() and postgres.scope_name().startswith("demo_"):
            connection.execute("BEGIN IMMEDIATE")
            count = connection.execute("SELECT count(*) AS total FROM incidents").fetchone()["total"]
            if count >= 50:
                raise ValueError("This demo workspace has reached its 50-incident limit.")

        connection.execute(
            """
            INSERT INTO incidents (
                incident_id,
                thread_id,
                service_name,
                logs,
                priority,
                status,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                incident_id,
                thread_id,
                service_name,
                logs,
                "UNKNOWN",
                "NEW",
                timestamp,
                timestamp
            )
        )

        write_history(
            connection,
            incident_id,
            None,
            "NEW"
        )

        write_audit(
            connection,
            incident_id,
            "INCIDENT_CREATED",
            {"service_name": service_name}
        )

    return get_incident(incident_id)


ALLOWED_TRANSITIONS = {
    "NEW": {"INVESTIGATING"},

    "INVESTIGATING": {
        "AWAITING_REVIEW",
        "ESCALATED",
        "FAILED",
        "NO_INCIDENT"
    },

    "FAILED": {"INVESTIGATING"},

    "AWAITING_REVIEW": {"RESOLVED"},

    "ESCALATED": {"INVESTIGATING", "RESOLVED"},

    "RESOLVED": {"CLOSED"},

    "NO_INCIDENT": {"CLOSED"},

    "CLOSED": set()
}


def can_start_investigation(status: str, *, retry: bool = False) -> bool:
    return (
        "INVESTIGATING" in ALLOWED_TRANSITIONS.get(status, set())
        or (retry and status == "INVESTIGATING")
    )


class InvalidIncidentTransition(ValueError):
    pass


def update_status(
    incident_id: str,
    new_status: str,
    reason: str
):

    with get_connection() as connection:

        connection.execute(
            "BEGIN IMMEDIATE"
        )

        row = connection.execute(
            """
            SELECT status
            FROM incidents
            WHERE incident_id = ?
              AND deleted_at IS NULL
            """,
            (incident_id,)
        ).fetchone()

        if row is None:

            raise KeyError("Incident not found")

        old_status = row["status"]

        allowed = ALLOWED_TRANSITIONS.get(
            old_status, set()
        )

        if new_status not in allowed:

            raise InvalidIncidentTransition(
                f"Invalid transition: "
                f"{old_status} -> {new_status}"
            )

        connection.execute(
            """
            UPDATE incidents
            SET status = ?,
                updated_at = ?
            WHERE incident_id = ?
            """,
            (
                new_status,
                utc_now(),
                incident_id
            )
        )

        write_history(
            connection,
            incident_id,
            old_status,
            new_status
        )

        write_audit(
            connection,
            incident_id,
            "STATUS_CHANGED",
            {
                "old_status": old_status,
                "new_status": new_status,
                "reason": reason
            }
        )

    return get_incident(incident_id)


def delete_incident(incident_id: str):

    with get_connection() as connection:

        connection.execute(
            "BEGIN IMMEDIATE"
        )

        row = connection.execute(
            """
            SELECT status
            FROM incidents
            WHERE incident_id = ?
              AND deleted_at IS NULL
            """,
            (incident_id,)
        ).fetchone()

        if row is None:

            raise KeyError("Incident not found")

        if row["status"] != "CLOSED":

            raise ValueError(
                "Only closed incidents "
                "can be deleted."
            )

        timestamp = utc_now()

        connection.execute(
            """
            UPDATE incidents
            SET deleted_at = ?,
                updated_at = ?
            WHERE incident_id = ?
            """,
            (
                timestamp,
                timestamp,
                incident_id
            )
        )

        write_audit(
            connection,
            incident_id,
            "INCIDENT_SOFT_DELETED",
            {}
        )

    return {
        "incident_id": incident_id,
        "deleted": True
    }


def save_investigation(
    incident_id: str,
    priority: str,
    status: str,
    report: dict,
    *,
    investigation_id=None,
):

    investigation_id = investigation_id or f"INV-{uuid4().hex}"

    with get_connection() as connection:

        connection.execute(
            "BEGIN IMMEDIATE"
        )

        existing = connection.execute(
            "SELECT 1 FROM investigations WHERE investigation_id = ? AND incident_id = ?",
            (investigation_id, incident_id),
        ).fetchone()
        if existing:
            return investigation_id

        row = connection.execute(
            """
            SELECT status
            FROM incidents
            WHERE incident_id = ? AND deleted_at IS NULL
            """,
            (incident_id,),
        ).fetchone()

        if row is None:
            raise KeyError("Incident not found")

        if row["status"] != "INVESTIGATING":

            raise ValueError(
                "Incident is not investigating"
            )

        if status not in ALLOWED_TRANSITIONS[
            "INVESTIGATING"
        ]:

            raise ValueError(
                "Invalid investigation status"
            )

        connection.execute(
            """
            INSERT INTO investigations (
                investigation_id,
                incident_id,
                report_json,
                status,
                created_at
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                investigation_id,
                incident_id,
                json.dumps(report),
                status,
                utc_now()
            )
        )

        connection.execute(
            """
            UPDATE incidents
            SET priority = ?,
                status = ?,
                updated_at = ?
            WHERE incident_id = ?
            """,
            (
                priority,
                status,
                utc_now(),
                incident_id
            )
        )

        write_history(
            connection,
            incident_id,
            "INVESTIGATING",
            status
        )

        write_audit(
            connection,
            incident_id,
            "INVESTIGATION_COMPLETED",
            {
                "investigation_id":
                    investigation_id,

                "status": status
            }
        )

    return investigation_id


def get_history(incident_id: str):

    with get_connection() as connection:

        rows = connection.execute(
            """
            SELECT *
            FROM incident_history
            WHERE incident_id = ?
            ORDER BY id ASC
            """,
            (incident_id,)
        ).fetchall()

        return [
            dict(row) for row in rows
        ]


def get_investigations(incident_id: str):

    with get_connection() as connection:

        rows = connection.execute(
            """
            SELECT *
            FROM investigations
            WHERE incident_id = ?
            ORDER BY created_at DESC
            """,
            (incident_id,)
        ).fetchall()

        results = []

        for row in rows:

            item = dict(row)

            item["report"] = json.loads(
                item.pop("report_json")
            )

            results.append(item)

        return results


def get_audit_logs(incident_id: str):

    with get_connection() as connection:

        rows = connection.execute(
            """
            SELECT *
            FROM audit_logs
            WHERE incident_id = ?
            ORDER BY id ASC
            """,
            (incident_id,)
        ).fetchall()

        results = []

        for row in rows:

            item = dict(row)

            item["details"] = json.loads(
                item["details"]
            )

            results.append(item)

        return results

