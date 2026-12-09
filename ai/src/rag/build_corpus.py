#!/usr/bin/env python3
"""Bangun corpus RAG dari 20 kamar UMKM, FAQ, dan policy.

Aturan isolasi:
1. Hanya membaca data/dummy/umkm_rooms.json, faq.json, dan policy.json.
2. Tidak membaca data pasar Mamikos.
3. Menolak dokumen yang mengandung email, NIK, nomor telepon pribadi,
   atau jejak listing Mamikos.

Jalankan dari root repo:
    python3 -m ai.src.rag.build_corpus
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from ai.config import ROOT, Settings, load_settings
from ai.data_sources import load_faq, load_policy, load_rooms
from ai.src.data.preprocess import CAMPUSES, haversine_km
from ai.src.knowledge.loader import build_static_knowledge_documents
from ai.src.rag.chunking import CHUNKING_VERSION, chunk_documents

CORPUS_VERSION = "rag-corpus-v2"
CORPUS_DOCS_PATH_NAME = "corpus.jsonl"
CORPUS_MANIFEST_NAME = "corpus_manifest.json"
RAG_CORPUS_DOC_PATH = ROOT / "docs" / "RAG-CORPUS.md"

EXPECTED_BASE_COUNTS = {
    "room": 20,
    "room_summary": 3,
    "property": 1,
    "faq": 22,
    "policy": 16,
    "static_profile": 1,
    "static_faq": 21,
    "market_insight": 4,
}

EMAIL_PATTERN = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
NIK_PATTERN = re.compile(r"(?<!\d)\d{16}(?!\d)")
PHONE_PATTERN = re.compile(r"(?<!\d)(?:\+?62|0)8[1-9][0-9\s\-\.]{6,14}(?!\d)")
MAMIKOS_PATTERN = re.compile(r"mamikos|kos_surabaya_clean|listing_id", re.IGNORECASE)


def _relative(path: Path) -> str:
    return str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)


def _money(value: int | float) -> str:
    return "Rp" + f"{int(round(value)):,}".replace(",", ".")


def _decimal(value: float, digits: int = 2) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def _hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _status_text(status: str) -> str:
    mapping = {
        "tersedia": "tersedia (kamar kosong, siap disewa)",
        "terisi": "terisi (sudah ada penghuni)",
        "belum_terkonfirmasi": "belum terkonfirmasi (status belum dicek pengelola)",
    }
    return mapping.get(status, status)


def _room_sort_key(code: str) -> tuple[str, int]:
    match = re.match(r"([A-Za-z]+)(\d+)", code)
    if not match:
        return code, 0
    return match.group(1), int(match.group(2))


def _metadata_common(source: str, updated_at: str) -> dict[str, Any]:
    return {
        "source": source,
        "is_dummy": True,
        "updated_at": updated_at,
        "corpus_version": CORPUS_VERSION,
    }


def build_room_documents(
    rooms_doc: dict[str, Any], shared_facilities: list[str], updated_at: str
) -> list[dict[str, Any]]:
    location = rooms_doc.get("location") or {}
    subdistrict = str(location.get("subdistrict") or "Rungkut")
    city = str(location.get("city") or "Kota Surabaya")
    documents: list[dict[str, Any]] = []

    for room in rooms_doc.get("rooms") or []:
        code = str(room["room_code"])
        room_type = str(room.get("room_type") or "")
        house = str(room.get("house") or "")
        floor = room.get("floor")
        gender = str(room.get("gender") or "campur")
        size_m2 = float(room.get("size_m2") or 0)
        price = int(room.get("price_monthly") or 0)
        status = str(room.get("status") or "belum_terkonfirmasi")
        has_ac = bool(room.get("has_ac"))
        facilities = [str(item) for item in room.get("facilities") or []]
        bath = "dalam" if "K. Mandi Dalam" in facilities else "luar"
        available_from = room.get("available_from")
        available_text = (
            f" Tersedia mulai {available_from}." if available_from else ""
        )
        room_updated = str(room.get("updated_at") or updated_at)

        text = "\n".join(
            [
                f"Kamar {code} adalah kamar {room_type} di rumah {house}, lantai {floor}.",
                f"Gender penghuni: {gender}.",
                f"Harga sewa: {_money(price)} per bulan.",
                f"Status: {_status_text(status)}.{available_text}",
                f"Ukuran kamar: {size_m2:.0f} m2.",
                f"Pendingin: {'AC' if has_ac else 'kipas angin'}.",
                f"Kamar mandi: {bath}.",
                f"Fasilitas kamar: {', '.join(facilities)}.",
                f"Fasilitas bersama: {', '.join(shared_facilities)}.",
                f"Deskripsi: {room.get('description') or '-'}.",
                f"Lokasi: Kecamatan {subdistrict}, {city}.",
                f"Diperbarui: {room_updated}. Sumber: data dummy UMKM Kost Umik Susi.",
            ]
        )
        metadata = _metadata_common("data/dummy/umkm_rooms.json", room_updated)
        metadata.update(
            {
                "room_code": code,
                "room_type": room_type,
                "house": house,
                "floor": floor,
                "gender": gender,
                "size_m2": size_m2,
                "price_monthly": price,
                "status": status,
                "has_ac": has_ac,
                "has_private_bathroom": bath == "dalam",
                "available_from": available_from,
                "facilities": facilities,
                "shared_facilities": shared_facilities,
                "subdistrict": subdistrict,
                "city": city,
            }
        )
        documents.append(
            {
                "doc_id": f"room:{code}",
                "type": "room",
                "text": text,
                "metadata": metadata,
                "source": "data/dummy/umkm_rooms.json",
                "updated_at": room_updated,
                "content_hash": _hash_text(text),
                "chunking_version": CHUNKING_VERSION,
            }
        )
    return documents


def build_room_summary_documents(
    rooms_doc: dict[str, Any], shared_facilities: list[str], updated_at: str
) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for room in rooms_doc.get("rooms") or []:
        grouped[str(room.get("room_type") or "Tipe Lain")].append(room)

    documents: list[dict[str, Any]] = []
    for room_type in sorted(grouped):
        rooms = sorted(grouped[room_type], key=lambda item: _room_sort_key(str(item["room_code"])))
        codes = [str(room["room_code"]) for room in rooms]
        prices = [int(room["price_monthly"]) for room in rooms]
        sizes = [float(room["size_m2"]) for room in rooms]
        status_counts = Counter(str(room.get("status")) for room in rooms)
        ac_count = sum(1 for room in rooms if room.get("has_ac"))
        private_bath = sum(
            1 for room in rooms if "K. Mandi Dalam" in (room.get("facilities") or [])
        )
        facility_union = sorted(
            {
                str(item).strip()
                for room in rooms
                for item in (room.get("facilities") or [])
                if str(item).strip()
            },
            key=str.casefold,
        )
        slug = room_type.replace(" ", "_")
        text = "\n".join(
            [
                f"Ringkasan kamar {room_type}.",
                f"Jumlah kamar: {len(rooms)}. Kode kamar: {', '.join(codes)}.",
                f"Rentang harga: {_money(min(prices))} sampai {_money(max(prices))} per bulan.",
                f"Rentang ukuran: {min(sizes):.0f} sampai {max(sizes):.0f} m2.",
                f"Pendingin: {'semua kamar ber-AC' if ac_count == len(rooms) else f'{ac_count} dari {len(rooms)} kamar ber-AC'}.",
                f"Kamar mandi dalam: {private_bath} dari {len(rooms)} kamar.",
                (
                    "Status: "
                    + ", ".join(
                        f"{status_counts.get(status, 0)} {status}"
                        for status in ("tersedia", "terisi", "belum_terkonfirmasi")
                    )
                    + "."
                ),
                f"Fasilitas kamar yang tercatat: {', '.join(facility_union)}.",
                f"Fasilitas bersama: {', '.join(shared_facilities)}.",
                f"Diperbarui: {updated_at}. Sumber: data dummy UMKM Kost Umik Susi.",
            ]
        )
        metadata = _metadata_common("data/dummy/umkm_rooms.json", updated_at)
        metadata.update(
            {
                "room_type": room_type,
                "room_codes": codes,
                "price_min": min(prices),
                "price_max": max(prices),
                "status_counts": dict(status_counts),
                "has_ac_any": ac_count > 0,
                "has_ac_all": ac_count == len(rooms),
                "private_bathroom_count": private_bath,
            }
        )
        documents.append(
            {
                "doc_id": f"room_summary:{slug}",
                "type": "room_summary",
                "text": text,
                "metadata": metadata,
                "source": "data/dummy/umkm_rooms.json",
                "updated_at": updated_at,
                "content_hash": _hash_text(text),
                "chunking_version": CHUNKING_VERSION,
            }
        )
    return documents


def build_property_document(
    rooms_doc: dict[str, Any], shared_facilities: list[str], updated_at: str
) -> dict[str, Any]:
    location = rooms_doc.get("location") or {}
    subdistrict = str(location.get("subdistrict") or "Rungkut")
    city = str(location.get("city") or "Kota Surabaya")
    rooms = rooms_doc.get("rooms") or []
    codes = [str(room["room_code"]) for room in rooms]
    front = [str(room["room_code"]) for room in rooms if room.get("house") == "depan"]
    back = [str(room["room_code"]) for room in rooms if room.get("house") == "belakang"]
    prices = [int(room["price_monthly"]) for room in rooms]
    status_counts = Counter(str(room.get("status")) for room in rooms)
    type_counts = Counter(str(room.get("room_type")) for room in rooms)
    ac_codes = [str(room["room_code"]) for room in rooms if room.get("has_ac")]

    map_url = str(location.get("map_url") or "")
    match = re.search(r"q=(-?\d+(?:\.\d+)?),\s*(-?\d+(?:\.\d+)?)", map_url)
    coordinates = (float(match.group(1)), float(match.group(2))) if match else (None, None)

    distance_lines = []
    if coordinates[0] is not None and coordinates[1] is not None:
        distances = {
            name: float(haversine_km(coordinates[0], coordinates[1], lat, lon))
            for name, (lat, lon) in CAMPUSES.items()
        }
        nearest = sorted(distances.items(), key=lambda item: item[1])[:3]
        distance_lines.append(
            "Jarak ke kampus: "
            + "; ".join(
                f"{name.replace('_', ' ')} {_decimal(distance)} km"
                for name, distance in nearest
            )
            + "."
        )

    text = "\n".join(
        [
            "Kost Umik Susi adalah kos campur di Kecamatan "
            f"{subdistrict}, {city}. Seluruh data kamar adalah data dummy.",
            f"Jumlah kamar: {len(rooms)}. Kode kamar: {', '.join(codes)}.",
            f"Rumah depan: {len(front)} kamar ({', '.join(front)}).",
            f"Rumah belakang: {len(back)} kamar ({', '.join(back)}).",
            "Tipe kamar: "
            + ", ".join(f"{room_type} {count} kamar" for room_type, count in sorted(type_counts.items()))
            + ".",
            f"Kamar ber-AC: {len(ac_codes)} kamar ({', '.join(ac_codes)}).",
            f"Harga sewa: {_money(min(prices))} sampai {_money(max(prices))} per bulan.",
            "Status ketersediaan: "
            + ", ".join(
                f"{status_counts.get(status, 0)} {status}"
                for status in ("tersedia", "terisi", "belum_terkonfirmasi")
            )
            + ".",
            f"Fasilitas bersama: {', '.join(shared_facilities)}.",
            f"Lokasi: Kecamatan {subdistrict}, {city}.",
            *distance_lines,
            f"Peta lokasi: {map_url or '-'}.",
            f"Alamat dummy: {location.get('address') or '-'}.",
            f"Diperbarui: {updated_at}. Sumber: data dummy UMKM Kost Umik Susi.",
        ]
    )
    metadata = _metadata_common("data/dummy/umkm_rooms.json", updated_at)
    metadata.update(
        {
            "property_name": "Kost Umik Susi",
            "subdistrict": subdistrict,
            "city": city,
            "room_count": len(rooms),
            "room_codes": codes,
            "price_min": min(prices),
            "price_max": max(prices),
            "status_counts": dict(status_counts),
            "type_counts": dict(type_counts),
            "ac_room_codes": ac_codes,
            "shared_facilities": shared_facilities,
            "latitude": coordinates[0],
            "longitude": coordinates[1],
        }
    )
    return {
        "doc_id": "property:overview",
        "type": "property",
        "text": text,
        "metadata": metadata,
        "source": "data/dummy/umkm_rooms.json",
        "updated_at": updated_at,
        "content_hash": _hash_text(text),
        "chunking_version": CHUNKING_VERSION,
    }


def build_faq_documents(faq_doc: dict[str, Any], updated_at: str) -> list[dict[str, Any]]:
    documents: list[dict[str, Any]] = []
    for faq in faq_doc.get("faqs") or []:
        faq_id = str(faq["id"])
        question = str(faq.get("question") or "").strip()
        answer = str(faq.get("answer") or "").strip()
        tags = [str(tag) for tag in faq.get("tags") or []]
        faq_updated = str(faq.get("updated_at") or updated_at)
        text = "\n".join(
            [
                f"Pertanyaan: {question}",
                f"Jawaban: {answer}",
                f"Kategori: {faq.get('intent') or 'umum'}. Tag: {', '.join(tags)}.",
                f"Diperbarui: {faq_updated}. Sumber: FAQ dummy Kost Umik Susi.",
            ]
        )
        metadata = _metadata_common("data/dummy/faq.json", faq_updated)
        metadata.update(
            {
                "faq_id": faq_id,
                "question": question,
                "intent": faq.get("intent"),
                "tags": tags,
                "is_dummy": bool(faq.get("is_dummy", faq_doc.get("is_dummy", True))),
            }
        )
        documents.append(
            {
                "doc_id": f"faq:{faq_id}",
                "type": "faq",
                "text": text,
                "metadata": metadata,
                "source": "data/dummy/faq.json",
                "updated_at": faq_updated,
                "content_hash": _hash_text(text),
                "chunking_version": CHUNKING_VERSION,
            }
        )
    return documents


def build_policy_documents(policy_doc: dict[str, Any], updated_at: str) -> list[dict[str, Any]]:
    documents: list[dict[str, Any]] = []
    for item in policy_doc.get("items") or []:
        topic = str(item["topic"])
        topic_label = topic.replace("_", " ")
        rule = str(item.get("rule") or "").strip()
        policy_updated = str(item.get("updated_at") or updated_at)
        text = "\n".join(
            [
                f"Aturan {topic_label}: {rule}",
                f"Topik: {topic_label}.",
                f"Diperbarui: {policy_updated}. Sumber: policy dummy Kost Umik Susi.",
            ]
        )
        metadata = _metadata_common("data/dummy/policy.json", policy_updated)
        metadata.update(
            {
                "topic": topic,
                "topic_label": topic_label,
                "rule": rule,
                "is_dummy": bool(item.get("is_dummy", policy_doc.get("is_dummy", True))),
            }
        )
        documents.append(
            {
                "doc_id": f"policy:{topic}",
                "type": "policy",
                "text": text,
                "metadata": metadata,
                "source": "data/dummy/policy.json",
                "updated_at": policy_updated,
                "content_hash": _hash_text(text),
                "chunking_version": CHUNKING_VERSION,
            }
        )
    return documents


def build_base_documents(settings: Settings | None = None) -> list[dict[str, Any]]:
    settings = settings or load_settings()
    rooms_doc = load_rooms(settings)
    faq_doc = load_faq(settings)
    policy_doc = load_policy(settings)

    updated_at = str(
        rooms_doc.get("updated_at")
        or faq_doc.get("updated_at")
        or policy_doc.get("updated_at")
        or datetime.now(timezone.utc).date().isoformat()
    )
    shared_facilities = [str(item) for item in rooms_doc.get("shared_facilities") or []]

    documents = [
        *build_room_documents(rooms_doc, shared_facilities, updated_at),
        *build_room_summary_documents(rooms_doc, shared_facilities, updated_at),
        build_property_document(rooms_doc, shared_facilities, updated_at),
        *build_faq_documents(faq_doc, updated_at),
        *build_policy_documents(policy_doc, updated_at),
        *build_static_knowledge_documents(CORPUS_VERSION),
    ]
    return documents


def _walk_strings(value: Any) -> Iterable[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _walk_strings(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _walk_strings(item)


def _normalize_digits(value: str) -> str:
    digits = re.sub(r"\D", "", value)
    if digits.startswith("62"):
        digits = "0" + digits[2:]
    return digits


def allowed_manager_phones(rooms_doc: dict[str, Any]) -> set[str]:
    location = rooms_doc.get("location") or {}
    raw = str(location.get("whatsapp") or "").strip()
    if not raw:
        return set()
    return {_normalize_digits(raw)}


def audit_corpus(
    documents: list[dict[str, Any]], allowed_phones: set[str]
) -> dict[str, Any]:
    pii_findings: list[dict[str, str]] = []
    mamikos_findings: list[dict[str, str]] = []

    for document in documents:
        doc_id = str(document["doc_id"])
        haystacks = [document.get("source", ""), *list(_walk_strings(document.get("metadata") or {}))]
        haystacks.extend([document.get("text", "")])
        for haystack in haystacks:
            text = str(haystack)
            if MAMIKOS_PATTERN.search(text):
                mamikos_findings.append({"doc_id": doc_id, "match": MAMIKOS_PATTERN.search(text).group(0)})

        for text in [str(document.get("text", "")), *map(str, _walk_strings(document.get("metadata") or {}))]:
            for match in EMAIL_PATTERN.finditer(text):
                pii_findings.append({"doc_id": doc_id, "kind": "email", "match": match.group(0)})
            for match in NIK_PATTERN.finditer(text):
                pii_findings.append({"doc_id": doc_id, "kind": "nik", "match": match.group(0)})
            for match in PHONE_PATTERN.finditer(text):
                normalized = _normalize_digits(match.group(0))
                if normalized not in allowed_phones:
                    pii_findings.append(
                        {"doc_id": doc_id, "kind": "phone", "match": match.group(0)}
                    )

    return {
        "pii_findings": pii_findings,
        "mamikos_findings": mamikos_findings,
        "pii_count": len(pii_findings),
        "mamikos_count": len(mamikos_findings),
        "allowed_manager_phones": sorted(allowed_phones),
    }


def validate_corpus(documents: list[dict[str, Any]]) -> None:
    counts = Counter(str(document["type"]) for document in documents)
    for doc_type, minimum in EXPECTED_BASE_COUNTS.items():
        actual = counts.get(doc_type, 0)
        if doc_type in {"room", "room_summary", "property", "static_profile"} and actual != minimum:
            raise ValueError(f"Jumlah dokumen {doc_type} harus {minimum}, ditemukan {actual}.")
        if doc_type in {"faq", "policy", "static_faq", "market_insight"} and actual < minimum:
            raise ValueError(f"Jumlah dokumen {doc_type} minimal {minimum}, ditemukan {actual}.")

    doc_ids = [str(document["doc_id"]) for document in documents]
    if len(doc_ids) != len(set(doc_ids)):
        raise ValueError("doc_id duplikat pada corpus.")
    for document in documents:
        for field in ("doc_id", "type", "text", "metadata", "source", "updated_at", "content_hash"):
            if not document.get(field):
                raise ValueError(f"Dokumen {document.get('doc_id')} tidak memiliki field {field}.")


def corpus_content_hash(documents: list[dict[str, Any]]) -> str:
    payload = "\n".join(
        f"{document['doc_id']}|{document['updated_at']}|{document['content_hash']}"
        for document in sorted(documents, key=lambda item: item["doc_id"])
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def save_corpus(
    documents: list[dict[str, Any]],
    manifest: dict[str, Any],
    index_dir: Path,
) -> tuple[Path, Path]:
    index_dir.mkdir(parents=True, exist_ok=True)
    docs_path = index_dir / CORPUS_DOCS_PATH_NAME
    manifest_path = index_dir / CORPUS_MANIFEST_NAME
    with docs_path.open("w", encoding="utf-8") as handle:
        for document in documents:
            handle.write(json.dumps(document, ensure_ascii=False, sort_keys=True) + "\n")
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return docs_path, manifest_path


def load_corpus(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(f"Corpus tidak ditemukan: {path}. Jalankan build_corpus dulu.")
    documents = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                documents.append(json.loads(line))
    return documents


def render_corpus_doc(
    documents: list[dict[str, Any]], manifest: dict[str, Any], chunk_counts: Counter[str]
) -> str:
    counts = Counter(str(document["type"]) for document in documents)
    base_counts = manifest["base_counts_by_type"]
    chunk_rows = "\n".join(
        f"| `{doc_type}` | {base_counts.get(doc_type, 0)} | {counts.get(doc_type, 0)} |"
        for doc_type in ("room", "room_summary", "property", "faq", "policy")
    )
    return f"""# Corpus RAG Kost Umik Susi

