
import os

from dotenv import load_dotenv

from database.connection import (
    BASE_DIR,
    DATA_DIR
)

load_dotenv(BASE_DIR / "backend" / ".env")

OLLAMA_BASE_URL = os.getenv(
    "OLLAMA_BASE_URL",
    "http://localhost:11434"
)

EMBEDDING_MODEL = os.getenv(
    "EMBEDDING_MODEL",
    "all-minilm"
)

KNOWLEDGE_DIR = BASE_DIR / "knowledge_base"

KNOWLEDGE_DB = DATA_DIR / "knowledge.db"

CHUNK_SIZE = int(
    os.getenv("RAG_CHUNK_SIZE", "800")
)

CHUNK_OVERLAP = int(
    os.getenv("RAG_CHUNK_OVERLAP", "120")
)

TOP_K = int(
    os.getenv("RAG_TOP_K", "4")
)

try:
    MIN_SCORE = float(os.getenv("RAG_MIN_SCORE", "0.30"))
except ValueError:
    raise ValueError("RAG_MIN_SCORE must be a number such as 0.30. Check that each .env setting has its own line.") from None
