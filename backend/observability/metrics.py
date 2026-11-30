from prometheus_client import (
    Counter,
    Gauge,
    Histogram
)


API_REQUESTS = Counter(
    "opsgraph_api_requests_total",
    "Total API requests",
    ["method", "route", "status"]
)


API_LATENCY = Histogram(
    "opsgraph_api_duration_seconds",
    "API request duration",
    ["method", "route"],
    buckets=(
        0.01, 0.05, 0.1,
        0.25, 0.5, 1,
        2, 5, 10, 30, 60
    )
)


ACTIVE_REQUESTS = Gauge(
    "opsgraph_active_requests",
    "Currently active API requests"
)


LLM_REQUESTS = Counter(
    "opsgraph_llm_requests_total",
    "Total LLM requests",
    ["model", "status"]
)


LLM_LATENCY = Histogram(
    "opsgraph_llm_duration_seconds",
    "LLM inference duration",
    ["model"],
    buckets=(
        0.5, 1, 2, 5,
        10, 20, 30, 60, 120
    )
)


LLM_TOKENS = Counter(
    "opsgraph_llm_tokens_total",
    "Reported LLM token usage",
    ["model", "direction"]
)


AGENT_EXECUTIONS = Counter(
    "opsgraph_agent_executions_total",
    "Total agent executions",
    ["agent", "status"]
)


AGENT_LATENCY = Histogram(
    "opsgraph_agent_duration_seconds",
    "Agent execution duration",
    ["agent"],
    buckets=(
        0.01, 0.1, 0.5,
        1, 2, 5, 10,
        30, 60, 120
    )
)


RAG_LATENCY = Histogram(
    "opsgraph_rag_duration_seconds",
    "RAG retrieval duration"
)


CACHE_REQUESTS = Counter(
    "opsgraph_cache_requests_total",
    "Cache access count",
    ["cache", "result"]
)


CPU_USAGE = Gauge(
    "opsgraph_cpu_percent",
    "Observed environment CPU utilization"
)


MEMORY_USAGE = Gauge(
    "opsgraph_memory_percent",
    "Observed environment memory utilization"
)


PROCESS_MEMORY = Gauge(
    "opsgraph_process_memory_bytes",
    "Backend process resident memory"
)