Status: **dummy**. Corpus ini dibangun hanya dari data internal UMKM di
`data/dummy/`. Tidak ada listing pasar Mamikos di dalam corpus.

| Item | Nilai |
|---|---|
| Corpus version | `{manifest['corpus_version']}` |
| Chunking version | `{manifest['chunking_version']}` |
| Dokumen dasar | **{manifest['base_doc_count']}** |
| Chunk terindeks | **{manifest['doc_count']}** |
| Sumber | `umkm_rooms.json`, `faq.json`, `policy.json` |
| Temuan PII | **{manifest['pii_findings']}** |
| Temuan Mamikos | **{manifest['mamikos_findings']}** |
| Content hash | `{manifest['content_hash']}` |
| File dokumen | `{manifest['documents_path']}` |
| Dibuat | `{manifest['created_at']}` |

## 1. Komposisi dokumen

| Tipe | Dokumen dasar | Chunk |
|---|---:|---:|
{chunk_rows}
| **Total** | **{manifest['base_doc_count']}** | **{manifest['doc_count']}** |

- `room`: satu dokumen utuh per kamar UMKM, berisi kode, tipe, rumah, lantai,
  harga, status, ukuran, pendingin, kamar mandi, fasilitas, dan deskripsi.
- `room_summary`: satu ringkasan per tipe kamar (`Tipe_A`, `Tipe_B`, `Tipe_C`).
- `property`: satu overview lokasi, jumlah kamar, sebaran status, fasilitas
  bersama, dan jarak ke kampus.
