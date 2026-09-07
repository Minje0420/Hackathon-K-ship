from datetime import date
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest
from llama_index.core import Document, VectorStoreIndex

from kship.retrieval import DocumentIngestor, RetrievalService
from kship.retrieval.embeddings import OfflineConceptEmbedding


def make_corpus(root: Path):
    docs = root / "data/documents/demo_mock"
    reqs = root / "data/requirements"
    docs.mkdir(parents=True)
    reqs.mkdir(parents=True)
    cards = []
    for rid, profile, obj, fuel, topic, content in [
        ("R-WELD", "NAVY", "WELD", "Diesel", "preheat", "용접 WPS preheat 예열 65 C를 작업 전에 확인한다."),
        ("R-GAS", "AMMONIA", "DETECTOR", "Ammonia", "detection", "암모니아 ammonia detector 검지기 시험 승인 기록."),
    ]:
        (docs / f"{rid}.md").write_text(f"# DEMO_MOCK {rid}\n\n## 3.1\n{content}", encoding="utf-8")
        cards.append(dict(requirement_id=rid, title=topic, applicable_context={"fuel":fuel},
            object_types=[obj], condition="DEMO ONLY", requirement_text=content,
            worker_action="승인 절차 확인", inspection_or_evidence="검사기록", safety_or_ppe="SOP 확인",
            source_document=rid, source_url=f"data/documents/demo_mock/{rid}.md", source_clause="3.1",
            source_page="1", version="DEMO-R1", effective_date="2026-01-01", source_type="DEMO_MOCK",
            extraction_method="MANUAL_DEMO", review_status="VERIFIED", profile_ids=[profile],topic=topic))
    (reqs / "demo.json").write_text(json.dumps(cards, ensure_ascii=False), encoding="utf-8")
    return root


def test_real_llamaindex_retrieval_returns_source_metadata(tmp_path):
    service = RetrievalService(make_corpus(tmp_path))
    manifest = service.build_index()
    assert isinstance(service.index, VectorStoreIndex)
    assert manifest["nodes"] >= 2
    result = service.retrieve("예열 preheat WPS", profile_id="NAVY", object_type="WELD")
    assert not result.missing_evidence
    assert [card.requirement_id for card in result.requirement_cards] == ["R-WELD"]
    meta = result.nodes[0].metadata
    assert meta["source_document"] == "R-WELD"
    assert meta["source_clause"] == "3.1"
    assert meta["version"] == "DEMO-R1"
    assert meta["source_page"] == "1"
    assert len(meta["checksum"]) == 64
    assert "SOURCE DOCUMENT" in result.nodes[0].text


def test_metadata_prefilter_removes_wrong_profile_object_and_fuel(tmp_path):
    service = RetrievalService(make_corpus(tmp_path))
    result = service.retrieve("WPS preheat", profile_id="AMMONIA", object_type="DETECTOR", fuel="Ammonia")
    assert [card.requirement_id for card in result.requirement_cards] == ["R-GAS"]
    wrong = service.retrieve("preheat", profile_id="NAVY", object_type="DETECTOR")
    assert wrong.nodes == []
    assert wrong.missing_evidence
    wrong_fuel = service.retrieve("preheat", profile_id="NAVY", fuel="Ammonia")
    assert wrong_fuel.missing_evidence


def test_effective_date_filter_excludes_future_evidence(tmp_path):
    service = RetrievalService(make_corpus(tmp_path))
    result = service.retrieve("preheat", reference_date=date(2025,12,31))
    assert result.nodes == [] and result.missing_evidence


def test_missing_source_card_cannot_be_retrieved(tmp_path):
    root = make_corpus(tmp_path)
    (root / "data/documents/demo_mock/R-WELD.md").unlink()
    result = RetrievalService(root).retrieve("preheat", profile_id="NAVY")
    assert result.missing_evidence
    assert any("source summary missing" in warning for warning in result.warnings)


def test_stale_card_cannot_supply_text_removed_from_source(tmp_path):
    root = make_corpus(tmp_path)
    (root / "data/documents/demo_mock/R-WELD.md").write_text("WPS source changed: no confirmed preheat requirement", encoding="utf-8")
    result = RetrievalService(root).retrieve("preheat", profile_id="NAVY")
    assert result.missing_evidence
    assert all(node.requirement_id != "R-WELD" for node in result.nodes)
    assert any("SOURCE_CONTENT_MISMATCH" in warning for warning in result.warnings)


@pytest.mark.parametrize("extension", ["md", "txt", "json"])
def test_ingestion_formats_preserve_metadata(tmp_path, extension):
    path = tmp_path / ("source." + extension)
    text = "WPS 예열 source text"
    path.write_text(json.dumps({"text":text}) if extension == "json" else text, encoding="utf-8")
    docs = DocumentIngestor().read(path, {"source_clause":"3.1", "version":"DEMO-R1"})
    assert isinstance(docs[0], Document)
    assert docs[0].text == text
    assert docs[0].metadata["source_clause"] == "3.1"


def test_docling_failure_falls_back_to_pypdf_without_network(tmp_path, monkeypatch):
    from pypdf import PdfWriter
    path = tmp_path / "blank.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    with path.open("wb") as file:
        writer.write(file)
    class BrokenConverter:
        def convert(self, path):
            raise RuntimeError("simulated parser failure")
    monkeypatch.setitem(sys.modules, "docling.document_converter", SimpleNamespace(DocumentConverter=BrokenConverter))
    parser = DocumentIngestor(prefer_docling=True)
    assert parser.read(path) == []
    assert any("pypdf fallback" in warning for warning in parser.warnings)
    assert any("OCR/review required" in warning for warning in parser.warnings)


def test_offline_embedding_reproducible_and_bilingual_concepts():
    emb = OfflineConceptEmbedding()
    assert emb.get_text_embedding("preheat") == emb.get_text_embedding("preheat")
    english = emb.get_text_embedding("preheat")
    korean = emb.get_text_embedding("예열")
    unrelated = emb.get_text_embedding("xyzzy")
    dot = lambda left, right: sum(a*b for a,b in zip(left,right))
    assert dot(english,korean) > dot(english,unrelated)


def test_public_cards_keep_applicability_conditional():
    root = Path(__file__).resolve().parents[1]
    from kship.models import RequirementCard
    payload = json.loads((root / "data/requirements/public_primary.json").read_text(encoding="utf-8"))
    assert len(payload) >= 7
    for record in payload:
        card = RequirementCard.model_validate(record)
        assert card.source_type.value == "PUBLIC_PRIMARY"
        assert card.review_status == "CONDITIONAL"
        assert not card.applicable_context["applicability_confirmed"]
        assert card.source_clause and card.source_page and card.version
        assert card.effective_date is None  # publication is not project adoption
