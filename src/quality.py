"""Data tests. ERROR stops the pipeline; WARN is logged for review."""
import duckdb
from ingest import DB

# name, severity, query returning the number of bad rows
CHECKS = [
 ("orders: order_id unique", "ERROR",
  "SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM mart.fact_orders"),
 ("orders: no rows lost or duplicated", "ERROR",
  "SELECT ABS((SELECT COUNT(*) FROM raw.orders) - (SELECT COUNT(*) FROM mart.fact_orders))"),
 ("items: price positive", "ERROR",
  "SELECT COUNT(*) FROM mart.fact_order_items WHERE price <= 0"),
 ("items: product exists", "ERROR",
  "SELECT COUNT(*) FROM mart.fact_order_items f ANTI JOIN mart.dim_product p USING (product_id)"),
 ("delivered orders missing delivery date", "WARN",
  "SELECT COUNT(*) FROM mart.fact_orders WHERE order_status='delivered' AND delivered_at IS NULL"),
 ("shipped before approved", "WARN",
  "SELECT COUNT(*) FROM mart.fact_orders WHERE shipped_at < approved_at"),
 ("payment differs from items+freight by > 1 BRL", "WARN",
  "SELECT COUNT(*) FROM mart.fact_orders WHERE ABS(payment_value - gmv - freight) > 1"),
 ("orders without items", "WARN",
  "SELECT COUNT(*) FROM mart.fact_orders WHERE n_items IS NULL"),
]

def main():
    con = duckdb.connect(str(DB), read_only=True)
    failed = []
    for name, severity, sql in CHECKS:
        bad = con.execute(sql).fetchone()[0]
        status = "PASS" if bad == 0 else severity
        print(f"{status:5} {bad:>6,}  {name}")
        if status == "ERROR":
            failed.append(name)
    con.close()
    if failed:
        raise SystemExit(f"Quality gate failed: {failed}")

if __name__ == "__main__":
    main()
