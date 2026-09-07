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
from kship.ui.components import (
    CSS, DRAFT_WARNING, concise_topic_label, difference_card_html, display_value, fingerprint,
    normalized_topic, numbered_result_title, plain, safe, topic_label,
)


QUICK_COMPARISONS = (
    ("numeric_unit_analyzer", "수치·단위"),
    ("engineering_mapping_analyzer", "매핑"),
    ("work_impact_analyzer", "작업 절차·영향"),
    ("llamaindex_requirement_retriever", "규정·요구사항"),
)

OBJECT_TYPE_LABELS = {
    "PIPE": "파이프",
    "VALVE": "밸브",
    "WELD": "용접부",
    "PLATE": "강판",
    "EQUIPMENT": "장비",
    "DETECTOR": "감지기",
}

INSPECTION_METHOD_LABELS = {
    "VT": "VT(육안)",
    "RT": "RT(방사선 투과)",
    "UT": "UT(초음파)",
    "MT": "MT(자분 탐상)",
    "PT": "PT(침투 탐상)",
}


@st.cache_resource
def get_client(api_url: str, data_dir: str) -> DemoClient:
    if api_url:
        return DemoClient(api_url=api_url)
    from kship.core.service import KshipService

    return DemoClient(service=KshipService(data_dir=Path(data_dir) if data_dir else None))


def option_index(items: list[dict[str, Any]], field: str, preferred: str | None) -> int:
    return next((i for i, item in enumerate(items) if item.get(field) == preferred), 0)


def show_context_details(package: dict[str, Any], obj: dict[str, Any], scope: dict[str, Any], baseline: dict[str, Any], target: dict[str, Any]) -> None:
    """Keep full engineering context available without crowding the main flow."""
    context = package["project_context"]
    with st.expander("전체 입력 상세 · Project Context · source provenance", expanded=False):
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


def profile_card(profile: dict[str, Any], heading: str, caption: str, context: dict[str, Any] | None = None) -> str:
    """Render a compact saved-profile summary; detailed JSON stays collapsed."""
    values = context or profile.get("applicable_context") or {}
    details = [
        values.get("company") or values.get("customer"),
        values.get("build_country") or values.get("customer_country"),
        values.get("ship_type"), values.get("fuel"), values.get("project_type"),
        values.get("contract_or_work_item"),
    ]
    detail_line = " · ".join(safe(value) for value in details if value not in (None, ""))
    versions = profile.get("versions") or {}
    version_line = " · ".join(f"{safe(key)} {safe(value)}" for key, value in versions.items()) or "판본 확인 필요"
    return (
        '<div class="profile-card">'
        f'<span class="profile-role">{safe(heading)}</span>'
        f'<h3>{safe(profile.get("display_label") or profile.get("name"))}</h3>'
        f'<p>{detail_line or "적용 조건 확인 필요"}</p>'
        f'<small>{safe(caption)}<br>{version_line}</small>'
        '</div>'
    )


def quick_comparison_summary(result: dict[str, Any], analyzer_id: str) -> dict[str, Any]:
    """Translate an internal analyzer result into a worker-facing yes/no comparison."""
    differences = result.get("differences") or []
    related = [
        difference for difference in differences
        if analyzer_id in (difference.get("analyzer_contributions") or [])
    ]
    changed = [difference for difference in related if difference.get("change_kind") != "SAME"]
    values = result.get("analyzer_states") or []
    if isinstance(values, dict):
        raw_state = values.get(analyzer_id, {})
        state = raw_state if isinstance(raw_state, dict) else {"status": raw_state}
    else:
        state = next(
            (item for item in values if isinstance(item, dict) and item.get("analyzer_id") == analyzer_id),
            {},
        )
    errors = state.get("errors") or []
    if errors or state.get("status") == "ERROR":
        status = "확인 필요"
    elif changed:
        status = f"변경 {len(changed)}건"
    elif related:
        status = "동일"
    else:
        status = "비교 대상 없음"
    return {"status": status, "related": related, "changed": changed, "errors": errors}


