"""Raw CSVs -> DuckDB -> quality gate -> Excel pivot dashboard."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent
for step in ["ingest", "transform", "quality", "pivot_dashboard"]:
    print(f"\n### {step}", flush=True)
    subprocess.run([sys.executable, str(ROOT / "src" / f"{step}.py")], check=True)
