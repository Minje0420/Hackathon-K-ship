from copy import deepcopy
import json
from pathlib import Path

import pytest

from kship.models import AnalysisTask, EngineeringProfile, IntegratedWorkPackage, RequirementCard
from kship.rules.engine import (check_wps_applicability, compare_nominal_size, compare_quantity,
                                engineering_mapping_analyzer, numeric_unit_analyzer, work_impact_analyzer)

ROOT = Path(__file__).resolve().parents[1]


def build_task(scenario="A", object_id="WELD-301"):
    wp = IntegratedWorkPackage.model_validate_json((ROOT / f"data/work_packages/WP-{scenario}.json").read_text(encoding="utf-8"))
    profiles = {p.stem: EngineeringProfile.model_validate_json(p.read_text(encoding="utf-8")) for p in (ROOT / "data/profiles").glob("*.json")}
    obj = next(obj for obj in wp.ship_objects if obj.object_id == object_id)
    scope = next(scope for scope in wp.object_work_scopes if scope.work_scope_id == obj.work_scope_ids[0])
    return AnalysisTask(run_id="test-run", work_package_id=wp.work_package_id, ship_object=obj,
                        work_scope=scope, project_context=wp.project_context,
                        baseline_engineering_profile=profiles[wp.baseline_profile_id],
                        target_engineering_profile=profiles[wp.target_profile_id], source_documents=wp.source_documents)


@pytest.fixture
def cards():
    rows = json.loads((ROOT / "data/requirements/demo_mock.json").read_text(encoding="utf-8"))
    return {row["requirement_id"]: RequirementCard.model_validate(row) for row in rows}


@pytest.mark.parametrize("left,right", [
    ({"value": 40, "unit": "degC"}, {"value": 104, "unit": "degF"}),
    ({"value": 1, "unit": "bar"}, {"value": 100, "unit": "kPa"}),
    ({"value": 1, "unit": "inch"}, {"value": 25.4, "unit": "mm"}),
    ({"value": 100, "unit": "percent"}, {"value": 1, "unit": "dimensionless"}),
])
def test_unit_conversion_handles_offset_temperature_pressure_length_and_percent(left, right):
    assert compare_quantity(left, right).equivalent is True


def test_numeric_tolerance_and_incompatible_units_fail_closed():
    assert compare_quantity({"value": 1, "unit": "mm"}, {"value": 1.0001, "unit": "mm"}, absolute_tolerance=0.001).equivalent
    assert not compare_quantity({"value": 1, "unit": "mm"}, {"value": 1.1, "unit": "mm"}, absolute_tolerance=0.001).equivalent
    bad = compare_quantity({"value": 10, "unit": "bar"}, {"value": 10, "unit": "mm"})
    assert bad.equivalent is None and bad.error
    assert compare_quantity({"value": float("nan"), "unit": "bar"}, {"value": 10, "unit": "bar"}).equivalent is None


def test_preheat_delta_and_inspection_percentage_are_deterministic(cards):
    result = numeric_unit_analyzer(build_task(), cards)
    by_topic = {d.field_or_topic: d for d in result.proposed_differences}
    assert "+25 degC" in by_topic["preheat_temperature"].difference_summary
    assert by_topic["preheat_temperature"].target_value_or_requirement == {"value": 65, "unit": "degC"}
    assert by_topic["inspection_extent"].target_value_or_requirement == {"value": 100, "unit": "percent"}
    assert all(len(d.source_citations) == 2 for d in result.proposed_differences)


def test_nominal_mapping_excludes_schedule_dimensions_and_material(cards):
    mapping = json.loads((ROOT / "data/mappings/approved_demo.json").read_text(encoding="utf-8"))
    result = compare_nominal_size("DN100", "NPS 4", mapping)
    assert result["equivalent"] is True
    assert result["scope"] == "NOMINAL_SIZE_ONLY"
    assert set(result["excluded_fields"]) == {"schedule", "outer_diameter", "wall_thickness", "material"}
    task = build_task(object_id="PIPE-101")
    task.target_engineering_profile.pipe_size_rules["schedule"]["value"] = "80"
    analyzed = engineering_mapping_analyzer(task, cards, mapping)
    schedule = next(d for d in analyzed.proposed_differences if d.field_or_topic == "pipe_schedule")
    assert schedule.decision_status.value == "HUMAN_REVIEW_REQUIRED"


def test_nominal_mapping_requires_approved_evidence():
    assert compare_nominal_size("DN100", "NPS 4")["equivalent"] is None
    bad = {"nominal_sizes": [{"dn": "DN100", "nps": "NPS 4", "approved": False}]}
    assert compare_nominal_size("DN100", "NPS 4", bad)["equivalent"] is None


