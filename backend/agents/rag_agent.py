
import logging

from cloud.catalog import search as cloud_search
from cloud.database import enabled
from cloud.fixtures import matched_case

from rag.retriever import (
    retrieve_knowledge,
    format_context
)
from observability.agent_tracer import trace_agent


logger = logging.getLogger(__name__)


@trace_agent("rag")
def rag_agent(state: dict):

    service_name = state.get(
        "service_name",
        "Unknown service"
    )

    logs = str(
        state.get("logs", "")
    )

    query = (
        f"Service: {service_name}\n"
        f"Incident symptoms: {logs[-1500:]}"
    )

    try:
        if enabled():
            case = matched_case(service_name, logs)
            results = cloud_search(case.query) if case else []
            return {
                "rag_query": case.query if case else "",
                "retrieved_knowledge": results,
                "rag_context": format_context(results),
                "rag_status": "FOUND" if results else "EMPTY",
            }

        runbooks = retrieve_knowledge(
            query,
            top_k=2,
            source_type="runbooks"
        )

        historical = retrieve_knowledge(
            query,
            top_k=2,
            source_type="historical_incident"
        )

        sops = retrieve_knowledge(
            query,
            top_k=1,
            source_type="sops"
        )

        documents = retrieve_knowledge(
            query,
            top_k=1,
            source_type="documents"
        )

        results = (
            runbooks
            + historical
            + sops
            + documents
        )

        results.sort(
            key=lambda item: item["score"],
            reverse=True
        )

        return {
            "rag_query": query,

            "retrieved_knowledge": results,

            "rag_context":
                format_context(results),

            "rag_status":
                "FOUND" if results else "EMPTY"
        }

    except Exception:

        logger.exception(
            "Knowledge retrieval failed"
        )

        return {
            "rag_query": query,

            "retrieved_knowledge": [],

            "rag_context": "",

            "rag_status": "FAILED"
        }
