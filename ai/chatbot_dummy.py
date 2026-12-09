#!/usr/bin/env python3
"""Prototype chatbot berbasis data dummy.

Tujuan:
- Membuktikan alur chatbot menjawab berdasarkan data kamar/FAQ/policy.
- Memudahkan penggantian sumber data: cukup ubah `.env` atau environment
  variable (`ROOMS_SOURCE`, `ROOMS_PATH`, `ROOMS_API_URL`).
- Menyediakan fallback deterministik jika Gemini belum dikonfigurasi.

Catatan: prototype ini memakai rule-based intent sebagai fallback lokal.
Layanan FastAPI nanti memakai Gemini untuk intent + generation; prototype ini
memastikan data dummy dan loader bekerja sebelum integrasi Gemini.

Contoh:
    python3 ai/chatbot_dummy.py --ask "Ada kamar AC?"
    python3 ai/chatbot_dummy.py
    python3 ai/chatbot_dummy.py --use-gemini --ask "Harga kamar A1?"
"""

from __future__ import annotations

import argparse
import re
import sys
from typing import Any

try:
    from .config import Settings, load_settings
    from .data_sources import load_faq, load_policy, load_rooms
except ImportError:
    from config import Settings, load_settings
    from data_sources import load_faq, load_policy, load_rooms


SLANG = {
    "gak": "tidak",
    "ga": "tidak",
    "gk": "tidak",
    "nggak": "tidak",
    "ngga": "tidak",
    "brp": "berapa",
    "brapa": "berapa",
    "kost": "kos",
    "udh": "sudah",
    "blm": "belum",
    "bgt": "banget",
    "dgn": "dengan",
    "yg": "yang",
    "utk": "untuk",
    "sy": "saya",
    "aq": "saya",
    "gue": "saya",
    "gua": "saya",
}


