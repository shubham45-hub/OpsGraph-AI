
from rag.document_loader import (
    load_all_documents
)

from rag.chunking import split_document

from rag.embeddings import embed_documents

from rag.vector_store import (
    initialize_vector_store,
    replace_source
)


def ingest_document(document: dict):

    chunks = split_document(document)

    vectors = []

    batch_size = 8

    for start in range(
        0,
        len(chunks),
        batch_size
    ):

        batch = chunks[
            start:start + batch_size
        ]

        texts = [
            chunk["text"]
            for chunk in batch
        ]

        vectors.extend(
            embed_documents(texts)
        )

    replace_source(
        document["source"],
        chunks,
        vectors
    )

    return len(chunks)


def ingest_knowledge_base():

    initialize_vector_store()

    documents = load_all_documents()

    total_chunks = 0

    for document in documents:

        count = ingest_document(
            document
        )

        total_chunks += count

        print(
            f"Indexed {document['source']}: "
            f"{count} chunks"
        )

    return {
        "documents": len(documents),
        "chunks": total_chunks
    }


if __name__ == "__main__":

    print(ingest_knowledge_base())
