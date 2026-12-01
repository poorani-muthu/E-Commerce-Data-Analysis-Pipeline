"""Weekly vendor review: which sellers are late more often than chance explains?"""
import duckdb
import numpy as np
from ingest import DB, ROOT

SQL = """
WITH s AS (
  SELECT DISTINCT i.seller_id, o.order_id, o.is_late, o.review_score
  FROM mart.fact_order_items i JOIN mart.fact_orders o USING (order_id)
  WHERE o.order_status = 'delivered' AND o.is_late IS NOT NULL
)
SELECT seller_id, COUNT(*) AS orders, SUM(is_late) AS late_orders,
       AVG(is_late) AS late_rate, AVG(review_score) AS avg_review
FROM s GROUP BY 1 HAVING COUNT(*) >= 30 ORDER BY seller_id
"""

def wilson_lower(k, n, z=1.96):
    p = k / n
    return (p + z*z/(2*n) - z*np.sqrt(p*(1-p)/n + z*z/(4*n*n))) / (1 + z*z/n)

def main():
    con = duckdb.connect(str(DB), read_only=True)
    df = con.execute(SQL).df()
    base = con.execute("SELECT AVG(is_late) FROM mart.fact_orders "
                       "WHERE order_status='delivered'").fetchone()[0]
    con.close()
    df["late_rate_low95"] = wilson_lower(df["late_orders"], df["orders"])
    df["flag"] = np.where(df["late_rate_low95"] > base, "ESCALATE",
                 np.where(df["late_rate"] > base, "WATCH", "OK"))
    df.sort_values(["late_rate_low95", "seller_id"], ascending=[False, True]).to_csv(
        ROOT / "outputs/seller_review.csv", index=False)
    print(f"platform late rate {base:.2%}; sellers reviewed {len(df)}")
    print(df["flag"].value_counts().to_string())

if __name__ == "__main__":
    main()