def test_material_without_approved_mapping_never_equivalent(cards):
    task = build_task(object_id="PIPE-101")
    task.target_engineering_profile.material_rules["grade"] = {"value": "UNMAPPED-GRADE", "evidence_ids": []}
    material = next(d for d in engineering_mapping_analyzer(task, cards).proposed_differences if d.field_or_topic == "material_grade")
    assert material.decision_status.value in {"UNKNOWN", "HUMAN_REVIEW_REQUIRED"}
    assert material.human_review_reason


@pytest.mark.parametrize("field,value", [("base_material", "OTHER"), ("thickness_max", 4), ("joint_type", "FILLET"),
                                        ("position", "6G"), ("process", "SMAW"), ("filler", "OTHER"),
                                        ("gas", "CO2"), ("qualification", "UNKNOWN"), ("inspection", "UT")])
def test_wps_checks_each_composite_axis_even_with_same_id(field, value):
    task = build_task()
    wps = deepcopy(task.baseline_engineering_profile.welding_rules["wps"])
    assert check_wps_applicability(task, wps)["applicable"] is True
    wps[field] = value
    assert check_wps_applicability(task, wps)["applicable"] is False


def test_target_wps_qualification_routes_review(cards):
    result = engineering_mapping_analyzer(build_task(), cards)
    wps = next(d for d in result.proposed_differences if d.field_or_topic == "wps_applicability")
    assert wps.decision_status.value == "HUMAN_REVIEW_REQUIRED"
    assert "qualification" in wps.human_review_reason


def test_wps_thickness_requires_explicit_units():
    task = build_task()
    task.ship_object.dimensions["thickness"] = 6.02
    check = check_wps_applicability(task, task.baseline_engineering_profile.welding_rules["wps"])
    assert not check["applicable"]
    assert "object.thickness" in check["missing_fields"]


@pytest.mark.parametrize("scenario,object_id", [("A", "WELD-301"), ("A", "PIPE-101"), ("B", "WELD-301"), ("B", "PIPE-101"), ("B", "DETECTOR-401")])
def test_scenarios_have_three_grounded_actionable_changes(scenario, object_id, cards):
    task = build_task(scenario, object_id)
    results = [f(task, cards) for f in [numeric_unit_analyzer, engineering_mapping_analyzer, work_impact_analyzer]]
    changed = [d for result in results for d in result.proposed_differences if d.change_kind.value in {"NEW", "CHANGED"}]
    assert len(changed) >= 3
    for difference in changed:
        assert difference.source_citations
        assert difference.before_during_after_actions.before
        assert difference.before_during_after_actions.during
        assert difference.before_during_after_actions.after
        assert all(c.requirement_id in cards for c in difference.source_citations)


def test_detector_excludes_welding_and_pipe_specific_safety_topics(cards):
    task = build_task("B", "DETECTOR-401")
    assert not numeric_unit_analyzer(task, cards).proposed_differences
    assert not engineering_mapping_analyzer(task, cards).proposed_differences
    topics = {d.field_or_topic for d in work_impact_analyzer(task, cards).proposed_differences}
    assert "gas_detection" in topics and "ppe" in topics
    assert "gas_free" not in topics and "secondary_containment" not in topics


@pytest.mark.parametrize("mutation", ["unbacked_value", "missing_clause", "wrong_version", "wrong_profile", "future_date"])
def test_rule_evidence_safeguards_reject_unverified_or_mismatched_sources(cards, mutation):
    task = build_task()
    rid = task.target_engineering_profile.welding_rules["preheat_temperature"]["evidence_ids"][0]
    if mutation == "unbacked_value":
        task.target_engineering_profile.welding_rules["preheat_temperature"]["value"] = 999
    elif mutation == "missing_clause":
        cards[rid].source_clause = None
    elif mutation == "wrong_version":
        cards[rid].version = "UNAPPROVED"
    elif mutation == "wrong_profile":
        cards[rid].profile_ids = ["AMMONIA-TARGET"]
    elif mutation == "future_date":
        from datetime import date
        cards[rid].effective_date = date(2099, 1, 1)
    diff = next(d for d in numeric_unit_analyzer(task, cards).proposed_differences if d.field_or_topic == "preheat_temperature")
    assert diff.decision_status.value == "HUMAN_REVIEW_REQUIRED"
    assert rid not in [c.requirement_id for c in diff.source_citations]
    assert diff.human_review_reason
