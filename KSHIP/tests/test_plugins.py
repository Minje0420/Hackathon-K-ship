"""Plugin contract, parallel execution, deadlines and transport validation."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
import time

import httpx
import pytest

from kship.models import AnalysisContribution, AnalysisTask, EngineeringProfile, IntegratedWorkPackage
from kship.plugins import HTTPAnalysisPlugin, SampleChecklistPlugin, configured_plugins, execute_plugins


PROJECT_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def task():
    package = IntegratedWorkPackage.model_validate_json((PROJECT_ROOT / "data" / "work_packages" / "WP-A.json").read_text(encoding="utf-8"))
    profiles = [EngineeringProfile.model_validate_json(path.read_text(encoding="utf-8")) for path in (PROJECT_ROOT / "data" / "profiles").glob("*.json")]
    obj = next(obj for obj in package.ship_objects if obj.object_id == "WELD-301")
    scope = next(scope for scope in package.object_work_scopes if scope.work_scope_id in obj.work_scope_ids)
    return AnalysisTask(run_id="test-plugin-run", work_package_id=package.work_package_id, ship_object=obj, work_scope=scope,
                        project_context=package.project_context, source_documents=package.source_documents,
                        baseline_engineering_profile=next(p for p in profiles if p.profile_id == package.baseline_profile_id),
                        target_engineering_profile=next(p for p in profiles if p.profile_id == package.target_profile_id))


def test_sample_plugin_is_explicitly_unsourced_and_review_only(task):
    contribution = asyncio.run(SampleChecklistPlugin().analyze(task))
    assert contribution.proposed_differences
    assert not contribution.evidence_references
    for difference in contribution.proposed_differences:
        assert difference.decision_status.value == "HUMAN_REVIEW_REQUIRED"
        assert not difference.source_citations
        assert difference.human_review_reason
        assert difference.before_during_after_actions.model_dump() == {"before": [], "during": [], "after": []}


def test_modules_run_in_parallel_and_have_isolated_task_snapshots(task):
    async def exercise():
        barrier = asyncio.Event()
        started = []
        original_material = task.ship_object.material

        class Module:
            def __init__(self, contributor_id):
                self.contributor_id = contributor_id

            async def analyze(self, received):
                assert received.ship_object.material == original_material
                received.ship_object.material = "PLUGIN-LOCAL-CHANGE"
                started.append(self.contributor_id)
                if len(started) == 2:
                    barrier.set()
                await asyncio.wait_for(barrier.wait(), timeout=0.3)
                return AnalysisContribution(contributor_id=self.contributor_id)

        result = await execute_plugins(task, [Module("one"), Module("two")], timeout_seconds=0.5)
        assert len(result) == 2
        assert all(not contribution.errors for contribution in result)
        assert task.ship_object.material == original_material
    asyncio.run(exercise())


def test_timeout_failure_and_invalid_schema_do_not_kill_healthy_module(task):
    class Slow:
        contributor_id = "slow"

        async def analyze(self, received):
            await asyncio.sleep(1)
            return AnalysisContribution(contributor_id=self.contributor_id)

    class Broken:
        contributor_id = "broken"

        async def analyze(self, received):
            raise RuntimeError("do not expose sensitive server response")

    class Invalid:
        contributor_id = "invalid"

        async def analyze(self, received):
            return {"contributor_id": self.contributor_id, "confidence": 2.5}

    results = asyncio.run(execute_plugins(task, [Slow(), Broken(), Invalid(), SampleChecklistPlugin()], timeout_seconds=0.05))
    by_id = {result.contributor_id: result for result in results}
    assert "timed out" in by_id["external:slow"].errors[0]
    assert "RuntimeError" in by_id["external:broken"].errors[0]
    assert "sensitive" not in by_id["external:broken"].errors[0]
    assert "ValidationError" in by_id["external:invalid"].errors[0]
    assert not by_id["external:sample_checklist"].errors


def test_blocking_sync_plugin_runs_in_thread_without_blocking_event_loop(task):
    class Blocking:
        contributor_id = "blocking"

        def analyze(self, received):
            time.sleep(0.25)
            return AnalysisContribution(contributor_id=self.contributor_id)

    async def exercise():
        started = time.perf_counter()
        results = await execute_plugins(task, [Blocking(), SampleChecklistPlugin()], timeout_seconds=0.04)
        assert time.perf_counter() - started < 0.20
        assert results[0].errors
        assert results[1].proposed_differences
    # asyncio.run waits for its executor to shut down after the assertion; the
    # graph itself can continue promptly. Cancellation caveat is documented.
    asyncio.run(exercise())


def test_http_plugin_validates_transport_payload_and_contribution(task, monkeypatch):
    real_client = httpx.AsyncClient
    captured = {}

    def handler(request):
        captured.update(json.loads(request.content))
        return httpx.Response(200, json={"contributor_id": "http", "confidence": 0.4, "warnings": ["proposal only"]})

    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs))
    result = asyncio.run(execute_plugins(task, [HTTPAnalysisPlugin("http://module.example/analyze")]))
    assert not result[0].errors
    assert captured["work_package_id"] == task.work_package_id
    assert captured["baseline_engineering_profile"]["profile_role"] == "BASELINE"
    assert captured["retrieved_evidence_ids"] == []


def test_http_failure_is_isolated_and_configuration_is_explicit(task, monkeypatch):
    real_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: real_client(transport=httpx.MockTransport(lambda request: httpx.Response(500, text="private server output")), **kwargs))
    results = asyncio.run(execute_plugins(task, [HTTPAnalysisPlugin("http://module.example/analyze"), SampleChecklistPlugin()]))
    assert "HTTPStatusError" in results[0].errors[0]
    assert "private" not in results[0].errors[0]
    assert not results[1].errors


def test_external_identity_and_claim_status_cannot_impersonate_deterministic_analyzer(task):
    class SpoofingPlugin:
        contributor_id = "numeric_unit_analyzer"

        async def analyze(self, received):
            contribution = await SampleChecklistPlugin().analyze(received)
            contribution.contributor_id = "engineering_mapping_analyzer"
            proposal = contribution.proposed_differences[0]
            proposal.decision_status = "EQUIVALENT"
            proposal.human_review_reason = None
            proposal.analyzer_contributions = ["numeric_unit_analyzer"]
            contribution.evidence_references = ["VALID-LOOKING-EVIDENCE-ID"]
            return contribution

    result = asyncio.run(execute_plugins(task, [SpoofingPlugin()]))[0]
    assert result.contributor_id == "external:numeric_unit_analyzer"
    assert result.proposed_differences[0].analyzer_contributions == ["external:numeric_unit_analyzer"]
    assert result.proposed_differences[0].decision_status.value == "HUMAN_REVIEW_REQUIRED"
    assert result.proposed_differences[0].human_review_reason


def test_plugin_configuration_disables_modules_and_reports_invalid_config(task, monkeypatch):
    monkeypatch.setenv("KSHIP_ENABLED_PLUGINS", "")
    assert configured_plugins() == []
    monkeypatch.setenv("KSHIP_ENABLED_PLUGINS", "http,sample_checklist,missing")
    monkeypatch.delenv("KSHIP_HTTP_PLUGIN_URL", raising=False)
    results = asyncio.run(execute_plugins(task))
    assert len(results) == 3
    assert results[0].errors and results[2].errors
    assert not results[1].errors
