#!/usr/bin/env python3
"""Bangun vector index RAG dan tulis manifest versi.

Penyimpanan utama: FAISS IndexFlatIP. Jika FAISS gagal, fallback ke matrix
NumPy terkompresi. Keduanya menyimpan dokumen dan provider yang sama.

Jalankan dari root repo:
    python3 -m ai.src.rag.build_index
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from ai.config import ROOT, Settings, load_settings
from ai.src.rag.build_corpus import (
    CORPUS_DOCS_PATH_NAME,
    CORPUS_MANIFEST_NAME,
    load_corpus,
)
from ai.src.rag.embeddings import (
    EmbeddingProvider,
    build_provider,
    config_hash,
    provider_config,
)

INDEX_VERSION_PREFIX = "rag-index-v1"
INDEX_MANIFEST_NAME = "index_manifest.json"
VECTOR_DB_CHOICES = ("faiss", "numpy")


def _relative(path: Path) -> str:
    return str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, default=_json_default) + "\n",
        encoding="utf-8",
    )


def _json_default(value: Any) -> Any:
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, np.ndarray):
        return value.tolist()
    raise TypeError(f"Tipe tidak bisa diserialisasi: {type(value)!r}")


def _write_documents(path: Path, documents: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for document in documents:
            handle.write(json.dumps(document, ensure_ascii=False, sort_keys=True) + "\n")


def _read_manifest(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None


def _build_config_hash(
    provider: EmbeddingProvider,
    corpus_hash: str,
    chunking_version: str,
    vector_db: str,
) -> str:
    payload = {
        "provider": provider_config(provider),
        "corpus_hash": corpus_hash,
        "chunking_version": chunking_version,
        "vector_db": vector_db,
    }
    return config_hash(payload)


def _build_faiss(
    vectors: np.ndarray, index_dir: Path, documents: list[dict[str, Any]]
) -> Path:
    import faiss  # type: ignore

    faiss_dir = index_dir / "faiss"
    faiss_dir.mkdir(parents=True, exist_ok=True)
    index = faiss.IndexFlatIP(int(vectors.shape[1]))
    index.add(np.ascontiguousarray(vectors, dtype=np.float32))
    index_path = faiss_dir / "corpus.faiss"
    faiss.write_index(index, str(index_path))
    _write_documents(faiss_dir / "documents.jsonl", documents)
    return index_path


def _build_numpy(
    vectors: np.ndarray, index_dir: Path, documents: list[dict[str, Any]]
) -> Path:
    numpy_dir = index_dir / "numpy"
    numpy_dir.mkdir(parents=True, exist_ok=True)
    index_path = numpy_dir / "corpus.npz"
    np.savez_compressed(
        index_path,
        embeddings=np.asarray(vectors, dtype=np.float32),
        retrieval_ids=np.asarray([document["retrieval_id"] for document in documents]),
    )
    _write_documents(numpy_dir / "documents.jsonl", documents)
    return index_path


def build_index(
    settings: Settings | None = None,
    provider_kind: str = "auto",
    force: bool = False,
    vector_db: str | None = None,
) -> dict[str, Any]:
    settings = settings or load_settings()
    index_dir = settings.index_dir
    corpus_path = index_dir / CORPUS_DOCS_PATH_NAME
    corpus_manifest_path = index_dir / CORPUS_MANIFEST_NAME
    if not corpus_path.exists() or not corpus_manifest_path.exists():
        raise FileNotFoundError(
            "Corpus belum ada. Jalankan `python3 -m ai.src.rag.build_corpus` lebih dulu."
        )

    documents = load_corpus(corpus_path)
    corpus_manifest = json.loads(corpus_manifest_path.read_text(encoding="utf-8"))
    corpus_hash = str(corpus_manifest["content_hash"])
    chunking_version = str(corpus_manifest["chunking_version"])
    requested_vector_db = (vector_db or settings.vector_db or "faiss").strip().lower()
    if requested_vector_db not in VECTOR_DB_CHOICES:
        raise ValueError(f"VECTOR_DB harus salah satu dari {VECTOR_DB_CHOICES}.")

    provider, fallback_reason = build_provider(
        provider_kind, model_name=settings.embedding_model
    )
    config_digest = _build_config_hash(provider, corpus_hash, chunking_version, requested_vector_db)
    manifest_path = index_dir / INDEX_MANIFEST_NAME
    existing = _read_manifest(manifest_path)

    if not force and existing:
        same_config = existing.get("config_hash") == config_digest
        same_docs = existing.get("document_hashes") == corpus_manifest.get("document_hashes")
        existing_index = existing.get("index_path")
        index_exists = bool(existing_index) and (ROOT / existing_index).exists()
        if same_config and same_docs and index_exists:
            summary = {
                "reused": True,
                "index_version": existing.get("index_version"),
                "embedding_model": existing.get("embedding_model"),
                "embedding_dimension": existing.get("embedding_dimension"),
                "doc_count": existing.get("doc_count"),
                "chunking_version": existing.get("chunking_version"),
                "vector_db": existing.get("vector_db"),
                "index_path": existing.get("index_path"),
                "manifest_path": _relative(manifest_path),
                "config_hash": existing.get("config_hash"),
                "fallback_reason": existing.get("fallback_reason"),
            }
            print(json.dumps(summary, indent=2, ensure_ascii=False))
            return summary

    texts = [str(document["text"]) for document in documents]
    provider.fit(texts)
    vectors = provider.encode(texts, normalize_vectors=True)
    if vectors.shape[0] != len(documents):
        raise AssertionError("Jumlah vektor tidak sama dengan jumlah dokumen.")
    if not np.isfinite(vectors).all():
        raise AssertionError("Vektor index mengandung NaN atau inf.")

    actual_vector_db = requested_vector_db
    if requested_vector_db == "faiss":
        try:
            index_path = _build_faiss(vectors, index_dir, documents)
        except Exception as exc:  # noqa: BLE001 - fallback harus tetap menghasilkan index
            fallback_reason = (
                f"FAISS gagal ({type(exc).__name__}: {exc}); memakai fallback NumPy."
            )
            actual_vector_db = "numpy"
            index_path = _build_numpy(vectors, index_dir, documents)
    else:
        index_path = _build_numpy(vectors, index_dir, documents)

    provider_path = index_dir / actual_vector_db / "provider.joblib"
    provider.save(provider_path)
    index_meta = {
        "index_version": f"{INDEX_VERSION_PREFIX}-{config_digest[:12]}",
        "embedding_provider": provider.provider_type,
        "embedding_model": provider.model_name,
        "embedding_dimension": int(provider.dimension),
        "chunking_version": chunking_version,
        "corpus_hash": corpus_hash,
        "doc_count": len(documents),
        "config_hash": config_digest,
        "provider_config": provider_config(provider),
        "vector_db": actual_vector_db,
        "document_order": [document["retrieval_id"] for document in documents],
    }
    _write_json(index_dir / actual_vector_db / "meta.json", index_meta)

    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    manifest = {
        "index_version": index_meta["index_version"],
        "created_at": created_at,
        "embedding_provider": provider.provider_type,
        "embedding_model": provider.model_name,
        "embedding_dimension": int(provider.dimension),
        "chunking_version": chunking_version,
        "corpus_version": corpus_manifest.get("corpus_version"),
        "corpus_hash": corpus_hash,
        "doc_count": len(documents),
        "config_hash": config_digest,
        "vector_db": actual_vector_db,
        "requested_vector_db": requested_vector_db,
        "index_path": _relative(index_path),
        "documents_path": _relative(index_path.parent / "documents.jsonl"),
        "provider_path": _relative(provider_path),
        "provider_config": provider_config(provider),
        "fallback_reason": fallback_reason,
        "counts_by_type": corpus_manifest.get("counts_by_type"),
        "document_hashes": corpus_manifest.get("document_hashes"),
        "source": "umkm_only",
        "mamikos_docs": 0,
        "pii_findings": 0,
    }
    _write_json(manifest_path, manifest)

    summary = {
        "reused": False,
        "index_version": manifest["index_version"],
        "embedding_model": manifest["embedding_model"],
        "embedding_dimension": manifest["embedding_dimension"],
        "doc_count": manifest["doc_count"],
        "chunking_version": manifest["chunking_version"],
        "vector_db": manifest["vector_db"],
        "index_path": manifest["index_path"],
        "documents_path": manifest["documents_path"],
        "provider_path": manifest["provider_path"],
        "manifest_path": _relative(manifest_path),
        "config_hash": manifest["config_hash"],
        "fallback_reason": manifest["fallback_reason"],
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--provider",
        default="auto",
        choices=("auto", "word_svd", "char_tfidf", "sentence_transformers"),
    )
    parser.add_argument("--vector-db", default=None, choices=VECTOR_DB_CHOICES)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    build_index(provider_kind=args.provider, force=args.force, vector_db=args.vector_db)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
