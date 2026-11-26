import os, shutil, socket, subprocess, tempfile, time
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]


def _port_open(port=10000) -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


@pytest.fixture(scope="session")
def azurite():
    """Use a running Azurite, else start one (AZURITE_BIN or `npx azurite-blob`). Skip if impossible."""
    proc = None
    if not _port_open():
        binary = os.environ.get("AZURITE_BIN") or shutil.which("azurite-blob")
        cmd = [binary] if binary else (["npx", "--yes", "--package=azurite", "azurite-blob"] if shutil.which("npx") else None)
        if cmd is None:
            pytest.skip("Azurite not available (install Node.js, then `npm i -g azurite`)")
        loc = tempfile.mkdtemp(prefix="azurite-")
        proc = subprocess.Popen(cmd + ["--silent", "--skipApiVersionCheck", "--location", loc, "--blobPort", "10000"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(120):
            if _port_open():
                break
            time.sleep(0.5)
        else:
            proc.kill()
            pytest.skip("Azurite did not start")
    yield
    if proc:
        proc.terminate()


@pytest.fixture()
def store(azurite):
    """A BlobStore with clean raw/curated/quarantine containers for each test."""
    from orders_etl.storage import AZURITE_CONNECTION_STRING, BlobStore
    s = BlobStore(AZURITE_CONNECTION_STRING)
    for c in ("raw", "curated", "quarantine"):
        cc = s.client.get_container_client(c)
        if cc.exists():
            for b in list(cc.list_blobs()):
                cc.delete_blob(b.name)
        else:
            cc.create_container()
    return s


@pytest.fixture(scope="session")
def sample_dir(tmp_path_factory):
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import make_sample_data
    d = tmp_path_factory.mktemp("sample")
    make_sample_data.main(str(d))
    return d
