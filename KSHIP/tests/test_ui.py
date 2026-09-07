"""Behavioral UI checks, including actual Streamlit scenario interactions."""

from __future__ import annotations

import copy
from pathlib import Path
import shutil

import pytest

from kship.ui.components import CARD_SECTION_ORDER, DRAFT_WARNING, difference_card_html, fingerprint, source_html


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_difference_cards_keep_all_required_sections_in_order_and_escape_sources():
    difference = {
        "difference_id": "d1", "severity": "RED", "field_or_topic": "PREHEAT", "decision_status": "CHANGED_REQUIREMENT",
        "baseline_value_or_requirement": "40 °C", "target_value_or_requirement": "65 °C", "difference_summary": "25 °C 상승",
        "why_it_matters": "승인된 시연 WPS 조건", "before_during_after_actions": {"before": ["확인"], "during": ["유지"], "after": ["기록"]},
        "source_citations": [{"source_document": "<script>alert(1)</script>", "source_url": "javascript:alert(1)", "source_clause": "§4", "source_page": "2", "version": "Rev 1", "source_type": "DEMO_MOCK"}],
    }
    rendered = difference_card_html(difference)
    offsets = [rendered.index(f"<h4>{section}") for section in CARD_SECTION_ORDER]
    assert offsets == sorted(offsets)
    assert "<script>" not in rendered
    assert 'href="javascript:' not in rendered
    assert "&lt;script&gt;" in rendered
    assert "Engineer / QA 승인 또는 Hold Point 확인 필요" in rendered
    for value in ["source_clause", "source_page", "version", "DEMO_MOCK"]:
        assert value in rendered


def test_fingerprint_invalidates_same_id_uploaded_content_and_profile_changes():
    selection = {"work_package_id": "WP-A", "object_id": "WELD-301", "baseline": "BASE-A", "target": "TARGET-A", "source": {"revision": "1", "material": "steel"}}
    original = fingerprint(selection)
    modified = copy.deepcopy(selection)
    modified["source"]["material"] = "copper"
    assert fingerprint(modified) != original
    modified = copy.deepcopy(selection)
    modified["target"] = "TARGET-B"
    assert fingerprint(modified) != original
    assert fingerprint(dict(reversed(list(selection.items())))) == original


def test_source_links_keep_full_metadata_and_only_safe_web_schemes():
    rendered = source_html({"source_document": "Official", "source_url": "https://example.gov/doc", "effective_date": "2026-01-01", "review_status": "UNVERIFIED", "extraction_method": "summary"})
    assert 'href="https://example.gov/doc"' in rendered
    assert "effective_date" in rendered and "UNVERIFIED" in rendered and "extraction_method" in rendered


@pytest.fixture
def isolated_ui_data(tmp_path, monkeypatch):
    data = tmp_path / "data"
    shutil.copytree(PROJECT_ROOT / "data", data, ignore=shutil.ignore_patterns("runs", "index"))
    monkeypatch.setenv("KSHIP_DATA_DIR", str(data))
    monkeypatch.delenv("KSHIP_API_URL", raising=False)
    monkeypatch.setenv("KSHIP_LLM_PROVIDER", "offline")
    from kship.ui.app import get_client

    get_client.clear()
    yield data
    get_client.clear()


def test_streamlit_scenario_a_and_b_complete_and_selection_invalidates_result(isolated_ui_data):
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_file(str(PROJECT_ROOT / "kship" / "ui" / "app.py"), default_timeout=90).run()
    assert not app.exception, [e.message for e in app.exception]
    assert app.radio(key="scenario").value.startswith("A")
    app.button(key="analyze").click().run(timeout=90)
    assert not app.exception, [e.message for e in app.exception]
    result_a = app.session_state["result"]
    assert result_a["differences"]
    assert any(DRAFT_WARNING in warning.value for warning in app.warning)
    app.radio(key="scenario").set_value("B · LNG → Ammonia").run()
    assert not app.exception, [e.message for e in app.exception]
    assert "result" not in app.session_state
    app.button(key="analyze").click().run(timeout=90)
    assert not app.exception, [e.message for e in app.exception]
    result_b = app.session_state["result"]
    assert result_b["differences"]
    assert result_b["run_id"] != result_a["run_id"]


def test_ui_explains_api_connection_failure(monkeypatch):
    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("KSHIP_API_URL", "http://127.0.0.1:1")
    app = AppTest.from_file(str(PROJECT_ROOT / "kship" / "ui" / "app.py"), default_timeout=20).run()
    assert not app.exception
    assert any("API" in error.value for error in app.error)
