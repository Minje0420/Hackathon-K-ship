"""Run with: streamlit run kship/ui/app.py."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
from typing import Any

# Support the documented file entry point even before editable installation.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st
from dotenv import load_dotenv

from kship.ui.client import DemoClient, DemoClientError
from kship.ui.components import CSS, DRAFT_WARNING, difference_card_html, display_value, fingerprint, plain, safe, topic_label


ANALYZERS = {
    "numeric_unit_analyzer": "수치 · 단위",
    "engineering_mapping_analyzer": "Engineering Mapping",
    "llamaindex_requirement_retriever": "LlamaIndex · 근거 검색",
    "work_impact_analyzer": "작업 절차 · 영향",
    "external_idea_analyzers": "외부 아이디어 모듈",
}


@st.cache_resource
def get_client(api_url: str, data_dir: str) -> DemoClient:
    if api_url:
        return DemoClient(api_url=api_url)
    from kship.core.service import KshipService

    return DemoClient(service=KshipService(data_dir=Path(data_dir) if data_dir else None))


def option_index(items: list[dict[str, Any]], field: str, preferred: str | None) -> int:
    return next((i for i, item in enumerate(items) if item.get(field) == preferred), 0)


def show_context(package: dict[str, Any], obj: dict[str, Any], scope: dict[str, Any], baseline: dict[str, Any], target: dict[str, Any]) -> None:
    st.markdown('<div class="step-label">02 / 비교 맥락 확인</div>', unsafe_allow_html=True)
    context = package["project_context"]
    c1, c2, c3 = st.columns([1, 1, 1.2])
    with c1:
        st.markdown(f'<div class="context-tile"><strong>Current Object</strong><p><b>{safe(obj["object_id"])}</b> · {safe(obj["object_type"])}<br>{safe(obj["location"])}<br>{safe(obj["material"])}</p></div>', unsafe_allow_html=True)
    with c2:
        st.markdown(f'<div class="context-tile"><strong>Object Work Scope</strong><p><b>{safe(scope["task_name"])}</b><br>{safe(scope["work_scope_id"])}<br>WPS · {safe(scope.get("wps_id"))}</p></div>', unsafe_allow_html=True)
    with c3:
        st.markdown(f'<div class="context-tile"><strong>Project Context</strong><p><b>{safe(context["customer"])} · {safe(context["project_type"])}</b><br>{safe(context["ship_type"])} · {safe(context["fuel"])}<br>{safe(context["contract_or_work_item"])}</p></div>', unsafe_allow_html=True)
    with st.expander("Work Package · source documents · revision · provenance", expanded=False):
        st.write(f"**{package['work_package_id']}** · revision **{package['revision']}** · {package['status']}")
        st.caption(f"Extraction: {package['extraction_status']} · Updated: {package['updated_at']}")
        st.dataframe(package["source_documents"], hide_index=True, width="stretch")
        st.caption("DEMO_MOCK은 가상의 시연 문서입니다. PUBLIC_PRIMARY는 확인된 공식 공개 자료의 요약과 링크이며, 계약별 적용성과 승인 여부는 별도로 확인합니다.")
        st.write("**Project Context — 국가, 선종, 연료, Flag, Class, Customer, 계약을 개별 확인**")
        st.json(context)
        st.write("**Current Object / Field provenance**")
        st.json(obj)
        st.write("**ObjectWorkScope / 절차·검사·안전·증빙**")
        st.json(scope)
        st.download_button("선택한 Work Package JSON 다운로드", json.dumps(package, ensure_ascii=False, indent=2), file_name=f"{package['work_package_id']}.json", mime="application/json")
    with st.expander("선택한 Engineering Profile · 적용 조건 · version / effective date", expanded=False):
        left, right = st.columns(2)
        with left:
            st.write("**Baseline Engineering Profile (기존 적용 작업 기준)**")
            st.json(baseline)
        with right:
            st.write("**Target Engineering Profile (이번 프로젝트 적용 기준)**")
            st.json(target)


def analyzer_rows(result: dict[str, Any]) -> list[dict[str, Any]]:
    values = result.get("analyzer_states") or result.get("analyzer_results") or result.get("contributions") or result.get("analyzer_contributions") or []
    if isinstance(values, dict):
        states = {key: value if isinstance(value, dict) else {"status": value} for key, value in values.items()}
    else:
        states = {item.get("analyzer_id") or item.get("contributor_id") or item.get("name"): item for item in values if isinstance(item, dict)}
    rows = []
    for name, label in ANALYZERS.items():
        state = states.get(name, {})
        errors = state.get("errors") or []
        status = state.get("status") or ("ERROR" if errors else "COMPLETED" if state else "기록 없음")
        rows.append({"분석기": label, "상태": status, "소요 시간 (ms)": round(state.get("elapsed_ms") or state.get("duration_ms") or 0, 2), "오류 / 경고": display_value(errors or state.get("warnings") or "—")})
    return rows


def show_result(result: dict[str, Any], package: dict[str, Any], obj: dict[str, Any], scope: dict[str, Any], baseline: dict[str, Any], target: dict[str, Any], client: DemoClient) -> None:
    differences = result.get("differences") or []
    brief = result.get("worker_brief") or result.get("brief") or {}
    if isinstance(brief, str):
        brief = {"summary": brief}
    counts = result.get("counts") or brief.get("summary_counts") or brief.get("counts") or {}
    if not counts:
        counts = {kind: sum(d.get("change_kind") == kind for d in differences) for kind in ("SAME", "CHANGED", "NEW")}
        counts["REVIEW"] = sum(bool(d.get("human_review_reason")) or d.get("decision_status") in {"CONFLICT", "UNKNOWN", "CONDITIONAL", "HUMAN_REVIEW_REQUIRED"} for d in differences)
    st.markdown('<div class="step-label">03 / 분석 완료 · WORKER DIFFERENCE BRIEF</div>', unsafe_allow_html=True)
    st.subheader("평소와 무엇이 달라지는가")
    st.caption(f"Run {result.get('run_id', '—')} · {package['work_package_id']} / {package['revision']} · {obj['object_id']} / {scope['work_scope_id']} · {obj['location']}")
    st.caption(f"Baseline: {baseline['display_label']} → Target: {target['display_label']}")
    st.warning(DRAFT_WARNING)
    metrics = st.columns(4)
    for column, name, label in zip(metrics, ["SAME", "CHANGED", "NEW", "REVIEW"], ["SAME · 확인된 동일", "CHANGED · 변경", "NEW · 추가", "REVIEW · 검토 필요"]):
        column.metric(label, counts.get(name, 0))
    if brief.get("summary"):
        if brief.get("llm_provider", "offline") != "offline":
            st.caption("LLM 보조 설명 · 비교 판정과 작업 행동은 검증된 근거와 규칙으로 생성한 아래 카드가 기준입니다.")
        st.info(display_value(brief["summary"]))
    if brief.get("generation_mode") or brief.get("llm_provider") or result.get("llm_mode"):
        st.caption(f"설명 생성: {brief.get('generation_mode') or brief.get('llm_provider') or result.get('llm_mode')}")
    with st.expander("병렬 분석 상태 · 실행 시간", expanded=True):
        st.dataframe(analyzer_rows(result), hide_index=True, width="stretch")
        st.caption("독립 분석기를 병렬 실행한 뒤 근거를 통합합니다. 한 모듈의 실패와 근거 없는 의견은 검토 대상으로 분리합니다.")
        if result.get("warnings"):
            st.warning(display_value(result["warnings"]))
    nodes = result.get("retrieved_nodes") or result.get("retrieval_nodes") or result.get("evidence_nodes") or []
    requirements = result.get("requirements") or result.get("retrieved_requirements") or []
    with st.expander(f"검색 Node {len(nodes)}개 · 원문 요약과 source metadata", expanded=False):
        for node in nodes:
            st.write(f"**Node · {node.get('node_id', node.get('requirement_id', 'evidence'))} · score {node.get('score', '—')}**")
            st.write(node.get("text") or node.get("content") or "")
            st.json(node.get("metadata") or node)
            st.divider()
        if not nodes:
            st.caption("검색 Node가 없습니다. 근거 부족 항목은 Engineer Review를 확인하세요.")
    if requirements:
        with st.expander(f"검색된 Requirement Cards {len(requirements)}개"):
            st.json(requirements)
    st.write("**Object별 비교 표**")
    rows = [{"중요도": d.get("severity"), "Topic": d.get("field_or_topic"), "Baseline": display_value(d.get("baseline_value_or_requirement")), "Target": display_value(d.get("target_value_or_requirement")), "판정": d.get("decision_status"), "변경": d.get("change_kind")} for d in differences]
    st.dataframe(rows, hide_index=True, width="stretch")
    st.caption("RED: Engineer / QA 승인 또는 Hold Point 확인 필요 · YELLOW: 조건 주의 · BLUE: 표기 차이 · GREEN: 검증 범위에서 동일")
    card_options = {d["difference_id"]: f"{d.get('severity')} · {topic_label(d.get('field_or_topic', 'Difference'))}" for d in differences}
    selected_card = st.selectbox("Difference 카드 빠르게 찾기", ["전체", *card_options], format_func=lambda key: "전체 Difference Cards" if key == "전체" else card_options[key], key=f"card_filter_{result.get('run_id')}")
    for difference in differences:
        if selected_card != "전체" and difference["difference_id"] != selected_card:
            continue
        st.markdown(difference_card_html(difference), unsafe_allow_html=True)
    left, right = st.columns(2)
    with left:
        st.write("**Hold Point · 승인 확인**")
        hold_points = brief.get("hold_points") or result.get("hold_points") or scope.get("hold_points") or []
        for point in hold_points:
            st.write(f"• {display_value(point)}")
        if not hold_points:
            st.caption("선택된 범위의 Hold Point를 Engineer / QA와 확인하세요.")
    with right:
        st.write("**안전 · PPE 확인**")
        safety = brief.get("safety_ppe") or brief.get("safety_ppe_checks") or brief.get("safety_requirements") or result.get("safety_checks") or [*scope.get("safety_requirements", []), *scope.get("ppe_requirements", [])]
        for item in safety:
            st.write(f"• {display_value(item)}")
    st.subheader("Engineer Review Queue")
    if brief.get("uncertainties"):
        st.warning(display_value(brief["uncertainties"]))
    reviews = result.get("reviews") or []
    if not reviews:
        try:
            reviews = [r for r in client.list_reviews() if r.get("run_id") == result.get("run_id")]
        except DemoClientError as exc:
            st.warning(str(exc))
    if reviews:
        for review in reviews:
            reason = review.get("reason") or review.get("human_review_reason") or review.get("reasons") or "적용 조건 및 근거 확인"
            st.error(f"{review.get('difference_id', review.get('review_id', 'Review'))} · {display_value(reason)}")
        with st.expander("검토 큐 상세"):
            st.json(reviews)
    else:
        st.info("현재 실행의 추가 검토 큐 항목이 없습니다. 이 초안은 현장 승인을 대체하지 않습니다.")
    st.download_button("분석 결과와 근거 JSON 다운로드", json.dumps(result, ensure_ascii=False, indent=2), file_name=f"kship-{result.get('run_id', 'run')}.json", mime="application/json", key="download_result")


def main() -> None:
    load_dotenv(PROJECT_ROOT / ".env", override=False)
    st.set_page_config(page_title="KSHIP · Worker Difference Brief", page_icon="⚓", layout="wide")
    st.markdown(CSS, unsafe_allow_html=True)
    st.markdown('<div class="hero"><div class="eyebrow">Engineering standards → worker action</div><h1>KSHIP</h1><p>Global Shipyard Worker Adaptation AI<br>기존에 승인된 작업 기준과 이번 프로젝트의 요구를 비교해, 실제로 달라지는 행동을 근거와 함께 확인합니다.</p><div class="tagline">Integrated Work Package → Baseline / Target → Object별 차이 → 작업 전 · 중 · 후</div></div>', unsafe_allow_html=True)
    api_url = os.getenv("KSHIP_API_URL", "").strip()
    try:
        client = get_client(api_url, os.getenv("KSHIP_DATA_DIR", ""))
        packages = client.list_work_packages()
        profiles = client.list_profiles()
    except Exception as exc:
        st.error(f"데모 데이터를 불러오지 못했습니다: {exc}")
        st.info("프로젝트 폴더에서 python scripts/seed_demo.py 실행 후 다시 열어주세요. API 모드에서는 서버 연결도 확인하세요.")
        st.stop()
    if not packages or not profiles:
        st.error("Work Package 또는 Engineering Profile이 없습니다. seed_demo.py를 먼저 실행하세요.")
        st.stop()

    with st.sidebar:
        st.markdown("### 비교할 작업 선택")
        st.caption(client.mode_label)
        scenario = st.radio("Demo Scenario", ["A · Korea Commercial → US Navy MRO", "B · LNG → Ammonia", "Integrated Work Package JSON 업로드"], key="scenario")
        st.caption("A는 주 시연, B는 선종·연료 변화로 확장하는 보조 시연입니다.")
        package: dict[str, Any]
        if scenario.startswith("Integrated"):
            uploaded = st.file_uploader("Integrated Work Package JSON", type=["json"], key="upload_wp")
            if uploaded is None:
                st.info("사전 추출·통합된 Work Package JSON 파일을 선택하세요.")
                st.stop()
            try:
                if uploaded.size > 5 * 1024 * 1024:
                    raise ValueError("데모 입력은 5 MB 이하 JSON을 사용하세요.")
                package = json.loads(uploaded.getvalue().decode("utf-8-sig"))
                validation = client.validate_work_package(package)
                if not validation.get("valid"):
                    st.error(display_value(validation.get("errors")))
                    st.stop()
                if validation.get("warnings"):
                    st.warning(display_value(validation["warnings"]))
                st.success("Work Package 검증 완료")
            except Exception as exc:
                st.error(f"JSON 입력을 확인하세요: {exc}")
                st.stop()
        else:
            marker = "A" if scenario.startswith("A") else "B"
            candidates = [p for p in packages if (marker == "A" and (p["project_context"]["project_type"] in ["MRO", "REPAIR"] or "navy" in p["title"].lower())) or (marker == "B" and "ammonia" in p["project_context"]["fuel"].lower())]
            candidates = candidates or packages
            package = st.selectbox("Integrated Work Package", candidates, format_func=lambda p: f"{p['work_package_id']} · {p['title']}", key=f"package_{marker}")
        st.caption(f"Revision {package['revision']} · {len(package['ship_objects'])} Objects · {len(package['source_documents'])} Sources")
        package_key = fingerprint(package)[:12]
        objects = package["ship_objects"]
        obj = st.selectbox("Current Object", objects, index=option_index(objects, "object_id", "WELD-301" if scenario.startswith("A") else "PIPE-101"), format_func=lambda item: f"{item['object_id']} · {item['object_type']} · {item['location']}", key=f"object_{package_key}")
        scopes = [s for s in package["object_work_scopes"] if obj["object_id"] in s["object_ids"] and s["work_scope_id"] in obj["work_scope_ids"]]
        if not scopes:
            st.error("선택 Object에 연결된 ObjectWorkScope가 없습니다.")
            st.stop()
        scope = st.selectbox("Object Work Scope", scopes, format_func=lambda item: f"{item['work_scope_id']} · {item['task_name']}", key=f"scope_{package_key}_{obj['object_id']}")
        st.divider()
        baseline_options = [p for p in profiles if p["profile_role"] == "BASELINE"]
        target_options = [p for p in profiles if p["profile_role"] == "TARGET"]
        if not baseline_options or not target_options:
            st.error("BASELINE과 TARGET 역할의 승인된 Profile이 모두 필요합니다.")
            st.stop()
        if package["baseline_profile_id"] not in {p["profile_id"] for p in baseline_options} or package["target_profile_id"] not in {p["profile_id"] for p in target_options}:
            st.warning("Work Package에 지정된 Profile이 저장소에 없습니다. 아래에서 이번 비교에 사용할 승인된 Profile을 직접 확인해 선택하세요.")
        baseline = st.selectbox("Baseline Engineering Profile (기존 적용 작업 기준)", baseline_options, index=option_index(baseline_options, "profile_id", package["baseline_profile_id"]), format_func=lambda p: p["display_label"], key=f"baseline_{package_key}")
        target = st.selectbox("Target Engineering Profile (이번 프로젝트 적용 기준)", target_options, index=option_index(target_options, "profile_id", package["target_profile_id"]), format_func=lambda p: p["display_label"], key=f"target_{package_key}")
        st.caption("Baseline은 기존 조직·프로젝트의 승인 기준입니다. 개인의 이력·숙련도·습관을 수집하지 않습니다.")

    st.markdown('<div class="step-label">01 / 승인된 기준 사이의 변화</div>', unsafe_allow_html=True)
    st.subheader("US Navy MRO 작업 전, 달라지는 조건 확인" if scenario.startswith("A") else "연료·프로젝트가 바뀌어도 같은 비교 흐름" if scenario.startswith("B") else "업로드한 작업 묶음 비교")
    st.write(f"**{baseline['display_label']}** → **{target['display_label']}**")
    st.caption("국가명만으로 규정을 확정하지 않습니다. Project Context, 계약, 선택한 문서 revision과 적용 조건을 함께 검토합니다.")
    show_context(package, obj, scope, baseline, target)
    request = {"work_package_id": package["work_package_id"], "object_id": obj["object_id"], "work_scope_id": scope["work_scope_id"], "baseline_profile_id": baseline["profile_id"], "target_profile_id": target["profile_id"]}
    if scenario.startswith("Integrated"):
        request.pop("work_package_id")
        request["work_package"] = package
    signature = fingerprint({"request": request, "source_package": package, "baseline": baseline, "target": target, "api_url": api_url})
    if st.session_state.get("result_signature") != signature:
        st.session_state.pop("result", None)
        st.session_state["result_signature"] = signature
    st.markdown('<div class="pipeline-strip"><span>수치·단위 Rule</span><span>Approved Mapping</span><span>LlamaIndex Retrieval</span><span>작업 영향</span><span>Plugin Contribution</span><span>Evidence Reconciliation → Review</span></div>', unsafe_allow_html=True)
    if st.button("Analyze Differences · 작업 차이 분석", type="primary", width="stretch", key="analyze"):
        try:
            with st.status("5개 분석기 병렬 실행 → 근거 확인 → Difference Brief 생성", expanded=True) as status:
                st.write("선택한 Work Package, Object, Profile의 적용 조건을 확인합니다.")
                result = client.run(request)
                st.session_state["result"] = plain(result)
                st.session_state["result_signature"] = signature
                status.update(label="분석 완료 · 근거와 Engineer Review 확인", state="complete", expanded=False)
        except Exception as exc:
            st.session_state.pop("result", None)
            st.error(f"분석을 완료하지 못했습니다: {exc}")
    if st.session_state.get("result"):
        show_result(st.session_state["result"], package, obj, scope, baseline, target, client)
    else:
        st.info("Object와 두 Engineering Profile을 확인한 뒤 분석을 실행하세요. 입력을 바꾸면 이전 결과는 자동으로 지워집니다.")


if __name__ == "__main__":
    main()
