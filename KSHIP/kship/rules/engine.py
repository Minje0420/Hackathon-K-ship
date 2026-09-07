"""Deterministic comparison candidates; graph reconciliation decides final use.

Profiles supply rules, but every candidate must cite an applicable RequirementCard.
The graph subsequently requires those cards to have been actually retrieved.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import math
from typing import Any, Mapping

from kship.models import (ActionGroup, AnalysisContribution, AnalysisTask, ChangeKind,
                          DecisionStatus, DifferenceResult, Quantity, RequirementCard,
                          Severity, SourceCitation)

try:
    import pint
    UNITS = pint.UnitRegistry(autoconvert_offset_to_baseunit=True)
except ImportError:  # Explicit conversion fallback retains a useful minimal demo.
    UNITS = None


@dataclass(frozen=True)
class QuantityComparison:
    equivalent: bool | None
    baseline_normalized: float | None
    target_normalized: float | None
    unit: str
    delta: float | None
    tolerance: float
    error: str | None = None


def _quantity(value: Quantity | Mapping[str, Any]) -> Quantity:
    if isinstance(value, Quantity):
        return value
    return Quantity(value=value["value"], unit=value["unit"])


def _convert(value: Quantity, target_unit: str) -> float:
    if UNITS is not None:
        return float(UNITS.Quantity(value.value, value.unit).to(target_unit).magnitude)
    # Base factor and offset are explicit; unsupported units always fail closed.
    table = {"degC": ("temperature", 1.0, 273.15), "degF": ("temperature", 5 / 9, 255.3722222222222),
             "K": ("temperature", 1.0, 0.0), "bar": ("pressure", 100000.0, 0.0),
             "Pa": ("pressure", 1.0, 0.0), "kPa": ("pressure", 1000.0, 0.0),
             "MPa": ("pressure", 1000000.0, 0.0), "psi": ("pressure", 6894.757293168, 0.0),
             "mm": ("length", 0.001, 0.0), "cm": ("length", 0.01, 0.0),
             "m": ("length", 1.0, 0.0), "inch": ("length", 0.0254, 0.0),
             "percent": ("ratio", 0.01, 0.0), "%": ("ratio", 0.01, 0.0),
             "dimensionless": ("ratio", 1.0, 0.0)}
    left, right = table[value.unit], table[target_unit]
    if left[0] != right[0]:
        raise ValueError("incompatible physical dimensions")
    return (value.value * left[1] + left[2] - right[2]) / right[1]


def compare_quantity(baseline: Quantity | Mapping[str, Any], target: Quantity | Mapping[str, Any],
                     absolute_tolerance: float = 1e-6, relative_tolerance: float = 1e-6,
                     canonical_unit: str | None = None) -> QuantityComparison:
    """Compare normalized quantities; absolute tolerance is in the returned unit."""
    if not math.isfinite(absolute_tolerance) or not math.isfinite(relative_tolerance) or absolute_tolerance < 0 or relative_tolerance < 0:
        raise ValueError("tolerances must be finite and nonnegative")
    unit = canonical_unit or (target.unit if isinstance(target, Quantity) else str(target.get("unit", "")))
    try:
        left, right = _quantity(baseline), _quantity(target)
        a, b = _convert(left, unit), _convert(right, unit)
        if not all(math.isfinite(v) for v in [a, b]):
            raise ValueError("non-finite quantity")
        tolerance = max(absolute_tolerance, relative_tolerance * max(abs(a), abs(b)))
        return QuantityComparison(abs(b - a) <= tolerance, a, b, unit, b - a, tolerance)
    except Exception as exc:
        return QuantityComparison(None, None, None, unit, None, absolute_tolerance,
                                  f"단위/수치 비교 실패: {type(exc).__name__}")


def _value(rule: Any) -> Any:
    if isinstance(rule, dict):
        if "unit" in rule and "value" in rule:
            return {"value": rule["value"], "unit": rule["unit"]}
        if "value" in rule:
            return rule["value"]
        return {k: v for k, v in rule.items() if k != "evidence_ids"}
    return rule


def _same_value(left: Any, right: Any) -> bool:
    if isinstance(left, dict) and isinstance(right, dict) and all(k in left and k in right for k in ["value", "unit"]):
        return compare_quantity(left, right).equivalent is True
    return left == right


def _evidence(rule: Any, profile_id: str, task: AnalysisTask,
              cards: Mapping[str, RequirementCard]) -> tuple[list[RequirementCard], list[str]]:
    ids = rule.get("evidence_ids", []) if isinstance(rule, dict) else []
    valid: list[RequirementCard] = []
    missing: list[str] = []
    profile = task.baseline_engineering_profile if profile_id == task.baseline_engineering_profile.profile_id else task.target_engineering_profile
    for rid in ids:
        card = cards.get(rid)
        if card is None:
            missing.append(f"근거 ID 미해결: {rid}")
        elif (card.profile_ids or card.applicable_context.get("profile_ids")) and profile_id not in (card.profile_ids or card.applicable_context.get("profile_ids", [])):
            missing.append(f"Profile이 일치하지 않는 근거: {rid}")
        elif task.ship_object.object_type not in card.object_types:
            missing.append(f"Object Type 적용 범위 불일치: {rid}")
        elif card.target_value is not None and not _same_value(_value(rule), card.target_value):
            missing.append(f"Profile 값과 원문 Requirement 값 불일치: {rid}")
        elif card.review_status != "VERIFIED" or not all([card.source_document, card.source_url, card.source_clause, card.source_page, card.version, card.effective_date]):
            missing.append(f"검증·조항·페이지·version·effective date 부족: {rid}")
        elif card.effective_date > task.project_context.reference_date:
            missing.append(f"기준일 이후 적용되는 근거: {rid}")
        elif profile.versions.get(card.source_document) != card.version:
            missing.append(f"Profile에 고정된 문서 version과 근거 version 불일치: {rid}")
        elif profile.effective_dates.get(card.source_document) != card.effective_date:
            missing.append(f"Profile에 고정된 effective date와 근거 날짜 불일치: {rid}")
        else:
            valid.append(card)
    if not ids:
        missing.append(f"{profile_id}: rule의 evidence_ids 없음")
    return valid, missing


def _citation(card: RequirementCard) -> SourceCitation:
    fields = SourceCitation.model_fields
    return SourceCitation(**{key: getattr(card, key) for key in fields})


def _format(value: Any) -> str:
    if isinstance(value, dict) and "value" in value and "unit" in value:
        return f"{value['value']:g} {value['unit']}" if isinstance(value["value"], (int, float)) else f"{value['value']} {value['unit']}"
    if isinstance(value, list):
        return "; ".join(str(item) for item in value)
    return str(value) if value is not None else "명시된 기준 없음"


def _difference(task: AnalysisTask, contributor: str, topic: str, baseline: Any, target: Any,
                before_cards: list[RequirementCard], after_cards: list[RequirementCard],
                status: DecisionStatus, kind: ChangeKind, severity: Severity,
                summary: str, missing: list[str] | None = None, reason: str | None = None) -> DifferenceResult:
    missing = missing or []
    # Missing target evidence cannot turn baseline actions into target guidance.
    applicable = after_cards if target is not None else before_cards
    card = applicable[0] if applicable else None
    if missing:
        status, severity = DecisionStatus.HUMAN_REVIEW_REQUIRED, Severity.RED
        reason = "; ".join(filter(None, [reason, *missing]))
    if not after_cards and target is not None:
        status, severity = DecisionStatus.HUMAN_REVIEW_REQUIRED, Severity.RED
        reason = "; ".join(filter(None, [reason, "Target 값에 연결된 적용 가능한 Requirement 근거 없음"]))
    citations = {_card.requirement_id: _citation(_card) for _card in [*before_cards, *after_cards]}
    if status in {DecisionStatus.UNKNOWN, DecisionStatus.CONFLICT, DecisionStatus.CONDITIONAL, DecisionStatus.HUMAN_REVIEW_REQUIRED} and not reason:
        reason = "근거 또는 적용 조건을 Engineer/QA가 확인해야 합니다."
    actions = card.before_during_after_actions.model_copy(deep=True) if card else ActionGroup(
        before=["작업 전 Engineer/QA에 누락된 근거와 적용 조건 확인을 요청한다."],
        during=["적용 조건이 확인되기 전에는 해당 변경 작업을 진행하지 않는다."],
        after=["검토 결과와 승인 담당자 확인을 기록한다."],
    )
    identifier = hashlib.sha256(f"{task.run_id}:{task.ship_object.object_id}:{contributor}:{topic}".encode()).hexdigest()[:16]
    return DifferenceResult(
        difference_id=f"DIFF-{identifier}", work_package_id=task.work_package_id,
        object_id=task.ship_object.object_id, work_scope_id=task.work_scope.work_scope_id,
        field_or_topic=topic, baseline_value_or_requirement=baseline, target_value_or_requirement=target,
        difference_summary=summary, why_it_matters=card.requirement_text if card else "연결된 규정·절차 근거가 부족하여 작업 조건을 확정할 수 없습니다.",
        decision_status=status, change_kind=kind, severity=severity,
        worker_impact=card.worker_action if card else "Engineer 검토 전 작업 변경 지침 확정 금지",
        before_during_after_actions=actions,
        required_evidence=list(dict.fromkeys(c.inspection_or_evidence for c in applicable if c.inspection_or_evidence)),
        source_citations=list(citations.values()), confidence=0.0 if not card else 0.55 if reason else 0.98,
        analyzer_contributions=[contributor], human_review_reason=reason,
    )


def _contribution(name: str, differences: list[DifferenceResult], missing: list[str]) -> AnalysisContribution:
    return AnalysisContribution(contributor_id=name, proposed_differences=differences,
                                evidence_references=list(dict.fromkeys(c.requirement_id for d in differences for c in d.source_citations)),
                                confidence=min((d.confidence for d in differences), default=1.0),
                                missing_data=list(dict.fromkeys(missing)))


def numeric_unit_analyzer(task: AnalysisTask, cards: Mapping[str, RequirementCard]) -> AnalysisContribution:
    name = "numeric_unit_analyzer"
    baseline, target = task.baseline_engineering_profile, task.target_engineering_profile
    specifications: list[tuple[str, Any, Any]] = []
    if task.ship_object.object_type.value == "WELD":
        specifications.append(("preheat_temperature", baseline.welding_rules.get("preheat_temperature"), target.welding_rules.get("preheat_temperature")))
    if task.ship_object.object_type.value in {"PIPE", "WELD"}:
        specifications.append(("inspection_extent", baseline.inspection_rules.get("extent"), target.inspection_rules.get("extent")))
    differences, all_missing = [], []
    for topic, a, b in specifications:
        if a is None and b is None:
            continue
        ca, ma = _evidence(a, baseline.profile_id, task, cards) if a is not None else ([], [])
        cb, mb = _evidence(b, target.profile_id, task, cards) if b is not None else ([], [])
        missing = ma + mb
        av, bv = _value(a), _value(b)
        if a is None or b is None:
            status = DecisionStatus.ADDITIONAL_REQUIREMENT if b is not None else DecisionStatus.HUMAN_REVIEW_REQUIRED
            kind = ChangeKind.NEW if a is None else ChangeKind.REMOVED
            severity = Severity.RED
            summary = f"{topic}: {_format(av)} → {_format(bv)}. 추가/제거 적용성 확인 필요."
        else:
            result = compare_quantity(av, bv)
            if result.error:
                missing.append(result.error)
            status = DecisionStatus.EQUIVALENT if result.equivalent else DecisionStatus.CHANGED_REQUIREMENT
            kind = ChangeKind.SAME if result.equivalent else ChangeKind.CHANGED
            severity = Severity.GREEN if result.equivalent and av == bv else Severity.BLUE if result.equivalent else Severity.RED if topic == "preheat_temperature" else Severity.YELLOW
            delta = f" (차이 {result.delta:+g} {result.unit}, 허용오차 {result.tolerance:g})" if result.delta is not None else ""
            summary = f"{topic}: {_format(av)} → {_format(bv)}{delta}"
            if result.equivalent:
                summary += ". 공통 단위와 허용오차 내 동일."
        if topic == "preheat_temperature":
            physical = check_wps_applicability(task, target.welding_rules.get("wps", {}))
            physical_issues = [field for field in physical["mismatches"] + physical["missing_fields"]
                               if field not in {"qualification", "inspection"}]
            if physical_issues:
                missing.append("Target WPS 물리·공정 적용 조건 미확인: " + ", ".join(physical_issues))
        reason = "Target 수치 변경은 Engineer/QA 승인 및 WPS hold point 확인 필요" if severity == Severity.RED else None
        differences.append(_difference(task, name, topic, av, bv, ca, cb, status, kind, severity, summary, missing, reason))
        all_missing += missing
    return _contribution(name, differences, all_missing)


def compare_nominal_size(baseline: str, target: str, mapping: dict[str, Any] | None = None) -> dict[str, Any]:
    """Return nominal identity only; never infer schedule or material identity."""
    excluded = ["schedule", "outer_diameter", "wall_thickness", "material"]
    if baseline.strip().upper() == target.strip().upper():
        return {"equivalent": True, "scope": "NOMINAL_SIZE_ONLY", "excluded_fields": excluded, "evidence_ids": []}
    for row in (mapping or {}).get("nominal_sizes", []):
        pair = {str(row.get("dn", "")).replace(" ", "").upper(), str(row.get("nps", "")).replace(" ", "").upper()}
        if {baseline.replace(" ", "").upper(), target.replace(" ", "").upper()} == pair:
            approved = row.get("approved") is True and row.get("equivalence_scope") == "NOMINAL_SIZE_ONLY" and bool(row.get("evidence_ids"))
            return {"equivalent": True if approved else None, "scope": "NOMINAL_SIZE_ONLY", "excluded_fields": excluded, "evidence_ids": row.get("evidence_ids", [])}
    return {"equivalent": None, "scope": "NOMINAL_SIZE_ONLY", "excluded_fields": excluded, "evidence_ids": []}


def check_wps_applicability(task: AnalysisTask, wps: dict[str, Any]) -> dict[str, Any]:
    """Check every required axis against the current object and selected scope."""
    required = ["base_material", "thickness_min", "thickness_max", "joint_type", "position", "process", "filler", "gas", "qualification", "inspection"]
    missing = [field for field in required if wps.get(field) in (None, "", [])]
    obj, scope = task.ship_object, task.work_scope
    actual = {"base_material": obj.material, "joint_type": obj.joint_type, "position": scope.welding_position,
              "process": scope.welding_process, "filler": scope.filler_metal, "gas": scope.shielding_gas}
    mismatches = [field for field, value in actual.items() if field not in missing and value != wps.get(field)]
    thickness = obj.dimensions.get("thickness", obj.dimensions.get("wall_thickness"))
    try:
        if thickness is None:
            raise ValueError("missing")
        if not isinstance(thickness, (dict, Quantity)):
            raise ValueError("object thickness must declare its unit")
        mm = _convert(_quantity(thickness), "mm")
        if not math.isfinite(mm):
            raise ValueError("non-finite")
        if "thickness_min" not in missing and "thickness_max" not in missing:
            if not (float(wps["thickness_min"]) <= mm <= float(wps["thickness_max"])):
                mismatches.append("thickness_range")
    except (ValueError, TypeError, KeyError):
        missing.append("object.thickness")
    if "qualification" not in missing:
        required_qualifications = wps["qualification"] if isinstance(wps["qualification"], list) else [wps["qualification"]]
        if not set(required_qualifications) <= set(scope.qualification_requirements):
            mismatches.append("qualification")
    if "inspection" not in missing:
        required_inspection = wps["inspection"] if isinstance(wps["inspection"], list) else str(wps["inspection"]).split("+")
        if not set(required_inspection) <= set(scope.inspection_methods):
            mismatches.append("inspection")
    return {"applicable": not missing and not mismatches, "missing_fields": sorted(set(missing)), "mismatches": sorted(set(mismatches)), "checked_fields": required}


def _mapping_cards(ids: list[str], cards: Mapping[str, RequirementCard], task: AnalysisTask) -> tuple[list[RequirementCard], list[str]]:
    valid, missing = [], []
    for rid in ids:
        card = cards.get(rid)
        if (card and card.review_status == "VERIFIED" and card.version and card.source_clause and card.source_page
                and card.source_document and card.source_url and card.effective_date
                and card.effective_date <= task.project_context.reference_date
                and task.ship_object.object_type in card.object_types):
            valid.append(card)
        else:
            missing.append(f"검증된 Mapping 원문 근거 없음: {rid}")
    return valid, missing


def engineering_mapping_analyzer(task: AnalysisTask, cards: Mapping[str, RequirementCard],
                                 mappings: dict[str, Any] | None = None) -> AnalysisContribution:
    name = "engineering_mapping_analyzer"
    baseline, target = task.baseline_engineering_profile, task.target_engineering_profile
    differences: list[DifferenceResult] = []
    all_missing: list[str] = []
    if task.ship_object.object_type.value == "DETECTOR":
        return _contribution(name, differences, all_missing)
    # Use an explicit approved mapping supplied by storage; evidence cards alone
    # can also carry the small demo nominal table without hardcoded DN/NPS rules.
    if mappings is None:
        mappings = {"nominal_sizes": []}
        for card in cards.values():
            if card.topic == "nominal_size_mapping" and card.review_status == "VERIFIED" and isinstance(card.target_value, dict):
                for dn, nps in card.target_value.items():
                    mappings["nominal_sizes"].append({"dn": dn, "nps": nps, "approved": True, "equivalence_scope": "NOMINAL_SIZE_ONLY", "evidence_ids": [card.requirement_id]})
    if task.ship_object.object_type.value == "PIPE":
        a, b = baseline.pipe_size_rules.get("nominal_size"), target.pipe_size_rules.get("nominal_size")
        if a is not None or b is not None:
            ca, ma = _evidence(a, baseline.profile_id, task, cards)
            cb, mb = _evidence(b, target.profile_id, task, cards)
            av, bv = _value(a), _value(b)
            result = compare_nominal_size(str(av), str(bv), mappings)
            cm, mm = _mapping_cards(result["evidence_ids"], cards, task)
            known = result["equivalent"] is True and (av == bv or bool(cm))
            missing = ma + mb + mm
            reason = None if known else "승인된 호칭 대응표와 적용 조건의 근거 부족"
            d = _difference(task, name, "nominal_size", av, bv, ca, cb + cm,
                            DecisionStatus.EQUIVALENT if known else DecisionStatus.UNKNOWN,
                            ChangeKind.SAME if known else ChangeKind.CHANGED,
                            Severity.GREEN if known and av == bv else Severity.BLUE if known else Severity.YELLOW,
                            f"호칭 {_format(av)} → {_format(bv)}. 판정 범위는 호칭뿐이며 Schedule·OD·두께·재료 동등성은 별도 확인.", missing, reason)
            differences.append(d)
            all_missing += missing
        # Schedule changes remain an independent result even with a valid DN/NPS pairing.
        a, b = baseline.pipe_size_rules.get("schedule"), target.pipe_size_rules.get("schedule")
        if a is not None and b is not None and _value(a) != _value(b):
            ca, ma = _evidence(a, baseline.profile_id, task, cards)
            cb, mb = _evidence(b, target.profile_id, task, cards)
            differences.append(_difference(task, name, "pipe_schedule", _value(a), _value(b), ca, cb,
                                             DecisionStatus.HUMAN_REVIEW_REQUIRED, ChangeKind.CHANGED, Severity.RED,
                                             "배관 Schedule 변경은 호칭 대응으로 승인할 수 없습니다.", ma + mb,
                                             "벽두께·OD·설계조건을 Engineer가 별도 검토해야 합니다."))
            all_missing += ma + mb
    a, b = baseline.material_rules.get("grade"), target.material_rules.get("grade")
    if a is not None or b is not None:
        ca, ma = _evidence(a, baseline.profile_id, task, cards)
        cb, mb = _evidence(b, target.profile_id, task, cards)
        av, bv = _value(a), _value(b)
        known = av == bv and bv == task.ship_object.material
        mapping_evidence: list[RequirementCard] = []
        if not known:
            for row in mappings.get("material_mappings", []):
                if row.get("baseline", row.get("source")) != av or row.get("target") != bv:
                    continue
                conditions = row.get("conditions", {})
                conditions_ok = bool(conditions) and all(getattr(task.project_context, k, None) == v for k, v in conditions.items())
                cm, mm = _mapping_cards(row.get("evidence_ids", []), cards, task)
                if row.get("approved") is True and conditions_ok and cm and not mm:
                    known, mapping_evidence = True, cm
                    break
        missing = ma + mb
        reason = None if known else "재료 grade의 승인된 mapping·적용 조건·원문 근거가 없어 동등성을 판단할 수 없습니다."
        differences.append(_difference(task, name, "material_grade", av, bv, ca, cb + mapping_evidence,
                                         DecisionStatus.EQUIVALENT if known else DecisionStatus.UNKNOWN,
                                         ChangeKind.SAME if known else ChangeKind.CHANGED,
                                         Severity.GREEN if known else Severity.RED,
                                         f"재료 식별자 {_format(av)} → {_format(bv)}. 식별자 일치는 서비스 적합성의 자동 승인이 아닙니다.", missing, reason))
        all_missing += missing
    if task.ship_object.object_type.value == "WELD":
        a, b = baseline.welding_rules.get("wps"), target.welding_rules.get("wps")
        if a is not None or b is not None:
            ca, ma = _evidence(a, baseline.profile_id, task, cards)
            cb, mb = _evidence(b, target.profile_id, task, cards)
            av, bv = _value(a), _value(b)
            check = check_wps_applicability(task, b or {})
            same = av == bv
            reason = "WPS 복합 적용성 확인 필요: " + ", ".join(check["mismatches"] + check["missing_fields"]) if not check["applicable"] else None
            differences.append(_difference(task, name, "wps_applicability", av, bv, ca, cb,
                                             DecisionStatus.EQUIVALENT if same and check["applicable"] else DecisionStatus.HUMAN_REVIEW_REQUIRED,
                                             ChangeKind.SAME if same else ChangeKind.CHANGED,
                                             Severity.GREEN if same and check["applicable"] else Severity.RED,
                                             "WPS는 모재·두께·이음·자세·공정·용가재·가스·자격·검사를 함께 확인합니다. " + ("선택된 범위의 조건 일치." if check["applicable"] else "미확인/불일치: " + ", ".join(check["mismatches"] + check["missing_fields"])), ma + mb, reason))
            all_missing += ma + mb + check["missing_fields"]
    return _contribution(name, differences, all_missing)


def work_impact_analyzer(task: AnalysisTask, cards: Mapping[str, RequirementCard]) -> AnalysisContribution:
    """Explain only procedural rule values already backed by applicable cards."""
    name = "work_impact_analyzer"
    baseline, target = task.baseline_engineering_profile, task.target_engineering_profile
    a_rules = {key: value for key, value in baseline.inspection_rules.items() if key in {"hold_points", "qa_records"}}
    b_rules = {key: value for key, value in target.inspection_rules.items() if key in {"hold_points", "qa_records"}}
    a_rules.update(baseline.safety_rules)
    b_rules.update(target.safety_rules)
    differences, all_missing = [], []
    for topic in sorted(a_rules.keys() | b_rules.keys()):
        a, b = a_rules.get(topic), b_rules.get(topic)
        # An Object-specific card is the applicability boundary, not a keyword guess.
        ids = [rid for rule in [a, b] if isinstance(rule, dict) for rid in rule.get("evidence_ids", [])]
        known_cards = [cards[rid] for rid in ids if rid in cards]
        if known_cards and all(task.ship_object.object_type not in c.object_types for c in known_cards):
            continue
        ca, ma = _evidence(a, baseline.profile_id, task, cards) if a is not None else ([], [])
        cb, mb = _evidence(b, target.profile_id, task, cards) if b is not None else ([], [])
        av, bv = _value(a), _value(b)
        same = av == bv
        kind = ChangeKind.SAME if same else ChangeKind.NEW if a is None else ChangeKind.REMOVED if b is None else ChangeKind.CHANGED
        status = DecisionStatus.EQUIVALENT if same else DecisionStatus.ADDITIONAL_REQUIREMENT if a is None else DecisionStatus.CHANGED_REQUIREMENT
        severity = Severity.GREEN if same else (cb[0].severity if cb else Severity.RED)
        reason = None
        if topic == "contract_applicability":
            status, severity = DecisionStatus.CONDITIONAL, Severity.RED
            reason = "DEMO 계약은 실제 계약 요건의 근거가 아닙니다. Work Item·자료 분류·적용 조항은 담당자 확인 필요."
        elif b is None:
            status, severity = DecisionStatus.HUMAN_REVIEW_REQUIRED, Severity.RED
            reason = "Target 문서에 없는 항목을 요구사항 해제로 자동 판단하지 않습니다."
        elif severity == Severity.RED and not same:
            reason = "Target 안전·승인 조건은 Engineer/QA 승인 또는 hold point 확인이 필요합니다."
        differences.append(_difference(task, name, topic, av, bv, ca, cb, status, kind, severity,
                                         f"{topic}: {_format(av)} → {_format(bv)}", ma + mb, reason))
        all_missing += ma + mb
    return _contribution(name, differences, all_missing)


__all__ = ["QuantityComparison", "compare_quantity", "compare_nominal_size", "check_wps_applicability",
           "numeric_unit_analyzer", "engineering_mapping_analyzer", "work_impact_analyzer"]
