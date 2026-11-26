import types
import pytest
import function_app


@pytest.fixture(scope="module")
def spec():
    # get_functions() registers the function and may only be called once per FunctionApp
    return function_app.app.get_functions()[0]


def call_trigger(spec, blob_name):
    spec.get_user_function()(types.SimpleNamespace(name=blob_name))


def test_trigger_strips_container_prefix(spec, monkeypatch):
    seen = []
    monkeypatch.setattr(function_app, "handle", lambda name, store=None: seen.append(name))
    call_trigger(spec, "raw/orders_2026-11-01.csv")
    assert seen == ["orders_2026-11-01.csv"]


def test_trigger_ignores_non_csv(spec, monkeypatch):
    seen = []
    monkeypatch.setattr(function_app, "handle", lambda name, store=None: seen.append(name))
    call_trigger(spec, "raw/readme.txt")
    assert seen == []


def test_binding_is_declared_on_raw_container(spec):
    b = [x for x in spec.get_bindings() if x.type == "blobTrigger"][0]
    assert b.path == "raw/{name}" and b.connection == "AzureWebJobsStorage"


def test_handle_runs_pipeline_against_azurite(store, sample_dir):
    store.put("raw", "orders_2026-11-02.csv", (sample_dir / "orders_2026-11-02.csv").read_bytes())
    m = function_app.handle("orders_2026-11-02.csv", store)
    assert m["status"] == "ok" and m["rows_clean"] == 150
