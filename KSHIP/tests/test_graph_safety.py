"""Adversarial runs exercise the real graph, retrieval and persisted review path."""
import asyncio
from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError

from kship.core.service import KshipService
from kship.models import DecisionStatus, IntegratedWorkPackage
from kship.models.runtime import RunRequest
from kship.retrieval import RetrievalResult
from scripts.seed_demo import seed_demo


@pytest.fixture
def service(tmp_path, monkeypatch):
    monkeypatch.setenv("KSHIP_LLM_PROVIDER", "offline")
    monkeypatch.setenv("KSHIP_EMBEDDING_PROVIDER", "offline")
    monkeypatch.setenv("KSHIP_ANALYZER_TIMEOUT_SECONDS", "20")
    seed_demo(tmp_path)
    return KshipService(data_dir=tmp_path / "data", plugins=[])


def run(service, **values):
    return asyncio.run(service.run(RunRequest(**values)))


def assert_global_review(result):
    assert result.status == "REVIEW_REQUIRED"
    assert result.differences and result.reviews
    assert all(d.decision_status == DecisionStatus.HUMAN_REVIEW_REQUIRED for d in result.differences)
    assert all("검토" in " ".join(d.before_during_after_actions.during) for d in result.differences)


def test_mismatched_target_fuel_and_project_context_cannot_produce_actionable_brief(service):
    result = run(service, work_package_id="WP-A", target_profile_id="AMMONIA-TARGET")
    assert_global_review(result)
    assert any("applicability mismatch" in item.reason for item in result.reviews)


def test_low_entity_link_confidence_routes_every_difference_to_review(service):
    wp = service.get_work_package("WP-A")
    wp.ship_objects[0].entity_link_confidence = 0.4
    result = run(service, work_package=wp)
    assert_global_review(result)
    assert any("entity-link confidence" in item.reason for item in result.reviews)


def test_unresolved_integrated_source_conflict_routes_every_difference_to_review(service):
    wp = service.get_work_package("WP-A")
    wp.unresolved_source_conflicts = ["P&ID와 Isometric의 배관 압력 값 충돌"]
    result = run(service, work_package=wp)
    assert_global_review(result)
    assert any("압력 값 충돌" in item.reason for item in result.reviews)


def test_unknown_object_material_blocks_preheat_and_material_equivalence(service):
    wp = service.get_work_package("WP-A")
    wp.ship_objects[0].material = "UNMAPPED-ALLOY"
    result = run(service, work_package=wp, object_id="WELD-301")
    relevant = [d for d in result.differences if d.field_or_topic in {"material_grade", "preheat_temperature", "wps_applicability"}]
    assert len(relevant) == 3
    assert all(d.decision_status in {DecisionStatus.UNKNOWN, DecisionStatus.HUMAN_REVIEW_REQUIRED} for d in relevant)
    assert all(d.human_review_reason for d in relevant)
    assert all("65" not in " ".join(d.before_during_after_actions.before) for d in relevant)


def test_source_revision_flag_and_missing_provenance_require_review(service):
    wp = service.get_work_package("WP-A")
    wp.source_documents[0].verification_status = "UNVERIFIED"
    wp.ship_objects[0].field_provenance.pop("material")
    result = run(service, work_package=wp)
    assert_global_review(result)
    assert any("source not verified" in item.reason for item in result.reviews)
    assert any("provenance missing" in item.reason for item in result.reviews)


def test_future_effective_profile_and_cards_cannot_be_used(service):
    target = service.profiles["US-NAVY-MRO"]
    target.effective_dates["DEMO-NAVY-WI-17"] = date(2099, 1, 1)
    result = run(service, work_package_id="WP-A")
    assert_global_review(result)
    assert any("not yet effective" in item.reason for item in result.reviews)


def test_selected_scope_must_belong_to_selected_object(service):
    with pytest.raises(ValueError, match="not linked"):
        run(service, work_package_id="WP-A", object_id="WELD-301", work_scope_id="SCOPE-A-PIPE")


