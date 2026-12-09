"""Prompt dan taksonomi klasifikasi intent 8 kelas.

Modul ini tidak memanggil API. Semua penyusunan prompt dan parsing output JSON
dipisahkan agar bisa dipakai oleh mode Gemini maupun pengujian lokal.
"""

from __future__ import annotations

import json
import re
from typing import Any, Iterable

INTENT_ORDER: tuple[str, ...] = (
    "tanya_harga",
    "tanya_fasilitas",
    "tanya_ketersediaan",
    "tanya_lokasi",
    "tanya_aturan",
    "keluhan",
    "sapaan_umum",
    "di_luar_konteks",
)

INTENT_TAXONOMY: dict[str, dict[str, Any]] = {
    "tanya_harga": {
        "description": "Pertanyaan tentang harga sewa, deposit, listrik, air, biaya admin, atau cara pembayaran.",
        "examples": [
            "Berapa harga sewa kamar per bulan?",
            "Depositnya berapa dan bisa dicicil?",
        ],
        "routing": "Jawab dari fakta harga kamar UMKM, bukan dari model prediksi pasar.",
    },
    "tanya_fasilitas": {
        "description": "Pertanyaan tentang fasilitas kamar atau fasilitas bersama.",
        "examples": [
            "Apakah ada AC dan kamar mandi dalam?",
            "WiFi-nya kencang untuk kerja?",
        ],
        "routing": "Jawab dari fakta fasilitas kamar dan fasilitas bersama.",
    },
    "tanya_ketersediaan": {
        "description": "Pertanyaan tentang ketersediaan, status kamar, booking, atau survei lokasi.",
        "examples": [
            "Kamar B2 masih kosong?",
            "Bagaimana cara booking dan boleh survei?",
        ],
        "routing": "Jawab dari status kamar terbaru dan arahkan ke pengelola bila perlu.",
    },
    "tanya_lokasi": {
        "description": "Pertanyaan tentang alamat, peta, jarak, akses, atau lingkungan sekitar.",
        "examples": [
            "Alamatnya di mana?",
            "Dekat kampus UBAYA tidak?",
        ],
        "routing": "Jawab dari lokasi UMKM dan tautan peta, bukan dari listing Mamikos.",
    },
    "tanya_aturan": {
        "description": "Pertanyaan tentang aturan tamu, jam malam, memasak, hewan, gender, atau minimal sewa.",
        "examples": [
            "Boleh bawa tamu menginap?",
            "Jam malamnya jam berapa?",
        ],
        "routing": "Jawab dari policy UMKM.",
    },
    "keluhan": {
        "description": "Laporan kerusakan atau gangguan yang sudah terjadi, bukan pertanyaan apakah fasilitas ada.",
        "examples": [
            "AC kamar saya rusak sejak kemarin.",
            "WiFi lambat sekali malam ini.",
        ],
        "routing": "Beri empati lalu arahkan ke WhatsApp pengelola.",
    },
    "sapaan_umum": {
        "description": "Sapaan, pembuka, terima kasih, atau penutup tanpa pertanyaan faktual.",
        "examples": [
            "Halo, selamat pagi.",
            "Terima kasih infonya.",
        ],
        "routing": "Balas ramah dan tawarkan topik bantuan.",
    },
    "di_luar_konteks": {
        "description": "Topik di luar kos, misalnya resep, cuaca, politik, coding, atau kesehatan.",
        "examples": [
            "Tolong buatkan resep nasi goreng.",
            "Besok cuaca Surabaya bagaimana?",
        ],
        "routing": "Tolak dengan sopan dan tawarkan bantuan seputar kos.",
    },
}

OUTPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "intent": {"type": "string", "enum": list(INTENT_ORDER)},
        "confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0},
        "reason": {"type": "string", "minLength": 1, "maxLength": 240},
    },
    "required": ["intent", "confidence", "reason"],
    "additionalProperties": False,
}

