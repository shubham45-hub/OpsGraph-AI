from fastapi import APIRouter, Response

from prometheus_client import (
    generate_latest,
    CONTENT_TYPE_LATEST
)

from observability.system_monitor import (
    get_system_metrics
)

from observability.trace_repository import (
    get_recent_traces
)

from observability.metrics import (
    API_REQUESTS,
    LLM_REQUESTS,
    LLM_TOKENS,
    LLM_LATENCY,
    CACHE_REQUESTS,
    AGENT_LATENCY
)


router = APIRouter(
    prefix="/monitoring",
    tags=["Monitoring"]
)


def metric_total(metric, suffix, labels=None):

    labels = labels or {}

    return sum(
        sample.value
        for family in metric.collect()
        for sample in family.samples
        if sample.name.endswith(suffix)
        and all(
            sample.labels.get(key) == value
            for key, value in labels.items()
        )
    )


@router.get("/system")
def system_metrics():

    return get_system_metrics()


@router.get("/traces")
def agent_traces(limit: int = 100):

    return get_recent_traces(limit)


@router.get("/summary")
def monitoring_summary():

    requests = metric_total(
        API_REQUESTS,
        "_total"
    )

    llm_calls = metric_total(
        LLM_REQUESTS,
        "_total"
    )

    tokens = metric_total(
        LLM_TOKENS,
        "_total"
    )

    llm_duration = metric_total(
        LLM_LATENCY,
        "_sum"
    )

    llm_count = metric_total(
        LLM_LATENCY,
        "_count"
    )

    hits = metric_total(
        CACHE_REQUESTS,
        "_total",
        {"result": "hit"}
    )

    misses = metric_total(
        CACHE_REQUESTS,
        "_total",
        {"result": "miss"}
    )

    return {
        "api_requests": requests,
        "llm_calls": llm_calls,
        "reported_tokens": tokens,

        "average_llm_seconds": round(
            llm_duration / llm_count, 2
        ) if llm_count else None,

        "cache_hit_percent": round(
            hits / (hits + misses) * 100, 2
        ) if hits + misses else None
    }


@router.get("/agents")
def agent_statistics():

    statistics = {}

    for family in AGENT_LATENCY.collect():

        for sample in family.samples:

            agent = sample.labels.get("agent")

            if not agent:
                continue

            item = statistics.setdefault(
                agent,
                {"count": 0, "sum": 0}
            )

            if sample.name.endswith("_count"):

                item["count"] = sample.value

            elif sample.name.endswith("_sum"):

                item["sum"] = sample.value

    return [
        {
            "agent": name,
            "executions": item["count"],
            "average_ms": round(
                item["sum"] / item["count"]
                * 1000, 2
            ) if item["count"] else 0
        }
        for name, item in statistics.items()
    ]


def prometheus_metrics():

    get_system_metrics()

    return Response(
        content=generate_latest(),
        headers={
            "Content-Type": CONTENT_TYPE_LATEST
        }
    )