def quick_comparison_line(
    difference: dict[str, Any],
    obj: dict[str, Any] | None = None,
    scope: dict[str, Any] | None = None,
) -> str:
    """One short path such as '기관실 / 파이프 / 검사 범위: 10% → 100%'."""
    topic = str(difference.get("field_or_topic") or "Difference")
    label = concise_topic_label(topic)
    context = obj or {}
    object_type = str(context.get("object_type") or "")
    object_name = OBJECT_TYPE_LABELS.get(object_type, object_type)
    object_id = str(context.get("tag") or context.get("object_id") or "")
    object_display = " ".join(filter(None, (object_name, object_id)))
    if normalized_topic(topic) == "inspection_extent":
        methods = (scope or {}).get("inspection_methods") or []
        method_display = "·".join(INSPECTION_METHOD_LABELS.get(str(method), str(method)) for method in methods)
        if method_display:
            label = f"{method_display} {label}"
    subject = " / ".join(filter(None, (
        str(context.get("location") or ""),
        object_display,
        label,
    )))
    kind = difference.get("change_kind")
    baseline_value = difference.get("baseline_value_or_requirement")
    target_value = difference.get("target_value_or_requirement")

    def compact(value: Any) -> str | None:
        if isinstance(value, (str, int, float, bool)) or value is None:
            rendered = display_value(value)
            return rendered if len(rendered) <= 55 else None
        if isinstance(value, dict) and "value" in value and "unit" in value:
            return display_value(value)
        return None

    baseline_text, target_text = compact(baseline_value), compact(target_value)
    if kind == "SAME":
        return f"{subject}: 동일" + (f" · {baseline_text}" if baseline_text and baseline_text != "미확인" else "")
    if kind == "NEW":
        return f"{subject}: 신규 추가" + (f" · {target_text}" if target_text else "")
    if kind == "REMOVED":
        return f"{subject}: 기존 요구 제거" + (f" · {baseline_text}" if baseline_text else "")
    if baseline_text and target_text:
        return f"{subject}: {baseline_text} → {target_text}"
    summary = display_value(difference.get("difference_summary"))
    if len(summary) > 100:
        summary = summary[:97].rstrip() + "…"
    return f"{subject}: {summary}"