def normalize(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return " ".join(SLANG.get(word, word) for word in text.split())


def has_any(text: str, terms: list[str]) -> bool:
    for term in terms:
        if " " in term:
            if term in text:
                return True
        elif re.search(rf"\b{re.escape(term)}\b", text):
            return True
    return False


def classify_intent(text: str) -> str:
    n = normalize(text)

    # Topik yang jelas di luar konteks kos.
    if has_any(
        n,
        [
            "resep",
            "cuaca",
            "presiden",
            "politik",
            "coding",
            "python",
            "bioskop",
            "tiket",
            "film",
            "lagu",
            "olahraga",
            "bola",
            "saham",
            "crypto",
        ],
    ):
        return "di_luar_konteks"

    if has_any(
        n,
        [
            "halo",
            "hai",
            "hi",
            "selamat pagi",
            "selamat siang",
            "selamat malam",
            "assalamualaikum",
            "terima kasih",
            "makasih",
        ],
    ):
        return "sapaan_umum"

    if has_any(
        n,
        [
            "rusak",
            "bocor",
            "mati",
            "lambat",
            "lemot",
            "komplain",
            "keluhan",
            "kotor",
            "belum dibersihkan",
            "berisik",
            "tidak nyaman",
            "error",
        ],
    ):
        return "keluhan"

    if has_any(n, ["air panas"]):
        return "tanya_fasilitas"

    if has_any(
        n,
        [
            "harga",
            "biaya",
            "sewa",
            "tarif",
            "deposit",
            "bayar",
            "pembayaran",
            "listrik",
            "air",
            "admin",
            "mahal",
            "murah",
            "budget",
            "uang",
        ],
    ):
        return "tanya_harga"

    if has_any(
        n,
        [
            "kosong",
            "tersedia",
            "terisi",
            "status",
            "bisa sewa",
            "booking",
            "pesan",
            "survei",
            "lihat kamar",
            "kapan",
        ],
    ):
        return "tanya_ketersediaan"

    if has_any(
        n,
        [
            "fasilitas",
            "ac",
            "wifi",
            "internet",
            "kasur",
            "lemari",
            "meja",
            "kursi",
            "kamar mandi",
            "mandi",
            "dapur",
            "parkir",
            "laundry",
            "tv",
            "kulkas",
            "dispenser",
            "jemuran",
            "ventilasi",
            "jendela",
            "shower",
        ],
    ):
        return "tanya_fasilitas"

    if has_any(n, ["ada kamar", "kamar apa"]):
        return "tanya_ketersediaan"

    if has_any(
        n,
        [
            "lokasi",
            "alamat",
            "di mana",
            "dimana",
            "peta",
            "maps",
            "dekat",
            "jarak",
            "kampus",
            "upn",
            "akses",
            "jalan",
        ],
    ):
        return "tanya_lokasi"

    if has_any(
        n,
        [
            "aturan",
            "boleh",
            "tamu",
            "jam malam",
            "gerbang",
            "minimal",
            "hewan",
            "merokok",
            "pasutri",
            "putra",
            "putri",
            "campur",
            "memasak",
            "denda",
            "keluar",
        ],
    ):
        return "tanya_aturan"

    return "di_luar_konteks"


def rupiah(value: int | float) -> str:
    return "Rp" + f"{int(value):,}".replace(",", ".")


def find_room_code(text: str, rooms: list[dict[str, Any]]) -> str | None:
    upper = text.upper()
    for room in rooms:
        code = str(room.get("room_code", "")).upper()
        if code and re.search(rf"\b{re.escape(code)}\b", upper):
            return code

    match = re.search(r"\b([AB])\s*-?\s*(\d{1,2})\b", upper)
    if match:
        candidate = f"{match.group(1)}{int(match.group(2))}"
        if any(str(room.get("room_code", "")).upper() == candidate for room in rooms):
            return candidate
    return None


def room_line(room: dict[str, Any]) -> str:
    ac = "AC" if room.get("has_ac") else "non-AC"
    return (
        f"{room['room_code']} ({room['room_type']}, {ac}), "
        f"{rupiah(room['price_monthly'])}/bulan, status: {room['status']}"
    )


def policy_answer(topic: str, policy_doc: dict[str, Any]) -> str | None:
    for item in policy_doc.get("items", []):
        if item.get("topic") == topic:
            return item.get("rule")
    return None


def best_faq(text: str, faq_doc: dict[str, Any]) -> dict[str, Any] | None:
    tokens = set(normalize(text).split())
    best: dict[str, Any] | None = None
    best_score = 0
    for faq in faq_doc.get("faqs", []):
        haystack = normalize(
            f"{faq.get('question', '')} {' '.join(faq.get('tags', []))}"
        )
        score = len(tokens & set(haystack.split()))
        if score > best_score:
            best = faq
            best_score = score
    return best if best_score > 0 else None


def faq_answer(text: str, faq_doc: dict[str, Any]) -> str | None:
    faq = best_faq(text, faq_doc)
    return faq.get("answer") if faq else None


def answer_price(
    text: str,
    rooms_doc: dict[str, Any],
    faq_doc: dict[str, Any],
    policy_doc: dict[str, Any],
) -> str:
    n = normalize(text)
    rooms = rooms_doc["rooms"]
    code = find_room_code(text, rooms)

    if code:
        room = next(r for r in rooms if r["room_code"] == code)
        return (
            f"Kamar {code} ({room['room_type']}, "
            f"{'AC' if room.get('has_ac') else 'non-AC'}) harganya "
            f"{rupiah(room['price_monthly'])}/bulan. Status: {room['status']}."
        )

    if has_any(n, ["deposit"]):
        return (
            policy_answer("deposit", policy_doc)
            or faq_answer("deposit", faq_doc)
            or "Deposit 1 bulan sewa. Konfirmasi ke pengelola."
        )
    if has_any(n, ["listrik"]):
        return (
            policy_answer("listrik", policy_doc)
            or faq_answer("listrik", faq_doc)
            or "Listrik menggunakan token dan ditanggung penghuni."
        )
    if has_any(n, ["admin"]):
        return (
            policy_answer("biaya_admin", policy_doc)
            or faq_answer("biaya admin", faq_doc)
            or "Tidak ada biaya admin."
        )
    if has_any(n, ["air"]):
        return (
            policy_answer("air", policy_doc)
            or faq_answer("air", faq_doc)
            or "Air termasuk dalam harga sewa."
        )

    available = [r for r in rooms if r.get("status") == "tersedia"]
    if not available:
        return "Belum ada kamar tersedia saat ini. Silakan hubungi pengelola."

    if has_any(n, ["murah", "termurah"]):
        cheapest = min(available, key=lambda r: r["price_monthly"])
        return f"Kamar tersedia paling murah: {room_line(cheapest)}."

    if has_any(n, ["mahal", "termahal"]):
        most_expensive = max(available, key=lambda r: r["price_monthly"])
        return f"Kamar tersedia paling mahal: {room_line(most_expensive)}."

    if has_any(n, ["ac"]):
        ac_available = [r for r in available if r.get("has_ac")]
        if not ac_available:
            return (
                "Saat ini tidak ada kamar AC yang tersedia. "
                "Kamar AC: A1, A2, B1, B2."
            )
        lines = "\n".join(f"- {room_line(r)}" for r in ac_available)
        return "Kamar AC yang tersedia:\n" + lines

    shown = available[:8]
    lines = "\n".join(f"- {room_line(r)}" for r in shown)
    if len(available) > len(shown):
        lines += f"\n- ... dan {len(available) - len(shown)} kamar lain."
    prices = [r["price_monthly"] for r in available]
    return (
        f"Kamar yang tersedia ({len(available)}):\n{lines}\n\n"
        f"Rentang harga: {rupiah(min(prices))}–{rupiah(max(prices))}/bulan."
    )


def answer_facilities(
    text: str,
    rooms_doc: dict[str, Any],
    faq_doc: dict[str, Any],
    policy_doc: dict[str, Any],
) -> str:
    n = normalize(text)
    rooms = rooms_doc["rooms"]
    shared = rooms_doc.get("shared_facilities", [])
    code = find_room_code(text, rooms)

    if code:
        room = next(r for r in rooms if r["room_code"] == code)
        return (
            f"Kamar {code} memiliki fasilitas: {', '.join(room['facilities'])}. "
            f"Status: {room['status']}."
        )

    if has_any(n, ["air panas"]):
        return "Data dummy belum mencatat air panas. Silakan konfirmasi ke pengelola."

    if has_any(n, ["dapur"]):
        return "Ada dapur bersama yang boleh digunakan untuk memasak."

    if has_any(n, ["laundry", "cuci"]):
        return (
            policy_answer("laundry", policy_doc)
            or "Laundry tidak termasuk; ada layanan laundry di sekitar kos."
        )

    if has_any(n, ["parkir"]):
        if has_any(n, ["mobil"]):
            return (
                policy_answer("parkir", policy_doc)
                or "Parkir mobil terbatas; konfirmasi ke pengelola."
            )
        return "Parkir motor tersedia."

    if has_any(n, ["cctv", "keamanan", "penjaga"]):
        return (
            policy_answer("keamanan", policy_doc)
            or "CCTV tersedia di area bersama; tidak ada penjaga 24 jam."
        )

    if has_any(n, ["kamar mandi dalam", "mandi dalam"]):
        return _facility_rooms("K. Mandi Dalam", rooms)
    if has_any(n, ["kamar mandi luar", "mandi luar"]):
        return _facility_rooms("K. Mandi Luar", rooms)
    if has_any(n, ["kamar mandi", "mandi"]):
        return (
            "Beberapa kamar memiliki kamar mandi dalam, kamar lain menggunakan "
            "kamar mandi luar. Cek detail kamar."
        )

    facility_map = [
        (["ac"], "AC"),
        (["wifi", "internet"], "WiFi"),
        (["tv"], "TV"),
        (["kulkas"], "Kulkas"),
        (["dispenser"], "Dispenser"),
        (["lemari"], "Lemari"),
        (["kasur"], "Kasur"),
        (["meja"], "Meja"),
        (["kursi"], "Kursi"),
        (["jemuran"], "Jemuran"),
        (["shower"], "Shower"),
        (["ventilasi"], "Ventilasi"),
        (["jendela"], "Jendela"),
    ]
    for terms, facility in facility_map:
        if has_any(n, terms):
            return _facility_rooms(facility, rooms)

    ac_count = sum(1 for r in rooms if r.get("has_ac"))
    return (
        "Fasilitas bersama: " + ", ".join(shared) + ". "
        f"Ada {ac_count} kamar ber-AC. Beberapa kamar memiliki kamar mandi dalam; "
        "cek detail kamar untuk fasilitas lengkap."
    )


def _facility_rooms(facility: str, rooms: list[dict[str, Any]]) -> str:
    matching = [
        r
        for r in rooms
        if facility.lower() in [str(f).lower() for f in r.get("facilities", [])]
    ]
    available = [r for r in matching if r.get("status") == "tersedia"]
    if not matching:
        return f"Tidak ada kamar dengan fasilitas {facility} di data dummy."
    if not available:
        return f"Ada kamar dengan {facility}, tetapi saat ini tidak ada yang tersedia."
    lines = "\n".join(f"- {room_line(r)}" for r in available)
    return f"Kamar tersedia dengan {facility}:\n{lines}"


def answer_availability(
    text: str, rooms_doc: dict[str, Any], faq_doc: dict[str, Any]
) -> str:
    n = normalize(text)
    rooms = rooms_doc["rooms"]
    code = find_room_code(text, rooms)

    if code:
        room = next(r for r in rooms if r["room_code"] == code)
        if room["status"] == "tersedia":
            return (
                f"Kamar {code} tersedia. Harga "
                f"{rupiah(room['price_monthly'])}/bulan."
            )
        if room["status"] == "terisi":
            return f"Kamar {code} sedang terisi. Silakan cek kamar lain yang tersedia."
        return (
            f"Status kamar {code} belum dikonfirmasi pengelola. "
            "Silakan hubungi pengelola."
        )

    if has_any(n, ["putra", "putri", "campur"]):
        return (
            faq_answer("putra putri campur", faq_doc)
            or "Data dummy mencatat kos ini campur; konfirmasi ke pengelola."
        )

    if has_any(n, ["survei", "lihat kamar", "kunjungan"]):
        return (
            faq_answer("survei", faq_doc)
            or "Silakan hubungi pengelola untuk membuat janji survei."
        )

    if has_any(n, ["booking", "pesan"]):
        return (
            faq_answer("booking", faq_doc)
            or "Booking melalui pengelola via WhatsApp; konfirmasi setelah deposit."
        )

    available = [r for r in rooms if r.get("status") == "tersedia"]
    ac_filter = has_any(n, ["ac"])
    if ac_filter:
        available = [r for r in available if r.get("has_ac")]
        if not available:
            return "Saat ini tidak ada kamar AC yang tersedia. Kamar AC: A1, A2, B1, B2."

    terisi = sum(1 for r in rooms if r.get("status") == "terisi")
    belum = sum(1 for r in rooms if r.get("status") == "belum_terkonfirmasi")
    shown = available[:8]
    lines = "\n".join(f"- {room_line(r)}" for r in shown)
    if len(available) > len(shown):
        lines += f"\n- ... dan {len(available) - len(shown)} kamar lain."

    label = "kamar AC" if ac_filter else "kamar"
    return (
        f"Saat ini ada {len(available)} {label} tersedia dari total {len(rooms)} kamar. "
        f"{terisi} terisi dan {belum} belum terkonfirmasi.\nKamar tersedia:\n{lines}"
    )


def answer_location(rooms_doc: dict[str, Any]) -> str:
    location = rooms_doc.get("location", {})
    note = " (data dummy)" if rooms_doc.get("is_dummy") else ""
    return (
        f"Lokasi kos{note}: {location.get('address', '-')}, "
        f"{location.get('subdistrict', '-')}, {location.get('city', '-')}. "
        f"Peta: {location.get('map_url', '-')}"
    )


def answer_rules(
    text: str, policy_doc: dict[str, Any], faq_doc: dict[str, Any]
) -> str:
    n = normalize(text)

    if has_any(n, ["hewan", "merokok", "pasutri"]):
        return (
            "Data dummy belum mencatat aturan khusus untuk hal itu. "
            "Silakan konfirmasi ke pengelola."
        )

    if has_any(n, ["putra", "putri", "campur"]):
        return (
            faq_answer("putra putri campur", faq_doc)
            or "Data dummy mencatat kos ini campur; konfirmasi ke pengelola."
        )

    topic_map = [
        (["tamu"], "tamu"),
        (["jam malam", "gerbang"], "jam_malam"),
        (["deposit"], "deposit"),
        (["minimal"], "minimal_sewa"),
        (["memasak", "dapur"], "dapur"),
        (["parkir"], "parkir"),
        (["laundry", "cuci"], "laundry"),
        (["kebersihan", "bersih"], "kebersihan"),
        (["cctv", "keamanan", "penjaga"], "keamanan"),
        (["booking", "pesan"], "booking"),
        (["survei", "lihat kamar"], "survei"),
        (["biaya admin", "admin"], "biaya_admin"),
        (["keluar", "pemberitahuan"], "pemberitahuan_keluar"),
        (["bayar", "pembayaran"], "pembayaran"),
        (["listrik"], "listrik"),
        (["air"], "air"),
    ]
    for terms, topic in topic_map:
        if has_any(n, terms):
            rule = policy_answer(topic, policy_doc)
            if rule:
                return rule

    rules = [
        f"- {item.get('topic')}: {item.get('rule')}"
        for item in policy_doc.get("items", [])
    ]
    return "Aturan yang tercatat:\n" + "\n".join(rules)


def answer_complaint(rooms_doc: dict[str, Any]) -> str:
    whatsapp = rooms_doc.get("location", {}).get("whatsapp", "")
    contact = f" via WhatsApp {whatsapp}" if whatsapp else ""
    return (
        "Maaf atas kendalanya. Keluhan seperti ini perlu ditindaklanjuti pengelola. "
        f"Silakan hubungi pengelola{contact} agar bisa segera dicek."
    )


def answer_out_of_context() -> str:
    return (
        "Maaf, saya hanya bisa membantu seputar Kost Umik Susi: harga, fasilitas, "
        "ketersediaan, lokasi, dan aturan. Ada yang ingin ditanyakan tentang kos?"
    )


def answer_question(
    text: str,
    rooms_doc: dict[str, Any],
    faq_doc: dict[str, Any],
    policy_doc: dict[str, Any],
) -> tuple[str, str]:
    intent = classify_intent(text)

    if intent == "sapaan_umum":
        return intent, (
            "Halo! Saya asisten virtual Kost Umik Susi. Saya bisa bantu info "
            "harga, fasilitas, ketersediaan, lokasi, dan aturan. Mau tanya apa?"
        )
    if intent == "keluhan":
        return intent, answer_complaint(rooms_doc)
    if intent == "tanya_harga":
        return intent, answer_price(text, rooms_doc, faq_doc, policy_doc)
    if intent == "tanya_fasilitas":
        return intent, answer_facilities(text, rooms_doc, faq_doc, policy_doc)
    if intent == "tanya_ketersediaan":
        return intent, answer_availability(text, rooms_doc, faq_doc)
    if intent == "tanya_lokasi":
        return intent, answer_location(rooms_doc)
    if intent == "tanya_aturan":
        return intent, answer_rules(text, policy_doc, faq_doc)
    return intent, answer_out_of_context()


def build_source_context(
    rooms_doc: dict[str, Any],
    faq_doc: dict[str, Any],
    policy_doc: dict[str, Any],
) -> str:
    location = rooms_doc.get("location", {})
    lines = [
        "LOKASI:",
        f"- Alamat: {location.get('address', '-')}",
        f"- Kecamatan: {location.get('subdistrict', '-')}",
        f"- Kota: {location.get('city', '-')}",
        f"- Peta: {location.get('map_url', '-')}",
        "",
        "FASILITAS BERSAMA:",
        "- " + ", ".join(rooms_doc.get("shared_facilities", [])),
        "",
        "KAMAR:",
    ]
    for room in rooms_doc.get("rooms", []):
        lines.append(
            f"- {room['room_code']} | {room['room_type']} | {room['house']} | "
            f"{room['size_m2']} m2 | {rupiah(room['price_monthly'])}/bulan | "
            f"status={room['status']} | AC={room.get('has_ac')} | "
            f"fasilitas: {', '.join(room.get('facilities', []))}"
        )
    lines.extend(["", "FAQ:"])
    for faq in faq_doc.get("faqs", []):
        lines.append(f"- Q: {faq['question']} A: {faq['answer']}")
    lines.extend(["", "ATURAN:"])
    for item in policy_doc.get("items", []):
        lines.append(f"- {item['topic']}: {item['rule']}")
    return "\n".join(lines)


def ask_gemini(
    question: str,
    context: str,
    settings: Settings,
) -> str:
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY belum diisi.")

    try:
        from google import genai  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "Package google-genai belum terpasang. Jalankan: "
            "pip install -r ai/requirements.txt"
        ) from exc

    client = genai.Client(api_key=settings.gemini_api_key)
    prompt = (
        "Anda adalah asisten virtual Kost Umik Susi di Surabaya.\n"
        "Jawab pertanyaan calon penghuni dengan ramah, singkat, dan jelas.\n"
        "Gunakan HANYA data di bawah ini. Jangan mengarang harga, fasilitas, "
        "status, atau aturan.\n"
        "Jika data tidak tersedia, katakan belum tersedia dan arahkan ke pengelola.\n"
        "Jika pertanyaan di luar topik kos, tolak dengan sopan.\n\n"
        f"DATA:\n{context}\n\n"
        f"PERTANYAAN USER:\n{question}\n\n"
        "JAWABAN:"
    )

    interaction = client.interactions.create(
        model=settings.gemini_model,
        input=prompt,
    )
    return str(interaction.output_text).strip()


