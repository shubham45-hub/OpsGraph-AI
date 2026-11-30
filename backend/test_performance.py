import time
import statistics
import httpx


URL = "http://127.0.0.1:8080/api/health"

durations = []

failures = 0


with httpx.Client(
    timeout=10
) as client:

    for _ in range(50):

        start = time.perf_counter()

        try:

            response = client.get(URL)

            if response.status_code == 200:

                durations.append(
                    (
                        time.perf_counter()
                        - start
                    ) * 1000
                )

            else:

                failures += 1

        except httpx.HTTPError:

            failures += 1


if durations:

    ordered = sorted(durations)

    p95_index = max(
        0,
        (95 * len(ordered) + 99) // 100 - 1
    )

    print(
        "Average latency:",
        round(statistics.mean(durations), 2),
        "ms"
    )

    print(
        "Median latency:",
        round(statistics.median(durations), 2),
        "ms"
    )

    print(
        "P95 latency:",
        round(ordered[p95_index], 2),
        "ms"
    )

print("Successful requests:", len(durations))

print("Failed requests:", failures)