
from tools.monitoring_tools import (
    get_cpu_usage,
    get_memory_usage,
    get_disk_usage
)


print("CPU:", get_cpu_usage.invoke({}))

print("RAM:", get_memory_usage.invoke({}))

print("Disk:", get_disk_usage.invoke({}))
