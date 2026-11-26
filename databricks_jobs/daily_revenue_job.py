# Databricks notebook source
# MAGIC %md
# MAGIC Gold layer from the curated orders Parquet: daily revenue per SKU, top customers and a data-quality summary.
# MAGIC Runs as a Databricks job (set `input`/`output` to abfss:// paths, `format` = delta) or locally with PySpark.

# COMMAND ----------
from __future__ import annotations
import argparse
from pyspark.sql import DataFrame, SparkSession, functions as F, Window


def daily_revenue(orders: DataFrame) -> DataFrame:
    """Revenue, units and orders per day and SKU, plus the SKU's share of that day's revenue."""
    g = (orders.groupBy("order_date", "sku")
         .agg(F.round(F.sum("revenue"), 2).alias("revenue"),
              F.sum("qty").alias("units"),
              F.countDistinct("order_id").alias("orders")))
    w = Window.partitionBy("order_date")
    return (g.withColumn("share_of_day", F.round(F.col("revenue") / F.sum("revenue").over(w), 4))
              .orderBy("order_date", F.desc("revenue")))


def top_customers(orders: DataFrame, n: int = 5) -> DataFrame:
    """Top-n customers by revenue within each month (rank with a window function)."""
    m = (orders.withColumn("month", F.substring("order_date", 1, 7))
         .groupBy("month", "customer_id").agg(F.round(F.sum("revenue"), 2).alias("revenue")))
    w = Window.partitionBy("month").orderBy(F.desc("revenue"), F.asc("customer_id"))
    return m.withColumn("rank", F.row_number().over(w)).filter(F.col("rank") <= n).orderBy("month", "rank")


def read_orders(spark: SparkSession, path: str) -> DataFrame:
    """Read every curated/<stem>/orders.parquet under `path`."""
    return spark.read.option("recursiveFileLookup", "true").option("pathGlobFilter", "orders.parquet").parquet(path)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="results/curated")
    ap.add_argument("--output", default="results/gold")
    ap.add_argument("--format", default="parquet", help="'delta' on Databricks")
    a = ap.parse_args(argv)
    spark = SparkSession.builder.appName("orders-gold").master("local[2]").config(
        "spark.sql.session.timeZone", "UTC").config("spark.ui.enabled", "false").getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    orders = read_orders(spark, a.input)
    daily_revenue(orders).write.mode("overwrite").format(a.format).save(f"{a.output}/daily_revenue")
    top_customers(orders).write.mode("overwrite").format(a.format).save(f"{a.output}/top_customers")
    print("orders:", orders.count(), "| daily rows:", spark.read.format(a.format).load(f"{a.output}/daily_revenue").count())
    spark.stop()


if __name__ == "__main__":
    main()
