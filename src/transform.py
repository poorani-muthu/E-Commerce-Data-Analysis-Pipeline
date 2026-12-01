"""Run the SQL files in order."""
import duckdb
from ingest import DB, ROOT

def main():
    con = duckdb.connect(str(DB))
    for f in ["01_staging.sql", "02_marts.sql", "03_features.sql"]:
        con.execute((ROOT / "sql" / f).read_text())
        print("ran", f)
    con.close()

if __name__ == "__main__":
    main()