def answer_once(
    question: str,
    settings: Settings,
    rooms_doc: dict[str, Any],
    faq_doc: dict[str, Any],
    policy_doc: dict[str, Any],
    use_gemini: bool,
) -> None:
    intent, answer = answer_question(question, rooms_doc, faq_doc, policy_doc)

    if use_gemini:
        try:
            context = build_source_context(rooms_doc, faq_doc, policy_doc)
            answer = ask_gemini(question, context, settings)
        except Exception as exc:  # noqa: BLE001 - prototype fallback
            print(f"[info] Gemini gagal, memakai fallback lokal: {exc}", file=sys.stderr)

    print(f"\n[Intent: {intent}]\n{answer}\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Chatbot dummy Kost Umik Susi")
    parser.add_argument("--ask", help="Pertanyaan sekali jalan")
    parser.add_argument(
        "--use-gemini",
        action="store_true",
        help="Gunakan Gemini API jika GEMINI_API_KEY tersedia",
    )
    args = parser.parse_args()

    settings = load_settings()
    rooms_doc = load_rooms(settings)
    faq_doc = load_faq(settings)
    policy_doc = load_policy(settings)

    if args.ask:
        answer_once(
            args.ask, settings, rooms_doc, faq_doc, policy_doc, args.use_gemini
        )
        return

    print("Chatbot Kost Umik Susi (data dummy). Ketik 'keluar' untuk berhenti.")
    while True:
        try:
            question = input("Anda: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not question:
            continue
        if question.lower() in {"keluar", "exit", "quit"}:
            break
        answer_once(
            question, settings, rooms_doc, faq_doc, policy_doc, args.use_gemini
        )


if __name__ == "__main__":
    main()
