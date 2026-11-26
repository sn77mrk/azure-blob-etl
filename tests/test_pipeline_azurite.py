import io, json
import pandas as pd
from orders_etl.pipeline import process_blob


def upload_all(store, sample_dir):
    for p in sorted(sample_dir.glob("*.csv")):
        store.put("raw", p.name, p.read_bytes())


def test_end_to_end_outputs_and_counts(store, sample_dir):
    upload_all(store, sample_dir)
    m1 = process_blob(store, "orders_2026-11-01.csv")
    assert (m1["status"], m1["rows_in"], m1["rows_clean"], m1["rows_rejected"]) == ("ok", 200, 186, 14)
    assert store.list("curated") == ["orders_2026-11-01/_manifest.json", "orders_2026-11-01/orders.parquet"]
    assert store.list("quarantine") == ["orders_2026-11-01.csv"]
    clean = pd.read_parquet(io.BytesIO(store.get("curated", "orders_2026-11-01/orders.parquet")))
    assert len(clean) == 186 and abs(clean["revenue"].sum() - m1["revenue_total"]) < 1e-6
    rej = pd.read_csv(io.BytesIO(store.get("quarantine", "orders_2026-11-01.csv")))
    assert len(rej) == 14 and set(rej["reject_reason"]) == {
        "qty_not_positive", "negative_price", "missing_key_field", "bad_timestamp", "non_numeric"}


def test_file_without_rejects_writes_no_quarantine(store, sample_dir):
    upload_all(store, sample_dir)
    m = process_blob(store, "orders_2026-11-02.csv")
    assert m["rows_rejected"] == 0 and store.list("quarantine") == []


def test_bad_schema_goes_to_quarantine_only(store, sample_dir):
    upload_all(store, sample_dir)
    m = process_blob(store, "bad_schema.csv")
    assert m["status"] == "rejected_file" and store.list("curated") == []
    assert store.list("quarantine") == ["bad_schema.error.json"]
    assert "missing columns" in json.loads(store.get("quarantine", "bad_schema.error.json"))["error"]


def test_reprocessing_is_idempotent(store, sample_dir):
    upload_all(store, sample_dir)
    process_blob(store, "orders_2026-11-03.csv")
    first = (store.get("curated", "orders_2026-11-03/orders.parquet"), store.list("curated"), store.list("quarantine"))
    process_blob(store, "orders_2026-11-03.csv")
    second = (store.get("curated", "orders_2026-11-03/orders.parquet"), store.list("curated"), store.list("quarantine"))
    assert first == second