def show_result(result: dict[str, Any], package: dict[str, Any], obj: dict[str, Any], scope: dict[str, Any], baseline: dict[str, Any], target: dict[str, Any], client: DemoClient) -> None:
    differences = result.get("differences") or []
    brief = result.get("worker_brief") or result.get("brief") or {}
    if isinstance(brief, str):
        brief = {"summary": brief}
    review_statuses = {"CONFLICT", "UNKNOWN", "CONDITIONAL", "HUMAN_REVIEW_REQUIRED"}
    review_differences = [
        difference for difference in differences
        if difference.get("human_review_reason") or difference.get("decision_status") in review_statuses
    ]
    changed_differences = [
        difference for difference in differences
        if difference.get("change_kind") != "SAME"
        and not (difference.get("human_review_reason") or difference.get("decision_status") in review_statuses)
    ]
    all_changes = [difference for difference in differences if difference.get("change_kind") != "SAME"]
    changed_or_review = [
        difference for difference in differences
        if difference.get("change_kind") != "SAME"
        or difference.get("human_review_reason")
        or difference.get("decision_status") in review_statuses
    ]
    nodes = result.get("retrieved_nodes") or result.get("retrieval_nodes") or result.get("evidence_nodes") or []
    requirements = result.get("requirements") or result.get("retrieved_requirements") or []

    st.markdown('<div class="step-label">05 / 분석 결과 · WORKER DIFFERENCE BRIEF</div>', unsafe_allow_html=True)
    st.subheader("평소와 무엇이 달라지는가")
    st.caption(f"※ {DRAFT_WARNING}")
    comparison_status = "변경 있음" if all_changes else "같음"
    review_status = f"검토 필요 {len(review_differences)}건" if review_differences else "추가 검토 없음"
    st.markdown(
        '<div class="result-overview"><span>전체 비교 결과</span>'
        f'<strong>{safe(comparison_status)}</strong><p>확정 변경 {len(changed_differences)}건 · {safe(review_status)}</p></div>',
        unsafe_allow_html=True,
    )
    if brief.get("summary"):
        if brief.get("llm_provider", "offline") != "offline":
            st.caption("LLM 보조 설명 · 비교 판정과 작업 행동은 검증된 근거와 규칙으로 생성한 아래 카드가 기준입니다.")
        st.info(display_value(brief["summary"]))
    if brief.get("generation_mode") or brief.get("llm_provider") or result.get("llm_mode"):
        st.caption(f"설명 생성: {brief.get('generation_mode') or brief.get('llm_provider') or result.get('llm_mode')}")

    st.subheader("초간단 비교 분석")
    st.caption("변경 건수 또는 동일 여부만 먼저 보여줍니다. 누르면 항목과 값의 변화만 한 줄로 확인할 수 있습니다.")
    for analyzer_id, label in QUICK_COMPARISONS:
        comparison = quick_comparison_summary(result, analyzer_id)
        with st.expander(f"{label} · {comparison['status']}", expanded=False):
            if comparison["changed"]:
                for difference in comparison["changed"]:
                    st.write(quick_comparison_line(difference, obj, scope))
            elif comparison["status"] == "동일":
                for difference in comparison["related"]:
                    st.write(quick_comparison_line(difference, obj, scope))
            elif comparison["status"] == "비교 대상 없음":
                st.write("현재 선택한 작업 부위에는 이 비교 항목이 없습니다.")
            else:
                st.write("분석 상태를 확인해야 합니다. 작업 조건을 확정하지 마세요.")

    st.subheader("구간별 변경 요약")
    st.caption("변경 항목을 누르면 간단 요약 뒤에 작업 전·중·후와 사용 근거가 포함된 상세 카드를 확인할 수 있습니다.")
    if not changed_differences:
        st.info("근거로 확정된 작업 변경은 없습니다. 아래 검토 필요 사항을 먼저 확인하세요.")
    for number, difference in enumerate(changed_differences, start=1):
        with st.expander(numbered_result_title(number, difference), expanded=False):
            st.markdown(
                '<div class="change-brief"><strong>한눈에 보는 변경</strong>'
                f'<p>{safe(difference.get("difference_summary"))}</p>'
                f'<p class="impact">작업자 영향 · {safe(difference.get("worker_impact"))}</p></div>',
                unsafe_allow_html=True,
            )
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
    st.subheader("검토가 필요한 사항")
    st.caption("확정된 변경과 별도로 다시 1번부터 표시합니다. Engineer/QA 확인 전에는 해당 조건으로 작업하지 않습니다.")
    reviews = result.get("reviews") or []
    if not reviews:
        try:
            reviews = [r for r in client.list_reviews() if r.get("run_id") == result.get("run_id")]
        except DemoClientError as exc:
            st.warning(str(exc))
    review_number = 1
    for difference in review_differences:
        with st.expander(numbered_result_title(review_number, difference, review=True), expanded=False):
            st.markdown(
                '<div class="change-brief review-brief"><strong>검토 요약</strong>'
                f'<p>{safe(difference.get("difference_summary"))}</p>'
                f'<p class="impact">검토 사유 · {safe(difference.get("human_review_reason") or "적용 조건 및 근거 확인")}</p></div>',
                unsafe_allow_html=True,
            )
            st.markdown(difference_card_html(difference), unsafe_allow_html=True)
        review_number += 1
    represented_review_ids = {
        difference.get("difference_id") for difference in review_differences if difference.get("difference_id")
    }
    extra_reviews = [review for review in reviews if not review.get("difference_id") or review.get("difference_id") not in represented_review_ids]
    for review in extra_reviews:
        with st.expander(f"{review_number}. 추가 적용 조건 검토", expanded=False):
            reason = review.get("reason") or review.get("human_review_reason") or review.get("reasons") or "적용 조건 및 근거 확인"
            st.markdown(
                '<div class="change-brief review-brief"><strong>검토 요약</strong>'
                f'<p>{safe(reason)}</p></div>',
                unsafe_allow_html=True,
            )
        review_number += 1
    if review_number == 1:
        st.info("현재 실행의 추가 검토 큐 항목이 없습니다. 이 초안은 현장 승인을 대체하지 않습니다.")

    st.subheader("전체 근거 및 판정 자료")
    st.caption("변경별 상세 근거는 위 항목 안에 표시됩니다. 아래에는 전체 판정과 검색 원문만 모았습니다.")
    with st.expander("전체 변경·검토 판정표", expanded=False):
        rows = [{"중요도": d.get("severity"), "Topic": topic_label(d.get("field_or_topic", "Difference")), "Baseline": display_value(d.get("baseline_value_or_requirement")), "Target": display_value(d.get("target_value_or_requirement")), "판정": d.get("decision_status"), "변경": d.get("change_kind")} for d in changed_or_review]
        st.dataframe(rows, hide_index=True, width="stretch")
        st.caption("SAME 항목은 제외하고 실제 변경 또는 검토 대상만 표시합니다.")
    if requirements:
        with st.expander(f"적용 요구사항 원문 카드 · {len(requirements)}개", expanded=False):
            st.json(requirements)
    with st.expander(f"검색된 원문 근거 상세 · {len(nodes)}개", expanded=False):
        for node in nodes:
            st.write(f"**근거 · {node.get('node_id', node.get('requirement_id', 'evidence'))} · score {node.get('score', '—')}**")
            st.write(node.get("text") or node.get("content") or "")
            st.json(node.get("metadata") or node)
            st.divider()
        if not nodes:
            st.caption("검색된 원문 근거가 없습니다. 근거 부족 항목은 검토 필요 사항을 확인하세요.")
    if brief.get("uncertainties") or reviews or result.get("warnings"):
        with st.expander("전체 검토 사유와 Queue 원문", expanded=False):
            if brief.get("uncertainties"):
                st.write(display_value(brief["uncertainties"]))
            if result.get("warnings"):
                st.write(display_value(result["warnings"]))
            st.json(reviews)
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
        st.markdown("### 분석 시작")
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
            package = candidates[0] if len(candidates) == 1 else st.selectbox("Integrated Work Package", candidates, format_func=lambda p: f"{p['work_package_id']} · {p['title']}", key=f"package_{marker}")
        st.success(f"{package['work_package_id']} · Revision {package['revision']}")
        st.caption(f"{len(package['ship_objects'])} Objects · {len(package['source_documents'])} Sources")
        st.divider()
        st.caption("입력 모드만 선택하세요. 비교 조건과 작업 부위는 본문에서 순서대로 확인합니다.")

    package_key = fingerprint(package)[:12]
    baseline_options = [p for p in profiles if p["profile_role"] == "BASELINE"]
    target_options = [p for p in profiles if p["profile_role"] == "TARGET"]
    if not baseline_options or not target_options:
        st.error("BASELINE과 TARGET 역할의 승인된 Profile이 모두 필요합니다.")
        st.stop()
    baseline_default = baseline_options[option_index(baseline_options, "profile_id", package["baseline_profile_id"])]
    target_default = target_options[option_index(target_options, "profile_id", package["target_profile_id"])]

    st.markdown('<div class="step-label">01 / 비교 조건</div>', unsafe_allow_html=True)
    st.subheader("기존 적용 기준과 이번 프로젝트 기준")
    profile_override = st.toggle("고급 설정 · Profile 직접 변경", value=False, key=f"profile_override_{package_key}")
    if profile_override:
        left_select, right_select = st.columns(2)
        with left_select:
            baseline = st.selectbox("Baseline Engineering Profile", baseline_options, index=option_index(baseline_options, "profile_id", package["baseline_profile_id"]), format_func=lambda p: p["display_label"], key=f"baseline_{package_key}")
        with right_select:
            target = st.selectbox("Target Engineering Profile", target_options, index=option_index(target_options, "profile_id", package["target_profile_id"]), format_func=lambda p: p["display_label"], key=f"target_{package_key}")
    else:
        baseline, target = baseline_default, target_default
    left_profile, arrow, right_profile = st.columns([1, .12, 1])
    with left_profile:
        st.markdown(profile_card(baseline, "BASELINE · 기존 적용 작업 기준", "승인된 기존 Yard / Company / Project 기준"), unsafe_allow_html=True)
    with arrow:
        st.markdown('<div class="profile-arrow">→</div>', unsafe_allow_html=True)
    with right_profile:
        st.markdown(profile_card(target, "TARGET · 이번 프로젝트 적용 기준", "선종·연료·Flag·Class·Customer·계약 조건", package["project_context"]), unsafe_allow_html=True)
    st.caption("국가나 회사명만으로 규정을 확정하지 않습니다. 저장된 Profile과 Project Context의 적용 조건·판본을 함께 확인합니다.")

    st.markdown('<div class="step-label">02 / 설계 · 작업 패키지</div>', unsafe_allow_html=True)
    st.subheader("이번 분석에 사용할 통합 설계 기준")
    wp1, wp2, wp3 = st.columns(3)
    wp1.metric("Work Package", package["work_package_id"])
    wp2.metric("Revision", package["revision"])
    wp3.metric("Source documents", len(package["source_documents"]))
    with st.expander("P&ID · Isometric · WPS · BOM 출처 확인", expanded=False):
        st.dataframe(package["source_documents"], hide_index=True, width="stretch")
        st.caption("문서는 개별 선택하지 않습니다. 통합된 Work Package의 revision과 provenance를 기준으로 함께 검증합니다.")

    st.markdown('<div class="step-label">03 / 작업 부위</div>', unsafe_allow_html=True)
    st.subheader("어디에서 어떤 작업을 비교할지 선택")
    objects = package["ship_objects"]
    object_col, scope_col = st.columns(2)
    with object_col:
        obj = st.selectbox("작업 부위 · Current Object", objects, index=option_index(objects, "object_id", "WELD-301" if scenario.startswith("A") else "PIPE-101"), format_func=lambda item: f"{item['object_id']} · {item['object_type']} · {item['location']}", key=f"object_{package_key}")
    scopes = [s for s in package["object_work_scopes"] if obj["object_id"] in s["object_ids"] and s["work_scope_id"] in obj["work_scope_ids"]]
    if not scopes:
        st.error("선택 Object에 연결된 ObjectWorkScope가 없습니다.")
        st.stop()
    with scope_col:
        if len(scopes) == 1:
            scope = scopes[0]
            st.text_input("작업 종류 · Object Work Scope", value=f"{scope['work_scope_id']} · {scope['task_name']}", disabled=True, key=f"scope_display_{package_key}_{obj['object_id']}")
        else:
            scope = st.selectbox("작업 종류 · Object Work Scope", scopes, format_func=lambda item: f"{item['work_scope_id']} · {item['task_name']}", key=f"scope_{package_key}_{obj['object_id']}")
    object_summary, scope_summary = st.columns(2)
    with object_summary:
        st.markdown(f'<div class="context-tile"><strong>Current Object</strong><p><b>{safe(obj["object_id"])}</b> · {safe(obj["object_type"])}<br>{safe(obj["location"])} · {safe(obj["material"])}</p></div>', unsafe_allow_html=True)
    with scope_summary:
        st.markdown(f'<div class="context-tile"><strong>Object Work Scope</strong><p><b>{safe(scope["task_name"])}</b><br>{safe(scope["task_type"])} · WPS {safe(scope.get("wps_id"))}</p></div>', unsafe_allow_html=True)
    show_context_details(package, obj, scope, baseline, target)

    st.markdown('<div class="step-label">04 / 차이 분석</div>', unsafe_allow_html=True)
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
