"""Hybrid retriever: structured room filters, vector search, and BM25 boost.

The index is produced by `ai/src/rag/build_index.py`. This module only reads
artifacts under `INDEX_DIR`; it never rebuilds them at request time.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np

from ai.config import ROOT, Settings, load_settings
from ai.src.rag.embeddings import (
    CharNgramTfidfEmbeddingProvider,
    EmbeddingProvider,
    TfidfSvdEmbeddingProvider,
    try_sentence_transformer,
)


class IndexNotReady(RuntimeError):
    """Raised when the RAG index has not been built yet."""


ROOM_CODE_PATTERN = re.compile(r"\b([AB](?:[1-9]|1[0-2]))\b", re.IGNORECASE)
AC_PATTERN = re.compile(r"\b(ac|air conditioner|pendingin)\b", re.IGNORECASE)
NON_AC_PATTERN = re.compile(r"\b(non[- ]?ac|tanpa ac|tidak pakai ac)\b", re.IGNORECASE)
CHEAP_PATTERN = re.compile(r"\b(murah|termurah|ekonomis|budget)\b", re.IGNORECASE)
PRICE_PATTERN = re.compile(r"\b(harga|biaya|sewa|tarif|deposit|bayar)\b", re.IGNORECASE)
STATUS_PATTERN = re.compile(r"\b(kosong|tersedia|terisi|penuh|status|booking|survei)\b", re.IGNORECASE)
RULE_PATTERN = re.compile(r"\b(aturan|jam malam|tamu|deposit|hewan|merokok|masak|listrik|air)\b", re.IGNORECASE)
LOCATION_PATTERN = re.compile(r"\b(alamat|lokasi|jarak|kampus|peta|dimana|di mana)\b", re.IGNORECASE)


def _relative(path: Path) -> str:
    return str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)


def _json_default(value: Any) -> Any:
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        return float(value)
    if isinstance(value, np.ndarray):
        return value.tolist()
    raise TypeError(f"Tipe tidak bisa diserialisasi: {type(value)!r}")


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


@dataclass
class RetrievalHit:
    doc_id: str
    type: str
    title: str
    text: str
    score: float
    updated_at: str | None
    metadata: dict[str, Any]
    vector_score: float = 0.0
    lexical_score: float = 0.0
    structured_boost: float = 0.0

    def as_source(self) -> dict[str, Any]:
        return {
            "doc_id": self.doc_id,
            "type": self.type,
            "title": self.title,
            "score": round(float(self.score), 6),
            "updated_at": self.updated_at,
            "metadata": self.metadata,
        }

    def as_result(self) -> dict[str, Any]:
        return {
            "doc_id": self.doc_id,
            "type": self.type,
            "title": self.title,
            "text": self.text,
            "score": round(float(self.score), 6),
            "metadata": self.metadata,
        }


def _document_title(document: dict[str, Any]) -> str:
    metadata = document.get("metadata") or {}
    doc_id = str(document.get("doc_id", ""))
    if doc_id.startswith("room:"):
        return f"Kamar {doc_id.split(':', 1)[1]}"
    if doc_id.startswith("room_summary:"):
        return f"Ringkasan {doc_id.split(':', 1)[1].replace('_', ' ')}"
    if doc_id == "property:overview":
        return "Ikhtisar properti"
    if doc_id.startswith("faq:"):
        return str(metadata.get("question") or doc_id)
    if doc_id.startswith("policy:"):
        return f"Aturan {str(metadata.get('topic_label') or doc_id.split(':', 1)[1]).replace('_', ' ')}"
    if doc_id.startswith("static_profile:"):
        return "Profil terverifikasi Kost Umik Susi"
    if doc_id.startswith("static_faq:"):
        return str(metadata.get("question") or doc_id)
    if doc_id.startswith("market_insight:"):
        return str(metadata.get("title") or doc_id)
    return doc_id


def _reconstruct_provider(state: dict[str, Any]) -> EmbeddingProvider:
    provider_type = state.get("provider_type")
    if provider_type == TfidfSvdEmbeddingProvider.provider_type:
        return TfidfSvdEmbeddingProvider.from_state(state)
    if provider_type == CharNgramTfidfEmbeddingProvider.provider_type:
        return CharNgramTfidfEmbeddingProvider.from_state(state)
    if provider_type == "sentence_transformers":
        base_model = str(state.get("base_model") or "paraphrase-multilingual-MiniLM-L12-v2")
        provider, reason = try_sentence_transformer(base_model)
        if provider is None:
            raise IndexNotReady(
                f"Provider sentence-transformers tidak bisa dimuat ulang: {reason}"
            )
        return provider
    raise IndexNotReady(f"Provider embedding tidak dikenal: {provider_type!r}")


class Retriever:
    """Loads one persisted index and serves hybrid top-k retrieval."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or load_settings()
        self.index_dir = self.settings.index_dir
        self.manifest_path = self.index_dir / "index_manifest.json"
        self.manifest: dict[str, Any] = {}
        self.documents: list[dict[str, Any]] = []
        self._by_id: dict[str, dict[str, Any]] = {}
        self.provider: EmbeddingProvider | None = None
        self._vectors: np.ndarray | None = None
        self._faiss_index: Any = None
        self._bm25: Any = None
        self._loaded = False

    @property
    def is_ready(self) -> bool:
        return self._loaded

    @property
    def index_version(self) -> str | None:
        return self.manifest.get("index_version")

    @property
    def doc_count(self) -> int:
        return len(self.documents)

    def load(self) -> "Retriever":
        if self._loaded:
            return self
        if not self.manifest_path.exists():
            raise IndexNotReady(
                "Indeks RAG belum ada. Jalankan `python3 -m ai.src.rag.build_index`."
            )
        self.manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        documents_path = ROOT / str(self.manifest["documents_path"])
        if not documents_path.exists():
            raise IndexNotReady(f"File dokumen index tidak ditemukan: {_relative(documents_path)}")
        self.documents = [
            json.loads(line)
            for line in documents_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        self._by_id = {str(document["doc_id"]): document for document in self.documents}

        provider_path = ROOT / str(self.manifest["provider_path"])
        if not provider_path.exists():
            raise IndexNotReady(f"File provider embedding tidak ditemukan: {_relative(provider_path)}")
        state = joblib.load(provider_path)
        self.provider = _reconstruct_provider(state)

        vector_db = str(self.manifest.get("vector_db") or "faiss")
        index_path = ROOT / str(self.manifest["index_path"])
        if vector_db == "faiss":
            import faiss  # type: ignore

            self._faiss_index = faiss.read_index(str(index_path))
        elif vector_db == "numpy":
            payload = np.load(index_path)
            self._vectors = np.asarray(payload["embeddings"], dtype=np.float32)
        else:
            raise IndexNotReady(f"Vector DB tidak dikenal: {vector_db!r}")

        try:
            from rank_bm25 import BM25Okapi

            corpus_tokens = [_tokenize(str(document.get("text", ""))) for document in self.documents]
            self._bm25 = BM25Okapi(corpus_tokens)
        except Exception:  # noqa: BLE001 - lexical boost bersifat opsional
            self._bm25 = None

        self._loaded = True
        return self

    def _vector_scores(self, query: str) -> np.ndarray:
        if self.provider is None:
            raise IndexNotReady("Provider embedding belum dimuat.")
        query_vector = self.provider.encode([query], normalize_vectors=True)
        if self._faiss_index is not None:
            scores, indices = self._faiss_index.search(
                np.ascontiguousarray(query_vector, dtype=np.float32), len(self.documents)
            )
            dense = np.full(len(self.documents), -1.0, dtype=np.float32)
            for score, index in zip(scores[0], indices[0]):
                if index >= 0:
                    dense[int(index)] = float(score)
            return dense
        if self._vectors is None:
            raise IndexNotReady("Matriks vektor belum dimuat.")
        return np.asarray(self._vectors @ query_vector[0], dtype=np.float32)

    def _lexical_scores(self, query: str) -> np.ndarray:
        if self._bm25 is None:
            return np.zeros(len(self.documents), dtype=np.float32)
        scores = np.asarray(self._bm25.get_scores(_tokenize(query)), dtype=np.float32)
        maximum = float(scores.max()) if scores.size else 0.0
        if maximum > 0:
            scores = scores / maximum
        return scores

    def _structured_boost(
        self, document: dict[str, Any], query: str, room_code: str | None
    ) -> float:
        metadata = document.get("metadata") or {}
        doc_id = str(document.get("doc_id", ""))
        boost = 0.0
        if room_code:
            if doc_id == f"room:{room_code.upper()}":
                boost += 0.45
            elif metadata.get("room_code") == room_code.upper():
                boost += 0.20
        mentioned = ROOM_CODE_PATTERN.findall(query)
        if mentioned and doc_id in {f"room:{code.upper()}" for code in mentioned}:
            boost += 0.45
        if AC_PATTERN.search(query) and not NON_AC_PATTERN.search(query):
            if doc_id.startswith("room:") and bool(metadata.get("has_ac")):
                boost += 0.12
            if doc_id.startswith("room_summary:"):
                boost += 0.05
        if NON_AC_PATTERN.search(query) and doc_id.startswith("room:") and not bool(
            metadata.get("has_ac")
        ):
            boost += 0.10
        if STATUS_PATTERN.search(query) and doc_id.startswith("room:"):
            if metadata.get("status") == "tersedia":
                boost += 0.08
        if PRICE_PATTERN.search(query) and doc_id.startswith("room:"):
            boost += 0.05
        if RULE_PATTERN.search(query) and doc_id.startswith("policy:"):
            boost += 0.16
        if LOCATION_PATTERN.search(query) and doc_id in {"property:overview"}:
            boost += 0.16
        if CHEAP_PATTERN.search(query) and doc_id.startswith("room:"):
            price = float(metadata.get("price_monthly") or 0)
            boost += max(0.0, 0.08 - price / 20_000_000)
        return boost

    def search(
        self,
        query: str,
        top_k: int = 6,
        room_code: str | None = None,
        vector_weight: float = 0.68,
        lexical_weight: float = 0.32,
    ) -> list[RetrievalHit]:
        self.load()
        if not self.documents:
            return []
        vector_scores = self._vector_scores(query)
        lexical_scores = self._lexical_scores(query)
        hits: list[RetrievalHit] = []
        for index, document in enumerate(self.documents):
            boost = self._structured_boost(document, query, room_code)
            score = (
                vector_weight * float(vector_scores[index])
                + lexical_weight * float(lexical_scores[index])
                + boost
            )
            metadata = document.get("metadata") or {}
            hits.append(
                RetrievalHit(
                    doc_id=str(document["doc_id"]),
                    type=str(document.get("type") or "unknown"),
                    title=_document_title(document),
                    text=str(document.get("text") or ""),
                    score=score,
                    updated_at=document.get("updated_at"),
                    metadata=metadata,
                    vector_score=float(vector_scores[index]),
                    lexical_score=float(lexical_scores[index]),
                    structured_boost=boost,
                )
            )
        hits.sort(key=lambda item: item.score, reverse=True)
        return hits[: max(1, top_k)]

    def search_rooms(
        self,
        query: str,
        top_k: int = 5,
        status: str | None = None,
        has_ac: bool | None = None,
    ) -> list[RetrievalHit]:
        hits = self.search(query, top_k=max(top_k * 4, 12))
        selected: list[RetrievalHit] = []
        for hit in hits:
            if hit.type != "room":
                continue
            metadata = hit.metadata or {}
            if status and metadata.get("status") != status:
                continue
            if has_ac is not None and bool(metadata.get("has_ac")) != has_ac:
                continue
            selected.append(hit)
            if len(selected) >= top_k:
                break
        return selected

    def get_document(self, doc_id: str) -> dict[str, Any] | None:
        self.load()
        return self._by_id.get(doc_id)

    def health(self) -> dict[str, Any]:
        if not self._loaded:
            return {
                "ready": False,
                "index_version": self.manifest.get("index_version"),
                "doc_count": 0,
            }
        return {
            "ready": True,
            "index_version": self.manifest.get("index_version"),
            "doc_count": len(self.documents),
            "vector_db": self.manifest.get("vector_db"),
            "embedding_model": self.manifest.get("embedding_model"),
            "counts_by_type": self.manifest.get("counts_by_type"),
        }


_RETRIEVER: Retriever | None = None


def get_retriever(settings: Settings | None = None) -> Retriever:
    global _RETRIEVER
    if _RETRIEVER is None:
        _RETRIEVER = Retriever(settings)
    return _RETRIEVER