- `faq`: satu dokumen per pasangan pertanyaan dan jawaban kanonis.
- `policy`: satu dokumen per aturan. Teks policy saat ini pendek, sehingga
  seluruh policy menghasilkan satu chunk. Chunker tetap mendukung pemecahan
  200 sampai 400 token dengan overlap 50 untuk teks panjang.

## 2. Skema dokumen

Setiap baris `corpus.jsonl` memiliki field berikut:

```json
{{
  "doc_id": "room:A1",
  "type": "room",
  "text": "Kamar A1 adalah kamar Tipe A ...",
  "metadata": {{
    "room_code": "A1",
    "room_type": "Tipe A",
    "price_monthly": 1500000,
    "status": "tersedia",
    "has_ac": true,
    "source": "data/dummy/umkm_rooms.json",
    "is_dummy": true
  }},
  "source": "data/dummy/umkm_rooms.json",
  "updated_at": "2026-11-13",
  "content_hash": "sha256...",
  "chunking_version": "{manifest['chunking_version']}",
  "chunk_id": "room:A1",
  "chunk_index": 0,
  "chunk_count": 1,
  "token_count": 88
}}
```

Field `doc_id` adalah identitas logis. Field `chunk_id` adalah identitas chunk
yang dipakai vector index. Untuk dokumen satu chunk, nilainya sama.

