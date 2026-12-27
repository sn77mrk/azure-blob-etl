# azure-blob-etl

[![ci](https://github.com/sn77mrk/azure-blob-etl/actions/workflows/ci.yml/badge.svg)](https://github.com/sn77mrk/azure-blob-etl/actions/workflows/ci.yml)

CSV orders land in **Azure Blob Storage**; a Python **Azure Function** (blob trigger) validates them and writes clean
Parquet, a quarantine file with a reject reason per bad row, and a manifest. A **Spark job** (Databricks-ready) builds the
gold tables. Infrastructure is described in **Bicep**; CI runs the tests against the **Azurite** Blob emulator.

```
raw/<file>.csv ──(blob trigger)──> function_app.on_raw_file ──> orders_etl.pipeline.process_blob
                                       ├─ curated/<file>/orders.parquet      (clean rows, normalised, revenue added)
                                       ├─ curated/<file>/_manifest.json      (counts, reject reasons, revenue)
                                       └─ quarantine/<file>.csv              (bad rows + reject_reason)  | <file>.error.json for bad schema
curated/ ──> databricks_jobs/daily_revenue_job.py (PySpark) ──> gold/daily_revenue, gold/top_customers
```

## Design decisions
- **Validation is plain pandas** (`orders_etl/core.py`, no Azure imports) so every rule is a fast unit test. A row gets the first rule it breaks: missing key field, non-numeric, qty <= 0, negative price, bad timestamp, duplicate `order_id` (first kept).
- **Idempotent:** output names derive from the input name, so a retried or re-delivered trigger overwrites the same blobs and changes nothing (tested).
- **A file with the wrong schema is quarantined as a whole** (`*.error.json`), never half-processed.
- **The trigger is a thin shell:** `handle()` is testable without the Functions host; the binding (`raw/{name}`, `AzureWebJobsStorage`) is asserted in a test.
- **Spark functions take and return DataFrames** (`daily_revenue`, `top_customers`: window functions), checked against pandas on the same data.

## Run it
```bash
bash run_all_mac.sh     # venv, deps, Azurite via npm, 23 tests, demo -> results/DEMO.md  (needs Node.js and Java 17/21)
```

## What was actually run
| Part | Status |
|---|---|
| Validation rules, pipeline, trigger wrapper, Spark functions | 23 pytest tests pass (Blob operations run against the **Azurite** emulator, Spark runs locally) |
| End-to-end demo (`scripts/run_demo.py`) | Run on Azurite + local PySpark; numbers in `results/DEMO.md` |
| `infra/main.bicep`, `databricks_jobs/job.yml` | **Written, not deployed or validated on a live Azure subscription or Databricks workspace** |
| Function on the real Functions host (`func start`) | Not run; the binding is covered by a test |

## Deploy to Azure (optional, needs your own subscription)
```bash
az group create -n rg-orders-etl -l westeurope
az deployment group create -g rg-orders-etl -f infra/main.bicep
func azure functionapp publish <functionApp output name>      # Azure Functions Core Tools
```
For Databricks, set `<storage>` in `databricks_jobs/job.yml`, give the cluster access to the storage account, and use `--format delta`.

## Limits
Sample data is synthetic (`scripts/make_sample_data.py`, seeded defects with known counts). One blob = one file; very large
files would need chunked reading. No retries or poison-blob alerting beyond the Functions defaults.
