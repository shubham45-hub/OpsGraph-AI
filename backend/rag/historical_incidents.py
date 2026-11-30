
import json

from database.connection import get_connection

from rag.ingestion import ingest_document

from rag.vector_store import (
    initialize_vector_store,
    knowledge_connection
)


def ingest_historical_incidents():

    initialize_vector_store()

    with get_connection() as connection:

        rows = connection.execute(
            """
            SELECT
                i.incident_id,
                i.service_name,
                i.priority,
                i.logs,
                r.investigation_id,
                r.report_json

            FROM incidents AS i

            INNER JOIN investigations AS r
                ON i.incident_id = r.incident_id

            WHERE i.status IN (
                'RESOLVED',
                'CLOSED'
            )

            AND i.deleted_at IS NULL

            AND r.status IN (
                'AWAITING_REVIEW',
                'ESCALATED'
            )
            """
        ).fetchall()

    active_sources = set()

    total_chunks = 0

    for row in rows:

        report = json.loads(
            row["report_json"]
        )

        source = (
            f"incident:{row['incident_id']}:"
            f"{row['investigation_id']}"
        )

        text = (
            f"Historical incident: {row['incident_id']}\n"
            f"Service: {row['service_name']}\n"
            f"Priority: {row['priority']}\n"
            f"Original logs: {row['logs']}\n"
            "AI investigation report "
            "(not independently verified):\n"
            f"{json.dumps(report, ensure_ascii=False)}"
        )

        document = {
            "source": source,

            "source_type":
                "historical_incident",

            "title": row["service_name"],

            "text": text
        }

        total_chunks += ingest_document(
            document
        )

        active_sources.add(source)

    with knowledge_connection() as connection:

        existing = connection.execute(
            """
            SELECT DISTINCT source
            FROM chunks
            WHERE source_type = ?
            """,
            ("historical_incident",)
        ).fetchall()

        for row in existing:

            if row["source"] not in active_sources:

                connection.execute(
                    "DELETE FROM chunks WHERE source = ?",
                    (row["source"],)
                )

    return {
        "historical_reports": len(rows),
        "chunks": total_chunks
    }


if __name__ == "__main__":

    print(ingest_historical_incidents())
