
import sqlite3
import hashlib

from contextlib import contextmanager

import numpy as np

from database.connection import utc_now

from rag.settings import (
    KNOWLEDGE_DB,
    EMBEDDING_MODEL
)


@contextmanager
def knowledge_connection():

    connection = sqlite3.connect(
        KNOWLEDGE_DB,
        timeout=10
    )

    connection.row_factory = sqlite3.Row

    try:

        yield connection

        connection.commit()

    except Exception:

        connection.rollback()

        raise

    finally:

        connection.close()


def initialize_vector_store():

    with knowledge_connection() as connection:

        connection.execute(
            "PRAGMA journal_mode = WAL"
        )

        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS chunks (

                chunk_id TEXT PRIMARY KEY,

                source TEXT NOT NULL,

                source_type TEXT NOT NULL,

                title TEXT NOT NULL,

                chunk_index INTEGER NOT NULL,

                content TEXT NOT NULL,

                embedding BLOB NOT NULL,

                embedding_model TEXT NOT NULL,

                dimensions INTEGER NOT NULL,

                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS
                idx_chunks_source
            ON chunks(source);

            CREATE INDEX IF NOT EXISTS
                idx_chunks_type
            ON chunks(source_type);
            """
        )


def generate_chunk_id(chunk: dict):

    identity = (
        f"{chunk['source']}:"
        f"{chunk['chunk_index']}:"
        f"{chunk['text']}"
    )

    return hashlib.sha256(
        identity.encode("utf-8")
    ).hexdigest()


def replace_source(
    source: str,
    chunks: list,
    vectors: list
):

    if len(chunks) != len(vectors):

        raise ValueError(
            "Chunk and vector counts differ"
        )

    with knowledge_connection() as connection:

        connection.execute(
            "BEGIN IMMEDIATE"
        )

        connection.execute(
            "DELETE FROM chunks WHERE source = ?",
            (source,)
        )

        for chunk, vector in zip(
            chunks,
            vectors
        ):

            array = np.asarray(
                vector,
                dtype=np.float32
            )

            connection.execute(
                """
                INSERT INTO chunks (
                    chunk_id,
                    source,
                    source_type,
                    title,
                    chunk_index,
                    content,
                    embedding,
                    embedding_model,
                    dimensions,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    generate_chunk_id(chunk),

                    chunk["source"],

                    chunk["source_type"],

                    chunk["title"],

                    chunk["chunk_index"],

                    chunk["text"],

                    array.tobytes(),

                    EMBEDDING_MODEL,

                    len(array),

                    utc_now()
                )
            )

import heapq


def search_vectors(
    query_vector,
    top_k: int = 4,
    min_score: float = 0.30,
    source_type: str | None = None
):

    sql = """
        SELECT *
        FROM chunks
        WHERE embedding_model = ?
          AND dimensions = ?
    """

    parameters = [
        EMBEDDING_MODEL,
        len(query_vector)
    ]

    if source_type is not None:

        sql += " AND source_type = ?"

        parameters.append(source_type)

    best_results = []

    with knowledge_connection() as connection:

        rows = connection.execute(
            sql,
            parameters
        )

        for row in rows:

            vector = np.frombuffer(
                row["embedding"],
                dtype=np.float32
            )

            score = float(
                np.dot(query_vector, vector)
            )

            if score < min_score:

                continue

            result = {
                "chunk_id": row["chunk_id"],

                "source": row["source"],

                "source_type": row["source_type"],

                "title": row["title"],

                "text": row["content"],

                "score": round(score, 4)
            }

            entry = (
                score,
                row["chunk_id"],
                result
            )

            if len(best_results) < top_k:

                heapq.heappush(
                    best_results,
                    entry
                )

            else:

                heapq.heappushpop(
                    best_results,
                    entry
                )

    return [
        item[2]
        for item in sorted(
            best_results,
            reverse=True
        )
    ]
