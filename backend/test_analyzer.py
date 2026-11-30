
from pathlib import Path
from agents.log_agent import analyze_logs

BASE_DIR = Path(__file__).resolve().parent.parent

log_file = (
    BASE_DIR / "sample_logs" / "payment_error.log"
)

logs = log_file.read_text(encoding="utf-8")

result = analyze_logs(logs)

print("\n===== AI INCIDENT ANALYSIS =====\n")

print(result)
