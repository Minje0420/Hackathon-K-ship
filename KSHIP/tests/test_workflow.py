import asyncio
from pathlib import Path
import threading
import pytest
from kship.core.service import KshipService
from kship.models import AnalysisContribution, DecisionStatus
from kship.models.runtime import RunRequest
from kship.retrieval import RetrievalResult


@pytest.fixture
def service(tmp_path,monkeypatch):
    monkeypatch.setenv("KSHIP_LLM_PROVIDER","offline")
    return KshipService(store_path=tmp_path/"runs.sqlite3")


@pytest.mark.parametrize("package,obj",[("WP-A","WELD-301"),("WP-A","PIPE-101"),("WP-B","PIPE-101"),("WP-B","WELD-301"),("WP-B","DETECTOR-401")])
async def test_offline_end_to_end_all_objects(service,package,obj):
    result=await service.run(RunRequest(work_package_id=package,object_id=obj))
    actual=[d for d in result.differences if d.decision_status in {DecisionStatus.CHANGED_REQUIREMENT,DecisionStatus.ADDITIONAL_REQUIREMENT}]
    assert len(actual)>=3
    assert result.worker_brief.llm_provider=="offline"
    assert "초안" in result.worker_brief.disclaimer
    assert len(result.analyzer_states)==5
    assert all(a.status=="COMPLETED" for a in result.analyzer_states)
    assert service.get_run(result.run_id)==result
    retrieved={c.requirement_id:c for c in result.requirements}
    for diff in actual:
        assert diff.source_citations
        assert all(c.requirement_id in retrieved for c in diff.source_citations)
        assert any(diff.before_during_after_actions==retrieved[c.requirement_id].before_during_after_actions for c in diff.source_citations)
    assert result.current_object.field_provenance
    assert result.reviews


async def test_actual_langgraph_parallel_fanout_and_join(tmp_path,monkeypatch):
    import kship.graph.workflow as module
    barrier=threading.Barrier(3,timeout=4)
    for name in ["numeric_unit_analyzer","engineering_mapping_analyzer","work_impact_analyzer"]:
        original=getattr(module,name)
        def synchronized(task,cards,original=original):
            barrier.wait()
            return original(task,cards)
        monkeypatch.setattr(module,name,synchronized)
    service=KshipService(store_path=tmp_path/"parallel.sqlite3")
    state=await service.graph.ainvoke({"request":RunRequest(work_package_id="WP-A"),"contributions":[],"analyzer_states":[],"warnings":[]})
    assert all(a.status=="COMPLETED" for a in state["analyzer_states"])
    trace=state["trace"]
    for name in ["numeric_unit_analyzer","engineering_mapping_analyzer","work_impact_analyzer","external_idea_analyzers","llamaindex_requirement_retriever"]:
        assert trace.index(name)<trace.index("reconcile_evidence")
    assert trace[-1]=="persist_run_result"


async def test_one_analyzer_failure_preserves_other_results(tmp_path,monkeypatch):
    import kship.graph.workflow as module
    def broken(*args):
        raise RuntimeError("injected failure")
    monkeypatch.setattr(module,"numeric_unit_analyzer",broken)
    service=KshipService(store_path=tmp_path/"partial.sqlite3")
    result=await service.run(RunRequest(work_package_id="WP-A"))
    assert next(a for a in result.analyzer_states if a.analyzer_id=="numeric_unit_analyzer").status=="ERROR"
    assert any(d.field_or_topic=="qa_records" for d in result.differences)
    assert result.status=="REVIEW_REQUIRED"


async def test_missing_retrieval_never_promotes_profile_candidates(service,monkeypatch):
    monkeypatch.setattr(service.retriever,"retrieve",lambda *a,**kw:RetrievalResult(query="empty"))
    result=await service.run(RunRequest(work_package_id="WP-A"))
    assert result.status=="REVIEW_REQUIRED"
    assert all(d.decision_status in {DecisionStatus.HUMAN_REVIEW_REQUIRED,DecisionStatus.CONDITIONAL,DecisionStatus.UNKNOWN,DecisionStatus.CONFLICT} for d in result.differences)
    assert not result.requirements


async def test_role_swap_and_cross_object_scope_rejected(service):
    with pytest.raises(ValueError,match="BASELINE"):
        await service.run(RunRequest(work_package_id="WP-A",baseline_profile_id="US-NAVY-MRO",target_profile_id="KR-COMMERCIAL"))
    with pytest.raises(ValueError,match="scope"):
        await service.run(RunRequest(work_package_id="WP-A",object_id="PIPE-101",work_scope_id="not-linked"))


async def test_sufficient_evidence_route_skips_review_node(tmp_path,monkeypatch):
    import kship.graph.workflow as module
    original=module.engineering_mapping_analyzer
    def material_only(task,cards):
        result=original(task,cards)
        result.proposed_differences=[d for d in result.proposed_differences if d.field_or_topic=="material_grade"]
        return result
    monkeypatch.setattr(module,"engineering_mapping_analyzer",material_only)
    for name in ["numeric_unit_analyzer","work_impact_analyzer"]:
        monkeypatch.setattr(module,name,lambda *args:AnalysisContribution(contributor_id="placeholder"))
    service=KshipService(store_path=tmp_path/"sufficient.sqlite3",plugins=[])
    retrieve=service.retriever.retrieve
    def material_retrieve(*args,**kwargs):
        result=retrieve(*args,**kwargs)
        result.requirement_cards=[c for c in result.requirement_cards if c.topic=="material_grade"]
        return result
    monkeypatch.setattr(service.retriever,"retrieve",material_retrieve)
    state=await service.graph.ainvoke({"request":RunRequest(work_package_id="WP-A",object_id="PIPE-101"),"contributions":[],"analyzer_states":[],"warnings":[]})
    assert "enqueue_engineer_review" not in state["trace"]
    assert state["result"].status=="COMPLETED"
    assert state["result"].counts["SAME"]==1
