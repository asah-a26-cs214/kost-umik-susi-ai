"""Chunking deterministik untuk corpus RAG UMKM."""

from __future__ import annotations

from typing import Any, Iterable

CHUNKING_VERSION = "rag-chunk-v1"
POLICY_MAX_TOKENS = 400
POLICY_MIN_TOKENS = 200
POLICY_OVERLAP_TOKENS = 50


def token_count(text: str) -> int:
    return len(text.split())


def chunk_text(
    text: str,
    max_tokens: int = POLICY_MAX_TOKENS,
    min_tokens: int = POLICY_MIN_TOKENS,
    overlap: int = POLICY_OVERLAP_TOKENS,
) -> list[str]:
    """Pecah teks panjang menjadi chunk 200 sampai 400 token.

    Teks pendek dikembalikan sebagai satu chunk. Untuk teks panjang, jendela
    digeser sebesar max_tokens - overlap. Chunk terakhir yang terlalu pendek
    digabung ke chunk sebelumnya bila totalnya masih <= max_tokens.
    """
    if max_tokens <= 0:
        raise ValueError("max_tokens harus positif.")
    if not 0 <= overlap < max_tokens:
        raise ValueError("overlap harus >= 0 dan < max_tokens.")
    if min_tokens > max_tokens:
        raise ValueError("min_tokens tidak boleh lebih besar dari max_tokens.")

    tokens = text.split()
    if len(tokens) <= max_tokens:
        return [text.strip()] if text.strip() else []

    step = max_tokens - overlap
    chunks: list[list[str]] = []
    start = 0
    while start < len(tokens):
        end = min(start + max_tokens, len(tokens))
        window = tokens[start:end]
        if len(window) < min_tokens and chunks:
            merged = chunks[-1] + window[overlap:]
            if len(merged) <= max_tokens:
                chunks[-1] = merged
                break
        chunks.append(window)
        if end >= len(tokens):
            break
        start += step

    return [" ".join(chunk).strip() for chunk in chunks if chunk]


def chunk_document(document: dict[str, Any]) -> list[dict[str, Any]]:
    """Terapkan strategi chunk per tipe dokumen.

    room dan room_summary : satu dokumen utuh.
    faq                   : satu dokumen per Q&A.
    policy                : 200 sampai 400 token, overlap 50 untuk teks panjang.
    """
    doc_type = document.get("type")
    text = str(document.get("text") or "").strip()
    if not text:
        return []

    if doc_type in {
        "room",
        "room_summary",
        "property",
        "faq",
        "static_profile",
        "static_faq",
        "market_insight",
    }:
        pieces = [text]
    elif doc_type == "policy":
        pieces = chunk_text(text)
    else:
        raise ValueError(f"Tipe dokumen tidak dikenal: {doc_type!r}")

    outputs: list[dict[str, Any]] = []
    total = len(pieces)
    for index, piece in enumerate(pieces):
        chunk = dict(document)
        chunk["chunk_index"] = index
        chunk["chunk_count"] = total
        chunk["chunk_id"] = f"{document['doc_id']}#c{index + 1:02d}" if total > 1 else document["doc_id"]
        chunk["retrieval_id"] = chunk["chunk_id"]
        chunk["text"] = piece
        chunk["token_count"] = token_count(piece)
        outputs.append(chunk)
    return outputs


def chunk_documents(documents: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    chunks: list[dict[str, Any]] = []
    for document in documents:
        chunks.extend(chunk_document(document))
    return chunks
