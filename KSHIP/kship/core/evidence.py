"""Fail-closed evidence reconciliation; module opinions cannot authorize operations.

The graph/plugin runner stamps contributor IDs from its trusted registry. A plugin
must not be allowed to submit an internal analyzer ID; this module cannot establish
process identity from an arbitrary string supplied by an untrusted caller.
"""
from __future__ import annotations

import hashlib
import json
from datetime import date
from typing import Any

from kship.models import (
    ActionGroup, AnalysisContribution, AnalysisTask, ChangeKind, DecisionStatus,
    DifferenceResult, RequirementCard, Severity, SourceCitation, SourceType,
)


TRUSTED_ANALYZERS = frozenset({
    "numeric_unit_analyzer", "engineering_mapping_analyzer", "work_impact_analyzer",
    "llamaindex_requirement_retriever",
})
REVIEW_STATUSES = frozenset({DecisionStatus.UNKNOWN, DecisionStatus.CONDITIONAL,
    DecisionStatus.CONFLICT, DecisionStatus.HUMAN_REVIEW_REQUIRED})
UNKNOWN_MARKERS = {"", "UNVERIFIED", "UNKNOWN", "NONE", "N/A"}


def citation_for(card: RequirementCard) -> SourceCitation:
    return SourceCitation(**{key:getattr(card,key) for key in SourceCitation.model_fields})


def _known(value: Any) -> bool:
    return value is not None and str(value).strip().upper() not in UNKNOWN_MARKERS


def validate_citations(difference: DifferenceResult, cards: dict[str, RequirementCard],
                       reference_date: date) -> list[str]:
    """`cards` must contain only evidence actually returned by this run's retrieval."""
    reasons: list[str] = []
    if not difference.source_citations:
        return ["NO_CITATION: 검색된 원문 근거가 없습니다."]
    for citation in difference.source_citations:
        rid = citation.requirement_id
        card = cards.get(rid)
        if card is None:
            reasons.append(f"NOT_RETRIEVED:{rid}: 이번 실행에서 검색된 근거가 아닙니다.")
            continue
        for key in SourceCitation.model_fields:
            if getattr(citation,key) != getattr(card,key):
                reasons.append(f"CITATION_MISMATCH:{rid}:{key}")
        for key in ("source_document", "source_url", "source_clause", "source_page", "version"):
            if not _known(getattr(card,key)):
                reasons.append(f"UNVERIFIED_METADATA:{rid}:{key}")
        if card.review_status.upper() != "VERIFIED":
            reasons.append(f"SOURCE_REVIEW:{rid}:{card.review_status}")
        if card.applicable_context.get("applicability_confirmed") is False:
            reasons.append(f"CONDITIONAL_APPLICABILITY:{rid}")
        if card.effective_date is None:
            reasons.append(f"UNVERIFIED_EFFECTIVE_DATE:{rid}")
        elif card.effective_date > reference_date:
            reasons.append(f"FUTURE_EFFECTIVE_DATE:{rid}")
    return list(dict.fromkeys(reasons))


def _evidence_ids(value: Any) -> set[str]:
    if isinstance(value, dict):
        result = set(value.get("evidence_ids", []))
        for nested in value.values():
            result |= _evidence_ids(nested)
        return result
    if isinstance(value, list):
        result: set[str] = set()
        for nested in value:
            result |= _evidence_ids(nested)
        return result
    return set()


def _without_evidence(value: Any) -> Any:
    if hasattr(value,"model_dump"):
        value = value.model_dump(mode="json")
    if isinstance(value,dict):
        cleaned = {key:_without_evidence(val) for key,val in value.items() if key != "evidence_ids"}
        # Scalar rule wrappers carry the same meaning as the card scalar.
        return cleaned["value"] if set(cleaned) == {"value"} else cleaned
    if isinstance(value,list):
        return [_without_evidence(item) for item in value]
    return value


def _value_key(value: Any) -> str:
    return json.dumps(_without_evidence(value),sort_keys=True,ensure_ascii=False,default=str)


def _profile_ids(card: RequirementCard) -> set[str]:
    return set(card.profile_ids or card.applicable_context.get("profile_ids", []))


