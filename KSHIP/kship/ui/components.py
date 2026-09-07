"""Pure, safely escaped render helpers shared by the UI and its tests."""

from __future__ import annotations

import hashlib
import html
import json
from enum import Enum
from typing import Any
from urllib.parse import urlparse


CARD_SECTION_ORDER = (
    "Baseline", "Target", "Difference", "Why", "Before", "During", "After", "Evidence"
)
DRAFT_WARNING = "근거 기반 사전 작업 Difference Brief 초안 · 현장 승인 문서가 아닙니다."
SEVERITY_COLORS = {"RED": "#e45b5b", "YELLOW": "#c58d19", "BLUE": "#4f86cb", "GREEN": "#369176"}
TOPIC_LABELS = {
    "preheat_temperature": "예열온도", "inspection_extent": "Inspection Extent(검사 범위)", "hold_points": "Hold Point와 승인 단계",
    "qa_records": "검사·QA 증빙", "wps_applicability": "용접 방식·WPS 적용성", "material_grade": "재료 식별자",
    "contract_applicability": "계약 적용 여부", "cmmc_contract_review": "CMMC 계약 조건 확인",
    "process_control_procedure": "공정관리 절차", "quality_management": "품질관리 체계",
    "technical_data_handling_review": "기술자료 취급 조건", "welding_qualification_review": "용접 자격 적용 조건",
    "nominal_pipe_size": "배관 호칭 크기", "nominal_size": "배관 호칭 크기", "pipe_schedule": "배관 Schedule",
    "material_compatibility": "재료 적합성", "toxic_gas_detection": "독성 가스 감지",
    "gas_free": "Gas-free 절차", "ppe": "보호구(PPE)", "secondary_containment": "이중 격리·누출 방지",
    "secondary_enclosure_review": "이중 외피 적용 조건", "toxic_detection_review": "독성 가스 감지 적용 조건",
    "TEAM_HANDOVER_CHECKLIST_IDEA": "작업 인계 체크리스트",
}


def normalized_topic(topic: str) -> str:
    return topic.removeprefix("external_review:").strip().lower().replace("-", "_").replace(" ", "_")


def topic_label(topic: str) -> str:
    normalized = normalized_topic(topic)
    return TOPIC_LABELS.get(normalized, topic)


def concise_topic_label(topic: str) -> str:
    """Human-facing label for the numbered, collapsible result outline."""
    normalized = normalized_topic(topic)
    return TOPIC_LABELS.get(normalized, normalized.replace("_", " ").strip().title())


def numbered_result_title(number: int, difference: dict[str, Any], review: bool = False) -> str:
    label = concise_topic_label(str(difference.get("field_or_topic") or "Difference"))
    if review:
        suffix = "검토"
    else:
        suffix = {"NEW": "추가", "REMOVED": "제거", "CHANGED": "변화"}.get(
            str(difference.get("change_kind")), "변화"
        )
    return f"{number}. {label} {suffix}"


def plain(value: Any) -> Any:
    """Convert service models to transport-safe data without dropping fields."""
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    return value


def display_value(value: Any) -> str:
    value = plain(value)
    if value is None or value == "" or value == [] or value == {}:
        return "미확인"
    if isinstance(value, dict):
        if "value" in value and "unit" in value:
            unit = {"degC": "°C", "degree_Celsius": "°C", "degF": "°F", "percent": "%"}.get(value["unit"], value["unit"])
            separator = "" if unit == "%" else " "
            return f"{value['value']}{separator}{unit}"
        return " · ".join(f"{k}: {display_value(v)}" for k, v in value.items())
    if isinstance(value, list):
        return " / ".join(display_value(v) for v in value)
    return str(value)


