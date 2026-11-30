from database.connection import get_connection

from jobs.job_database import job_connection


def get_dashboard_statistics():

    with get_connection() as conn:

        total = conn.execute(
            """
            SELECT COUNT(*) AS total
            FROM incidents
            WHERE deleted_at IS NULL
            """
        ).fetchone()["total"]

        priorities = conn.execute(
            """
            SELECT priority, COUNT(*) AS count
            FROM incidents
            WHERE deleted_at IS NULL
            GROUP BY priority
            """
        ).fetchall()

        statuses = conn.execute(
            """
            SELECT status, COUNT(*) AS count
            FROM incidents
            WHERE deleted_at IS NULL
            GROUP BY status
            """
        ).fetchall()

    with job_connection() as conn:

        jobs = conn.execute(
            """
            SELECT status, COUNT(*) AS count
            FROM jobs
            GROUP BY status
            """
        ).fetchall()

    return {
        "total_incidents": total,

        "by_priority": {
            row["priority"]: row["count"]
            for row in priorities
        },

        "by_status": {
            row["status"]: row["count"]
            for row in statuses
        },

        "jobs": {
            row["status"]: row["count"]
            for row in jobs
        }
    }
def search_incidents(
    search=None,
    priority=None,
    status=None,
    limit=20,
    offset=0
):

    conditions = [
        "deleted_at IS NULL"
    ]

    parameters = []

    if search:

        conditions.append(
            "service_name LIKE ?"
        )

        parameters.append(
            f"%{search}%"
        )

    if priority:

        conditions.append(
            "priority = ?"
        )

        parameters.append(priority)

    if status:

        conditions.append(
            "status = ?"
        )

        parameters.append(status)

    where_clause = " AND ".join(
        conditions
    )

    with get_connection() as conn:

        total = conn.execute(
            f"""
            SELECT COUNT(*) AS total
            FROM incidents
            WHERE {where_clause}
            """,
            parameters
        ).fetchone()["total"]

        rows = conn.execute(
            f"""
            SELECT
                incident_id,
                service_name,
                priority,
                status,
                created_at
            FROM incidents
            WHERE {where_clause}
            ORDER BY created_at DESC,
                     incident_id DESC
            LIMIT ? OFFSET ?
            """,
            parameters + [limit, offset]
        ).fetchall()

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": [
            dict(row)
            for row in rows
        ]
    }