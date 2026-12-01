"""Gemini Developer API integration with a synthetic-only input boundary."""
import hashlib
import json
import logging
import os
import re
from functools import lru_cache
from time import monotonic

import httpx

from cloud.database import AUTH, connection
from cloud.fixtures import BY_KEY, DOCUMENTS, matched_case
from observability.metrics import LLM_LATENCY, LLM_REQUESTS, LLM_TOKENS
from schemas.grounded_rca_schema import GroundedRCA


DIMENSIONS = 768
CHAT_MODEL = "gemini-3.1-flash-lite"
VECTOR_MODEL = "gemini-embedding-2"
OFFLINE_MODEL = "fixture-token-hash-v1"
logger = logging.getLogger(__name__)


def mode():
    return os.getenv("OPSGRAPH_PROVIDER", "fixture")


def vector_model():
    return VECTOR_MODEL if mode() == "gemini" else OFFLINE_MODEL


class ProviderUnavailable(Exception):
    pass


def reserve_request(model):
    daily_cap = int(os.getenv("OPSGRAPH_GEMINI_DAILY_LIMIT", "30"))
    if daily_cap < 1:
        raise ProviderUnavailable("The daily application budget is disabled.")
    with connection(AUTH) as conn:
        reserved = conn.execute(
            """INSERT INTO provider_usage(model, usage_day, requests)
               VALUES (?, (now() AT TIME ZONE 'America/Los_Angeles')::date, 1)
               ON CONFLICT (model, usage_day) DO UPDATE
               SET requests = provider_usage.requests + 1 WHERE provider_usage.requests < ?
               RETURNING requests""",
            (model, daily_cap),
        ).fetchone()
    if not reserved:
        raise ProviderUnavailable("Daily application quota reached.")


def gemini(model, method, payload):
    reserve_request(model)
    try:
        response = httpx.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:{method}",
            headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
            json=payload, timeout=httpx.Timeout(18.0, connect=4.0),
        )
        response.raise_for_status()
        return response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise ProviderUnavailable("Gemini request unavailable.") from exc


@lru_cache(maxsize=32)
def embedding(text, *, title=None):
    allowed = {item.query for item in BY_KEY.values()} | {item[3] for item in DOCUMENTS}
    if text not in allowed:
        raise ValueError("Only bundled synthetic texts can be embedded in cloud mode.")
    if title is not None and not any((title, text) == (item[2], item[3]) for item in DOCUMENTS):
        raise ValueError("Unknown synthetic document.")
    if mode() == "gemini":
        result = gemini(VECTOR_MODEL, "embedContent", {
            "model": f"models/{VECTOR_MODEL}",
            "content": {"parts": [{"text": (
                f"title: {title} | text: {text}" if title else f"task: search result | query: {text}"
            )}]},
            "outputDimensionality": DIMENSIONS,
        })
        values = result["embedding"]["values"]
        if len(values) != DIMENSIONS:
            raise ProviderUnavailable("Unexpected embedding dimensions.")
        return tuple(values)

    values = [0.0] * DIMENSIONS
    for token in re.findall(r"[a-z0-9]+", text.lower()):
        digest = hashlib.sha256(token.encode()).digest()
        values[int.from_bytes(digest[:4], "big") % DIMENSIONS] += 1.0
    return tuple(values)


def fixture_rca(case, references):
    return GroundedRCA(
        probable_root_cause=case.cause,
        confidence=0.72,
        supporting_claims=[{"claim": case.logs.splitlines()[0], "evidence_ids": ["LOG-1"]}],
        knowledge_evidence_ids=[f"KB-{item['chunk_id']}" for item in references],
        diagnostic_steps=["Compare the fixture error rate with the previous sample."],
        recommended_resolution=["Review the synthetic recovery exercise."],
        missing_evidence=["This exercise has no production monitoring observations."],
    )


def analyze(service, logs, references):
    case = matched_case(service, logs)
    if case is None:
        raise ValueError("Cloud analysis requires a bundled synthetic incident.")
    if mode() != "gemini":
        return fixture_rca(case, references), "fixture"

    # Rebuild context from static documents and canonical IDs. Do not transmit state,
    # arbitrary database content, reviewer feedback, account data or host metrics.
    documents = {item[0]: item[3] for item in DOCUMENTS}
    citations = {
        f"KB-{item['chunk_id']}": documents[item["source"]]
        for item in references if item["source"] in documents
        and item["chunk_id"] == hashlib.sha256(item["source"].encode()).hexdigest()[:24]
    }
    payload = {
        "systemInstruction": {"parts": [{"text": (
            "Analyze this synthetic exercise. Distinguish symptoms from causes. "
            "Cite LOG-N for observed log lines and supplied KB IDs only as reference. "
            "Require human review and suggest only simulated recovery."
        )}]},
        "contents": [{"parts": [{"text": json.dumps({
            "service": case.service_name,
            "observations": {f"LOG-{i}": line for i, line in enumerate(case.logs.splitlines(), 1)},
            "runbooks": citations,
        })}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseJsonSchema": GroundedRCA.model_json_schema(),
            "maxOutputTokens": 1400,
        },
    }
    start = monotonic()
    outcome = "error"
    try:
        result = gemini(CHAT_MODEL, "generateContent", payload)
        raw = result["candidates"][0]["content"]["parts"]
        report = GroundedRCA.model_validate_json("".join(part.get("text", "") for part in raw if not part.get("thought")))
        usage = result.get("usageMetadata", {})
        LLM_TOKENS.labels(model=CHAT_MODEL, direction="input").inc(usage.get("promptTokenCount", 0))
        LLM_TOKENS.labels(model=CHAT_MODEL, direction="output").inc(
            usage.get("candidatesTokenCount", 0) + usage.get("thoughtsTokenCount", 0)
        )
        outcome = "success"
        return report, CHAT_MODEL
    except (ProviderUnavailable, ValueError, KeyError, IndexError, TypeError) as exc:
        logger.warning("Synthetic provider fallback (%s)", type(exc).__name__)
        return fixture_rca(case, references), "fixture-fallback"
    finally:
        LLM_REQUESTS.labels(model=CHAT_MODEL, status=outcome).inc()
        LLM_LATENCY.labels(model=CHAT_MODEL).observe(monotonic() - start)