## 3. Metadata per tipe

| Tipe | Metadata wajib |
|---|---|
| `room` | `room_code`, `room_type`, `house`, `floor`, `gender`, `size_m2`, `price_monthly`, `status`, `has_ac`, `has_private_bathroom`, `facilities`, `subdistrict` |
| `room_summary` | `room_type`, `room_codes`, `price_min`, `price_max`, `status_counts`, `has_ac_any`, `private_bathroom_count` |
| `property` | `room_count`, `room_codes`, `price_min`, `price_max`, `status_counts`, `shared_facilities`, `subdistrict`, `latitude`, `longitude` |
| `faq` | `faq_id`, `question`, `intent`, `tags` |
| `policy` | `topic`, `rule` |

Semua metadata memuat `source`, `updated_at`, `is_dummy`, dan
`corpus_version`.

## 4. Audit isolasi dan PII

Audit dijalankan otomatis setiap kali corpus dibangun.

1. Sumber yang dibaca hanya tiga file UMKM. Tidak ada pembacaan
   `data/kos_surabaya_clean_v2.parquet` atau file Mamikos lain.
2. Pola `mamikos`, `kos_surabaya_clean`, dan `listing_id` ditolak.
3. Email ditolak.
4. NIK 16 digit ditolak.
5. Nomor telepon yang mirip nomor pribadi ditolak, kecuali nomor pengelola
   yang sudah tercatat pada data UMKM.
