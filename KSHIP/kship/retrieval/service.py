"""Real LlamaIndex ingestion, metadata filtering and vector retrieval."""
from __future__ import annotations

import json
import os
import re
from datetime import date
from pathlib import Path
from threading import RLock
from typing import Any

from llama_index.core import VectorStoreIndex
from llama_index.core.indices.vector_store.retrievers import VectorIndexRetriever
from llama_index.core.node_parser import SentenceSplitter
from llama_index.core.vector_stores.types import FilterCondition, FilterOperator, MetadataFilter, MetadataFilters
from pydantic import BaseModel, Field

from kship.models import RequirementCard
from .embeddings import get_embedding
from .ingestion import DocumentIngestor


class RetrievalRequest(BaseModel):
    query: str = Field(min_length=1, max_length=4000)
    profile_id: str | None = None
    object_type: str | None = None
    fuel: str | None = None
    process: str | None = None
    material: str | None = None
    top_k: int = Field(default=8, ge=1, le=50)
    reference_date: date | None = None


class RetrievedEvidence(BaseModel):
    node_id: str
    requirement_id: str | None = None
    text: str
    score: float
    metadata: dict[str, Any]


class RetrievalResult(BaseModel):
    query: str
    nodes: list[RetrievedEvidence] = Field(default_factory=list)
    requirement_cards: list[RequirementCard] = Field(default_factory=list)
    missing_evidence: bool = True
    warnings: list[str] = Field(default_factory=list)
    engine: str = "llamaindex.VectorStoreIndex"
    embedding_mode: str = "offline-concept-hash"
    filters_applied: dict[str, Any] = Field(default_factory=dict)


def _strings(value: Any) -> list[str]:
    if value is None or value == "":
        return ["*"]
    return [str(x).casefold() for x in value] if isinstance(value, list) else [str(value).casefold()]


