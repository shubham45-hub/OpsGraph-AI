import logging
import time
import uuid

from observability.logger import request_id_var

from observability.metrics import (
    API_REQUESTS,
    API_LATENCY,
    ACTIVE_REQUESTS
)


logger = logging.getLogger("opsgraph.api")


class ObservabilityMiddleware:

    def __init__(self, app):
        self.app = app

    async def __call__(
        self,
        scope,
        receive,
        send
    ):

        if scope["type"] != "http":

            await self.app(
                scope,
                receive,
                send
            )

            return

        request_id = str(uuid.uuid4())

        context_token = request_id_var.set(
            request_id
        )

        start = time.perf_counter()

        status_code = 500

        ACTIVE_REQUESTS.inc()

        async def send_wrapper(message):

            nonlocal status_code

            if message["type"] == (
                "http.response.start"
            ):

                status_code = message["status"]

                headers = list(
                    message.get("headers", [])
                )

                headers.append((
                    b"x-request-id",
                    request_id.encode()
                ))

                message["headers"] = headers

            await send(message)

        try:

            await self.app(
                scope,
                receive,
                send_wrapper
            )

        finally:

            duration = (
                time.perf_counter() - start
            )

            route_object = scope.get("route")

            route = getattr(
                route_object,
                "path",
                "unmatched"
            )

            method = scope.get(
                "method",
                "UNKNOWN"
            )

            API_REQUESTS.labels(
                method,
                route,
                str(status_code)
            ).inc()

            API_LATENCY.labels(
                method,
                route
            ).observe(duration)

            ACTIVE_REQUESTS.dec()

            logger.info(
                "HTTP request completed",
                extra={
                    "duration_ms": round(
                        duration * 1000, 2
                    ),
                    "status": status_code
                }
            )

            request_id_var.reset(context_token)