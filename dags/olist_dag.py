"""Airflow DAG: nightly refresh. Set OLIST_HOME to the project folder."""
import os
from datetime import datetime, timedelta
from airflow import DAG
from airflow.providers.standard.operators.bash import BashOperator

HOME = os.environ.get("OLIST_HOME", "/opt/olist_pipeline")

with DAG("olist_daily", schedule="0 6 * * *", start_date=datetime(2026, 1, 1),
         catchup=False, default_args={"retries": 1, "retry_delay": timedelta(minutes=5)}) as dag:
    def step(name):
        return BashOperator(task_id=name, bash_command=f"python {HOME}/src/{name}.py")

    ingest, transform, quality = step("ingest"), step("transform"), step("quality")
    ingest >> transform >> quality
    # reporting runs only if the quality gate passes
    quality >> [step("analyze"), step("daily_report"), step("export_powerbi")]
    quality >> step("seller_review")