def _binding_reasons(task: AnalysisTask, diff: DifferenceResult,
                     cards: dict[str, RequirementCard]) -> tuple[list[str], RequirementCard | None]:
    reasons = []
    if diff.work_package_id != task.work_package_id or diff.object_id != task.ship_object.object_id:
        reasons.append("OBJECT_BINDING_MISMATCH")
    if diff.work_scope_id not in (None, task.work_scope.work_scope_id):
        reasons.append("WORK_SCOPE_BINDING_MISMATCH")
    cited = [cards[c.requirement_id] for c in diff.source_citations if c.requirement_id in cards]
    baseline_id = task.baseline_engineering_profile.profile_id
    target_id = task.target_engineering_profile.profile_id
    baseline_evidence = _evidence_ids(task.baseline_engineering_profile.model_dump(mode="json"))
    target_evidence = _evidence_ids(task.target_engineering_profile.model_dump(mode="json"))
    target_cards = [card for card in cited if card.topic == diff.field_or_topic and
                    target_id in _profile_ids(card) and card.requirement_id in target_evidence]
    baseline_cards = [card for card in cited if card.topic == diff.field_or_topic and
                      baseline_id in _profile_ids(card) and card.requirement_id in baseline_evidence]
    matched_target = next((card for card in target_cards
        if _value_key(card.target_value) == _value_key(diff.target_value_or_requirement)), None)
    matched_baseline = next((card for card in baseline_cards
        if _value_key(card.target_value) == _value_key(diff.baseline_value_or_requirement)), None)
    if matched_target is None:
        reasons.append("TARGET_CLAIM_NOT_BOUND_TO_PROFILE_EVIDENCE")
    profile_key = {"inspection_extent":"extent", "material_grade":"grade",
                   "wps_applicability":"wps"}.get(diff.field_or_topic,diff.field_or_topic)
    baseline_rules = task.baseline_engineering_profile
    baseline_has_rule = any(profile_key in getattr(baseline_rules, section) for section in (
        "material_rules","pipe_size_rules","welding_rules","inspection_rules","safety_rules"))
    explicit_addition = (diff.baseline_value_or_requirement is None and not baseline_has_rule and
                         diff.decision_status == DecisionStatus.ADDITIONAL_REQUIREMENT)
    if matched_baseline is None and not explicit_addition:
        reasons.append("BASELINE_CLAIM_NOT_BOUND_TO_PROFILE_EVIDENCE")
    for card in cited:
        if card.object_types and task.ship_object.object_type not in card.object_types:
            reasons.append(f"OBJECT_TYPE_NOT_APPLICABLE:{card.requirement_id}")
        if card.process and card.process.casefold() != (task.work_scope.welding_process or "").casefold():
            reasons.append(f"PROCESS_NOT_APPLICABLE:{card.requirement_id}")
        if card.material and card.material.casefold() != task.ship_object.material.casefold():
            reasons.append(f"MATERIAL_NOT_APPLICABLE:{card.requirement_id}")
    return reasons, matched_target


def safe_review_actions() -> ActionGroup:
    return ActionGroup(before=["Engineer/QA에게 원문과 적용조건 검토를 요청한다."],
        during=["이 초안만으로 작업조건을 변경하거나 Hold Point를 해제하지 않는다."],
        after=["확인된 문서 판본과 검토·승인 결과를 기록한다."])


def _quarantine(diff: DifferenceResult, reasons: list[str], cards: dict[str, RequirementCard],
                status: DecisionStatus = DecisionStatus.HUMAN_REVIEW_REQUIRED,
                external: bool = False, preserve_public_summary: bool = False) -> DifferenceResult:
    result = diff.model_copy(deep=True)
    result.decision_status = status
    result.severity = Severity.RED if diff.severity == Severity.RED or status == DecisionStatus.CONFLICT else Severity.YELLOW
    result.before_during_after_actions = safe_review_actions()
    result.worker_impact = "운영 조건 확정 전 Engineer/QA 검토가 필요합니다."
    result.human_review_reason = "; ".join(dict.fromkeys(reasons))
    result.confidence = min(result.confidence, 0.49)
    result.source_citations = [citation_for(cards[c.requirement_id]) for c in diff.source_citations if c.requirement_id in cards]
    result.required_evidence = ["검증된 원문 조항·판본 및 적용성 승인"]
    if not preserve_public_summary or external:
        result.baseline_value_or_requirement = "검증된 Baseline 확인 필요"
        result.target_value_or_requirement = "검증된 Target 확인 필요"
        result.difference_summary = "확정되지 않은 차이 후보 — Engineer Review"
        result.why_it_matters = "근거 또는 적용조건이 충분하지 않아 작업 변경을 확정할 수 없습니다."
    if external:
        result.field_or_topic = "external_review:" + diff.field_or_topic
    return result