6. Hasil audit saat ini: **{manifest['pii_findings']} temuan PII** dan
   **{manifest['mamikos_findings']} temuan Mamikos**.

Nomor pengelola tidak dimasukkan ke teks corpus. Jika kontak dibutuhkan,
chatbot memakai tautan eskalasi dari lapisan aplikasi, bukan dari retrieval.

## 5. Aturan pembaruan

1. Ubah data sumber di `data/dummy/` atau endpoint internal.
2. Jalankan `python3 -m ai.src.rag.build_corpus`.
3. Jalankan `python3 -m ai.src.rag.build_index`.
4. Index mendeteksi perubahan lewat hash `doc_id + updated_at + text`.
5. Jika hash berubah, index dibangun ulang karena model TF-IDF dan SVD
   di-fit pada corpus. Untuk corpus kecil ini rebuild lebih murah dan lebih
   aman daripada update parsial yang mengubah ruang vektor.

## 6. Keterbatasan

1. Seluruh fakta kamar, FAQ, dan policy masih dummy dan belum diverifikasi
   pengelola.
2. Corpus tidak memuat foto, denah, atau data pembayaran.
3. Policy yang sangat pendek belum menguji chunking panjang secara nyata.
   Chunker diuji lewat batas token, bukan lewat policy produksi.
