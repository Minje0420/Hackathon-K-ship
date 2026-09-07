from __future__ import annotations
import asyncio
import operator
import os
import time
import uuid
from typing import Annotated, Any, TypedDict
from langgraph.graph import StateGraph, START, END
from kship.models import AnalysisContribution, AnalysisTask, ActionGroup, DecisionStatus, ProfileRole
from kship.models.runtime import AnalyzerState, ReviewItem, RunResult
from kship.llm import GuidanceProvider
from kship.plugins import execute_plugins
from kship.rules.engine import numeric_unit_analyzer, engineering_mapping_analyzer, work_impact_analyzer
from kship.core.evidence import reconcile_contributions, validate_citations, public_requirement_differences


class RunState(TypedDict, total=False):
    request: Any
    run_id: str
    package: Any
    object: Any
    scope: Any
    task: AnalysisTask
    contributions: Annotated[list, operator.add]
    analyzer_states: Annotated[list, operator.add]
    warnings: Annotated[list, operator.add]
    trace: Annotated[list, operator.add]
    review_reasons: list[str]
    requirements: list
    retrieved_nodes: list
    differences: list
    reviews: list
    counts: dict
    brief: Any
    result: RunResult


def build_graph(service):
    graph = StateGraph(RunState)

    def load(state):
        request = state["request"]
        package = request.work_package.model_copy(deep=True) if request.work_package else service.get_work_package(request.work_package_id)
        return {"package":package,"run_id":str(uuid.uuid4()),"trace":["load_integrated_work_package"]}

    def validate(state):
        report = service.validate_work_package(state["package"])
        return {"review_reasons":report["warnings"],"trace":["validate_work_package_and_project_context"]}

    def select(state):
        package, request = state["package"], state["request"]
        object_id = request.object_id or ("WELD-301" if package.work_package_id == "WP-A" else "PIPE-101")
        obj = next((o for o in package.ship_objects if o.object_id == object_id), None)
        if obj is None:
            raise ValueError(f"Object {object_id} is not in selected work package")
        scope_id = request.work_scope_id or next(iter(obj.work_scope_ids), None)
        scope = next((s for s in package.object_work_scopes if s.work_scope_id == scope_id), None)
        if scope is None or obj.object_id not in scope.object_ids:
            raise ValueError("Selected work scope is not linked to selected Object")
        # Domain enums/quantities were normalized during Pydantic validation.
        # Preserve every original value and provenance; physical conversion is in rules.
        return {"object":obj,"scope":scope,"trace":["select_and_normalize_object"]}

    def profiles(state):
        package, request = state["package"], state["request"]
        baseline = service.profiles[request.baseline_profile_id or package.baseline_profile_id].model_copy(deep=True)
        target = service.profiles[request.target_profile_id or package.target_profile_id].model_copy(deep=True)
        if baseline.profile_role != ProfileRole.BASELINE or target.profile_role != ProfileRole.TARGET:
            raise ValueError("Select a BASELINE profile and a TARGET profile, respectively")
        reasons = list(state["review_reasons"])
        context = package.project_context.model_dump(mode="json")
        for field, expected in target.applicable_context.items():
            if field not in context or field == "reference_date":
                continue
            allowed = expected if isinstance(expected, list) else [expected]
            if context[field] not in allowed:
                reasons.append(f"Target applicability mismatch {field}: {context[field]} / {expected}")
        for profile in (baseline,target):
            if not profile.versions or not profile.effective_dates:
                reasons.append(f"{profile.profile_id}: profile version/effective date unknown")
            for document_id, version in profile.versions.items():
                if not version or version.upper() == "UNVERIFIED" or document_id not in profile.effective_dates:
                    reasons.append(f"{document_id}: version/effective date unavailable")
            if any(day > package.project_context.reference_date for day in profile.effective_dates.values()):
                reasons.append(f"{profile.profile_id}: profile not yet effective")
        task = AnalysisTask(run_id=state["run_id"],work_package_id=package.work_package_id,
            ship_object=state["object"],work_scope=state["scope"], project_context=package.project_context,
            baseline_engineering_profile=baseline,target_engineering_profile=target,source_documents=package.source_documents)
        return {"task":task,"review_reasons":reasons,"trace":["resolve_baseline_and_target_profiles"]}

    def rule_branch(analyzer_id, function):
        async def branch(state):
            started = time.time()
            errors, warnings = [], []
            try:
                contribution = await asyncio.wait_for(asyncio.to_thread(function, state["task"].model_copy(deep=True),
                    {k:v.model_copy(deep=True) for k,v in service.cards.items()}),
                    timeout=float(os.getenv("KSHIP_ANALYZER_TIMEOUT_SECONDS", "10")))
                contribution.contributor_id = analyzer_id
                errors, warnings = contribution.errors, contribution.warnings
                status = "PARTIAL" if errors else "COMPLETED"
            except Exception as exc:
                status = "TIMEOUT" if isinstance(exc, TimeoutError) else "ERROR"
                errors = [f"{analyzer_id}: {type(exc).__name__}"]
                contribution = AnalysisContribution(contributor_id=analyzer_id,errors=errors)
            ended = time.time()
            return {"contributions":[contribution],"analyzer_states":[AnalyzerState(analyzer_id=analyzer_id,status=status,
                started_at=started,ended_at=ended,elapsed_ms=(ended-started)*1000,errors=errors,warnings=warnings)],"trace":[analyzer_id]}
        return branch

    async def retrieve(state):
        started = time.time()
        cards, nodes, warnings, errors = {}, {}, [], []
        task = state["task"]
        query = f"{task.ship_object.object_type.value} {task.ship_object.system} {task.work_scope.task_name} preheat welding WPS NDT hold point QA material gas detection secondary containment PPE contract"
        def do_retrieve():
            results=[]
            for profile in (task.baseline_engineering_profile, task.target_engineering_profile):
                results.append(service.retriever.retrieve(query,profile_id=profile.profile_id,
                    object_type=task.ship_object.object_type.value, fuel=profile.applicable_context.get("fuel"),
                    reference_date=task.project_context.reference_date,top_k=50))
            return results
        try:
            results = await asyncio.wait_for(asyncio.to_thread(do_retrieve),
                timeout=float(os.getenv("KSHIP_ANALYZER_TIMEOUT_SECONDS", "10")))
            for result in results:
                cards.update({c.requirement_id:c for c in result.requirement_cards})
                nodes.update({n.node_id:n.model_dump(mode="json") for n in result.nodes})
                warnings.extend(result.warnings)
            status = "COMPLETED" if cards else "PARTIAL"
            if not cards:
                errors.append("No relevant requirement evidence retrieved")
        except Exception as exc:
            status = "TIMEOUT" if isinstance(exc, TimeoutError) else "ERROR"
            errors.append(f"retrieval: {type(exc).__name__}")
        ended=time.time()
        return {"requirements":list(cards.values()),"retrieved_nodes":list(nodes.values()),"warnings":list(dict.fromkeys(warnings)),
            "analyzer_states":[AnalyzerState(analyzer_id="llamaindex_requirement_retriever",status=status,started_at=started,ended_at=ended,elapsed_ms=(ended-started)*1000,errors=errors,warnings=warnings)],
            "trace":["llamaindex_requirement_retriever"]}

    async def external(state):
        started=time.time()
        contributions = await execute_plugins(state["task"].model_copy(deep=True),plugins=service.plugins,
            timeout_seconds=float(os.getenv("KSHIP_PLUGIN_TIMEOUT_SECONDS","2")))
        errors = [error for c in contributions for error in c.errors]
        warnings = [warning for c in contributions for warning in c.warnings]
        ended=time.time()
        return {"contributions":contributions,"analyzer_states":[AnalyzerState(analyzer_id="external_idea_analyzers",
            status="PARTIAL" if errors else "COMPLETED",started_at=started,ended_at=ended,elapsed_ms=(ended-started)*1000,errors=errors,warnings=warnings)],
            "trace":["external_idea_analyzers"]}

    def reconcile(state):
        task = state["task"].model_copy(update={"retrieved_evidence_ids":[c.requirement_id for c in state["requirements"]]})
        differences, warnings = reconcile_contributions(task,state["contributions"],state["requirements"])
        differences.extend(public_requirement_differences(task,state["requirements"]))
        return {"task":task,"differences":differences,"warnings":warnings,"trace":["reconcile_evidence"]}

    def classify(state):
        differences = sorted(state["differences"],key=lambda d:({"RED":0,"YELLOW":1,"BLUE":2,"GREEN":3}[d.severity],d.field_or_topic,d.difference_id))
        return {"differences":differences,"trace":["classify_differences"]}

    def citations(state):
        cards={c.requirement_id:c for c in state["requirements"]}
        reasons=list(state["review_reasons"])
        for analyzer in state["analyzer_states"]:
            if analyzer.errors:
                reasons.extend(analyzer.errors)
        for diff in state["differences"]:
            issues=validate_citations(diff,cards,state["task"].project_context.reference_date)
            if issues:
                diff.decision_status=DecisionStatus.HUMAN_REVIEW_REQUIRED
                diff.human_review_reason="; ".join(issues)
            if state["review_reasons"]:
                diff.decision_status=DecisionStatus.HUMAN_REVIEW_REQUIRED
                diff.human_review_reason="; ".join([*(issues or []),*state["review_reasons"]])
                diff.baseline_value_or_requirement="검증된 Baseline 확인 필요"
                diff.target_value_or_requirement="검증된 Target 확인 필요"
                diff.difference_summary="대상·출처·적용 조건 검토 전 차이를 확정할 수 없습니다."
                diff.why_it_matters="작업 묶음 또는 프로젝트 적용 조건을 Engineer/QA가 먼저 검토해야 합니다."
                diff.worker_impact="검토 완료 전 운영 조건을 확정하지 마세요."
                diff.confidence=min(diff.confidence,.49)
            if diff.decision_status in {DecisionStatus.HUMAN_REVIEW_REQUIRED, DecisionStatus.UNKNOWN, DecisionStatus.CONFLICT, DecisionStatus.CONDITIONAL}:
                diff.before_during_after_actions=ActionGroup(before=["Engineer/QA에게 근거와 적용 조건을 확인받으세요."],
                    during=["검토 중인 변경 조건으로 작업을 진행하지 마세요."],after=["검토 결과와 승인 문서 참조를 기록하세요."])
            if diff.severity == "RED" and not diff.human_review_reason:
                diff.human_review_reason="RED: Engineer/QA 승인 또는 Hold Point 해제 확인 필요"
            if diff.human_review_reason:
                reasons.append(diff.human_review_reason)
        if not state["differences"]:
            reasons.append("No supported differences could be established; engineer review required")
        counts={"SAME":0,"CHANGED":0,"NEW":0,"REMOVED":0,"REVIEW":0}
        for diff in state["differences"]:
            counts[diff.change_kind.value]+=1
            counts["REVIEW"]+=int(bool(diff.human_review_reason))
        return {"review_reasons":list(dict.fromkeys(reasons)),"counts":counts,"trace":["validate_citations"]}

    def review(state):
        items=[]
        for diff in state["differences"]:
            if diff.human_review_reason:
                items.append(ReviewItem(review_id=str(uuid.uuid4()),run_id=state["run_id"],object_id=state["object"].object_id,
                    difference_id=diff.difference_id,reason=diff.human_review_reason))
        covered={r.reason for r in items}
        for reason in state["review_reasons"]:
            if reason not in covered:
                items.append(ReviewItem(review_id=str(uuid.uuid4()),run_id=state["run_id"],object_id=state["object"].object_id,reason=reason))
        return {"reviews":items,"trace":["enqueue_engineer_review"]}

    async def guidance(state):
        brief, warnings=await GuidanceProvider().generate(state["task"],state["differences"],state["requirements"],state["review_reasons"])
        return {"brief":brief,"warnings":warnings,"trace":["generate_worker_brief"]}

    def persist(state):
        task=state["task"]
        result=RunResult(run_id=state["run_id"],work_package_id=task.work_package_id,work_package_revision=state["package"].revision,
            object_id=task.ship_object.object_id,work_scope_id=task.work_scope.work_scope_id,
            baseline_profile_id=task.baseline_engineering_profile.profile_id,target_profile_id=task.target_engineering_profile.profile_id,
            work_package=state["package"],current_object=task.ship_object,work_scope=task.work_scope,
            baseline_profile=task.baseline_engineering_profile,target_profile=task.target_engineering_profile,
            differences=state["differences"],requirements=state["requirements"],retrieved_nodes=state["retrieved_nodes"],
            analyzer_states=state["analyzer_states"],worker_brief=state["brief"],counts=state["counts"],reviews=state.get("reviews",[]),
            warnings=list(dict.fromkeys(state["warnings"])),status="REVIEW_REQUIRED" if state["review_reasons"] else "COMPLETED")
        service.store.save(result)
        return {"result":result,"trace":["persist_run_result"]}

    initial=[("load_integrated_work_package",load),("validate_work_package_and_project_context",validate),
             ("select_and_normalize_object",select),("resolve_baseline_and_target_profiles",profiles)]
    for name, function in initial:
        graph.add_node(name,function)
    graph.add_edge(START,initial[0][0])
    for (left,_),(right,_) in zip(initial,initial[1:]):
        graph.add_edge(left,right)
    branches={"numeric_unit_analyzer":rule_branch("numeric_unit_analyzer",numeric_unit_analyzer),
              "engineering_mapping_analyzer":rule_branch("engineering_mapping_analyzer",engineering_mapping_analyzer),
              "work_impact_analyzer":rule_branch("work_impact_analyzer",work_impact_analyzer),
              "llamaindex_requirement_retriever":retrieve,"external_idea_analyzers":external}
    for name,function in branches.items():
        graph.add_node(name,function)
        graph.add_edge(initial[-1][0],name)
    for name,function in [("reconcile_evidence",reconcile),("classify_differences",classify),("validate_citations",citations),
                          ("enqueue_engineer_review",review),("generate_worker_brief",guidance),("persist_run_result",persist)]:
        graph.add_node(name,function)
    graph.add_edge(list(branches),"reconcile_evidence")
    graph.add_edge("reconcile_evidence","classify_differences")
    graph.add_edge("classify_differences","validate_citations")
    graph.add_conditional_edges("validate_citations",lambda state:"review" if state["review_reasons"] else "brief",
        {"review":"enqueue_engineer_review","brief":"generate_worker_brief"})
    graph.add_edge("enqueue_engineer_review","generate_worker_brief")
    graph.add_edge("generate_worker_brief","persist_run_result")
    graph.add_edge("persist_run_result",END)
    return graph.compile()