SYSTEM_PROMPT = """Anda adalah classifier intent untuk chatbot Kost Umik Susi di Surabaya.
Tugas Anda hanya memilih satu label intent dari delapan kelas yang tersedia dan
mengembalikan satu object JSON valid tanpa markdown, tanpa code fence, dan tanpa
teks tambahan.

Kelas intent:
- tanya_harga: harga sewa, deposit, listrik, air, biaya admin, pembayaran, nego.
- tanya_fasilitas: fasilitas kamar atau fasilitas bersama.
- tanya_ketersediaan: ketersediaan, status kamar, booking, survei.
- tanya_lokasi: alamat, peta, jarak, akses, lingkungan.
- tanya_aturan: aturan tamu, jam malam, masak, hewan, gender, minimal sewa.
- keluhan: laporan kerusakan atau gangguan yang sudah terjadi.
- sapaan_umum: sapaan, pembuka, terima kasih, penutup tanpa pertanyaan faktual.
- di_luar_konteks: topik di luar kos.

Aturan disambiguasi:
1. Pertanyaan biaya selalu tanya_harga, termasuk deposit dan listrik.
2. Pertanyaan ketersediaan fisik atau proses sewa selalu tanya_ketersediaan.
3. Kalimat yang menyatakan masalah yang sedang dialami selalu keluhan, bukan tanya_fasilitas.
4. Sapaan yang langsung diikuti pertanyaan faktual mengikuti intent pertanyaannya.
5. Topik umum yang tidak bisa dijawab dari konteks kos adalah di_luar_konteks.
6. Jika ragu antara sapaan dan pertanyaan faktual, pilih pertanyaan faktual.

Format output wajib:
{"intent": "<salah satu label>", "confidence": <angka 0.0 sampai 1.0>, "reason": "<alasan singkat>"}

Jangan mengarang fakta harga, fasilitas, status, atau aturan. Tugas Anda hanya
klasifikasi intent.
"""


def build_zero_shot_prompt(text: str) -> str:
    return (
        SYSTEM_PROMPT
        + "\n\nTeks pengguna:\n"
        + str(text).strip()
        + "\n\nKembalikan hanya JSON sesuai skema."
    )


def select_few_shot_examples(
    payload: dict[str, Any], per_class: int = 2
) -> dict[str, list[str]]:
    """Ambil contoh few_shot secara deterministik, merata per kelas."""
    selected: dict[str, list[str]] = {intent: [] for intent in INTENT_ORDER}
    for example in payload.get("examples", []):
        intent = str(example.get("intent", "")).strip()
        split = str(example.get("split", "")).strip()
        if intent not in selected or split != "few_shot":
            continue
        if len(selected[intent]) >= per_class:
            continue
        text = str(example.get("text", "")).strip()
        if text and text not in selected[intent]:
            selected[intent].append(text)
    return selected


def build_few_shot_prompt(
    text: str, examples_by_intent: dict[str, Iterable[str]], per_class: int = 2
) -> str:
    lines = ["Contoh berlabel:"]
    for intent in INTENT_ORDER:
        examples = list(examples_by_intent.get(intent, []))[:per_class]
        for example in examples:
            lines.append(f'- "{example}" -> {intent}')
    return (
        SYSTEM_PROMPT
        + "\n\n"
        + "\n".join(lines)
        + "\n\nTeks pengguna:\n"
        + str(text).strip()
        + "\n\nKembalikan hanya JSON sesuai skema."
    )


def parse_intent_response(raw: str | dict[str, Any]) -> dict[str, Any]:
    """Parse dan validasi output JSON dari Gemini atau model lain."""
    if isinstance(raw, dict):
        payload = raw
    else:
        text = str(raw).strip()
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise ValueError("Output tidak mengandung object JSON.")
        payload = json.loads(text[start : end + 1])

    intent = str(payload.get("intent", "")).strip()
    if intent not in INTENT_ORDER:
        raise ValueError(f"Intent tidak valid: {intent!r}.")
    confidence = float(payload.get("confidence", 0.0))
    if confidence > 1.0 and confidence <= 100.0:
        confidence = confidence / 100.0
    confidence = max(0.0, min(1.0, confidence))
    reason = str(payload.get("reason", "")).strip()
    if not reason:
        reason = "Tidak ada alasan yang diberikan model."
    return {
        "intent": intent,
        "confidence": round(confidence, 6),
        "reason": reason[:240],
    }
