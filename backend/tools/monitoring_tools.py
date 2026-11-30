
from pathlib import Path

import psutil

from langchain_core.tools import tool


@tool
def get_cpu_usage() -> dict:
    """Return local machine CPU utilization."""

    return {
        "cpu_percent": psutil.cpu_percent(
            interval=1
        ),

        "logical_cores": psutil.cpu_count(
            logical=True
        )
    }


@tool
def get_memory_usage() -> dict:
    """Return local machine memory utilization."""

    memory = psutil.virtual_memory()

    return {
        "total_gb": round(
            memory.total / (1024 ** 3), 2
        ),

        "available_gb": round(
            memory.available / (1024 ** 3), 2
        ),

        "used_percent": memory.percent
    }


@tool
def get_disk_usage() -> dict:
    """Return disk usage for the local system drive."""

    root = Path.cwd().anchor

    disk = psutil.disk_usage(root)

    return {
        "total_gb": round(
            disk.total / (1024 ** 3), 2
        ),

        "free_gb": round(
            disk.free / (1024 ** 3), 2
        ),

        "used_percent": disk.percent
    }


MONITORING_TOOLS = [
    get_cpu_usage,
    get_memory_usage,
    get_disk_usage
]
