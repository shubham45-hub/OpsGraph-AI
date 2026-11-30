
from langchain_text_splitters import (
    RecursiveCharacterTextSplitter
)

from rag.settings import (
    CHUNK_SIZE,
    CHUNK_OVERLAP
)


splitter = RecursiveCharacterTextSplitter(
    chunk_size=CHUNK_SIZE,

    chunk_overlap=CHUNK_OVERLAP,

    separators=[
        "\n\n",
        "\n",
        ". ",
        " ",
        ""
    ],

    length_function=len
)


def split_document(document: dict):

    texts = splitter.split_text(
        document["text"]
    )

    chunks = []

    for index, text in enumerate(texts):

        if not text.strip():

            continue

        chunks.append({
            "source": document["source"],

            "source_type":
                document["source_type"],

            "title": document["title"],

            "chunk_index": index,

            "text": text
        })

    return chunks
