import io
import pandas as pd
import pytest

pyspark = pytest.importorskip("pyspark")
from orders_etl.core import validate_orders  # noqa: E402


@pytest.fixture(scope="module")
def spark():
    from pyspark.sql import SparkSession
    try:
        s = (SparkSession.builder.master("local[1]").appName("t").config("spark.ui.enabled", "false")
             .config("spark.sql.session.timeZone", "UTC").config("spark.sql.shuffle.partitions", "2").getOrCreate())
    except Exception as exc:  # no usable Java
        pytest.skip(f"Spark cannot start: {exc}")
    yield s
    s.stop()


@pytest.fixture(scope="module")
def clean(sample_dir):
    df = pd.read_csv(sample_dir / "orders_2026-11-01.csv", dtype=str, keep_default_na=False, na_values=[""])
    return validate_orders(df)[0]


def test_daily_revenue_matches_pandas(spark, clean):
    from databricks_jobs.daily_revenue_job import daily_revenue
    got = daily_revenue(spark.createDataFrame(clean.assign(order_ts=clean["order_ts"].dt.tz_localize(None)))).toPandas()
    exp = clean.groupby(["order_date", "sku"]).agg(revenue=("revenue", "sum"), units=("qty", "sum")).reset_index()
    m = got.merge(exp, on=["order_date", "sku"], suffixes=("", "_exp"))
    assert len(m) == len(exp) == len(got)
    assert (m["revenue"] - m["revenue_exp"]).abs().max() < 1e-6 and (m["units"] == m["units_exp"]).all()
    assert abs(got.groupby("order_date")["share_of_day"].sum() - 1).max() < 1e-3


def test_top_customers_rank_and_limit(spark, clean):
    from databricks_jobs.daily_revenue_job import top_customers
    got = top_customers(spark.createDataFrame(clean.assign(order_ts=clean["order_ts"].dt.tz_localize(None))), n=3).toPandas()
    assert got["rank"].max() == 3 and len(got) == 3
    best = clean.groupby("customer_id")["revenue"].sum().sort_values(ascending=False)
    assert got.iloc[0]["customer_id"] == best.index[0]
