"""Azure Functions (Python v2 programming model): blob trigger on raw/{name}.

Deploy settings: AzureWebJobsStorage = the storage account connection string (the trigger and the
code use the same account). Locally, `func start` with Azurite works the same way (see README).
"""
import logging
import azure.functions as func
from orders_etl.pipeline import process_blob
from orders_etl.storage import BlobStore

app = func.FunctionApp()


def handle(blob_name: str, store: BlobStore | None = None) -> dict:
    """Separated from the trigger so it can be tested without the Functions host."""
    manifest = process_blob(store or BlobStore(), blob_name)
    logging.info("manifest: %s", manifest)
    return manifest


@app.blob_trigger(arg_name="blob", path="raw/{name}", connection="AzureWebJobsStorage")
def on_raw_file(blob: func.InputStream) -> None:
    name = blob.name.split("/", 1)[1] if "/" in blob.name else blob.name  # "raw/<name>" -> "<name>"
    if not name.lower().endswith(".csv"):
        logging.warning("ignoring non-CSV blob %s", blob.name)
        return
    handle(name)
