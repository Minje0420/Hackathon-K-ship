"""Contract and offline end-to-end checks for every required HTTP endpoint."""

from __future__ import annotations

import copy
from pathlib import Path
import shutil

from fastapi.testclient import TestClient
import pytest


PROJECT_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setenv("KSHIP_LLM_PROVIDER", "offline")
    data = tmp_path / "data"
    shutil.copytree(PROJECT_ROOT / "data", data, ignore=shutil.ignore_patterns("runs", "index"))
    from kship.api.main import create_app
    from kship.core.service import KshipService

    with TestClient(create_app(KshipService(data_dir=data))) as client:
        yield client


def request_for(package):
    obj = next((obj for obj in package["ship_objects"] if obj["object_id"] == "WELD-301"), package["ship_objects"][0])
    return {"work_package_id": package["work_package_id"], "object_id": obj["object_id"], "work_scope_id": obj["work_scope_ids"][0], "baseline_profile_id": package["baseline_profile_id"], "target_profile_id": package["target_profile_id"]}


def test_health_openapi_and_all_input_endpoints(api):
    assert api.get("/health").json()["status"] == "ok"
    schema = api.get("/openapi.json").json()
    required = ["/health", "/work-packages", "/work-packages/{work_package_id}", "/work-packages/validate", "/objects", "/objects/{object_id}", "/work-scopes/{work_scope_id}", "/profiles", "/retrieve", "/compare", "/guidance", "/runs", "/runs/{run_id}", "/reviews"]
    assert all(path in schema["paths"] for path in required)
    packages = api.get("/work-packages").json()
    assert len(packages) >= 2
    assert {p["profile_role"] for p in api.get("/profiles").json()} == {"BASELINE", "TARGET"}
    for package in packages:
        package_id = package["work_package_id"]
        assert api.get(f"/work-packages/{package_id}").json()["revision"] == package["revision"]
        validation = api.post("/work-packages/validate", json=package)
        assert validation.status_code == 200, validation.text
        assert validation.json()["valid"]
        obj = package["ship_objects"][0]
        assert api.get("/objects", params={"work_package_id": package_id}).status_code == 200
        assert api.get(f"/objects/{obj['object_id']}", params={"work_package_id": package_id}).json()["object_id"] == obj["object_id"]
        assert api.get(f"/work-scopes/{obj['work_scope_ids'][0]}").status_code == 200


def test_api_validation_and_missing_item_errors_are_actionable(api):
    for path in ["/work-packages/not-a-package", "/objects/no-object", "/work-scopes/no-scope", "/runs/not-a-run"]:
        response = api.get(path)
        assert response.status_code == 404, response.text
        assert response.json()["error"]["code"] == "NOT_FOUND"
    response = api.post("/runs", json={"unknown_field": "invalid"})
    assert response.status_code == 422
    assert response.json()["error"]["details"]
    package = api.get("/work-packages").json()[0]
    broken = copy.deepcopy(package)
    broken["revision"] = ""
    response = api.post("/work-packages/validate", json=broken)
    assert response.status_code == 422
    assert "error" in response.json()
    broken = copy.deepcopy(package)
    broken["ship_objects"][0]["source_links"] = ["NONEXISTENT-SOURCE"]
    assert api.post("/work-packages/validate", json=broken).status_code == 422


def test_api_retrieval_returns_real_nodes_and_full_source_metadata(api):
    package = api.get("/work-packages").json()[0]
    response = api.post("/retrieve", json={"query": "WPS welding inspection preheat hold point", "profile_id": package["target_profile_id"], "object_type": "WELD", "top_k": 12})
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["engine"] == "llamaindex.VectorStoreIndex"
    assert result["nodes"]
    for node in result["nodes"]:
        assert "source_document" in node["metadata"]
        assert "source_clause" in node["metadata"]
        assert "source_page" in node["metadata"]
        assert "version" in node["metadata"]
        assert "source_type" in node["metadata"]


def test_api_runs_both_scenarios_upload_persistence_compare_and_guidance(api):
    packages = api.get("/work-packages").json()
    for package in packages:
        response = api.post("/runs", json=request_for(package))
        assert response.status_code == 200, response.text
        result = response.json()
        assert len(result["differences"]) >= 2
        assert api.get(f"/runs/{result['run_id']}").json() == result
        reviews = api.get("/reviews", params={"run_id": result["run_id"]})
        assert reviews.status_code == 200
        for difference in result["differences"]:
            assert set(difference["before_during_after_actions"]) == {"before", "during", "after"}
    request = request_for(packages[0])
    request.pop("work_package_id")
    request["work_package"] = packages[0]
    for path in ["/compare", "/guidance"]:
        response = api.post(path, json=request)
        assert response.status_code == 200, response.text
        assert response.json()["differences"]
