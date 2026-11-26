import pandas as pd
import pytest
from orders_etl.core import SchemaError, validate_orders


def frame(**over):
    base = {"order_id": ["O1"], "customer_id": ["C1"], "sku": [" sku-a1 "], "qty": ["2"],
            "unit_price": ["9.99"], "order_ts": ["2026-11-01T10:00:00Z"]}
    base.update(over)
    return pd.DataFrame(base)


def test_clean_row_is_normalised():
    clean, rej = validate_orders(frame())
    assert len(rej) == 0
    r = clean.iloc[0]
    assert r["sku"] == "SKU-A1" and r["qty"] == 2 and r["revenue"] == 19.98 and r["order_date"] == "2026-11-01"


@pytest.mark.parametrize("col,val,reason", [
    ("qty", "0", "qty_not_positive"), ("qty", "-3", "qty_not_positive"), ("qty", "two", "non_numeric"),
    ("qty", "1.5", "non_numeric"), ("unit_price", "-1", "negative_price"), ("unit_price", "abc", "non_numeric"),
    ("order_ts", "yesterday", "bad_timestamp"), ("customer_id", "  ", "missing_key_field"),
])
def test_each_rule(col, val, reason):
    clean, rej = validate_orders(frame(**{col: [val]}))
    assert len(clean) == 0 and rej.iloc[0]["reject_reason"] == reason


def test_duplicate_keeps_first():
    df = pd.concat([frame(), frame(qty=["5"])], ignore_index=True)
    clean, rej = validate_orders(df)
    assert list(clean["qty"]) == [2] and list(rej["reject_reason"]) == ["duplicate_order_id"]


def test_row_gets_first_broken_rule_only():
    clean, rej = validate_orders(frame(qty=["0"], unit_price=["-1"]))
    assert list(rej["reject_reason"]) == ["qty_not_positive"]


def test_missing_columns_rejects_file():
    with pytest.raises(SchemaError):
        validate_orders(pd.DataFrame({"id": [1], "amount": [5]}))


def test_sample_file_has_exact_known_defects(sample_dir):
    df = pd.read_csv(sample_dir / "orders_2026-11-01.csv", dtype=str, keep_default_na=False, na_values=[""])
    clean, rej = validate_orders(df)
    assert (len(df), len(clean), len(rej)) == (200, 186, 14)
    assert rej["reject_reason"].value_counts().to_dict() == {
        "qty_not_positive": 4, "negative_price": 3, "missing_key_field": 3, "bad_timestamp": 2, "non_numeric": 2}