class RetrievalService:
    def __init__(self, root: Path | str | None = None):
        self.root = Path(root) if root else Path(__file__).resolve().parents[2]
        self.cards: dict[str, RequirementCard] = {}
        self.index: VectorStoreIndex | None = None
        self.nodes = []
        self.ingestor = DocumentIngestor(prefer_docling=os.getenv("KSHIP_PDF_PARSER", "pypdf") == "docling")
        self.embed_model = get_embedding()
        self._lock = RLock()
        self.warnings: list[str] = []

    def _metadata(self, card: RequirementCard) -> dict[str, Any]:
        data = card.model_dump(mode="json")
        context = data.get("applicable_context") or {}
        return {
            "requirement_id": card.requirement_id,
            "title": card.title,
            "profile_ids": _strings(data.get("profile_ids") or context.get("profile_ids")),
            "object_types": _strings(data.get("object_types")),
            "fuel": _strings(context.get("fuel") or context.get("fuels")),
            "process": _strings(data.get("process") or context.get("process")),
            "material": _strings(data.get("material") or context.get("material")),
            "topic": data.get("topic", "requirement"),
            "document_type": context.get("document_type", "REGULATION" if data["source_type"] == "PUBLIC_PRIMARY" else "SOP"),
            **{key: data.get(key) or "UNVERIFIED" for key in (
                "source_document", "source_url", "source_clause", "source_page", "version",
                "effective_date", "source_type", "extraction_method", "review_status")},
        }

    def _source_path(self, card: RequirementCard, files: list[Path]) -> Path | None:
        # Local source URLs are confined to the project, external URLs are never fetched.
        if not card.source_url.startswith(("http://", "https://")):
            candidate = (self.root / card.source_url).resolve()
            if candidate.is_relative_to(self.root.resolve()) and candidate.is_file():
                return candidate
        return next((p for p in files if p.stem == card.source_document), None)

    def build_index(self, persist: bool = False) -> dict[str, Any]:
        with self._lock:
            self.cards = {}
            self.warnings = []
            self.ingestor.warnings.clear()
            for path in sorted((self.root / "data" / "requirements").glob("*.json")):
                payload = json.loads(path.read_text(encoding="utf-8-sig"))
                records = payload if isinstance(payload, list) else payload.get("requirements", [payload])
                for record in records:
                    card = RequirementCard.model_validate(record)
                    if card.requirement_id in self.cards:
                        raise ValueError(f"Duplicate requirement ID: {card.requirement_id}")
                    self.cards[card.requirement_id] = card
            paths = sorted(p for p in (self.root / "data" / "documents").rglob("*") if p.suffix.casefold() in {".md", ".txt", ".json", ".pdf"})
            documents = []
            used: set[Path] = set()
            for card in self.cards.values():
                path = self._source_path(card, paths)
                if path is None:
                    self.warnings.append(f"{card.requirement_id}: local source summary missing; excluded")
                    continue
                meta = self._metadata(card)
                try:
                    ingested = self.ingestor.read(path, meta)
                    normalized_source = " ".join(" ".join(doc.text for doc in ingested).split())
                    normalized_claim = " ".join(card.requirement_text.split())
                    if not normalized_claim or normalized_claim not in normalized_source:
                        self.warnings.append(f"{card.requirement_id}: SOURCE_CONTENT_MISMATCH; card excluded")
                        continue
                    # Each card is an evidence anchor to a manually verified clause in
                    # the source. Source text itself is ingested, not invented by an LLM.
                    for doc in ingested:
                        doc.set_content(f"SOURCE DOCUMENT:\n{doc.text}")
                    documents.extend(ingested)
                    used.add(path)
                except Exception as exc:
                    self.warnings.append(f"{path.name}: ingestion failed ({type(exc).__name__}); excluded")
            for path in paths:
                if path in used or path.name.endswith(".metadata.json"):
                    continue
                try:
                    documents.extend(self.ingestor.read(path))
                except Exception as exc:
                    self.warnings.append(f"{path.name}: ingestion failed ({type(exc).__name__}); excluded")
            # A whitespace tokenizer avoids a first-run tokenizer network dependency.
            # SentenceSplitter still owns sentence/paragraph chunk boundaries.
            parser = SentenceSplitter(chunk_size=1600, chunk_overlap=100,
                tokenizer=lambda text: text.split(),
                chunking_tokenizer_fn=lambda text: re.split(r"(?<=[.!?。])(?=\s)", text))
            self.nodes = parser.get_nodes_from_documents(documents)
            self.index = VectorStoreIndex(self.nodes, embed_model=self.embed_model, show_progress=False)
            self.warnings.extend(self.ingestor.warnings)
            manifest = {"engine": "llamaindex.VectorStoreIndex", "embedding_model": self.embed_model.model_name,
                        "documents": len(documents), "nodes": len(self.nodes), "requirements": len(self.cards),
                        "warnings": self.warnings, "corpus_files": len(paths)}
            if persist:
                index_dir = self.root / "data" / "index"
                index_dir.mkdir(parents=True, exist_ok=True)
                self.index.storage_context.persist(persist_dir=str(index_dir))
                (index_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
            return manifest

    @staticmethod
    def _filters(values: dict[str, Any]) -> MetadataFilters | None:
        filters = []
        for key, value in values.items():
            if value is None:
                continue
            # Exact metadata prefilter is applied inside LlamaIndex SimpleVectorStore
            # before vector top-k selection. '*' means explicitly generic scope.
            filters.append(MetadataFilter(key=key,
                value=[str(getattr(value, "value", value)).casefold(), "*"],
                operator=FilterOperator.ANY))
        return MetadataFilters(condition=FilterCondition.AND, filters=filters) if filters else None

    def retrieve(self, query: str, profile_id: str | None = None, object_type: str | None = None,
                 fuel: str | None = None, process: str | None = None, material: str | None = None,
                 top_k: int = 8, reference_date: date | None = None) -> RetrievalResult:
        request = RetrievalRequest(query=query, profile_id=profile_id, object_type=object_type, fuel=fuel,
                                   process=process, material=material, top_k=top_k, reference_date=reference_date)
        with self._lock:
            if self.index is None:
                self.build_index()
            values = {"profile_ids": profile_id, "object_types": object_type, "fuel": fuel, "process": process, "material": material}
            candidates = [node.node_id for node in self.nodes if not reference_date or
                          node.metadata.get("effective_date", "UNVERIFIED") == "UNVERIFIED" or
                          str(node.metadata["effective_date"]) <= reference_date.isoformat()]
            if not candidates:
                return RetrievalResult(query=query, warnings=[*self.warnings, "No evidence eligible for selected date"], filters_applied=request.model_dump(mode="json", exclude={"query", "top_k"}, exclude_none=True))
            retriever = VectorIndexRetriever(index=self.index,
                similarity_top_k=min(max(top_k * 4, top_k), len(candidates)),
                filters=self._filters(values), node_ids=candidates)
            hits = retriever.retrieve(query)
            result_nodes: list[RetrievedEvidence] = []
            cards = []
            seen: set[str] = set()
            for hit in hits:
                rid = hit.node.metadata.get("requirement_id")
                identity = rid or hit.node.node_id
                if identity in seen:
                    continue
                seen.add(identity)
                result_nodes.append(RetrievedEvidence(node_id=hit.node.node_id, requirement_id=rid,
                    text=hit.node.get_content(), score=float(hit.score or 0.0), metadata=dict(hit.node.metadata)))
                if rid in self.cards:
                    cards.append(self.cards[rid])
                if len(result_nodes) >= top_k:
                    break
            mode = "offline-concept-hash" if self.embed_model.model_name == "kship-concept-hash-v1" else self.embed_model.model_name
            warnings = list(self.warnings)
            if mode == "offline-concept-hash":
                warnings.append("Offline retrieval uses deterministic concept hashing, not a trained semantic model; similarity is not engineering confidence.")
            return RetrievalResult(query=query, nodes=result_nodes, requirement_cards=cards,
                missing_evidence=not cards, warnings=warnings, embedding_mode=mode,
                filters_applied=request.model_dump(mode="json", exclude={"query", "top_k"}, exclude_none=True))
