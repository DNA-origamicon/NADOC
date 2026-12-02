"""Read-only batch selection contract; cached payload doubles, no authored structures."""
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api import routes_assembly_geometry as routes


def test_response_separates_portable_identity_from_live_geometry_version(monkeypatch):
    from backend.api import assembly as api
    from backend.core import assembly_source_identity
    instances = [SimpleNamespace(id=i, source=SimpleNamespace(type="file")) for i in ("a", "copy")]
    assembly = SimpleNamespace(instances=instances, to_dict=lambda: {"instances": []})
    entries = [{"id": i.id, "src_key": "portable-source"} for i in instances]
    monkeypatch.setattr(assembly_source_identity, "compact_sources", lambda _: ({"portable-source": {}}, entries))
    calls = []
    monkeypatch.setattr(api, "_geo_cache_key", lambda instance: calls.append(instance.id) or "f:/part:123:")
    monkeypatch.setattr(api.assembly_state, "revision", lambda: 1)
    result = api._assembly_response(assembly)["assembly"]
    assert calls == ["a"]
    assert set(result["sources"]) == {"portable-source"}
    assert all(entry["src_key"] == "portable-source" and entry["geometry_source_key"] == "f:/part:123:"
               for entry in result["instances_v2"])
    for entry in entries:
        entry.pop("geometry_source_key")
    def unavailable(_):
        raise OSError("source disappeared")
    monkeypatch.setattr(api, "_geo_cache_key", unavailable)
    assert all("geometry_source_key" not in entry for entry in api._assembly_response(assembly)["assembly"]["instances_v2"])


def test_selected_geometry_never_resolves_unrequested_sources(monkeypatch):
    instances = [SimpleNamespace(id=i, visible=i != "hidden") for i in ("a", "copy", "b", "hidden")]
    monkeypatch.setattr(routes.assembly_state, "get_or_404", lambda: SimpleNamespace(instances=instances))
    resolved = []

    def key(instance):
        resolved.append(instance.id)
        return "a" if instance.id == "copy" else instance.id

    monkeypatch.setattr(routes, "_geo_cache_key", key)
    monkeypatch.setattr(routes, "_geo_cache_get", lambda key: {"cached": key})
    app = FastAPI()
    app.include_router(routes.router)
    with TestClient(app) as client:
        response = client.post("/assembly/geometry", json={"instance_ids": ["a", "copy", "hidden", "missing", "a"]})
        assert response.status_code == 200
        body = response.json()
        assert set(body["instances"]) == {"a", "copy", "hidden"}
        assert len(body["sources"]) == 2
        assert body["instances"]["a"] == body["instances"]["copy"]
        assert body["errors"] == {"missing": "Instance not found"}
        assert "b" not in resolved
        assert client.post("/assembly/geometry", json={"instance_ids": []}).status_code == 422
        assert client.post("/assembly/geometry", json={"instance_ids": ["a"] * 4097}).status_code == 422
        assert "hidden" not in client.get("/assembly/geometry").json()["instances"]
