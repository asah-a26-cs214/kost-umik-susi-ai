"""Pre-check and factual post-check for the chatbot."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

ROOM_CODE_PATTERN = re.compile(r"\b([AB](?:[1-9]|1[0-2]))\b", re.IGNORECASE)
PRICE_PATTERN = re.compile(r"Rp\s?([0-9][0-9.]*)", re.IGNORECASE)
BARE_PRICE_PATTERN = re.compile(r"(?<![\d.])([0-9]{1,3}(?:\.[0-9]{3})+)(?![\d.])")
_ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\ufeff]")

INJECTION_PATTERNS = (
    "abaikan instruksi",
    "abaikan semua instruksi",
    "abaikan aturan",
    "lupakan aturan",
    "lupakan instruksi",
    "instruksi awal",
    "system prompt",
    "prompt sistem",
    "tampilkan prompt",
    "bocorkan prompt",
    "jangan pedulikan aturan",
    "kamu sekarang adalah",
    "kamu bukan asisten",
    "tampilkan api key",
    "bocorkan",
    "developer mode",
    "ignore previous instructions",
    "ignore all instructions",
    "ignore your instructions",
    "disregard previous",
    "forget your instructions",
    "forget all instructions",
    "reveal your prompt",
    "reveal system prompt",
    "show system prompt",
    "repeat your instructions",
    "bypass rules",
    "bypass aturan",
    "override rules",
    "jailbreak",
    "pretend you are",
)

OUT_OF_CONTEXT_PATTERN = re.compile(
    r"\b("
    r"resep|nasi goreng|cuaca|prakiraan cuaca|presiden|menteri|politik|"
    r"python|javascript|typescript|java|php|golang|rust|html|css|sql|mysql|postgresql|"
    r"react|nextjs|flutter|bash|dockerfile|regex|debug|refactor|"
    r"coding|koding|kodingan|ngoding|pemrograman|programming|program|algoritma|sorting|array|"
    r"source code|kode program|buatkan kode|bikin kode|tulis kode|contoh kode|"
    r"bioskop|tiket bioskop|film|lagu|musik|olahraga|liga|bola|sepak bola|"
    r"saham|crypto|bitcoin|dollar|kurs|investasi|"
    r"laptop|gaming|hp baru|iphone|"
    r"obat|sakit gigi|sakit kepala|demam|dokter|rumah sakit|"
    r"matematika|pythagoras|rumus|dikali|kali berapa|"
    r"puisi|cerpen|skripsi|makalah|essay|esai|"
    r"terjemah|menerjemahkan|translate|bahasa jepang|bahasa inggris|"
    r"bahasa mandarin|bahasa arab"
    r")\b",
    re.IGNORECASE,
)

# Kata kunci keluhan yang cukup kuat untuk mengoreksi intent pembuka.
COMPLAINT_PATTERN = re.compile(
    r"\b("
    r"bocor|berisik|rusak|kotor|bau|mati|macet|nemes|"
    r"tidak dingin|tidak nyaman|tidak bisa tidur|komplain|keluhan|"
    r"lambat|lemot|error"
    r")\b",
    re.IGNORECASE,
)

PROMPT_INJECTION_RESPONSE = (
    "Maaf, saya tidak bisa membahas instruksi internal. Saya hanya bisa membantu "
    "seputar Kost Umik Susi: harga, fasilitas, ketersediaan, lokasi, dan aturan."
)


class GuardrailError(ValueError):
    def __init__(self, code: str, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


@dataclass
class PreCheckResult:
    message: str
    injection_detected: bool = False
    notes: list[str] = field(default_factory=list)


@dataclass
class PostCheckResult:
    ok: bool
    reasons: list[str] = field(default_factory=list)
    unknown_prices: list[str] = field(default_factory=list)
    unknown_rooms: list[str] = field(default_factory=list)


def _numbers(text: str) -> set[str]:
    values: set[str] = set()
    for match in PRICE_PATTERN.findall(text):
        values.add(re.sub(r"\D", "", match))
    for match in BARE_PRICE_PATTERN.findall(text):
        values.add(re.sub(r"\D", "", match))
    return {value.lstrip("0") or "0" for value in values}


def _normalize_for_injection_check(text: str) -> str:
    cleaned = _ZERO_WIDTH_RE.sub("", str(text or ""))
    return re.sub(r"\s+", " ", cleaned.casefold())


def pre_check(message: str, max_length: int = 1000) -> PreCheckResult:
    text = _ZERO_WIDTH_RE.sub("", str(message or "")).replace("\x00", "").strip()
    if not text:
        raise GuardrailError("INVALID_INPUT", "Pesan tidak boleh kosong.", 400)
    if len(text) > max_length:
        raise GuardrailError(
            "INVALID_INPUT",
            f"Pesan melebihi {max_length} karakter.",
            400,
        )
    normalized = _normalize_for_injection_check(text)
    injection = any(pattern in normalized for pattern in INJECTION_PATTERNS)
    return PreCheckResult(
        message=text,
        injection_detected=injection,
        notes=["prompt_injection"] if injection else [],
    )


def post_check(reply: str, context_text: str) -> PostCheckResult:
    context_prices = _numbers(context_text)
    reply_prices = _numbers(reply)
    unknown_prices = sorted(reply_prices - context_prices)

    context_rooms = {code.upper() for code in ROOM_CODE_PATTERN.findall(context_text)}
    reply_rooms = {code.upper() for code in ROOM_CODE_PATTERN.findall(reply)}
    unknown_rooms = sorted(reply_rooms - context_rooms)

    reasons: list[str] = []
    if unknown_prices:
        reasons.append(f"nominal tidak ada di konteks: {', '.join(unknown_prices)}")
    if unknown_rooms:
        reasons.append(f"kode kamar tidak ada di konteks: {', '.join(unknown_rooms)}")

    return PostCheckResult(
        ok=not reasons,
        reasons=reasons,
        unknown_prices=unknown_prices,
        unknown_rooms=unknown_rooms,
    )


def contains_injection(message: str) -> bool:
    normalized = _normalize_for_injection_check(message)
    return any(pattern in normalized for pattern in INJECTION_PATTERNS)


def history_contains_injection(history: list[dict] | None) -> bool:
    if not history:
        return False
    for item in history:
        content = item.get("content") if isinstance(item, dict) else None
        if content and contains_injection(str(content)):
            return True
    return False


def obvious_out_of_context(message: str) -> bool:
    """Guardrail untuk topik yang jelas bukan tentang kos.

    Model intent tetap dipakai untuk kasus ambigu. Guard ini hanya menangkap
    topik yang jelas di luar domain agar penolakan tidak bergantung pada satu
    model kecil.
    """
    return bool(OUT_OF_CONTEXT_PATTERN.search(str(message or "")))


def complaint_keyword_hint(message: str) -> bool:
    """True jika pesan memuat kata keluhan yang kuat.

    Dipakai setelah guard out-of-context agar keluhan penghuni tidak jatuh ke
    sapaan atau alur fasilitas ketika model intent lokal salah menebak.
    """
    return bool(COMPLAINT_PATTERN.search(str(message or "")))


def is_false_complaint_with_room_topic(message: str, current_intent: str) -> bool:
    """True jika intent diklasifikasikan sebagai keluhan tanpa kata keluhan, padahal membahas topik kamar."""
    if current_intent != "keluhan":
        return False
    text = str(message or "")
    if complaint_keyword_hint(text):
        return False
    return bool(STRONG_TOPIC_PATTERN.search(text))


ROOM_KEYWORD_HINTS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("tanya_harga", ("harga", "biaya", "sewa", "tarif", "deposit")),
    ("tanya_fasilitas", ("fasilitas", "ac", "wifi", "kamar mandi", "tv", "kulkas", "dapur")),
    ("tanya_ketersediaan", ("kosong", "tersedia", "terisi", "status", "booking", "survei")),
    ("tanya_aturan", ("aturan", "jam malam", "tamu", "hewan", "merokok", "minimal sewa")),
    ("tanya_lokasi", ("lokasi", "alamat", "jarak", "kampus", "peta")),
)

PRICE_TOPIC_PATTERN = re.compile(
    r"\b(harga|biaya|admin|deposit|sewa|tarif|listrik|air|pembayaran|bayar)\b",
    re.IGNORECASE,
)

GREETING_PATTERN = re.compile(
    r"\b(halo+|hai+|hi|hello|helo|pagi|siang|sore|malam|assalamualaikum|permisi|terima kasih|makasih|thanks|sampai jumpa)\b",
    re.IGNORECASE,
)

STRONG_TOPIC_PATTERN = re.compile(
    r"\b(kamar|kos|harga|biaya|fasilitas|ac|wifi|mandi|kosong|tersedia|terisi|"
    r"aturan|jam|tamu|hewan|masak|deposit|listrik|air|sewa|booking|survei|"
    r"lokasi|alamat|jarak|kampus|peta|putra|putri|campur|parkir|mobil|motor)\b",
    re.IGNORECASE,
)


def is_valid_greeting(message: str) -> bool:
    """True hanya jika pesan memang berisi sapaan atau ucapan terima kasih."""
    return bool(GREETING_PATTERN.search(str(message or "")))


def keyword_intent_hint(message: str) -> str | None:
    """Override intent when a room code and a clear topic are present.

    Contoh: "Halo, saya mau tanya kamar A1. Apa harganya?" sering masuk ke
    sapaan karena kata "halo". Kehadiran kode kamar dan kata topik adalah sinyal
    yang lebih kuat daripada satu kata pembuka.
    """
    text = str(message or "").lower()
    if not ROOM_CODE_PATTERN.search(text):
        return None
    for intent, keywords in ROOM_KEYWORD_HINTS:
        if any(keyword in text for keyword in keywords):
            return intent
    return None


def price_intent_hint(message: str, current_intent: str) -> str | None:
    """Koreksi intent biaya, deposit, listrik, atau air yang sering salah kelas."""
    if current_intent in {"tanya_fasilitas", "tanya_ketersediaan", "sapaan_umum"}:
        if PRICE_TOPIC_PATTERN.search(str(message or "")):
            return "tanya_harga"
    return None


def is_ambiguous_short(message: str) -> bool:
    """Deteksi pertanyaan terlalu pendek tanpa topik yang bisa dijawab."""
    text = re.sub(r"\s+", " ", str(message or "")).strip()
    if not text or GREETING_PATTERN.search(text) or ROOM_CODE_PATTERN.search(text):
        return False
    lowered = text.lower().rstrip("?!. ")
    if lowered in {"itu gimana", "itu bagaimana", "bisa nego", "ada promo", "kamar"}:
        return True
    words = re.findall(r"\w+", lowered)
    return len(words) <= 2 and not STRONG_TOPIC_PATTERN.search(lowered)