def fingerprint(request: dict[str, Any]) -> str:
    """Any change to source JSON or selections invalidates an earlier result."""
    encoded = json.dumps(plain(request), ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def safe(value: Any) -> str:
    return html.escape(display_value(value), quote=True)


def action_list(actions: Any) -> str:
    if not actions:
        return '<p class="muted">추가 행동 없음 / 적용 조건 확인</p>'
    if isinstance(actions, str):
        actions = [actions]
    return "<ul>" + "".join(f"<li>{safe(action)}</li>" for action in actions) + "</ul>"


def source_html(citation: dict[str, Any]) -> str:
    """Display all citation metadata; do not turn arbitrary schemes into links."""
    citation = plain(citation)
    title = citation.get("source_document") or citation.get("title") or citation.get("document_id") or "근거 문서"
    if isinstance(title, dict):
        title = title.get("title") or title.get("document_id") or display_value(title)
    url = citation.get("source_url") or citation.get("source_uri") or ""
    heading = safe(title)
    if isinstance(url, str) and urlparse(url).scheme in {"https", "http"}:
        heading = f'<a href="{html.escape(url, quote=True)}" target="_blank" rel="noopener noreferrer">{heading} ↗</a>'
    # Keep every field visible, including IDs, verification status and extraction method.
    rows = "".join(
        f'<div class="source-row"><span>{safe(key)}</span><span>{safe(value)}</span></div>'
        for key, value in citation.items()
    )
    return f'<div class="source"><strong>{heading}</strong>{rows}</div>'


def difference_card_html(difference: dict[str, Any]) -> str:
    d = plain(difference)
    severity = d.get("severity", "YELLOW")
    color = SEVERITY_COLORS.get(severity, SEVERITY_COLORS["YELLOW"])
    actions = d.get("before_during_after_actions") or {}
    evidence = d.get("source_citations") or []
    why_sources = "<br>".join(
        f"{safe(c.get('source_document'))} · clause {safe(c.get('source_clause'))} · page {safe(c.get('source_page'))} · version {safe(c.get('version'))}"
        for c in evidence if isinstance(c, dict)
    )
    evidence_html = "".join(source_html(c) if isinstance(c, dict) else f"<p>{safe(c)}</p>" for c in evidence)
    if not evidence_html:
        evidence_html = '<p class="review-note">확인된 출처 없음 · Engineer Review 필요</p>'
    review = ""
    if severity == "RED":
        review += '<p class="review-note">Engineer / QA 승인 또는 Hold Point 확인 필요</p>'
    if d.get("human_review_reason"):
        review += f'<p class="review-note">검토 사유: {safe(d["human_review_reason"])}</p>'
    return f"""
    <article class="difference-card" style="--severity:{color}">
      <div class="card-top"><span class="severity">{safe(severity)}</span>
        <span>{safe(d.get('decision_status'))} · {safe(d.get('change_kind'))}</span></div>
      <h3>{safe(topic_label(d.get('field_or_topic') or d.get('difference_id') or 'Difference'))}</h3>
      <div class="comparison-pair">
        <section><h4>Baseline <small>기존 적용 기준</small></h4><p>{safe(d.get('baseline_value_or_requirement'))}</p></section>
        <section><h4>Target <small>이번 프로젝트 기준</small></h4><p>{safe(d.get('target_value_or_requirement'))}</p></section>
      </div>
      <section class="card-section"><h4>Difference <small>달라지는 점</small></h4><p>{safe(d.get('difference_summary'))}</p></section>
      <section class="card-section"><h4>Why <small>작업에 중요한 이유</small></h4><p>{safe(d.get('why_it_matters'))}</p>
        <p class="muted">{why_sources or '근거 metadata 미확인 · Engineer Review 필요'}</p></section>
      <div class="action-grid">
        <section><h4>Before <small>작업 전</small></h4>{action_list(actions.get('before'))}</section>
        <section><h4>During <small>작업 중</small></h4>{action_list(actions.get('during'))}</section>
        <section><h4>After <small>작업 후</small></h4>{action_list(actions.get('after'))}</section>
      </div>
      <section class="card-section"><h4>Evidence <small>근거와 필요한 증빙</small></h4>
        <p>요구 증빙: {safe(d.get('required_evidence'))}</p>{evidence_html}</section>
      {review}
      <div class="card-footer">Confidence {safe(d.get('confidence'))} · Object {safe(d.get('object_id'))} · Scope {safe(d.get('work_scope_id'))}</div>
    </article>"""


CSS = """
<style>
:root { --ink:#162d46; --muted:#617187; --line:#dfe7ef; --teal:#087c83; }
html, body, [class*="css"], .stApp { font-family: 'Noto Sans KR', 'Malgun Gothic', sans-serif; }
.stApp { background: #f5f7fa; color:var(--ink); }
.block-container { max-width: 1320px; padding-top: 2.1rem; padding-bottom:4rem; }
[data-testid="stSidebar"] { background:#ecf1f6; border-right:1px solid var(--line); }
[data-testid="stMetric"] { background:white; border:1px solid var(--line); border-radius:12px; padding:14px 18px; }
[data-testid="stMetricLabel"] { color:var(--muted); }
.hero { padding:26px 30px; background:linear-gradient(115deg,#10283f,#174867); border-radius:18px; color:white; margin-bottom:18px; }
.hero .eyebrow { letter-spacing:.17em; text-transform:uppercase; font-size:12px; color:#8fe0d5; margin-bottom:6px; }
.hero h1 { font-size:32px; margin:0 0 8px; font-weight:700; color:white; padding:0; }
.hero p { color:#dae6f0; margin:0; font-size:15px; line-height:1.7; }
.hero .tagline { font-size:12px; color:#abc3d7; margin-top:12px; }
.step-label { font-size:12px; letter-spacing:.09em; color:var(--teal); font-weight:700; margin-top:20px; }
.context-tile { background:white; border:1px solid var(--line); padding:18px; border-radius:12px; margin:8px 0 16px; min-height:100px; }
.context-tile strong { display:block; font-size:13px; color:var(--muted); margin-bottom:8px; }
.context-tile p { margin:0; line-height:1.7; }
.profile-card { background:white; border:1px solid var(--line); border-top:4px solid var(--teal); border-radius:14px; padding:20px 22px; min-height:165px; }
.profile-card .profile-role { color:var(--teal); font-size:11px; letter-spacing:.08em; font-weight:700; }
.profile-card h3 { color:var(--ink); font-size:18px; margin:9px 0 12px; padding:0; }
.profile-card p { color:var(--ink); font-size:13px; line-height:1.7; margin:0 0 12px; }
.profile-card small { color:var(--muted); line-height:1.7; }
.profile-arrow { display:flex; align-items:center; justify-content:center; min-height:165px; color:var(--teal); font-size:28px; font-weight:700; }
.result-overview { background:white; border:1px solid var(--line); border-left:5px solid var(--teal); border-radius:12px; padding:16px 20px; margin:12px 0 14px; }
.result-overview span { display:block; color:var(--muted); font-size:12px; margin-bottom:4px; }
.result-overview strong { color:var(--ink); font-size:22px; }
.result-overview p { color:var(--muted); font-size:13px; margin:5px 0 0; }
.change-brief { background:#edf7f5; border:1px solid #d4e9e5; border-radius:10px; padding:14px 16px; margin:2px 0 14px; }
.change-brief strong { display:block; color:var(--teal); font-size:12px; margin-bottom:6px; }
.change-brief p { margin:0; color:var(--ink); font-size:14px; line-height:1.7; }
.change-brief .impact { color:var(--muted); margin-top:5px; }
.review-brief { background:#fff2ef; border-color:#f2d7d1; }
.review-brief strong { color:#a03931; }
.evidence-brief { background:#f7fafc; border:1px solid var(--line); border-radius:10px; padding:14px 16px; margin:2px 0 14px; }
.evidence-brief strong { display:block; color:var(--teal); font-size:12px; margin-bottom:7px; }
.evidence-brief p { color:var(--ink); font-size:13px; line-height:1.65; margin:3px 0; }
.difference-card { background:white; border:1px solid var(--line); border-left:5px solid var(--severity); border-radius:14px; padding:21px 24px; margin:16px 0 26px; box-shadow:0 3px 12px #152f4910; }
.card-top { display:flex; justify-content:space-between; align-items:center; gap:12px; font-size:12px; color:var(--muted); }
.severity { color:var(--severity); font-weight:700; letter-spacing:.1em; }
.difference-card h3 { font-size:19px; font-weight:700; margin:10px 0 18px; color:var(--ink); padding:0; }
.difference-card h4 { font-size:13px; color:var(--teal); margin:0 0 7px; padding:0; }
.difference-card h4 small { font-weight:400; margin-left:6px; color:var(--muted); }
.difference-card p, .difference-card li { font-size:14px; line-height:1.8; margin:0; overflow-wrap:anywhere; }
.comparison-pair { display:grid; grid-template-columns:1fr 1fr; gap:14px; }
.comparison-pair section { background:#f3f6f9; padding:14px; border-radius:8px; }
.comparison-pair section:last-child { background:#edf7f5; }
.card-section { margin-top:19px; }
.action-grid { display:grid; grid-template-columns:repeat(3,1fr); gap:18px; border-top:1px solid var(--line); border-bottom:1px solid var(--line); padding:18px 0; margin-top:18px; }
.action-grid ul { padding-left:18px; margin:0; }
.action-grid li + li { margin-top:5px; }
.source { background:#f7f9fb; border:1px solid #e8edf2; border-radius:8px; padding:12px 14px; margin-top:10px; font-size:12px; }
.source strong { display:block; margin-bottom:7px; }
.source a { color:#21677b; }
.source-row { display:grid; grid-template-columns:150px 1fr; gap:8px; font-size:11px; line-height:1.7; overflow-wrap:anywhere; }
.source-row > span:first-child { color:var(--muted); }
.review-note { margin-top:13px !important; color:#a03931; background:#fff2ef; padding:10px 12px; border-radius:8px; font-weight:600; }
.card-footer { margin-top:14px; padding-top:10px; border-top:1px solid var(--line); font-size:11px; color:var(--muted); }
.muted { color:var(--muted); }
.pipeline-strip { display:flex; flex-wrap:wrap; gap:7px; margin:10px 0 22px; }
.pipeline-strip span { background:#e8eff4; color:#536b80; font-size:11px; padding:7px 10px; border-radius:20px; }
@media(max-width:800px) { .comparison-pair,.action-grid {grid-template-columns:1fr;} .source-row {grid-template-columns:1fr;} .hero h1 {font-size:26px;} }
</style>
"""
