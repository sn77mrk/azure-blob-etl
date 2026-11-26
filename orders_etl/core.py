"""Pure validation logic (pandas only, no Azure imports) so it is easy to unit-test."""
from __future__ import annotations
import pandas as pd

REQUIRED = ["order_id", "customer_id", "sku", "qty", "unit_price", "order_ts"]


class SchemaError(ValueError):
    """The file does not have the expected columns at all (whole file is rejected)."""


def validate_orders(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (clean, rejects). Rejects carry a `reject_reason`; a row gets the first rule it breaks.

    Rules (in order): missing key fields, non-numeric qty/price, qty <= 0, price < 0,
    unparseable timestamp, duplicate order_id (the first occurrence is kept).
    """
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise SchemaError(f"missing columns: {missing}")

    d = df[REQUIRED].copy()
    d["reject_reason"] = pd.NA

    def mark(mask: pd.Series, reason: str) -> None:
        todo = mask & d["reject_reason"].isna()
        d.loc[todo, "reject_reason"] = reason

    blank = d[["order_id", "customer_id", "sku"]].isna().any(axis=1) | (
        d[["order_id", "customer_id", "sku"]].astype(str).apply(lambda s: s.str.strip() == "").any(axis=1)
    )
    mark(blank, "missing_key_field")

    qty = pd.to_numeric(d["qty"], errors="coerce")
    price = pd.to_numeric(d["unit_price"], errors="coerce")
    mark(qty.isna() | price.isna() | (qty % 1 != 0), "non_numeric")
    mark(qty <= 0, "qty_not_positive")
    mark(price < 0, "negative_price")

    ts = pd.to_datetime(d["order_ts"], errors="coerce", utc=True)
    mark(ts.isna(), "bad_timestamp")

    dup = d["order_id"].duplicated(keep="first") & d["order_id"].notna()
    mark(dup, "duplicate_order_id")

    ok = d["reject_reason"].isna()
    clean = pd.DataFrame({
        "order_id": d.loc[ok, "order_id"].astype(str).str.strip(),
        "customer_id": d.loc[ok, "customer_id"].astype(str).str.strip(),
        "sku": d.loc[ok, "sku"].astype(str).str.strip().str.upper(),
        "qty": qty[ok].astype("int64"),
        "unit_price": price[ok].round(2),
        "order_ts": ts[ok],
    })
    clean["revenue"] = (clean["qty"] * clean["unit_price"]).round(2)
    clean["order_date"] = clean["order_ts"].dt.strftime("%Y-%m-%d")
    rejects = d.loc[~ok, REQUIRED + ["reject_reason"]]
    return clean.reset_index(drop=True), rejects.reset_index(drop=True)
