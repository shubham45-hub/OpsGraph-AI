from langchain_core.documents import Document
from unittest.mock import Mock


def test_document_retrieval():

    retriever = Mock()

    retriever.invoke.return_value = [
        Document(
            page_content=(
                "Database connection pool exhaustion "
                "can cause HTTP 503 errors."
            ),
            metadata={
                "source": "database_runbook.txt"
            }
        )
    ]

    documents = retriever.invoke(
        "Database connection timeout"
    )

    assert len(documents) == 1

    assert "HTTP 503" in documents[0].page_content

    assert documents[0].metadata["source"] == (
        "database_runbook.txt"
    )