def test_unknown_object_cannot_fall_back_to_another_object(service):
    with pytest.raises(ValueError, match="not in selected work package"):
        run(service, work_package_id="WP-A", object_id="UNKNOWN-OBJECT")


def test_missing_retrieval_evidence_quarantines_every_claim(service, monkeypatch):
    monkeypatch.setattr(service.retriever, "retrieve", lambda *args, **kwargs: RetrievalResult(query="empty", missing_evidence=True))
    result = run(service, work_package_id="WP-A")
    assert result.status == "REVIEW_REQUIRED" and result.reviews
    assert not result.requirements
    assert all(d.decision_status in {DecisionStatus.HUMAN_REVIEW_REQUIRED, DecisionStatus.UNKNOWN, DecisionStatus.CONDITIONAL} for d in result.differences)
    assert all(not d.source_citations for d in result.differences)
    assert all("65" not in " ".join(d.before_during_after_actions.before) for d in result.differences)


def test_numeric_analyzer_failure_keeps_other_branches_and_persists_review(service, monkeypatch):
    from kship.graph import workflow
    def fail(*args, **kwargs):
        raise RuntimeError("adversarial analyzer failure")
    monkeypatch.setattr(workflow, "numeric_unit_analyzer", fail)
    service.graph = workflow.build_graph(service)
    result = run(service, work_package_id="WP-A")
    states = {state.analyzer_id: state for state in result.analyzer_states}
    assert states["numeric_unit_analyzer"].status == "ERROR"
    assert states["work_impact_analyzer"].status == "COMPLETED"
    assert result.differences and result.reviews
    assert any("RuntimeError" in item.reason for item in result.reviews)
    assert service.get_run(result.run_id).run_id == result.run_id


def test_changed_local_source_checksum_requires_review(service):
    source_path = service.data_dir / "documents/demo_mock/DEMO-NAVY-WI-17.md"
    source_path.write_text(source_path.read_text(encoding="utf-8") + "\nChanged after integration.\n", encoding="utf-8")
    result = run(service, work_package_id="WP-A")
    assert_global_review(result)
    assert any("checksum" in item.reason.casefold() for item in result.reviews)


def test_claim_value_changed_without_source_evidence_never_reaches_actions(service):
    target = service.profiles["US-NAVY-MRO"]
    target.welding_rules["preheat_temperature"]["value"] = 999
    result = run(service, work_package_id="WP-A")
    diff = next(d for d in result.differences if d.field_or_topic == "preheat_temperature")
    assert diff.decision_status == DecisionStatus.HUMAN_REVIEW_REQUIRED
    assert "999" not in diff.model_dump_json()


def test_wrong_profile_roles_cannot_run(service):
    with pytest.raises(ValueError, match="BASELINE profile"):
        run(service, work_package_id="WP-A", baseline_profile_id="US-NAVY-MRO")


@pytest.mark.parametrize("field", ["created_at", "updated_at", "extracted_at"])
def test_naive_upload_timestamps_return_validation_error_not_type_error(service, field):
    data = service.get_work_package("WP-A").model_dump(mode="json")
    container = data["source_documents"][0] if field == "extracted_at" else data
    container[field] = "2026-09-07T00:00:00"
    with pytest.raises(ValidationError, match="timezone"):
        IntegratedWorkPackage.model_validate(data)


@pytest.mark.parametrize("source_uri,reason", [("../../external-document.md", "outside data directory"),
                                               ("https://example.invalid/private-source", "remote source checksum"),
                                               ("data/documents/missing-source.md", "source document missing")])
def test_unverifiable_or_outside_source_paths_require_review(service, source_uri, reason):
    package = service.get_work_package("WP-A")
    package.source_documents[0].source_uri = source_uri
    result = run(service, work_package=package)
    assert_global_review(result)
    assert any(reason in item.reason for item in result.reviews)