4. Corpus tidak memuat data penghuni, data booking, atau kontak pribadi.
5. Status kamar dapat berubah tanpa perubahan teks jika sumber tidak
   memperbarui `updated_at`. Lapisan aplikasi tetap harus membaca status
   terbaru dari sumber terstruktur.

## 7. Reproduksi

```bash
python3 -m ai.src.rag.build_corpus
```

Output:

- `{manifest['documents_path']}`
- `{manifest['manifest_path']}`
- `docs/RAG-CORPUS.md`
"""


def build_corpus(
    settings: Settings | None = None,
    write_docs: bool = True,
) -> dict[str, Any]:
    settings = settings or load_settings()
    rooms_doc = load_rooms(settings)
    base_documents = build_base_documents(settings)
    validate_corpus(base_documents)

    audit = audit_corpus(base_documents, allowed_manager_phones(rooms_doc))
    if audit["pii_count"] or audit["mamikos_count"]:
        raise RuntimeError(
            "Audit corpus gagal: "
            + json.dumps(
                {
                    "pii": audit["pii_findings"][:10],
                    "mamikos": audit["mamikos_findings"][:10],
                },
                ensure_ascii=False,
            )
        )

    documents = chunk_documents(base_documents)

    chunk_counts = Counter(str(document["type"]) for document in documents)
    base_counts = Counter(str(document["type"]) for document in base_documents)
    content_hash = corpus_content_hash(documents)
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    index_dir = settings.index_dir
    docs_path = index_dir / CORPUS_DOCS_PATH_NAME
    manifest_path = index_dir / CORPUS_MANIFEST_NAME

    manifest = {
        "corpus_version": CORPUS_VERSION,
        "chunking_version": CHUNKING_VERSION,
        "created_at": created_at,
        "base_doc_count": len(base_documents),
        "doc_count": len(documents),
        "base_counts_by_type": dict(base_counts),
        "counts_by_type": dict(chunk_counts),
        "content_hash": content_hash,
        "documents_path": _relative(docs_path),
        "manifest_path": _relative(manifest_path),
        "source_files": [
            "data/dummy/umkm_rooms.json",
            "data/dummy/faq.json",
            "data/dummy/policy.json",
            "data/knowledge/property_profile.json",
            "data/knowledge/static_faq.json",
            "data/knowledge/market_insights.json",
        ],
        "pii_findings": audit["pii_count"],
        "mamikos_findings": audit["mamikos_count"],
        "allowed_manager_phones": audit["allowed_manager_phones"],
        "chunk_token_stats": {
            "min": min(int(document["token_count"]) for document in documents),
            "max": max(int(document["token_count"]) for document in documents),
        },
        "document_hashes": {
            document["chunk_id"]: document["content_hash"] for document in documents
        },
    }

    save_corpus(documents, manifest, index_dir)

    if write_docs:
        RAG_CORPUS_DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
        RAG_CORPUS_DOC_PATH.write_text(
            render_corpus_doc(documents, manifest, chunk_counts), encoding="utf-8"
        )

    summary = {
        "base_doc_count": manifest["base_doc_count"],
        "chunk_count": manifest["doc_count"],
        "counts_by_type": dict(chunk_counts),
        "pii_findings": audit["pii_count"],
        "mamikos_findings": audit["mamikos_count"],
        "content_hash": content_hash,
        "documents_path": _relative(docs_path),
        "manifest_path": _relative(manifest_path),
        "docs_path": _relative(RAG_CORPUS_DOC_PATH),
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return summary


def main() -> int:
    build_corpus()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
