
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

APP_NAME = os.getenv("APP_NAME", "OpsGraph AI")

OLLAMA_BASE_URL = os.getenv(
    "OLLAMA_BASE_URL",
    "http://127.0.0.1:11434"
)

OLLAMA_MODEL = os.getenv(
    "OLLAMA_MODEL",
    "qwen3:4b-instruct"
)

OLLAMA_TEMPERATURE = float(
    os.getenv("OLLAMA_TEMPERATURE", "0.1")
)

OLLAMA_CONTEXT_LENGTH = int(
    os.getenv("OLLAMA_CONTEXT_LENGTH", "4096")
)

OLLAMA_MAX_TOKENS = int(
    os.getenv("OLLAMA_MAX_TOKENS", "512")
)
