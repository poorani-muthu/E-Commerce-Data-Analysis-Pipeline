# Marketplace Operations Analytics (Olist)

An analyst's daily, weekly and monthly routine on the public Olist Brazilian e-commerce data.

## Run
1. Python 3.10+, then `pip install -r requirements.txt`
2. Put the eight Olist CSVs in `data/raw/` (original file names)
3. `python run_pipeline.py`
4. Optional: `python src/spark_etl.py` (needs `pip install pyspark` and Java)

## Routine
| When | Command or file | Decision it supports |
|---|---|---|
| Daily | `python src/daily_report.py --date 2018-08-15` | Which overdue orders to chase |
| Weekly | `outputs/seller_review.csv` | Which sellers to escalate |
| Weekly | `outputs/forecast_next_28_days.csv` | Expected order volume |
| Monthly | `outputs/olist_dashboard.xlsx` | Sales, delivery and customer review |
| Ad hoc | `outputs/cost_benefit.xlsx` | Whether an intervention pays |

## Limits
- Historical data replayed by date; it is not a live feed.
- Airflow DAG: task graph loads; not run under a scheduler.
- Power BI / Tableau: data export, DAX and Power Query provided; build the report yourself.
- Cost-benefit inputs marked ASSUMPTION are placeholders.

## Pivot dashboard
`python run_dashboard.py` runs CSVs -> DuckDB -> quality gate -> `outputs/revenue_dashboard.xlsx`.
- SQL: `sql/05_dashboard.sql` (one row per delivered item, Jan-Aug 2018)
- Python: `src/pivot_dashboard.py` (4 pivot tables, 2 averages blocks, 2 charts)
- Charts are regular Excel charts that read the pivot cells, not PivotCharts.
- Pivot tables were checked in LibreOffice, not in Microsoft Excel.
