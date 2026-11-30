
from langchain_ollama import ChatOllama

from config import (
    OLLAMA_MODEL,
    OLLAMA_BASE_URL,
    OLLAMA_TEMPERATURE,
    OLLAMA_CONTEXT_LENGTH,
    OLLAMA_MAX_TOKENS
)


llm = ChatOllama(
    model=OLLAMA_MODEL,
    base_url=OLLAMA_BASE_URL,
    temperature=OLLAMA_TEMPERATURE,
    num_ctx=OLLAMA_CONTEXT_LENGTH,
    num_predict=OLLAMA_MAX_TOKENS
)
