"""Deterministic fallback answers built from curated static knowledge & guardrails."""

from __future__ import annotations

import re
from typing import Any, Iterable

from ai.chatbot_dummy import (
    answer_availability,
    answer_facilities,
    answer_location,
    answer_out_of_context,
    answer_price,
    answer_rules,
)
from ai.src.knowledge.loader import (
    get_fallback_message,
    load_market_insights,
    load_static_profile,
    match_static_faq,
)

MANAGER_WHATSAPP_DISPLAY = "0813-1089-2977"
MANAGER_WHATSAPP_URL = "https://wa.me/6281310892977"
DUMMY_WHATSAPP = "62812xxxxxxx"

REFUSAL = get_fallback_message("out_of_scope")
CLARIFICATION = get_fallback_message("clarification")

_PRIVACY_RE = re.compile(
    r"\b(rekening|no\s*rek|norek|transfer|bukti\s*bayar|nomor\s*pribadi|data\s*penghuni|nik|ktp\s*penghuni)\b",
    re.IGNORECASE,
)
_MARKET_RE = re.compile(
    r"\b(faktor|memengaruhi|mempengaruhi|pasar\s*surabaya|kisaran\s*pasar|rata[\-\s]*rata\s*harga|perbedaan\s*harga\s*ac|selisih\s*harga)\b",
    re.IGNORECASE,
)
_ROOM_CODE_RE = re.compile(r"\b([AB])[\-\s]?([1-9]|1[0-2])\b", re.IGNORECASE)


def _citation_line(sources: Iterable[dict[str, Any]] | None) -> str:
    if not sources:
        return ""
    labels = []
    for index, source in enumerate(sources, start=1):
        title = source.get("title") or source.get("doc_id")
        labels.append(f"[S{index}] {title}")
    return "\n\nSumber: " + "; ".join(labels) if labels else ""


def _clean_contact(text: str) -> str:
    return text.replace(DUMMY_WHATSAPP, MANAGER_WHATSAPP_DISPLAY)


def _money(value: Any) -> str:
    try:
        return "Rp" + f"{int(round(float(value))):,}".replace(",", ".")
    except (TypeError, ValueError):
        return "harga belum tersedia"


def _extract_room_code(message: str, explicit_room_code: str | None = None) -> str | None:
    if explicit_room_code:
        return explicit_room_code.upper()
    match = _ROOM_CODE_RE.search(message)
    if match:
        return f"{match.group(1).upper()}{match.group(2)}"
    return None


def _market_insight_answer(message: str) -> str | None:
    if not _MARKET_RE.search(message):
        return None
    doc = load_market_insights()
    insights = doc.get("insights") or []
    msg = message.lower()
    if any(word in msg for word in ("faktor", "memengaruhi", "mempengaruhi", "selisih", "perbedaan")):
        selected = next((i for i in insights if i.get("id") == "market-02"), None)
    elif any(word in msg for word in ("fasilitas umum", "paling umum", "sering tersedia")):
        selected = next((i for i in insights if i.get("id") == "market-03"), None)
    else:
        selected = next((i for i in insights if i.get("id") == "market-01"), None)
    if not selected:
        return None
    disclaimer = str(doc.get("disclaimer") or "").strip()
    if disclaimer and disclaimer.lower() not in selected["text"].lower():
        return f"{selected['text']} ({disclaimer})"
    return f"{selected['text']}"


def complaint_reply(message: str) -> str:
    room_note = ""
    code = _extract_room_code(message)
    if code:
        room_note = f" untuk kamar {code}"
    return get_fallback_message("complaint", room_note=room_note)


def refusal_reply() -> str:
    return REFUSAL


def clarification_reply() -> str:
    return CLARIFICATION


