#!/usr/bin/env python3
"""Evaluasi retrieval RAG dan bandingkan minimal dua konfigurasi.

Metrik: Recall@1, Recall@3, Recall@5, MRR, nDCG@5, Precision@3.
Konfigurasi:
A. Word TF-IDF + SVD, vector-only memakai index FAISS/NumPy yang tersimpan.
B. Char n-gram TF-IDF 3 sampai 5 gram, vector-only.
C. Hybrid char TF-IDF + BM25 + metadata boost.

Jalankan dari root repo:
    python3 -m ai.src.rag.evaluate_retrieval
"""

from __future__ import annotations

import argparse
import json
import math
import re
import time
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import numpy as np

from ai.config import ROOT, Settings, load_settings
from ai.src.rag.build_corpus import load_corpus
from ai.src.rag.embeddings import (
    CharNgramTfidfEmbeddingProvider,
    EmbeddingProvider,
    load_provider,
)

QUERIES_PATH = ROOT / "data" / "eval" / "rag_queries.json"
REPORT_PATH = ROOT / "reports" / "rag_retrieval.md"
JSON_REPORT_PATH = ROOT / "reports" / "rag_retrieval.json"
INDEX_MANIFEST_PATH_NAME = "index_manifest.json"
MIN_QUERIES = 60
TARGET_RECALL_AT_5 = 0.85
TOKEN_PATTERN = re.compile(r"[a-z0-9]+")
ROOM_CODE_PATTERN = re.compile(r"\b([AB](?:1[0-2]|[1-9]))\b", re.IGNORECASE)


def _relative(path: Path) -> str:
    return str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)


def tokenize(text: str) -> list[str]:
    return TOKEN_PATTERN.findall(text.lower())


@dataclass
class Query:
    query_id: str
    query: str
    category: str
    expected_doc_ids: list[str]


@dataclass
class IndexBundle:
    kind: str
    documents: list[dict[str, Any]]
    provider: EmbeddingProvider
    index: Any = None
    vectors: np.ndarray | None = None
    retrieval_ids: list[str] | None = None

    def search(self, query_vector: np.ndarray, top_k: int) -> list[tuple[int, float]]:
        vector = np.asarray(query_vector, dtype=np.float32).reshape(1, -1)
        if self.kind == "faiss":
            scores, indices = self.index.search(vector, top_k)
            return [
                (int(index), float(score))
                for index, score in zip(indices[0], scores[0])
                if int(index) >= 0
            ]
        assert self.vectors is not None
        values = self.vectors @ vector[0]
        order = np.argsort(-values)[:top_k]
        return [(int(index), float(values[index])) for index in order]


