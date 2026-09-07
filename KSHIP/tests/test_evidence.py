from datetime import date
import json
from pathlib import Path

import pytest

from kship.core.evidence import (citation_for, public_requirement_differences,
    reconcile_contributions, validate_citations)
from kship.models import (AnalysisContribution, AnalysisTask, DecisionStatus,
    EngineeringProfile, IntegratedWorkPackage, RequirementCard)
from kship.rules.engine import numeric_unit_analyzer

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def task():
    wp = IntegratedWorkPackage.model_validate_json((ROOT/'data/work_packages/WP-A.json').read_text(encoding='utf-8'))
    baseline = EngineeringProfile.model_validate_json((ROOT/f'data/profiles/{wp.baseline_profile_id}.json').read_text(encoding='utf-8'))
    target = EngineeringProfile.model_validate_json((ROOT/f'data/profiles/{wp.target_profile_id}.json').read_text(encoding='utf-8'))
    obj = next(obj for obj in wp.ship_objects if obj.object_id == 'WELD-301')
    scope = next(scope for scope in wp.object_work_scopes if scope.work_scope_id == obj.work_scope_ids[0])
    return AnalysisTask(run_id='test-evidence',work_package_id=wp.work_package_id,
        ship_object=obj,work_scope=scope,project_context=wp.project_context,
        baseline_engineering_profile=baseline,target_engineering_profile=target,
        source_documents=wp.source_documents)


@pytest.fixture
def cards():
    result = {}
    for path in (ROOT/'data/requirements').glob('*.json'):
        for row in json.loads(path.read_text(encoding='utf-8')):
            card = RequirementCard.model_validate(row)
            result[card.requirement_id] = card
    return result


def preheat(task,cards):
    contribution = numeric_unit_analyzer(task,cards)
    contribution.proposed_differences = [next(d for d in contribution.proposed_differences if d.field_or_topic == 'preheat_temperature')]
    return contribution


def test_verified_rules_survive_and_actions_are_grounded(task,cards):
    contribution = preheat(task,cards)
    contribution.proposed_differences[0].before_during_after_actions.before = ['UNSUPPORTED 999 C']
    diffs,warnings = reconcile_contributions(task,[contribution],list(cards.values()))
    assert diffs[0].decision_status == DecisionStatus.CHANGED_REQUIREMENT
    assert diffs[0].target_value_or_requirement == {'value':65,'unit':'degC'}
    assert 'UNSUPPORTED' not in str(diffs[0].before_during_after_actions)
    assert not validate_citations(diffs[0],cards,task.project_context.reference_date)


@pytest.mark.parametrize('field,value,marker',[
    ('source_clause',None,'UNVERIFIED_METADATA'),('source_page','UNVERIFIED','UNVERIFIED_METADATA'),
    ('version',None,'UNVERIFIED_METADATA'),('effective_date',None,'UNVERIFIED_EFFECTIVE_DATE'),
    ('effective_date',date(2027,1,1),'FUTURE_EFFECTIVE_DATE'),('review_status','UNVERIFIED','SOURCE_REVIEW')])
def test_source_metadata_fail_closed(task,cards,field,value,marker):
    contribution = preheat(task,cards)
    card = cards['DEMO-US-NAVY-MRO-PREHEAT-B'].model_copy(update={field:value})
    cards[card.requirement_id] = card
    contribution.proposed_differences[0].source_citations[1] = citation_for(card)
    diffs,_ = reconcile_contributions(task,[contribution],list(cards.values()))
    assert diffs[0].decision_status == DecisionStatus.HUMAN_REVIEW_REQUIRED
    assert marker in diffs[0].human_review_reason
    assert diffs[0].target_value_or_requirement == '검증된 Target 확인 필요'


def test_mismatched_citation_is_reviewed_even_when_id_valid(task,cards):
    contribution = preheat(task,cards)
    contribution.proposed_differences[0].source_citations[0].version = 'FORGED'
    diffs,_ = reconcile_contributions(task,[contribution],list(cards.values()))
    assert diffs[0].decision_status == DecisionStatus.HUMAN_REVIEW_REQUIRED
    assert 'CITATION_MISMATCH' in diffs[0].human_review_reason


def test_known_but_not_retrieved_card_cannot_authorize(task,cards):
    contribution = preheat(task,cards)
    allowed = [card for rid,card in cards.items() if rid != 'DEMO-US-NAVY-MRO-PREHEAT-B']
    diffs,_ = reconcile_contributions(task,[contribution],allowed)
    assert diffs[0].decision_status == DecisionStatus.HUMAN_REVIEW_REQUIRED
    assert 'NOT_RETRIEVED' in diffs[0].human_review_reason


def test_external_plugin_cannot_self_authorize_with_real_evidence_ids(task,cards):
    contribution = preheat(task,cards)
    contribution.contributor_id = 'external:real_ids_plugin'
    diffs,warnings = reconcile_contributions(task,[contribution],list(cards.values()))
    assert diffs[0].decision_status == DecisionStatus.HUMAN_REVIEW_REQUIRED
    assert diffs[0].field_or_topic.startswith('external_review:')
    assert diffs[0].target_value_or_requirement == '검증된 Target 확인 필요'
    assert 'UNTRUSTED_EXTERNAL_CLAIM' in diffs[0].human_review_reason


def test_unsupported_internal_target_value_is_not_operation(task,cards):
    contribution = preheat(task,cards)
    contribution.proposed_differences[0].target_value_or_requirement = {'value':999,'unit':'degC'}
    diffs,_ = reconcile_contributions(task,[contribution],list(cards.values()))
    assert diffs[0].decision_status == DecisionStatus.HUMAN_REVIEW_REQUIRED
    assert '999' not in str(diffs[0].model_dump())


def test_disagreeing_internal_analyzers_route_conflict(task,cards):
    first = preheat(task,cards)
    second = first.model_copy(deep=True)
    second.contributor_id = 'work_impact_analyzer'
    second.proposed_differences[0].decision_status = DecisionStatus.EQUIVALENT
    diffs,warnings = reconcile_contributions(task,[first,second],list(cards.values()))
    assert len(diffs) == 1
    assert diffs[0].decision_status == DecisionStatus.CONFLICT
    assert 'ANALYZER_CONFLICT' in diffs[0].human_review_reason


def test_public_candidates_are_conditional_with_review_actions(task,cards):
    public = public_requirement_differences(task,list(cards.values()))
    assert len(public) >= 3
    contribution = AnalysisContribution(contributor_id='llamaindex_requirement_retriever',
        proposed_differences=public,evidence_references=[c.requirement_id for c in cards.values()])
    diffs,_ = reconcile_contributions(task,[contribution],list(cards.values()))
    assert all(diff.decision_status == DecisionStatus.CONDITIONAL for diff in diffs)
    assert all('Engineer/QA' in diff.before_during_after_actions.before[0] for diff in diffs)
    assert all('CONDITIONAL_APPLICABILITY' in diff.human_review_reason for diff in diffs)
