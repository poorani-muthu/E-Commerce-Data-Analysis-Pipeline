"""Run every stage in order; stop at the first failure."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent
for step in ["ingest", "transform", "quality", "analyze", "model", "export_excel",
             "daily_report", "seller_review", "forecast", "stats", "cost_benefit",
             "export_powerbi"]:
    print(f"\n### {step}", flush=True)
    subprocess.run([sys.executable, str(ROOT / "src" / f"{step}.py")], check=True)