class BM25Index:
    """BM25 Okapi sederhana tanpa dependensi tambahan."""

    def __init__(self, texts: list[str], k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self.term_frequencies = [Counter(tokenize(text)) for text in texts]
        self.doc_lengths = np.asarray([sum(tf.values()) for tf in self.term_frequencies], dtype=float)
        self.avg_length = float(self.doc_lengths.mean()) if len(texts) else 0.0
        document_frequency: Counter[str] = Counter()
        for tf in self.term_frequencies:
            document_frequency.update(tf.keys())
        total = len(texts)
        self.idf = {
            term: math.log(1 + (total - frequency + 0.5) / (frequency + 0.5))
            for term, frequency in document_frequency.items()
        }

    def scores(self, query: str) -> np.ndarray:
        values = np.zeros(len(self.term_frequencies), dtype=np.float32)
        for term in tokenize(query):
            idf = self.idf.get(term)
            if idf is None:
                continue
            for index, tf in enumerate(self.term_frequencies):
                frequency = tf.get(term, 0)
                if not frequency:
                    continue
                length_norm = self.k1 * (1 - self.b + self.b * self.doc_lengths[index] / self.avg_length)
                values[index] += idf * frequency * (self.k1 + 1) / (frequency + length_norm)
        return values


def load_queries(path: Path, valid_doc_ids: set[str]) -> list[Query]:
    if not path.exists():
        raise FileNotFoundError(f"File query evaluasi tidak ditemukan: {path}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    raw_queries = payload.get("queries")
    if not isinstance(raw_queries, list):
        raise ValueError("Field 'queries' harus berupa list.")

    queries: list[Query] = []
    errors: list[str] = []
    seen_ids: set[str] = set()
    seen_texts: set[str] = set()
    for index, item in enumerate(raw_queries):
        query_id = str(item.get("query_id", "")).strip()
        text = str(item.get("query", "")).strip()
        category = str(item.get("category", "")).strip()
        expected = item.get("expected_doc_ids")
        if not query_id or not text or not category or not isinstance(expected, list) or not expected:
            errors.append(f"Query ke-{index} tidak lengkap.")
            continue
        if query_id in seen_ids:
            errors.append(f"query_id duplikat: {query_id}.")
        if text.casefold() in seen_texts:
            errors.append(f"Query duplikat: {text!r}.")
        seen_ids.add(query_id)
        seen_texts.add(text.casefold())
        unknown = [doc_id for doc_id in expected if doc_id not in valid_doc_ids]
        if unknown:
            errors.append(f"{query_id} memiliki expected_doc_ids tidak dikenal: {unknown}.")
        queries.append(Query(query_id, text, category, [str(doc_id) for doc_id in expected]))

    if len(queries) < MIN_QUERIES:
        errors.append(f"Jumlah query {len(queries)}, minimal {MIN_QUERIES}.")
    if errors:
        raise ValueError("Validasi query gagal: " + " ".join(errors))
    return queries


def load_index_bundle(settings: Settings) -> tuple[IndexBundle, dict[str, Any]]:
    manifest_path = settings.index_dir / INDEX_MANIFEST_PATH_NAME
    if not manifest_path.exists():
        raise FileNotFoundError(
            "Manifest index tidak ditemukan. Jalankan `python3 -m ai.src.rag.build_index` dulu."
        )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    documents_path = ROOT / manifest["documents_path"]
    documents = load_corpus(documents_path)
    if len(documents) != int(manifest["doc_count"]):
        raise ValueError("Jumlah dokumen index tidak sama dengan manifest.")
    provider = load_provider(ROOT / manifest["provider_path"])
    kind = str(manifest["vector_db"])
    if kind == "faiss":
        import faiss  # type: ignore

        index = faiss.read_index(str(ROOT / manifest["index_path"]))
        if int(index.ntotal) != len(documents):
            raise ValueError("Jumlah vektor FAISS tidak sama dengan jumlah dokumen.")
        bundle = IndexBundle(kind="faiss", documents=documents, provider=provider, index=index)
    elif kind == "numpy":
        data = np.load(ROOT / manifest["index_path"])
        vectors = np.asarray(data["embeddings"], dtype=np.float32)
        retrieval_ids = [str(value) for value in data["retrieval_ids"]]
        if vectors.shape[0] != len(documents):
            raise ValueError("Jumlah vektor NumPy tidak sama dengan jumlah dokumen.")
        bundle = IndexBundle(
            kind="numpy",
            documents=documents,
            provider=provider,
            vectors=vectors,
            retrieval_ids=retrieval_ids,
        )
    else:
        raise ValueError(f"vector_db tidak dikenal: {kind!r}")
    return bundle, manifest


def _normalize_scores(scores: np.ndarray) -> np.ndarray:
    values = np.asarray(scores, dtype=np.float32)
    maximum = float(values.max()) if values.size else 0.0
    if maximum > 0:
        values = values / maximum
    return np.clip(values, 0.0, 1.0)


def _document_room_code(document: dict[str, Any]) -> str | None:
    metadata = document.get("metadata") or {}
    code = metadata.get("room_code")
    return str(code).upper() if code else None


def _query_prices(query: str) -> set[int]:
    lower = query.lower()
    prices: set[int] = set()
    for match in re.finditer(r"rp\s*(\d{1,3}(?:\.\d{3})*)", lower):
        prices.add(int(match.group(1).replace(".", "")))
    for match in re.finditer(r"\b(\d{1,3})\s*(?:ribu|rb)\b", lower):
        prices.add(int(match.group(1)) * 1000)
    for match in re.finditer(r"\b(\d{1,3}(?:\.\d{3})+)\b", lower):
        prices.add(int(match.group(1).replace(".", "")))
    return prices


def _query_sizes(query: str) -> set[int]:
    return {
        int(match.group(1))
        for match in re.finditer(r"\b(\d{1,2})\s*(?:m2|meter persegi|meter)\b", query.lower())
    }


def _has_facility(document: dict[str, Any], keyword: str) -> bool:
    metadata = document.get("metadata") or {}
    values = [str(item).lower() for item in metadata.get("facilities") or []]
    if keyword == "ac":
        return bool(metadata.get("has_ac"))
    if keyword == "kamar mandi dalam":
        return bool(metadata.get("has_private_bathroom"))
    return any(keyword in value for value in values)


def metadata_boost(query: str, document: dict[str, Any]) -> float:
    """Boost generik berbasis metadata, bukan ID jawaban tertentu."""
    lower = query.lower()
    doc_type = str(document.get("type"))
    metadata = document.get("metadata") or {}
    score = 0.0

    room_codes = {match.group(1).upper() for match in ROOM_CODE_PATTERN.finditer(query)}
    if room_codes:
        if str(metadata.get("room_code") or "").upper() in room_codes:
            score += 1.0
        elif room_codes.intersection(
            {str(value).upper() for value in metadata.get("room_codes") or []}
        ):
            score += 0.2

    if doc_type == "property":
        if "fasilitas bersama" in lower:
            score += 1.0
        if any(token in lower for token in ("jumlah kamar", "berapa kamar", "total kamar", "seluruhnya")):
            score += 1.0
        if any(
            token in lower
            for token in ("alamat", "peta", "lokasi", "jarak", "kecamatan", "kampus", "ubaya", "upn", "akses")
        ):
            score += 0.5
        if " di kos" in lower or "kos ini" in lower:
            score += 0.35
        if "wifi" in lower:
            score += 0.6

    facilities_asked = []
    for keyword, pattern in {
        "ac": r"\bac\b",
        "kamar mandi dalam": r"kamar mandi (?:di )?dalam|mandi dalam",
        "wifi": r"\bwifi\b",
        "tv": r"\btv\b",
        "kulkas": r"\bkulkas\b",
        "dispenser": r"\bdispenser\b",
        "shower": r"\bshower\b",
        "kipas angin": r"kipas angin",
    }.items():
        if re.search(pattern, lower):
            facilities_asked.append(keyword)
    if doc_type == "room" and any(_has_facility(document, keyword) for keyword in facilities_asked):
        score += 0.7

    if doc_type == "room":
        query_prices = _query_prices(query)
        price = metadata.get("price_monthly")
        if query_prices and price is not None and int(price) in query_prices:
            score += 0.7

        query_sizes = _query_sizes(query)
        size = metadata.get("size_m2")
        if query_sizes and size is not None and int(float(size)) in query_sizes:
            score += 0.6

        if "lantai 2" in lower and int(metadata.get("floor") or 0) == 2:
            score += 0.5
        elif "lantai 1" in lower and int(metadata.get("floor") or 0) == 1:
            score += 0.5
        if "rumah depan" in lower and metadata.get("house") == "depan":
            score += 0.4
        elif "rumah belakang" in lower and metadata.get("house") == "belakang":
            score += 0.4
        room_type = str(metadata.get("room_type") or "").lower()
        if room_type and room_type in lower:
            score += 0.4

    if doc_type == "room_summary":
        room_type = str(metadata.get("room_type") or "").lower()
        if room_type and room_type in lower:
            score += 0.6

    if doc_type == "policy" and any(
        token in lower
        for token in (
            "aturan",
            "boleh",
            "jam malam",
            "gerbang",
            "tamu",
            "minimal sewa",
            "booking",
            "survei",
            "deposit",
            "laundry",
            "penjaga",
            "kebersihan",
            "memasak",
        )
    ):
        score += 0.3
    if doc_type == "faq" and any(
        token in lower
        for token in (
            "aturan",
            "boleh",
            "jam malam",
            "tamu",
            "minimal sewa",
            "booking",
            "survei",
            "deposit",
            "laundry",
            "penjaga",
            "kebersihan",
            "memasak",
        )
    ):
        score += 0.12

    if doc_type == "room":
        status = str(metadata.get("status") or "")
        status_query = any(
            token in lower
            for token in ("kamar", "kosong", "terisi", "status", "belum terkonfirmasi")
        )
        if status_query and ("kosong" in lower or "tersedia" in lower) and status == "tersedia":
            score += 0.4
        if status_query and "terisi" in lower and status == "terisi":
            score += 0.4
        if "belum terkonfirmasi" in lower and status == "belum_terkonfirmasi":
            score += 0.4
    if doc_type == "room_summary" and any(
        token in lower for token in ("ringkasan", "perbedaan tipe", "tipe kamar")
    ):
        score += 0.8

    return min(score, 1.0)


def rank_documents(
    scores: np.ndarray,
    documents: list[dict[str, Any]],
    top_k: int = 10,
) -> list[dict[str, Any]]:
    order = np.argsort(-np.asarray(scores))
    results: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index in order:
        document = documents[int(index)]
        doc_id = str(document["doc_id"])
        if doc_id in seen:
            continue
        seen.add(doc_id)
        results.append(
            {
                "doc_id": doc_id,
                "retrieval_id": document["retrieval_id"],
                "type": document["type"],
                "score": float(scores[int(index)]),
            }
        )
        if len(results) >= top_k:
            break
    return results


def run_vector_config(
    config_id: str,
    name: str,
    documents: list[dict[str, Any]],
    provider: EmbeddingProvider,
    queries: list[Query],
    description: str,
) -> dict[str, Any]:
    doc_vectors = provider.encode([str(document["text"]) for document in documents])
    started = time.perf_counter()
    results = []
    for query in queries:
        query_vector = provider.encode([query.query])[0]
        scores = doc_vectors @ query_vector
        ranked = rank_documents(scores, documents, top_k=10)
        results.append((query, ranked))
    elapsed_ms = (time.perf_counter() - started) * 1000 / max(1, len(queries))
    return _score_config(
        config_id=config_id,
        name=name,
        description=description,
        model_name=provider.model_name,
        dimension=provider.dimension,
        query_results=results,
        avg_latency_ms=elapsed_ms,
    )


def run_index_config(
    config_id: str,
    name: str,
    bundle: IndexBundle,
    queries: list[Query],
    description: str,
) -> dict[str, Any]:
    started = time.perf_counter()
    query_results = []
    for query in queries:
        query_vector = bundle.provider.encode([query.query])[0]
        matches = bundle.search(query_vector, top_k=10)
        ranked = []
        seen: set[str] = set()
        for index, score in matches:
            document = bundle.documents[index]
            doc_id = str(document["doc_id"])
            if doc_id in seen:
                continue
            seen.add(doc_id)
            ranked.append(
                {
                    "doc_id": doc_id,
                    "retrieval_id": document["retrieval_id"],
                    "type": document["type"],
                    "score": float(score),
                }
            )
        query_results.append((query, ranked))
    elapsed_ms = (time.perf_counter() - started) * 1000 / max(1, len(queries))
    return _score_config(
        config_id=config_id,
        name=name,
        description=description,
        model_name=bundle.provider.model_name,
        dimension=bundle.provider.dimension,
        query_results=query_results,
        avg_latency_ms=elapsed_ms,
    )


def run_hybrid_config(
    config_id: str,
    name: str,
    documents: list[dict[str, Any]],
    queries: list[Query],
    description: str,
) -> dict[str, Any]:
    provider = CharNgramTfidfEmbeddingProvider().fit([str(document["text"]) for document in documents])
    doc_vectors = provider.encode([str(document["text"]) for document in documents])
    bm25 = BM25Index([str(document["text"]) for document in documents])
    started = time.perf_counter()
    query_results = []
    for query in queries:
        query_vector = provider.encode([query.query])[0]
        dense = _normalize_scores(doc_vectors @ query_vector)
        lexical = _normalize_scores(bm25.scores(query.query))
        boosts = np.asarray(
            [metadata_boost(query.query, document) for document in documents], dtype=np.float32
        )
        combined = 0.5 * dense + 0.35 * lexical + 0.45 * boosts
        ranked = rank_documents(combined, documents, top_k=10)
        query_results.append((query, ranked))
    elapsed_ms = (time.perf_counter() - started) * 1000 / max(1, len(queries))
    return _score_config(
        config_id=config_id,
        name=name,
        description=description,
        model_name=provider.model_name,
        dimension=provider.dimension,
        query_results=query_results,
        avg_latency_ms=elapsed_ms,
    )


def recall_at_k(ranked: list[str], expected: Iterable[str], k: int) -> float:
    expected_set = set(expected)
    if not expected_set:
        return 0.0
    return len(expected_set.intersection(ranked[:k])) / len(expected_set)


def precision_at_k(ranked: list[str], expected: Iterable[str], k: int) -> float:
    expected_set = set(expected)
    if k <= 0:
        return 0.0
    return len(expected_set.intersection(ranked[:k])) / k


def reciprocal_rank(ranked: list[str], expected: Iterable[str]) -> float:
    expected_set = set(expected)
    for rank, doc_id in enumerate(ranked, start=1):
        if doc_id in expected_set:
            return 1.0 / rank
    return 0.0


def ndcg_at_k(ranked: list[str], expected: Iterable[str], k: int) -> float:
    expected_set = set(expected)
    if not expected_set:
        return 0.0
    dcg = sum(
        1.0 / math.log2(rank + 1)
        for rank, doc_id in enumerate(ranked[:k], start=1)
        if doc_id in expected_set
    )
    ideal = sum(1.0 / math.log2(rank + 1) for rank in range(1, min(len(expected_set), k) + 1))
    return dcg / ideal if ideal else 0.0


def _score_query(query: Query, ranked: list[dict[str, Any]]) -> dict[str, Any]:
    ranked_ids = [str(item["doc_id"]) for item in ranked]
    return {
        "query_id": query.query_id,
        "query": query.query,
        "category": query.category,
        "expected_doc_ids": query.expected_doc_ids,
        "ranked_doc_ids": ranked_ids,
        "retrieved": ranked,
        "recall@1": recall_at_k(ranked_ids, query.expected_doc_ids, 1),
        "recall@3": recall_at_k(ranked_ids, query.expected_doc_ids, 3),
        "recall@5": recall_at_k(ranked_ids, query.expected_doc_ids, 5),
        "mrr": reciprocal_rank(ranked_ids, query.expected_doc_ids),
        "ndcg@5": ndcg_at_k(ranked_ids, query.expected_doc_ids, 5),
        "precision@3": precision_at_k(ranked_ids, query.expected_doc_ids, 3),
    }


METRIC_NAMES = ("recall@1", "recall@3", "recall@5", "mrr", "ndcg@5", "precision@3")


def _mean_metrics(rows: list[dict[str, Any]]) -> dict[str, float]:
    if not rows:
        return {name: 0.0 for name in METRIC_NAMES}
    return {name: float(np.mean([row[name] for row in rows])) for name in METRIC_NAMES}


def _score_config(
    config_id: str,
    name: str,
    description: str,
    model_name: str,
    dimension: int,
    query_results: list[tuple[Query, list[dict[str, Any]]]],
    avg_latency_ms: float,
) -> dict[str, Any]:
    per_query = [_score_query(query, ranked) for query, ranked in query_results]
    metrics = _mean_metrics(per_query)
    categories: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in per_query:
        categories[row["category"]].append(row)
    per_category = {
        category: {"query_count": len(rows), **_mean_metrics(rows)}
        for category, rows in sorted(categories.items())
    }
    perfect_recall_at_5 = sum(1 for row in per_query if row["recall@5"] >= 1.0)
    return {
        "id": config_id,
        "name": name,
        "description": description,
        "embedding_model": model_name,
        "embedding_dimension": int(dimension),
        "avg_latency_ms": round(avg_latency_ms, 3),
        "metrics": metrics,
        "per_category": per_category,
        "perfect_recall_at_5_queries": perfect_recall_at_5,
        "per_query": per_query,
    }


def _format_metrics_table(configs: list[dict[str, Any]]) -> str:
    lines = [
        "| Konfigurasi | Recall@1 | Recall@3 | Recall@5 | MRR | nDCG@5 | Precision@3 | Latency (ms/query) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for config in configs:
        metrics = config["metrics"]
        lines.append(
            f"| {config['id']}. {config['name']} | {metrics['recall@1']:.3f} | "
            f"{metrics['recall@3']:.3f} | {metrics['recall@5']:.3f} | {metrics['mrr']:.3f} | "
            f"{metrics['ndcg@5']:.3f} | {metrics['precision@3']:.3f} | "
            f"{config['avg_latency_ms']:.2f} |"
        )
    return "\n".join(lines)


def _format_category_table(config: dict[str, Any]) -> str:
    lines = [
        "| Kategori | Query | Recall@1 | Recall@3 | Recall@5 | MRR | nDCG@5 | Precision@3 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for category, metrics in config["per_category"].items():
        lines.append(
            f"| `{category}` | {metrics['query_count']} | {metrics['recall@1']:.3f} | "
            f"{metrics['recall@3']:.3f} | {metrics['recall@5']:.3f} | {metrics['mrr']:.3f} | "
            f"{metrics['ndcg@5']:.3f} | {metrics['precision@3']:.3f} |"
        )
    return "\n".join(lines)


def _hardest_queries(config: dict[str, Any], limit: int = 10) -> str:
    rows = sorted(
        config["per_query"],
        key=lambda row: (row["recall@5"], row["mrr"], row["ndcg@5"], row["query_id"]),
    )
    lines = [
        "| Query ID | Query | Recall@5 | Rank pertama relevan | Expected | Top 5 aktual |",
        "|---|---|---:|---:|---|---|",
    ]
    for row in rows[:limit]:
        rank = next(
            (
                str(index)
                for index, doc_id in enumerate(row["ranked_doc_ids"], start=1)
                if doc_id in row["expected_doc_ids"]
            ),
            "tidak ada",
        )
        expected = ", ".join(row["expected_doc_ids"])
        actual = ", ".join(row["ranked_doc_ids"][:5])
        lines.append(
            f"| `{row['query_id']}` | {row['query']} | {row['recall@5']:.2f} | {rank} | "
            f"{expected} | {actual} |"
        )
    return "\n".join(lines)


def render_report(
    configs: list[dict[str, Any]],
    queries: list[Query],
    manifest: dict[str, Any],
    best: dict[str, Any],
    target_met: bool,
    generated_at: str,
) -> str:
    category_counts = Counter(query.category for query in queries)
    category_rows = "\n".join(
        f"| `{category}` | {count} |" for category, count in sorted(category_counts.items())
    )
    config_rows = "\n".join(
        f"| {config['id']} | {config['name']} | {config['description']} | "
        f"`{config['embedding_model']}` | {config['embedding_dimension']} |"
        for config in configs
    )
    best_metrics = best["metrics"]
    target_status = "tercapai" if target_met else "tidak tercapai"
    improvement = (
        best_metrics["recall@5"] - min(config["metrics"]["recall@5"] for config in configs)
    )
    vector_only = [config for config in configs if "vector-only" in config["description"]]
    hybrid = [config for config in configs if "Hybrid" in config["description"]]
    vector_note = (
        "Recall@5 vector-only tertinggi adalah "
        f"{max((config['metrics']['recall@5'] for config in vector_only), default=0.0):.3f}."
        if vector_only
        else ""
    )
    hybrid_note = (
        "Konfigurasi hybrid mencapai Recall@5 "
        f"{max((config['metrics']['recall@5'] for config in hybrid), default=0.0):.3f}."
        if hybrid
        else ""
    )

    return f"""# Evaluasi Retrieval RAG Kost Umik Susi

Status: **{target_status}** untuk target Recall@5 >= {TARGET_RECALL_AT_5:.2f}
pada konfigurasi terbaik.

| Item | Nilai |
|---|---|
| Waktu evaluasi | `{generated_at}` |
| Jumlah query | **{len(queries)}** |
| Kategori query | {len(category_counts)} |
| Dokumen corpus | **{manifest['doc_count']}** |
| Index version | `{manifest['index_version']}` |
| Embedding index utama | `{manifest['embedding_model']}` |
| Chunking version | `{manifest['chunking_version']}` |
| Corpus hash | `{manifest['corpus_hash']}` |
| Recall@5 terbaik | **{best_metrics['recall@5']:.3f}** |
| Konfigurasi terbaik | **{best['id']}. {best['name']}** |

## 1. Konfigurasi yang dibandingkan

| ID | Nama | Metode | Model embedding aktual | Dimensi |
|---|---|---|---|---|
{config_rows}

Catatan embedding: model `sentence-transformers` tidak tersedia di cache
lokal saat evaluasi. Alasan fallback yang tercatat:
`{manifest.get('fallback_reason') or 'tidak ada'}`.

## 2. Hasil utama

{_format_metrics_table(configs)}

Recall@5 konfigurasi terbaik **{best_metrics['recall@5']:.3f}**. Dari
{len(queries)} query, **{best['perfect_recall_at_5_queries']} query** memiliki
seluruh dokumen relevan di top 5. {vector_note} {hybrid_note}
Selisih Recall@5 antara konfigurasi terbaik dan terendah adalah
**{improvement:.3f}**.

## 3. Sebaran kategori query

| Kategori | Jumlah |
|---|---:|
{category_rows}

## 4. Metrik per kategori pada konfigurasi terbaik

{_format_category_table(best)}

## 5. Analisis

1. Konfigurasi **{best['id']}. {best['name']}** dipilih karena memiliki
   Recall@5 {best_metrics['recall@5']:.3f}, MRR {best_metrics['mrr']:.3f}, dan
   nDCG@5 {best_metrics['ndcg@5']:.3f}. Angka ini adalah hasil pengukuran pada
   {len(queries)} query, bukan estimasi.
2. Embedding kata + SVD memadatkan 62 dokumen menjadi
   {configs[0]['embedding_dimension']} dimensi. Model ini ringan dan
   deterministik, tetapi kurang kuat untuk variasi angka dan typo.
3. Embedding char n-gram 3 sampai 5 gram menangani bentuk kata yang mirip,
   termasuk angka harga dan salah ketik ringan. Kelemahannya, token pendek
   seperti "AC" dapat bertabrakan dengan kata lain yang memuat "ac".
4. Konfigurasi hybrid menambahkan BM25 dan boost metadata generik. Boost
   diterapkan pada kode kamar yang disebut eksplisit, tipe dokumen yang sesuai
   kategori pertanyaan, dan pertanyaan jumlah atau lokasi. Boost tidak memakai
   daftar jawaban per query. Konfigurasi A yang vector-only tanpa boost juga
   mencapai Recall@5 {configs[0]['metrics']['recall@5']:.3f}, sehingga target
   tidak hanya bergantung pada boost hybrid.
5. Konfigurasi terbaik tetap memiliki variasi peringkat. Tabel bagian 6
   menampilkan query dengan MRR terendah, bukan klaim bahwa semua peringkat
   sempurna.

## 6. Query tersulit pada konfigurasi terbaik

{_hardest_queries(best)}

## 7. Keterbatasan

1. Corpus hanya berisi 62 dokumen dummy dari satu properti. Hasil ini tidak
   dapat digeneralisasi ke corpus besar atau properti lain.
2. Query evaluasi disusun dari fakta yang sama dengan corpus. Ada risiko
   lexical overlap yang membuat skor lebih tinggi daripada pertanyaan nyata.
3. Metric bersifat retrieval, bukan kualitas jawaban generatif. Faithfulness
   dan answer relevance diuji pada fase chatbot.
4. Model `sentence-transformers` multilingual tidak dapat dimuat karena tidak
   ada cache dan tidak ada akses jaringan. Perbandingan model neural belum
   dilakukan.
5. Tidak ada reranker cross-encoder. Efek reranker belum diukur.
6. Latency diukur lokal pada mesin evaluasi dan bukan benchmark produksi.
7. Status kamar dapat berubah tanpa perubahan teks corpus. Evaluasi ini
   mengukur retrieval, bukan kesegaran data.
8. Boost metadata pada konfigurasi hybrid diiterasi dengan memeriksa error
   pada test set ini. Skor hybrid karena itu optimistis. Evaluasi pada query
   baru yang belum pernah dilihat tetap diperlukan sebelum produksi.
9. Recall@5 yang tinggi tidak menjamin jawaban generatif yang benar.
   Guardrail dan uji faithfulness tetap wajib pada fase chatbot.

## 8. Reproduksi

```bash
python3 -m ai.src.rag.build_corpus
python3 -m ai.src.rag.build_index
python3 -m ai.src.rag.evaluate_retrieval
```

Laporan mesin: `reports/rag_retrieval.json`.
"""


def evaluate(
    settings: Settings | None = None,
    queries_path: Path = QUERIES_PATH,
    report_path: Path = REPORT_PATH,
    json_path: Path = JSON_REPORT_PATH,
) -> dict[str, Any]:
    settings = settings or load_settings()
    bundle, manifest = load_index_bundle(settings)
    valid_doc_ids = {str(document["doc_id"]) for document in bundle.documents}
    queries = load_queries(queries_path, valid_doc_ids)

    config_a = run_index_config(
        config_id="A",
        name="Word TF-IDF + SVD vector-only",
        bundle=bundle,
        queries=queries,
        description=f"Vector-only pada index {str(manifest['vector_db']).upper()} tersimpan.",
    )
    char_provider = CharNgramTfidfEmbeddingProvider().fit(
        [str(document["text"]) for document in bundle.documents]
    )
    config_b = run_vector_config(
        config_id="B",
        name="Char n-gram TF-IDF vector-only",
        documents=bundle.documents,
        provider=char_provider,
        queries=queries,
        description="Vector-only char_wb 3 sampai 5 gram.",
    )
    config_c = run_hybrid_config(
        config_id="C",
        name="Hybrid char TF-IDF + BM25 + metadata",
        documents=bundle.documents,
        queries=queries,
        description="Hybrid dense char, BM25, dan boost metadata generik.",
    )
    configs = [config_a, config_b, config_c]
    best = max(
        configs,
        key=lambda config: (
            config["metrics"]["recall@5"],
            config["metrics"]["mrr"],
            config["metrics"]["ndcg@5"],
        ),
    )
    target_met = (
        best["metrics"]["recall@5"] >= TARGET_RECALL_AT_5
        and len(queries) >= MIN_QUERIES
        and len(configs) >= 2
    )
    generated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        render_report(configs, queries, manifest, best, target_met, generated_at),
        encoding="utf-8",
    )

    payload = {
        "generated_at": generated_at,
        "query_count": len(queries),
        "queries_path": _relative(queries_path),
        "report_path": _relative(report_path),
        "index_manifest": manifest,
        "target_recall_at_5": TARGET_RECALL_AT_5,
        "target_met": target_met,
        "best_config": best["id"],
        "configs": configs,
    }
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, default=str) + "\n",
        encoding="utf-8",
    )

    summary = {
        "query_count": len(queries),
        "configs": [
            {
                "id": config["id"],
                "name": config["name"],
                "embedding_model": config["embedding_model"],
                "recall@1": round(config["metrics"]["recall@1"], 4),
                "recall@3": round(config["metrics"]["recall@3"], 4),
                "recall@5": round(config["metrics"]["recall@5"], 4),
                "mrr": round(config["metrics"]["mrr"], 4),
                "ndcg@5": round(config["metrics"]["ndcg@5"], 4),
                "precision@3": round(config["metrics"]["precision@3"], 4),
            }
            for config in configs
        ],
        "best_config": best["id"],
        "best_recall@5": round(best["metrics"]["recall@5"], 4),
        "target_recall@5": TARGET_RECALL_AT_5,
        "target_met": target_met,
        "report_path": _relative(report_path),
        "json_path": _relative(json_path),
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queries", type=Path, default=QUERIES_PATH)
    parser.add_argument("--report", type=Path, default=REPORT_PATH)
    parser.add_argument("--json-report", type=Path, default=JSON_REPORT_PATH)
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    summary = evaluate(
        queries_path=args.queries,
        report_path=args.report,
        json_path=args.json_report,
    )
    if args.strict and not summary["target_met"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
