
from rag.embeddings import (
    embed_text,
    cosine_similarity
)


query = embed_text(
    "Database connection pool exhausted"
)

related = embed_text(
    "No available SQL database connections"
)

unrelated = embed_text(
    "How to cook vegetable soup"
)


print("Dimensions:", len(query))

print(
    "Related similarity:",
    cosine_similarity(query, related)
)

print(
    "Unrelated similarity:",
    cosine_similarity(query, unrelated)
)
