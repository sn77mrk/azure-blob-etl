"""One blob in, three blobs out. Idempotent: outputs are named after the input, so a re-run overwrites."""
from __future__ import annotations
import io, json, logging
from datetime import datetime, timezone
import pandas as pd
from .core import SchemaError, validate_orders
from .storage import BlobStore

log = logging.getLogger("orders_etl")
RAW, CURATED, QUARANTINE = "raw", "curated", "quarantine"


def _stem(name: str) -> str:
    return name.rsplit("/", 1)[-1].rsplit(".", 1)[0]


def process_blob(store: BlobStore, name: str) -> dict:
    """Validate raw/<name>. Writes curated/<stem>/orders.parquet, quarantine/<stem>.csv, curated/<stem>/_manifest.json."""
    for c in (CURATED, QUARANTINE):
        store.ensure_container(c)
    stem = _stem(name)
    raw_bytes = store.get(RAW, name)
    manifest = {"source": f"{RAW}/{name}", "bytes": len(raw_bytes),
                "processed_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    try:
        df = pd.read_csv(io.BytesIO(raw_bytes), dtype=str, keep_default_na=False, na_values=[""])
        clean, rejects = validate_orders(df)
    except (SchemaError, pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
        manifest.update(status="rejected_file", error=str(exc), rows_in=0, rows_clean=0, rows_rejected=0)
        store.put(QUARANTINE, f"{stem}.error.json", json.dumps(manifest, indent=2).encode())
        log.error("file rejected: %s (%s)", name, exc)
        return manifest

    buf = io.BytesIO()
    clean.to_parquet(buf, index=False)
    store.put(CURATED, f"{stem}/orders.parquet", buf.getvalue())
    if len(rejects):
        store.put(QUARANTINE, f"{stem}.csv", rejects.to_csv(index=False).encode())
    manifest.update(
        status="ok", rows_in=int(len(df)), rows_clean=int(len(clean)), rows_rejected=int(len(rejects)),
        reject_reasons={k: int(v) for k, v in rejects["reject_reason"].value_counts().items()},
        revenue_total=float(clean["revenue"].sum()) if len(clean) else 0.0,
    )
    store.put(CURATED, f"{stem}/_manifest.json", json.dumps(manifest, indent=2).encode())
    log.info("processed %s: %s clean, %s rejected", name, len(clean), len(rejects))
    return manifest
