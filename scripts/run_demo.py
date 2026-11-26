"""End-to-end demo against the Azurite emulator (must be running or startable).

raw/ (upload) -> process (same code path the Azure Function runs) -> curated/ + quarantine/
-> download curated Parquet -> Spark gold job -> results/DEMO.md
"""
from __future__ import annotations
import json, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import pandas as pd  # noqa: E402
import make_sample_data  # noqa: E402
from orders_etl.pipeline import process_blob  # noqa: E402
from orders_etl.storage import BlobStore  # noqa: E402


def main() -> None:
    out = ROOT / "results"
    shutil.rmtree(out, ignore_errors=True)
    (out / "curated").mkdir(parents=True)
    make_sample_data.main(str(ROOT / "sample_data"))
    store = BlobStore()
    for c in ("raw", "curated", "quarantine"):
        cc = store.client.get_container_client(c)
        if cc.exists():
            for b in list(cc.list_blobs()):
                cc.delete_blob(b.name)
        else:
            cc.create_container()
    names = sorted(p.name for p in (ROOT / "sample_data").glob("*.csv"))
    for n in names:
        store.put("raw", n, (ROOT / "sample_data" / n).read_bytes())
    manifests = [process_blob(store, n) for n in names]
    for blob in store.list("curated"):
        dest = out / "curated" / blob
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(store.get("curated", blob))
    quarantine = store.list("quarantine")
    subprocess.run([sys.executable, "-m", "databricks_jobs.daily_revenue_job",
                    "--input", str(out / "curated"), "--output", str(out / "gold")], cwd=ROOT, check=True)
    daily = pd.read_parquet(out / "gold" / "daily_revenue")
    top = pd.read_parquet(out / "gold" / "top_customers")

    rows = "\n".join(
        f"| {Path(m['source']).name} | {m['status']} | {m['rows_in']} | {m['rows_clean']} | {m['rows_rejected']} | "
        f"{json.dumps(m.get('reject_reasons', {}))} |" for m in manifests)
    md = f"""# Demo results (Azurite emulator + local PySpark)

Everything below was produced by `python scripts/run_demo.py` against the **Azurite** Blob emulator, not a live Azure account.

## Validation (raw -> curated / quarantine)
| file | status | rows in | clean | rejected | reasons |
|---|---|---|---|---|---|
{rows}

Blobs in `curated`: {len(store.list('curated'))} | blobs in `quarantine`: {len(quarantine)} ({', '.join(quarantine)})

## Gold layer (Spark job)
Daily revenue rows: {len(daily)} | total revenue: {daily['revenue'].sum():,.2f}

Top customers of {top['month'].iloc[0]}:

{top[top['month'] == top['month'].iloc[0]][['rank', 'customer_id', 'revenue']].to_markdown(index=False)}
"""
    (out / "DEMO.md").write_text(md)
    print(md)


if __name__ == "__main__":
    main()
