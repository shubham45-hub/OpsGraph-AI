"""Load the fixed runbooks and search a model-specific pgvector corpus."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import os

from cloud.database import CATALOG, connection, open_direct, set_path
from cloud.fixtures import DOCUMENTS
from cloud.provider import DIMENSIONS, embedding, vector_model


def seed(conn):
    vectors = [(document, embedding(document[3], title=document[2])) for document in DOCUMENTS]
    with conn.transaction():
        set_path(conn, CATALOG, local=True)
        for (source, kind, title, content), vector in vectors:
            conn.execute(
                """INSERT INTO chunks VALUES (%s, %s, %s, %s, 0, %s, %s::vector, %s, %s, %s)
                   ON CONFLICT (chunk_id, embedding_model) DO UPDATE SET embedding = excluded.embedding,
                   content = excluded.content,
                   title = excluded.title""",
                (sha256(source.encode()).hexdigest()[:24], source, kind, title, content,
                 json.dumps(vector), vector_model(), DIMENSIONS, datetime.now(timezone.utc).isoformat()),
            )


def search(query, top_k=4, source_type=None):
    vector = json.dumps(embedding(query))
    with connection(CATALOG) as conn:
        rows = conn.execute(
            """SELECT chunk_id, source, source_type, title, content AS text,
                      1 - (embedding <=> ?::vector) AS score
               FROM chunks WHERE embedding_model = ? AND (CAST(? AS TEXT) IS NULL OR source_type = ?)
               ORDER BY embedding <=> ?::vector LIMIT ?""",
            (vector, vector_model(), source_type, source_type, vector, top_k),
        ).fetchall()
    return [row for row in rows if row["score"] >= 0.2]


def main():
    parser = argparse.ArgumentParser()
    parser.parse_args()
    with open_direct(os.environ["MIGRATION_DATABASE_URL"]) as conn:
        seed(conn)
    print(f"Indexed {len(DOCUMENTS)} synthetic runbooks using {vector_model()}.")


if __name__ == "__main__":
    main()
