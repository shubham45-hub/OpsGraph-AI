
from rag.embeddings import embed_text

from rag.vector_store import search_vectors

from rag.settings import (
    TOP_K,
    MIN_SCORE
)


def retrieve_knowledge(
    query: str,
    top_k: int = TOP_K,
    source_type: str | None = None
):

    if not query.strip():

        return []

    if not 1 <= top_k <= 20:

        raise ValueError("Invalid top_k")

    query_vector = embed_text(query)

    return search_vectors(
        query_vector=query_vector,

        top_k=top_k,

        min_score=MIN_SCORE,

        source_type=source_type
    )


def format_context(results: list):

    sections = []

    for result in results:

        section = (
            f"Evidence ID: KB-{result['chunk_id']}\n"
            f"Source: {result['source']}\n"
            f"Type: {result['source_type']}\n"
            f"Similarity: {result['score']}\n"
            f"Content:\n{result['text']}"
        )

        sections.append(section)

    return "\n\n---\n\n".join(sections)
