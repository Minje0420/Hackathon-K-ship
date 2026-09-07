"""Small reproducible offline vectors and an optional genuine neural embedding adapter."""
from __future__ import annotations

import hashlib
import math
import os
import re
from collections import Counter

from llama_index.core.base.embeddings.base import BaseEmbedding


CONCEPTS = {
    "preheat": ("preheat", "예열", "temperature", "온도"),
    "welding": ("weld", "welding", "wps", "용접", "gtaw", "tig"),
    "inspection": ("inspection", "inspect", "ndt", "검사", "검측", "rt", "ut"),
    "record": ("record", "evidence", "기록", "증빙", "oqe", "qa"),
    "approval": ("approval", "approved", "hold", "승인", "보류", "pcp"),
    "ammonia": ("ammonia", "암모니아", "nh3", "toxic", "독성"),
    "detection": ("detection", "detector", "alarm", "검지", "감지", "경보"),
    "enclosure": ("enclosure", "double", "이중", "격납", "secondary"),
    "material": ("material", "grade", "재질", "재료", "compatibility"),
    "security": ("cui", "cmmc", "dfars", "itar", "보안", "security", "data"),
    "pipe": ("pipe", "piping", "배관", "파이프", "nps", "dn"),
}


class OfflineConceptEmbedding(BaseEmbedding):
    """Feature hashing with bilingual concept expansion; NOT a trained semantic model.

    Stable token vectors make an offline presentation reproducible. Concept expansion
    handles this tiny corpus' engineering synonyms, but cannot generalize like a neural
    embedding. Similarity is retrieval relevance, never engineering confidence.
    """

    model_name: str = "kship-concept-hash-v1"
    dimensions: int = 512

    def _vector(self, text: str) -> list[float]:
        normalized = text.casefold()
        tokens = re.findall(r"[\w]+", normalized)
        counts = Counter(tokens)
        for concept, terms in CONCEPTS.items():
            if any(term in normalized for term in terms):
                counts[f"concept:{concept}"] += 3
        vector = [0.0] * self.dimensions
        for token, count in counts.items():
            digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
            idx = int.from_bytes(digest[:4], "big") % self.dimensions
            sign = 1.0 if digest[4] % 2 else -1.0
            vector[idx] += sign * (1.0 + math.log(count))
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]

    def _get_query_embedding(self, query: str) -> list[float]:
        return self._vector(query)

    async def _aget_query_embedding(self, query: str) -> list[float]:
        return self._vector(query)

    def _get_text_embedding(self, text: str) -> list[float]:
        return self._vector(text)


def get_embedding() -> BaseEmbedding:
    mode = os.getenv("KSHIP_EMBEDDING_PROVIDER", "offline").casefold()
    if mode == "offline":
        return OfflineConceptEmbedding()
    if mode == "huggingface":
        try:
            from llama_index.embeddings.huggingface import HuggingFaceEmbedding
        except ImportError as exc:
            raise RuntimeError("Install KSHIP's semantic extra for HuggingFace embeddings") from exc
        return HuggingFaceEmbedding(model_name=os.getenv(
            "KSHIP_EMBEDDING_MODEL", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
        ))
    raise ValueError("KSHIP_EMBEDDING_PROVIDER must be offline or huggingface")
