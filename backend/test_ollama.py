
from ai.llm import llm

response = llm.invoke(
    "Explain HTTP 503 Service Unavailable in simple words."
)

print(response.content)
