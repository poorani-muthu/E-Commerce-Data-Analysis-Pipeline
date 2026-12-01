"""PySpark version of the order-grain build, reconciled against the DuckDB mart."""
import duckdb
from pyspark.sql import SparkSession, functions as F
from ingest import DB, ROOT

def main():
    spark = (SparkSession.builder.appName("olist").master("local[*]")
             .config("spark.sql.shuffle.partitions", "8").getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")

    def read(name):
        return spark.read.csv(str(ROOT / f"data/raw/{name}.csv"), header=True, inferSchema=True)

    orders = read("olist_orders_dataset")
    items = (read("olist_order_items_dataset").groupBy("order_id")
             .agg(F.count("*").alias("n_items"), F.sum("price").alias("gmv"),
                  F.sum("freight_value").alias("freight")))
    fact = (orders.join(items, "order_id", "left")
            .withColumn("year_month", F.date_format("order_purchase_timestamp", "yyyy-MM")))
    fact.write.mode("overwrite").partitionBy("year_month").parquet(
        str(ROOT / "data/lake/fact_orders"))

    delivered = fact.filter(F.col("order_status") == "delivered")
    n, gmv = delivered.agg(F.count("*"), F.sum("gmv")).first()
    spark.stop()

    con = duckdb.connect(str(DB), read_only=True)
    n2, gmv2 = con.execute("SELECT COUNT(*), SUM(gmv) FROM mart.fact_orders "
                           "WHERE order_status='delivered'").fetchone()
    con.close()
    print(f"spark  : {n:,} orders, GMV {gmv:,.2f}\nduckdb : {n2:,} orders, GMV {gmv2:,.2f}")
    if n != n2 or abs(gmv - gmv2) > 0.01:
        raise SystemExit("Reconciliation FAILED")
    print("Reconciliation passed")

if __name__ == "__main__":
    main()
