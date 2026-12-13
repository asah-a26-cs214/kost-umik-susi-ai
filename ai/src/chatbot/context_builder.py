"""Build factual, citation-numbered context for the chatbot prompt."""

from __future__ import annotations

import re
from typing import Any, Iterable

_PROMPT_HEADER_RE = re.compile(
    r"(?im)^(RIWAYAT PERCAKAPAN|KONTEKS FAKTUAL|PERTANYAAN PENGGUNA|JAWABAN BER-SITASI|SYSTEM|DEVELOPER)\s*:"
)


def sanitize_prompt_text(text: str) -> str:
    cleaned = str(text or "").replace("\x00", "").strip()
    cleaned = _PROMPT_HEADER_RE.sub(lambda m: f"[{m.group(1)}]", cleaned)
    return cleaned


def _money(value: Any) -> str:
    try:
        return "Rp" + f"{int(round(float(value))):,}".replace(",", ".")
    except (TypeError, ValueError):
        return "harga belum tersedia"


def _source_block(index: int, source: dict[str, Any]) -> str:
    metadata = source.get("metadata") or {}
    lines = [
        f"[S{index}] {source.get('title') or source.get('doc_id')} ({source.get('doc_id')})",
        str(source.get("text") or "").strip(),
    ]
    if metadata.get("room_code"):
        lines.append(
            "Ringkas: kamar {code}, status {status}, harga {price}, AC {ac}.".format(
                code=metadata.get("room_code"),
                status=metadata.get("status", "belum diketahui"),
                price=_money(metadata.get("price_monthly")),
                ac="ya" if metadata.get("has_ac") else "tidak",
            )
        )
    updated_at = source.get("updated_at")
    if updated_at:
        lines.append(f"Diperbarui: {updated_at}.")
    return "\n".join(line for line in lines if line)


def build_context(sources: Iterable[dict[str, Any]], max_chars: int = 7000) -> str:
    blocks: list[str] = []
    total = 0
    for index, source in enumerate(sources, start=1):
        block = _source_block(index, source)
        if not block:
            continue
        if total + len(block) > max_chars and blocks:
            break
        blocks.append(block)
        total += len(block)
    return "\n\n".join(blocks)


def source_labels(sources: Iterable[dict[str, Any]]) -> list[str]:
    labels: list[str] = []
    for index, source in enumerate(sources, start=1):
        labels.append(f"[S{index}] {source.get('title') or source.get('doc_id')}")
    return labels


def format_history(history: Iterable[dict[str, Any]] | None, limit: int = 6) -> str:
    if not history:
        return "(belum ada riwayat)"
    items = list(history)[-limit:]
    lines: list[str] = []
    for item in items:
        role = "Pengguna" if item.get("role") == "user" else "Asisten"
        content = sanitize_prompt_text(str(item.get("content") or ""))
        content = re.sub(r"\s+", " ", content)[:800]
        if content:
            lines.append(f"{role}: {content}")
    return "\n".join(lines) if lines else "(belum ada riwayat)"
