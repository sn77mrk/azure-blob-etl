"""Generate three sample CSV files with seeded, known defects (so tests can assert exact counts)."""
from __future__ import annotations
import random
from pathlib import Path
import pandas as pd

SKUS = ["sku-a1", "sku-b2", "sku-c3", "sku-d4", "sku-e5"]
PRICE = {"SKU-A1": 9.99, "SKU-B2": 24.5, "SKU-C3": 4.2, "SKU-D4": 99.0, "SKU-E5": 15.75}


def make(day: str, n: int, seed: int, defects: dict[str, int], start_id: int) -> pd.DataFrame:
    rng = random.Random(seed)
    rows = []
    for i in range(n):
        sku = rng.choice(SKUS)
        rows.append({"order_id": f"O{start_id + i}", "customer_id": f"C{rng.randint(1, 12):03d}", "sku": sku,
                     "qty": rng.randint(1, 5), "unit_price": PRICE[sku.upper()],
                     "order_ts": f"{day}T{rng.randint(0, 23):02d}:{rng.randint(0, 59):02d}:00Z"})
    df = pd.DataFrame(rows).astype(str)
    idx = list(range(n))
    rng.shuffle(idx)
    cur = 0

    def take(k):
        nonlocal cur
        out = idx[cur:cur + k]; cur += k; return out

    for i in take(defects.get("qty_not_positive", 0)): df.loc[i, "qty"] = "0"
    for i in take(defects.get("negative_price", 0)): df.loc[i, "unit_price"] = "-5"
    for i in take(defects.get("bad_timestamp", 0)): df.loc[i, "order_ts"] = "not-a-date"
    for i in take(defects.get("missing_key_field", 0)): df.loc[i, "customer_id"] = ""
    for i in take(defects.get("non_numeric", 0)): df.loc[i, "qty"] = "two"
    dups = take(defects.get("duplicate_order_id", 0))
    for i in dups:
        df.loc[i, "order_id"] = df.loc[(i + 1) % n, "order_id"] if (i + 1) % n not in dups else "O-dup"
    return df


FILES = {
    "orders_2026-11-01.csv": dict(day="2026-11-01", n=200, seed=1, start_id=1000,
                                  defects=dict(qty_not_positive=4, negative_price=3, bad_timestamp=2, missing_key_field=3, non_numeric=2)),
    "orders_2026-11-02.csv": dict(day="2026-11-02", n=150, seed=2, start_id=2000, defects=dict()),
    "orders_2026-11-03.csv": dict(day="2026-11-03", n=120, seed=3, start_id=3000, defects=dict(bad_timestamp=5)),
}


def main(out: str = "sample_data") -> None:
    Path(out).mkdir(exist_ok=True)
    for name, spec in FILES.items():
        make(**spec).to_csv(Path(out) / name, index=False)
    (Path(out) / "bad_schema.csv").write_text("id,amount\n1,5\n")
    print("wrote", len(FILES) + 1, "files to", out)


if __name__ == "__main__":
    main()
