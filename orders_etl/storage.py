"""Thin wrapper around azure-storage-blob. Works against real Azure and the Azurite emulator."""
from __future__ import annotations
import os
from azure.storage.blob import BlobServiceClient

# Public, well-known Azurite development credentials (not a secret).
AZURITE_CONNECTION_STRING = (
    "DefaultEndpointsProtocol=http;AccountName=devstoreaccount1;"
    "AccountKey=Eby8vdM02xNOcqFlqUwJPLlmEtlCDXJ1OUzFT50uSRZ6IFsuFq2UVErCz4I6tq/K1SZFPTOtr/KBHBeksoGMGw==;"
    "BlobEndpoint=http://127.0.0.1:10000/devstoreaccount1;"
)


def connection_string() -> str:
    return os.environ.get("AZURE_STORAGE_CONNECTION_STRING") or AZURITE_CONNECTION_STRING


class BlobStore:
    def __init__(self, conn_str: str | None = None):
        self.client = BlobServiceClient.from_connection_string(conn_str or connection_string())

    def ensure_container(self, name: str) -> None:
        c = self.client.get_container_client(name)
        if not c.exists():
            c.create_container()

    def put(self, container: str, name: str, data: bytes) -> None:
        self.client.get_blob_client(container, name).upload_blob(data, overwrite=True)

    def get(self, container: str, name: str) -> bytes:
        return self.client.get_blob_client(container, name).download_blob().readall()

    def list(self, container: str, prefix: str = "") -> list[str]:
        return sorted(b.name for b in self.client.get_container_client(container).list_blobs(name_starts_with=prefix))
