import time
import logging

from datetime import datetime, timezone
from functools import wraps

from langgraph.errors import GraphInterrupt

from observability.metrics import (
    AGENT_EXECUTIONS,
    AGENT_LATENCY
)

from observability.trace_repository import (
    save_trace
)


logger = logging.getLogger("opsgraph.agents")


def trace_agent(agent_name):

    def decorator(function):

        @wraps(function)
        def wrapper(state, *args, **kwargs):

            start = time.perf_counter()

            status = "error"

            try:

                result = function(
                    state,
                    *args,
                    **kwargs
                )

                status = "success"

                return result

            except GraphInterrupt:

                status = "paused"

                raise

            finally:

                duration = (
                    time.perf_counter() - start
                )

                AGENT_EXECUTIONS.labels(
                    agent_name,
                    status
                ).inc()

                AGENT_LATENCY.labels(
                    agent_name
                ).observe(duration)

                try:

                    save_trace(
                        incident_id=state.get(
                            "incident_id"
                        ),
                        agent_name=agent_name,
                        duration_ms=round(
                            duration * 1000, 2
                        ),
                        status=status,
                        created_at=datetime.now(
                            timezone.utc
                        ).isoformat()
                    )

                except Exception:

                    logger.warning(
                        "Unable to persist agent trace"
                    )

        return wrapper

    return decorator