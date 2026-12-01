"""Star-schema CSVs for Power BI or Tableau."""
import duckdb
from ingest import DB, ROOT

def main():
    out = ROOT / "outputs/bi"
    out.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB), read_only=True)
    for t in ["fact_orders", "fact_order_items", "dim_customer", "dim_product",
              "dim_seller", "dim_date"]:
        con.execute(f"COPY mart.{t} TO '{(out / (t + '.csv')).as_posix()}' (HEADER)")
    con.close()
    print("exported 6 tables to outputs/bi")

if __name__ == "__main__":
    main()
