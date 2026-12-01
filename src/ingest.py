"""Load raw CSVs into the 'raw' schema, unchanged."""
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data/warehouse/olist.duckdb"

def main():
    DB.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB))
    con.execute("CREATE SCHEMA IF NOT EXISTS raw")
    for f in sorted((ROOT / "data/raw").glob("*.csv")):
        table = f.stem.replace("olist_", "").replace("_dataset", "")
        con.execute(f"CREATE OR REPLACE TABLE raw.{table} AS "
                    "SELECT * FROM read_csv(?, header=true, sample_size=-1)", [str(f)])
        n = con.execute(f"SELECT COUNT(*) FROM raw.{table}").fetchone()[0]
        print(f"raw.{table}: {n:,} rows")
    con.close()

if __name__ == "__main__":
    main()