def reconcile_contributions(task: AnalysisTask, contributions: list[AnalysisContribution],
                            retrieved_cards: list[RequirementCard]) -> tuple[list[DifferenceResult], list[str]]:
    cards = {card.requirement_id:card for card in retrieved_cards}
    warnings: list[str] = []
    results: list[DifferenceResult] = []
    trusted_groups: dict[tuple[str,str|None,str], list[DifferenceResult]] = {}
    trusted_original_claims: dict[tuple[str,str|None,str], set[tuple[str,str,str]]] = {}
    for contribution in contributions:
        warnings.extend(f"{contribution.contributor_id}: {message}" for message in
                        [*contribution.errors,*contribution.warnings,*contribution.missing_data])
        external = contribution.contributor_id not in TRUSTED_ANALYZERS
        for original in contribution.proposed_differences:
            diff = original.model_copy(deep=True)
            diff.analyzer_contributions = list(dict.fromkeys([*diff.analyzer_contributions,contribution.contributor_id]))
            reasons = validate_citations(diff,cards,task.project_context.reference_date)
            if task.retrieved_evidence_ids:
                reasons.extend(f"NOT_IN_RUN_EVIDENCE:{c.requirement_id}" for c in diff.source_citations
                    if c.requirement_id not in task.retrieved_evidence_ids)
            if external:
                reasons.insert(0,"UNTRUSTED_EXTERNAL_CLAIM: 증거 ID만으로 주장을 승인하지 않습니다.")
                results.append(_quarantine(diff,reasons,cards,external=True))
                warnings.append(f"{contribution.contributor_id}: external claim quarantined")
                continue
            cited_ids = {c.requirement_id for c in diff.source_citations}
            if not cited_ids.issubset(set(contribution.evidence_references)):
                reasons.append("CONTRIBUTION_EVIDENCE_BINDING_MISMATCH")
            # Public source candidates deliberately remain applicability review items.
            if contribution.contributor_id == "llamaindex_requirement_retriever":
                valid_public = bool(diff.source_citations) and all(
                    c.requirement_id in cards and cards[c.requirement_id].source_type == SourceType.PUBLIC_PRIMARY
                    for c in diff.source_citations)
                if not valid_public:
                    reasons.append("PUBLIC_REVIEW_SOURCE_MISMATCH")
                canonical = public_requirement_differences(task,
                    [cards[c.requirement_id] for c in diff.source_citations if c.requirement_id in cards]) if valid_public else []
                public_diff = canonical[0] if canonical else diff
                results.append(_quarantine(public_diff, reasons or ["PROJECT_APPLICABILITY_REVIEW"], cards,
                    status=DecisionStatus.CONDITIONAL, preserve_public_summary=bool(canonical)))
                continue
            binding_reasons, target_card = _binding_reasons(task,diff,cards)
            reasons.extend(binding_reasons)
            key = (diff.object_id,diff.work_scope_id,diff.field_or_topic)
            trusted_original_claims.setdefault(key,set()).add((
                _value_key(diff.baseline_value_or_requirement), _value_key(diff.target_value_or_requirement),
                diff.decision_status.value))
            if diff.decision_status in REVIEW_STATUSES:
                reasons.append(diff.human_review_reason or "ANALYZER_REQUESTED_REVIEW")
            if reasons:
                status = diff.decision_status if diff.decision_status in REVIEW_STATUSES else DecisionStatus.HUMAN_REVIEW_REQUIRED
                diff = _quarantine(diff,reasons,cards,status=status)
            elif target_card:
                # Operational actions are copied from the cited card; a prose module
                # cannot sneak an unsupported process value into before/during/after.
                diff.before_during_after_actions = target_card.before_during_after_actions.model_copy(deep=True)
                diff.worker_impact = target_card.worker_action
                diff.required_evidence = [target_card.inspection_or_evidence]
            trusted_groups.setdefault(key,[]).append(diff)
    for key, group in trusted_groups.items():
        if len(trusted_original_claims[key]) > 1:
            merged = group[0].model_copy(deep=True)
            merged.analyzer_contributions = sorted({item for d in group for item in d.analyzer_contributions})
            merged.source_citations = list({c.requirement_id:c for d in group for c in d.source_citations}.values())
            results.append(_quarantine(merged,["ANALYZER_CONFLICT: 분석기 간 확정 주장 충돌"],cards,status=DecisionStatus.CONFLICT))
            warnings.append(f"ANALYZER_CONFLICT:{merged.field_or_topic}")
        else:
            seen: set[tuple[str,str,str]] = set()
            for diff in group:
                identity = (diff.decision_status.value,_value_key(diff.target_value_or_requirement),diff.human_review_reason or "")
                if identity not in seen:
                    results.append(diff)
                    seen.add(identity)
    return results, list(dict.fromkeys(warnings))


def public_requirement_differences(task: AnalysisTask, cards: list[RequirementCard]) -> list[DifferenceResult]:
    results = []
    for card in cards:
        if card.source_type != SourceType.PUBLIC_PRIMARY:
            continue
        if task.target_engineering_profile.profile_id not in _profile_ids(card):
            continue
        if card.object_types and task.ship_object.object_type not in card.object_types:
            continue
        identity = hashlib.sha256(f"{task.run_id}:{card.requirement_id}:{task.ship_object.object_id}".encode()).hexdigest()[:12]
        results.append(DifferenceResult(difference_id=f"PUBLIC-{identity}",work_package_id=task.work_package_id,
            object_id=task.ship_object.object_id,work_scope_id=task.work_scope.work_scope_id,
            field_or_topic=card.topic,baseline_value_or_requirement="기존 승인 Profile의 적용 문서",
            target_value_or_requirement="해당 공개문서의 계약/설계 적용성 확인 필요",
            difference_summary="공개 근거의 적용 여부를 추가 검토합니다.",why_it_matters=card.requirement_text,
            decision_status=DecisionStatus.CONDITIONAL,change_kind=ChangeKind.NEW,severity=Severity.YELLOW,
            worker_impact="원문을 바탕으로 적용조건을 Engineer에게 확인합니다.",
            before_during_after_actions=safe_review_actions(),required_evidence=["계약 또는 기국/선급 적용성 확인"],
            source_citations=[citation_for(card)],confidence=0.45,
            analyzer_contributions=["llamaindex_requirement_retriever"],human_review_reason=card.condition))
    return results
