
from pathlib import Path

from pypdf import PdfReader

from rag.settings import KNOWLEDGE_DIR


SUPPORTED_EXTENSIONS = {
    ".txt",
    ".md",
    ".pdf"
}


def load_document(path: Path):

    extension = path.suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:

        raise ValueError(
            f"Unsupported file: {extension}"
        )

    if extension == ".pdf":

        reader = PdfReader(path)

        text = "\n\n".join(
            page.extract_text() or ""
            for page in reader.pages
        )

    else:

        text = path.read_text(
            encoding="utf-8"
        )

    relative_path = path.relative_to(
        KNOWLEDGE_DIR
    )

    source_type = relative_path.parts[0]

    return {
        "source": relative_path.as_posix(),
        "source_type": source_type,
        "title": path.stem,
        "text": text
    }


def load_all_documents():

    documents = []

    for path in sorted(
        KNOWLEDGE_DIR.rglob("*")
    ):

        if (
            path.is_file()
            and not path.is_symlink()
            and path.suffix.lower()
            in SUPPORTED_EXTENSIONS
        ):

            documents.append(
                load_document(path)
            )

    return documents
