
import numpy as np

from langchain_ollama import OllamaEmbeddings

from rag.settings import (
    OLLAMA_BASE_URL,
    EMBEDDING_MODEL
)


embedding_model = OllamaEmbeddings(
    model=EMBEDDING_MODEL,
    base_url=OLLAMA_BASE_URL
)


def normalize_vector(vector):

    array = np.asarray(
        vector,
        dtype=np.float32
    )

    norm = np.linalg.norm(array)

    if not np.isfinite(array).all() or norm == 0:

        raise ValueError("Invalid embedding")

    return array / norm


def embed_text(text: str):

    vector = embedding_model.embed_query(
        text
    )

    return normalize_vector(vector)


def embed_documents(texts: list[str]):

    vectors = embedding_model.embed_documents(
        texts
    )

    return [
        normalize_vector(vector)
        for vector in vectors
    ]


def cosine_similarity(vector_a, vector_b):

    return float(
        np.dot(vector_a, vector_b)
    )
