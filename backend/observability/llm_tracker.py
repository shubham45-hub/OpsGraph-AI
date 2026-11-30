import time
import logging

from observability.metrics import (
    LLM_REQUESTS,
    LLM_LATENCY,
    LLM_TOKENS
)


logger = logging.getLogger("opsgraph.llm")


def tracked_invoke(
    model,
    messages,
    model_name
):

    start = time.perf_counter()

    status = "error"

    try:

        response = model.invoke(messages)

        status = "success"

        usage = getattr(
            response,
            "usage_metadata",
            None
        ) or {}

        metadata = getattr(
            response,
            "response_metadata",
            None
        ) or {}

        input_tokens = usage.get(
            "input_tokens",
            metadata.get("prompt_eval_count")
        )

        output_tokens = usage.get(
            "output_tokens",
            metadata.get("eval_count")
        )

        if input_tokens is not None:

            LLM_TOKENS.labels(
                model_name,
                "input"
            ).inc(input_tokens)

        if output_tokens is not None:

            LLM_TOKENS.labels(
                model_name,
                "output"
            ).inc(output_tokens)

        return response

    except Exception:

        logger.error(
            "LLM inference failed",
            exc_info=True
        )

        raise

    finally:

        duration = (
            time.perf_counter() - start
        )

        LLM_REQUESTS.labels(
            model_name,
            status
        ).inc()

        LLM_LATENCY.labels(
            model_name
        ).observe(duration)

        logger.info(
            "LLM request completed",
            extra={
                "duration_ms": round(
                    duration * 1000, 2
                ),
                "status": status
            }
        )