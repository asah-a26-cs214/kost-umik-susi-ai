"""Loader terstruktur untuk Static Knowledge, Fallback Knowledge, dan Dynamic Adapter.

Pemisahan arsitektur:
1. Static Knowledge (`data/knowledge/*.json`): fakta terverifikasi dari wawancara
   pengelola, profil kost, FAQ publik, dan wawasan agregat pasar Surabaya.
2. Fallback Knowledge (`data/knowledge/fallback_guidance.json`): respons terstruktur
   saat informasi belum tersedia, di luar cakupan, atau membutuhkan data dinamis.
3. Dynamic Knowledge (`DynamicKnowledgeAdapter`): titik integrasi database masa depan
   (aktif hanya bila `ROOMS_SOURCE=api` dan `ROOMS_API_URL` dikonfigurasi).
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ai.config import ROOT, Settings
from ai.src.rag.chunking import CHUNKING_VERSION

KNOWLEDGE_DIR = ROOT / "data" / "knowledge"
STATIC_PROFILE_PATH = KNOWLEDGE_DIR / "property_profile.json"
STATIC_FAQ_PATH = KNOWLEDGE_DIR / "static_faq.json"
MARKET_INSIGHTS_PATH = KNOWLEDGE_DIR / "market_insights.json"
FALLBACK_GUIDANCE_PATH = KNOWLEDGE_DIR / "fallback_guidance.json"

STATIC_KB_VERSION = "static-kb-v1"

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"File knowledge base tidak ditemukan: {path}")
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def _hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_static_profile(path: Path = STATIC_PROFILE_PATH) -> dict[str, Any]:
    return _read_json(path)


def load_static_faq(path: Path = STATIC_FAQ_PATH) -> dict[str, Any]:
    return _read_json(path)


def load_market_insights(path: Path = MARKET_INSIGHTS_PATH) -> dict[str, Any]:
    return _read_json(path)


def load_fallback_guidance(path: Path = FALLBACK_GUIDANCE_PATH) -> dict[str, Any]:
    return _read_json(path)


def is_dynamic_db_connected(settings: Settings | None) -> bool:
    """True hanya jika sumber data kamar dinamis via API/DB sudah diaktifkan."""
    if settings is None:
        return False
    return settings.rooms_source == "api" and bool(settings.rooms_api_url)


@dataclass(frozen=True)
class DynamicKnowledgeAdapter:
    """Adapter siap-integrasi untuk data dinamis dari database (fase berikutnya)."""

    connected: bool
    source_mode: str
    endpoint: str | None = None

    @classmethod
    def from_settings(cls, settings: Settings | None) -> "DynamicKnowledgeAdapter":
        if settings is None:
            return cls(connected=False, source_mode="static_only", endpoint=None)
        connected = is_dynamic_db_connected(settings)
        return cls(
            connected=connected,
            source_mode="dynamic_api" if connected else "static_only",
            endpoint=settings.rooms_api_url if connected else None,
        )

    def status_dict(self) -> dict[str, Any]:
        return {
            "dynamic_db_connected": self.connected,
            "mode": self.source_mode,
            "ready_for_integration": True,
        }


def get_fallback_message(key: str, **kwargs: Any) -> str:
    """Ambil template respons fallback terstruktur dari `fallback_guidance.json`."""
    guidance = load_fallback_guidance()
    responses = guidance.get("responses") or {}
    template = str(
        responses.get(key)
        or responses.get("insufficient_knowledge")
        or "Maaf, informasi tersebut belum tersedia. Silakan hubungi pengelola."
    )
    params = {
        "whatsapp": guidance.get("manager_whatsapp_display", "0813-1089-2977"),
        "whatsapp_url": guidance.get("manager_whatsapp_url", "https://wa.me/6281310892977"),
        "room_note": "",
        **kwargs,
    }
    return template.format(**params)


def match_static_faq(message: str, min_overlap: float = 0.55) -> dict[str, Any] | None:
    """Pencocokan ringan berbasis kata kunci & tag untuk fallback statis tanpa LLM."""
    tokens = set(_TOKEN_RE.findall(message.lower()))
    if not tokens:
        return None
    stopwords = {
        "apa", "apakah", "ada", "di", "ke", "yang", "dan", "atau", "untuk", "ini",
        "itu", "ya", "kak", "bu", "pak", "saya", "bisa", "boleh", "berapa", "bagaimana",
        "gimana", "kost", "kos", "umik", "susi", "nya", "ga", "gak", "tidak", "kamar",
        "saja", "aja", "per", "bulan", "bulanan", "sewa", "sini", "situ", "mau", "ingin",
    }
    query_terms = tokens - stopwords
    if not query_terms:
        return None

    best_entry: dict[str, Any] | None = None
    best_score = 0.0
    msg_lower = message.lower()
    for entry in load_static_faq().get("entries") or []:
        haystack = " ".join(
            [
                str(entry.get("question") or ""),
                str(entry.get("topic") or "").replace("_", " "),
                " ".join(str(tag) for tag in (entry.get("tags") or [])),
            ]
        ).lower()
        entry_terms = set(_TOKEN_RE.findall(haystack)) - stopwords
        if not entry_terms:
            continue
        overlap = len(query_terms & entry_terms)
        tag_hits = sum(
            1
            for tag in (entry.get("tags") or [])
            if str(tag).strip().lower() and str(tag).strip().lower() in msg_lower
        )
        if overlap == 0 and tag_hits == 0:
            continue
        score = (overlap / max(1, min(len(query_terms), 4))) + (0.5 * tag_hits)
        if score > best_score:
            best_score = score
            best_entry = entry

    if best_entry and best_score >= min_overlap:
        return best_entry
    return None


def build_static_knowledge_documents(corpus_version: str = "rag-corpus-v2") -> list[dict[str, Any]]:
    """Konversi seluruh static knowledge terkurasi menjadi dokumen RAG terstruktur."""
    documents: list[dict[str, Any]] = []

    # 1. Static property profile (terverifikasi dari wawancara + snapshot profil)
    profile_doc = load_static_profile()
    prop = profile_doc.get("property") or {}
    region = prop.get("region") or {}
    building = prop.get("building") or {}
    facilities = prop.get("facilities") or {}
    electricity = prop.get("electricity") or {}
    management = prop.get("management") or {}
    profile_updated = str(profile_doc.get("updated_at") or "2026-12-08")

    profile_text = "\n".join(
        [
            f"Profil Resmi (Statis Terverifikasi) {prop.get('name', 'Kost Umik Susi')}.",
            f"Jenis kost: {prop.get('gender_description', 'Kost Umik Susi adalah kost putra.')}",
            (
                f"Lokasi wilayah: Kecamatan {region.get('subdistrict', 'Rungkut')}, "
                f"{region.get('city', 'Kota Surabaya')}, Provinsi {region.get('province', 'Jawa Timur')} "
                f"(area sekitar {region.get('nearest_campus_label', 'UPN Veteran Jawa Timur')})."
            ),
            f"Akses jalan: {'Jalan menuju kost bisa dilewati mobil.' if region.get('car_accessible') else 'Informasi akses mobil belum tersedia.'}",
            f"Bangunan: Terdiri dari {', '.join(building.get('houses') or [])}. {building.get('back_house_size_note', '')} {building.get('front_house_size_note', '')}",
            f"Fasilitas umum kamar: {', '.join(facilities.get('common_room_facilities') or [])}.",
            f"Fasilitas opsional sebagian kamar: {', '.join(facilities.get('optional_room_facilities') or [])}.",
            f"Fasilitas bersama terkonfirmasi: {', '.join(facilities.get('confirmed_shared_facilities') or [])}.",
            f"Tidak tersedia: {', '.join(facilities.get('not_available') or [])}.",
            f"Listrik: {electricity.get('note', '')}",
            f"Pengelolaan & survei: {management.get('survey_hours', '')} {management.get('response_hours', '')}",
            f"Perawatan: {management.get('maintenance_policy', '')}",
            f"Catatan data dinamis: {prop.get('dynamic_data_notice', '')}",
        ]
    )
    documents.append(
        {
            "doc_id": "static_profile:kost_umik_susi",
            "type": "static_profile",
            "text": profile_text,
            "metadata": {
                "source": "data/knowledge/property_profile.json",
                "knowledge_layer": "static",
                "is_dummy": False,
                "updated_at": profile_updated,
                "corpus_version": corpus_version,
                "kb_version": STATIC_KB_VERSION,
                "subdistrict": region.get("subdistrict", "Rungkut"),
                "city": region.get("city", "Kota Surabaya"),
                "province": region.get("province", "Jawa Timur"),
                "gender": prop.get("gender", "putra"),
            },
            "source": "data/knowledge/property_profile.json",
            "updated_at": profile_updated,
            "content_hash": _hash_text(profile_text),
            "chunking_version": CHUNKING_VERSION,
        }
    )

    # 2. Curated static FAQ (dari FAQ publik + wawancara pengelola)
    faq_doc = load_static_faq()
    faq_updated = str(faq_doc.get("updated_at") or "2026-12-08")
    for entry in faq_doc.get("entries") or []:
        entry_id = str(entry["id"])
        question = str(entry.get("question") or "").strip()
        answer = str(entry.get("answer") or "").strip()
        tags = [str(tag) for tag in entry.get("tags") or []]
        text = "\n".join(
            [
                f"Pertanyaan (FAQ Terverifikasi): {question}",
                f"Jawaban: {answer}",
                f"Topik: {entry.get('topic', 'umum')} | Kategori: {entry.get('category', 'umum')}.",
                f"Tag: {', '.join(tags)}.",
                f"Diperbarui: {faq_updated}. Sumber: basis pengetahuan statis terverifikasi Kost Umik Susi.",
            ]
        )
        documents.append(
            {
                "doc_id": f"static_faq:{entry_id}",
                "type": "static_faq",
                "text": text,
                "metadata": {
                    "source": "data/knowledge/static_faq.json",
                    "knowledge_layer": "static",
                    "is_dummy": False,
                    "updated_at": faq_updated,
                    "corpus_version": corpus_version,
                    "kb_version": STATIC_KB_VERSION,
                    "faq_id": entry_id,
                    "topic": entry.get("topic"),
                    "category": entry.get("category"),
                    "intent": entry.get("intent"),
                    "question": question,
                    "tags": tags,
                },
                "source": "data/knowledge/static_faq.json",
                "updated_at": faq_updated,
                "content_hash": _hash_text(text),
                "chunking_version": CHUNKING_VERSION,
            }
        )

    # 3. Curated market insights (agregat data pasar Surabaya, tanpa listing mentah)
    insights_doc = load_market_insights()
    insights_updated = str(insights_doc.get("updated_at") or "2026-12-08")
    disclaimer = str(insights_doc.get("disclaimer") or "")
    for item in insights_doc.get("insights") or []:
        item_id = str(item["id"])
        title = str(item.get("title") or "").strip()
        body = str(item.get("text") or "").strip()
        tags = [str(tag) for tag in item.get("tags") or []]
        text = "\n".join(
            [
                f"Wawasan Pasar Kos Surabaya: {title}",
                body,
                f"Catatan: {disclaimer}",
                f"Tag: {', '.join(tags)}.",
            ]
        )
        documents.append(
            {
                "doc_id": f"market_insight:{item_id}",
                "type": "market_insight",
                "text": text,
                "metadata": {
                    "source": "data/knowledge/market_insights.json",
                    "knowledge_layer": "static",
                    "is_dummy": False,
                    "updated_at": insights_updated,
                    "corpus_version": corpus_version,
                    "kb_version": STATIC_KB_VERSION,
                    "topic": item.get("topic"),
                    "title": title,
                    "tags": tags,
                },
                "source": "data/knowledge/market_insights.json",
                "updated_at": insights_updated,
                "content_hash": _hash_text(text),
                "chunking_version": CHUNKING_VERSION,
            }
        )

    return documents
