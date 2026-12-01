"""Morning report for one business date, replayed from history.

Usage: python src/daily_report.py --date 2018-08-15
"""
import argparse
import duckdb
import xlsxwriter
from ingest import DB, ROOT

# Orders placed that day against the average of the previous 28 days
KPIS = """
WITH d AS (
  SELECT CAST(purchased_at AS DATE) AS day, COUNT(*) AS orders, SUM(gmv) AS gmv,
         SUM(gmv) / COUNT(gmv) AS aov
  FROM mart.fact_orders
  WHERE order_status NOT IN ('canceled', 'unavailable')
  GROUP BY 1
)
SELECT t.orders, AVG(p.orders), t.gmv, AVG(p.gmv), t.aov, AVG(p.aov)
FROM d t JOIN d p ON p.day >= t.day - 28 AND p.day < t.day
WHERE t.day = CAST($as_of AS DATE)
GROUP BY ALL
"""

# Work queue: undelivered at close of the date and already past the promised date
OVERDUE = """
SELECT order_id, customer_state, CAST(purchased_at AS DATE) AS purchased,
       CAST(estimated_at AS DATE) AS promised,
       DATE_DIFF('day', estimated_at, CAST($as_of AS DATE)) AS days_overdue,
       CASE WHEN shipped_at IS NULL OR CAST(shipped_at AS DATE) > CAST($as_of AS DATE)
            THEN 'Chase seller: not shipped' ELSE 'Chase carrier: in transit' END AS action,
       gmv
FROM mart.fact_orders
WHERE order_status NOT IN ('canceled', 'unavailable')
  AND CAST(estimated_at AS DATE) < CAST($as_of AS DATE)
  AND CAST(estimated_at AS DATE) >= CAST($as_of AS DATE) - 14
  AND (delivered_at IS NULL OR CAST(delivered_at AS DATE) > CAST($as_of AS DATE))
ORDER BY days_overdue DESC, gmv DESC, order_id
"""

def main(as_of):
    con = duckdb.connect(str(DB), read_only=True)
    row = con.execute(KPIS, {"as_of": as_of}).fetchone()
    queue = con.execute(OVERDUE, {"as_of": as_of}).fetchall()
    cols = [c[0] for c in con.description]
    con.close()
    if row is None:
        raise SystemExit(f"No orders on {as_of}")

    out = ROOT / f"outputs/daily_report_{as_of}.xlsx"
    wb = xlsxwriter.Workbook(out)
    head = wb.add_format({"bold": True, "bg_color": "#1F3864", "font_color": "white"})
    num, money = wb.add_format({"num_format": "#,##0"}), wb.add_format({"num_format": "#,##0.00"})
    pct = wb.add_format({"num_format": "+0.0%;-0.0%"})
    date = wb.add_format({"num_format": "yyyy-mm-dd"})

    ws = wb.add_worksheet("Summary")
    ws.set_column("A:A", 22)
    ws.set_column("B:D", 18)
    ws.write_row("A1", ["Metric", as_of, "Prior 28-day avg", "Change"], head)
    for r, (name, i) in enumerate([("Orders", 0), ("GMV (BRL)", 2), ("Avg order value", 4)], 2):
        ws.write(f"A{r}", name)
        ws.write_number(f"B{r}", row[i], money)
        ws.write_number(f"C{r}", row[i + 1], money)
        change = row[i] / row[i + 1] - 1
        ws.write_formula(f"D{r}", f"=IFERROR(B{r}/C{r}-1,0)", pct, change)
    ws.conditional_format("D2:D4", {"type": "cell", "criteria": "<", "value": -0.2,
                                    "format": wb.add_format({"bg_color": "#F4B6B6"})})
    ws.write("A6", "Overdue orders (1-14 days)")
    ws.write_formula("B6", "=COUNTA('Action queue'!A:A)-1", num, len(queue))
    ws.write("A8", "Red = more than 20% below the 28-day average.")

    q = wb.add_worksheet("Action queue")
    q.set_column("A:A", 36)
    q.set_column("B:E", 14)
    q.set_column("F:F", 28)
    q.set_column("G:G", 12)
    q.write_row(0, 0, cols, head)
    for r, rec in enumerate(queue, 1):
        for c, value in enumerate(rec):
            if hasattr(value, "year"):
                q.write_datetime(r, c, value, date)
            else:
                q.write(r, c, value, money if cols[c] == "gmv" else None)
    q.freeze_panes(1, 0)
    q.autofilter(0, 0, max(len(queue), 1), len(cols) - 1)
    wb.close()
    print(f"saved {out.name}: orders {row[0]:,} (avg {row[1]:,.0f}), overdue queue {len(queue):,}")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default="2018-08-15")
    main(ap.parse_args().date)
