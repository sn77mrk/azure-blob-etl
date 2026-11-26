# Demo results (Azurite emulator + local PySpark)

Everything below was produced by `python scripts/run_demo.py` against the **Azurite** Blob emulator, not a live Azure account.

## Validation (raw -> curated / quarantine)
| file | status | rows in | clean | rejected | reasons |
|---|---|---|---|---|---|
| bad_schema.csv | rejected_file | 0 | 0 | 0 | {} |
| orders_2026-11-01.csv | ok | 200 | 186 | 14 | {"qty_not_positive": 4, "negative_price": 3, "missing_key_field": 3, "non_numeric": 2, "bad_timestamp": 2} |
| orders_2026-11-02.csv | ok | 150 | 150 | 0 | {} |
| orders_2026-11-03.csv | ok | 120 | 115 | 5 | {"bad_timestamp": 5} |

Blobs in `curated`: 6 | blobs in `quarantine`: 3 (bad_schema.error.json, orders_2026-11-01.csv, orders_2026-11-03.csv)

## Gold layer (Spark job)
Daily revenue rows: 15 | total revenue: 39,697.70

Top customers of 2026-11:

|   rank | customer_id   |   revenue |
|-------:|:--------------|----------:|
|      1 | C010          |   5669.97 |
|      2 | C003          |   3840.37 |
|      3 | C011          |   3828.04 |
|      4 | C007          |   3691.76 |
|      5 | C008          |   3637.23 |
