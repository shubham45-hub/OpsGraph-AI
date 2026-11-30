import os
import psutil

from pathlib import Path

from observability.metrics import (
    CPU_USAGE,
    MEMORY_USAGE,
    PROCESS_MEMORY
)


process = psutil.Process(os.getpid())

psutil.cpu_percent(interval=None)


def get_system_metrics():

    cpu = psutil.cpu_percent(
        interval=None
    )

    memory = psutil.virtual_memory()

    data_path = Path(
        os.getenv("DATA_DIR", ".")
    )

    disk = psutil.disk_usage(
        str(data_path)
    )

    process_memory = (
        process.memory_info().rss
    )

    CPU_USAGE.set(cpu)

    MEMORY_USAGE.set(memory.percent)

    PROCESS_MEMORY.set(process_memory)

    return {
        "cpu_percent": cpu,

        "memory_percent": memory.percent,

        "memory_total_gb": round(
            memory.total / 1024**3, 2
        ),

        "memory_available_gb": round(
            memory.available / 1024**3, 2
        ),

        "disk_percent": disk.percent,

        "disk_free_gb": round(
            disk.free / 1024**3, 2
        ),

        "process_memory_mb": round(
            process_memory / 1024**2, 2
        )
    }