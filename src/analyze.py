"""Run each named query and save the result as CSV."""
import re
import duckdb
import pandas as pd
from ingest import DB, ROOT

def run_queries():
    text = (ROOT / "sql/04_analysis.sql").read_text()
    parts = re.split(r"^-- name: (\w+)\s*$", text, flags=re.M)[1:]
    con = duckdb.connect(str(DB), read_only=True)
    out = {name: con.execute(sql).df() for name, sql in zip(parts[::2], parts[1::2])}
    con.close()
    return out

def main():
    (ROOT / "outputs").mkdir(exist_ok=True)
    for name, df in run_queries().items():
        df.to_csv(ROOT / f"outputs/{name}.csv", index=False)
        print(f"\n== {name} ({len(df)} rows)\n{df.head(12).to_string(index=False)}")

if __name__ == "__main__":
    main()
