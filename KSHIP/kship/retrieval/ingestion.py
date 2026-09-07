"""Local corpus ingestion. PDF parsing is optional and never silently approves evidence."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from llama_index.core import Document


class DocumentIngestor:
    def __init__(self, prefer_docling: bool = False):
        self.prefer_docling = prefer_docling
        self.warnings: list[str] = []

    def read(self, path: Path | str, metadata: dict[str, Any] | None = None) -> list[Document]:
        path = Path(path)
        meta = dict(metadata or {})
        meta.update({"corpus_path": str(path), "checksum": hashlib.sha256(path.read_bytes()).hexdigest()})
        meta.setdefault("source_document", path.stem)
        meta.setdefault("source_type", "UNVERIFIED")
        meta.setdefault("source_page", "UNVERIFIED")
        suffix = path.suffix.casefold()
        if suffix == ".pdf":
            return self._pdf(path, meta)
        if suffix not in {".md", ".txt", ".json"}:
            raise ValueError(f"Unsupported corpus format: {suffix}")
        text = path.read_text(encoding="utf-8-sig")
        if suffix == ".json":
            payload = json.loads(text)
            text = payload.get("text", json.dumps(payload, ensure_ascii=False, indent=2)) if isinstance(payload, dict) else json.dumps(payload, ensure_ascii=False, indent=2)
        meta.setdefault("parsing_method", "local_utf8")
        return [self._document(text, meta, path.name)]

    @staticmethod
    def _document(text: str, meta: dict[str, Any], identity: str) -> Document:
        # Keep citation metadata retrievable without allowing it to dominate vector ranking.
        excluded = [key for key in meta if key not in {"title", "topic", "fuel", "object_types"}]
        doc_id = hashlib.sha256((identity + json.dumps(meta, sort_keys=True, default=str)).encode()).hexdigest()
        return Document(text=text, metadata=meta, id_=doc_id,
                        excluded_embed_metadata_keys=excluded, excluded_llm_metadata_keys=[])

    def _pdf(self, path: Path, metadata: dict[str, Any]) -> list[Document]:
        if self.prefer_docling:
            try:
                from docling.document_converter import DocumentConverter
                converted = DocumentConverter().convert(str(path)).document
                text = converted.export_to_markdown()
                if not text.strip():
                    raise ValueError("Docling produced empty text")
                # The consolidated markdown has no reliable page-to-chunk mapping here.
                meta = {**metadata, "parsing_method": "docling", "source_page": "UNVERIFIED"}
                self.warnings.append(f"{path.name}: Docling output requires page/clause verification")
                return [self._document(text, meta, path.name)]
            except Exception as exc:
                self.warnings.append(f"{path.name}: Docling unavailable/failed ({type(exc).__name__}); pypdf fallback")
        from pypdf import PdfReader
        reader = PdfReader(str(path))
        documents = []
        for number, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            if not text.strip():
                self.warnings.append(f"{path.name} PDF page {number}: no text; OCR/review required")
                continue
            meta = {**metadata, "parsing_method": "pypdf", "source_page": f"PDF page {number}"}
            documents.append(self._document(text, meta, f"{path.name}:{number}"))
        return documents