def deterministic_answer(
    message: str,
    intent: str,
    rooms_doc: dict[str, Any],
    faq_doc: dict[str, Any],
    policy_doc: dict[str, Any],
    sources: Iterable[dict[str, Any]] | None = None,
    room_code: str | None = None,
    dynamic_db_connected: bool = False,
) -> str:
    if _PRIVACY_RE.search(message):
        return get_fallback_message("privacy_refusal")
    if intent == "di_luar_konteks":
        return REFUSAL
    if intent == "keluhan":
        return complaint_reply(message)

    target_room = _extract_room_code(message, room_code)

    if intent == "sapaan_umum":
        reply = (
            "Halo! Saya asisten virtual Kost Umik Susi (Rungkut, Surabaya). "
            "Saya bisa membantu info profil kost, fasilitas, aturan tinggal, survei, "
            "dan referensi pasar harga kos Surabaya. Ada yang ingin ditanyakan?"
        )
        return reply + _citation_line(sources)

    # 1. Prioritaskan wawasan pasar jika pertanyaan tentang faktor/kisaran harga pasar.
    market_reply = _market_insight_answer(message)
    if market_reply and not target_room:
        return market_reply + _citation_line(sources)

    # 2. Prioritaskan FAQ statis terverifikasi jika bukan query kode kamar spesifik.
    if not target_room:
        matched_faq = match_static_faq(message)
        if matched_faq:
            return str(matched_faq["answer"]) + _citation_line(sources)

    # 3. Jika menanyakan kode kamar spesifik (mis. A1), tetap layani untuk kompatibilitas,
    #    atau gunakan data dinamis bila DB sudah terhubung.
    if intent == "tanya_harga":
        if target_room or dynamic_db_connected:
            reply = answer_price(message, rooms_doc, faq_doc, policy_doc)
        else:
            reply = get_fallback_message("dynamic_price_unavailable")
    elif intent == "tanya_fasilitas":
        if target_room or dynamic_db_connected:
            reply = answer_facilities(message, rooms_doc, faq_doc, policy_doc)
        else:
            profile = load_static_profile().get("property") or {}
            fac = profile.get("facilities") or {}
            reply = (
                "Fasilitas umum kamar di Kost Umik Susi meliputi "
                f"{', '.join(fac.get('common_room_facilities') or [])} "
                "(dengan AC dan kamar mandi dalam pada tipe kamar tertentu). "
                "Fasilitas bersama terkonfirmasi: "
                f"{', '.join(fac.get('confirmed_shared_facilities') or [])}. "
                "Catatan: tidak tersedia galon air minum bersama."
            )
    elif intent == "tanya_ketersediaan":
        if target_room or dynamic_db_connected:
            reply = answer_availability(message, rooms_doc, faq_doc)
        else:
            reply = get_fallback_message("dynamic_availability_unavailable")
    elif intent == "tanya_lokasi":
        profile = load_static_profile().get("property") or {}
        region = profile.get("region") or {}
        mgmt = profile.get("management") or {}
        reply = (
            f"Kost Umik Susi berlokasi di Kecamatan {region.get('subdistrict', 'Rungkut')}, "
            f"{region.get('city', 'Kota Surabaya')}, Provinsi {region.get('province', 'Jawa Timur')} "
            f"(sekitar {region.get('nearest_campus_label', 'UPN Veteran Jawa Timur')}). "
            f"Jalan menuju kost bisa dilewati mobil. {mgmt.get('survey_hours', '')}"
        )
    elif intent == "tanya_aturan":
        reply = answer_rules(message, policy_doc, faq_doc)
    else:
        reply = get_fallback_message("insufficient_knowledge")

    reply = _clean_contact(reply)
    if target_room and target_room.upper() not in reply.upper():
        room = next(
            (
                item
                for item in rooms_doc.get("rooms", [])
                if str(item.get("room_code", "")).upper() == target_room.upper()
            ),
            None,
        )
        if room:
            reply = (
                f"Kamar {target_room.upper()}: {room.get('room_type')}, "
                f"status {room.get('status')}, harga {_money(room.get('price_monthly'))} "
                f"per bulan.\n\n{reply}"
            )
    return reply + _citation_line(sources)


def out_of_context_sources() -> list[dict[str, Any]]:
    return []
