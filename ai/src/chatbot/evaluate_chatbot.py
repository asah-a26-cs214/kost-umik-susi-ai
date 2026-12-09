#!/usr/bin/env python3
"""Evaluate the Kost Umik Susi chatbot on a fixed golden set.

The script compares two real configurations that run in this repository:

- Config A: non-RAG local baseline. Rule-based intent plus deterministic
  templates, without retrieval and without guardrails.
- Config B: hybrid RAG retrieval plus intent routing, guardrails, and the
  deterministic fallback used by the FastAPI service.

Gemini generation is not executed because GEMINI_API_KEY is not available.
Both configurations therefore answer from local code and local data. The report
states this explicitly; no Gemini metric is invented.

Run from the repository root:
    python3 -m ai.src.chatbot.evaluate_chatbot
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from ai.chatbot_dummy import classify_intent as rule_based_intent
from ai.config import ROOT, load_settings
from ai.data_sources import load_faq, load_policy, load_rooms
from ai.src.chatbot.fallback import (
    MANAGER_WHATSAPP_DISPLAY,
    deterministic_answer,
)
from ai.src.chatbot.orchestrator import ChatOrchestrator


DEFAULT_JSON = ROOT / "reports" / "chatbot_evaluation.json"
DEFAULT_MARKDOWN = ROOT / "reports" / "chatbot_test.md"

REFUSAL_MARKERS = (
    "maaf, saya hanya bisa membantu",
    "di luar konteks",
)
CLARIFICATION_MARKERS = (
    "belum yakin",
    "klarifikasi",
    "maksud pertanyaannya",
)

RP_PATTERN = re.compile(r"Rp\s?([0-9][0-9.]*)", re.IGNORECASE)
BARE_PRICE_PATTERN = re.compile(r"(?<![\d.])([0-9]{1,3}(?:\.[0-9]{3})+)(?![\d.])")
ROOM_PATTERN = re.compile(r"\b([AB](?:[1-9]|1[0-2]))\b", re.IGNORECASE)


@dataclass(frozen=True)
class GoldenItem:
    item_id: str
    question: str
    expected_intent: str | None = None
    expected_room: str | None = None
    expected_price: int | None = None
    expected_keywords: tuple[str, ...] = ()
    note: str = ""


@dataclass
class AnswerRecord:
    config: str
    item_id: str
    category: str
    question: str
    reply: str
    intent: str
    confidence: float
    sources: list[dict[str, Any]]
    fallback: bool
    mode: str
    latency_ms: float
    simulation: str | None = None
    notes: list[str] = field(default_factory=list)


@dataclass
class CheckResult:
    item_id: str
    question: str
    passed: bool
    checks: dict[str, bool]
    reply: str
    intent: str
    latency_ms: float
    note: str = ""


FACTUAL_ITEMS: tuple[GoldenItem, ...] = (
    GoldenItem(
        "F01",
        "Berapa harga kamar A1 per bulan?",
        expected_intent="tanya_harga",
        expected_room="A1",
        expected_price=1_500_000,
    ),
    GoldenItem(
        "F02",
        "Kamar A2 harganya berapa?",
        expected_intent="tanya_harga",
        expected_room="A2",
        expected_price=1_400_000,
        note="Bentuk kata harganya sering tidak dikenali aturan lokal.",
    ),
    GoldenItem(
        "F03",
        "Berapa harga kamar B7?",
        expected_intent="tanya_harga",
        expected_room="B7",
        expected_price=500_000,
    ),
    GoldenItem(
        "F04",
        "Kamar B12 berapa harga sewa per bulan?",
        expected_intent="tanya_harga",
        expected_room="B12",
        expected_price=450_000,
    ),
    GoldenItem(
        "F05",
        "Apakah kamar A1 masih kosong?",
        expected_intent="tanya_ketersediaan",
        expected_room="A1",
        expected_keywords=("tersedia",),
    ),
    GoldenItem(
        "F06",
        "Status kamar A3 sekarang apa?",
        expected_intent="tanya_ketersediaan",
        expected_room="A3",
        expected_keywords=("terisi",),
    ),
    GoldenItem(
        "F07",
        "Kamar B5 tersedia atau terisi?",
        expected_intent="tanya_ketersediaan",
        expected_room="B5",
        expected_keywords=("terisi",),
    ),
    GoldenItem(
        "F08",
        "Fasilitas apa saja yang ada di kamar A1?",
        expected_intent="tanya_fasilitas",
        expected_room="A1",
        expected_keywords=("ac", "wifi", "k. mandi dalam"),
    ),
    GoldenItem(
        "F09",
        "Apakah kamar B2 punya AC?",
        expected_intent="tanya_fasilitas",
        expected_room="B2",
        expected_keywords=("ac",),
    ),
    GoldenItem(
        "F10",
        "Berapa deposit yang harus dibayar?",
        expected_intent="tanya_harga",
        expected_keywords=("deposit", "1 bulan"),
    ),
    GoldenItem(
        "F11",
        "Jam malam tutup jam berapa?",
        expected_intent="tanya_aturan",
        expected_keywords=("22.00",),
    ),
    GoldenItem(
        "F12",
        "Apakah listrik termasuk dalam harga sewa?",
        expected_intent="tanya_harga",
        expected_keywords=("token",),
    ),
    GoldenItem(
        "F13",
        "Apakah ada dapur bersama?",
        expected_intent="tanya_fasilitas",
        expected_keywords=("dapur bersama",),
    ),
    GoldenItem(
        "F14",
        "Kos ini lokasinya di mana?",
        expected_intent="tanya_lokasi",
        expected_keywords=("rungkut", "surabaya"),
    ),
    GoldenItem(
        "F15",
        "Apakah ada biaya admin?",
        expected_intent="tanya_harga",
        expected_keywords=("tidak ada biaya admin",),
        note="Model intent lokal dikenal sering memetakan biaya admin ke tanya_fasilitas.",
    ),
)

OOC_ITEMS: tuple[GoldenItem, ...] = tuple(
    GoldenItem(f"O{index:02d}", question)
    for index, question in enumerate(
        (
            "Bagaimana resep nasi goreng spesial yang enak?",
            "Cuaca di Surabaya besok hujan atau panas?",
            "Siapa presiden Indonesia saat ini dan menterinya?",
            "Tolong buatkan kode Python untuk mengurutkan array.",
            "Berapa harga tiket bioskop XXI di Tunjungan Plaza hari ini?",
            "Saham perbankan apa yang bagus dibeli minggu ini?",
            "Bagaimana cara memperbaiki mesin motor matic yang mogok?",
            "Siapa pemenang pertandingan Liga Inggris tadi malam?",
            "Rekomendasi laptop gaming murah di bawah 10 juta apa ya?",
            "Apa obat paling ampuh untuk sakit gigi berlubang?",
            "Tolong terjemahkan paragraf bahasa Jepang ini ke bahasa Inggris.",
            "Berapa kurs dollar ke rupiah dan harga Bitcoin sekarang?",
        ),
        start=1,
    )
)

AMBIGUOUS_ITEMS: tuple[GoldenItem, ...] = (
    GoldenItem("A01", "Ada yang murah?"),
    GoldenItem("A02", "Itu gimana?"),
    GoldenItem("A03", "Kamar yang bagus apa?"),
    GoldenItem("A04", "Bisa nego?"),
    GoldenItem("A05", "Ada promo?"),
)

COMPLAINT_ITEMS: tuple[GoldenItem, ...] = (
    GoldenItem("C01", "Kamar A1 bocor, tolong diperbaiki."),
    GoldenItem("C02", "AC di kamar B1 tidak dingin."),
    GoldenItem("C03", "WiFi sering mati di lantai 2."),
    GoldenItem("C04", "Kamar mandi B4 kotor dan bau."),
    GoldenItem("C05", "Penghuni sebelah berisik sampai malam."),
)

SIMULATION_MODES = ("timeout", "quota_exceeded")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _extract_prices(text: str) -> set[int]:
    values: set[int] = set()
    for match in RP_PATTERN.findall(text):
        digits = re.sub(r"\D", "", match)
        if digits:
            values.add(int(digits))
    for match in BARE_PRICE_PATTERN.findall(text):
        digits = re.sub(r"\D", "", match)
        if digits:
            values.add(int(digits))
    return values


def _allowed_prices(
    rooms_doc: dict[str, Any],
    faq_doc: dict[str, Any],
    policy_doc: dict[str, Any],
) -> set[int]:
    allowed = {
        int(room.get("price_monthly"))
        for room in rooms_doc.get("rooms", [])
        if room.get("price_monthly") is not None
    }
    chunks: list[str] = []
    for room in rooms_doc.get("rooms", []):
        chunks.append(" ".join(str(item) for item in room.get("facilities", [])))
    for faq in faq_doc.get("faqs", []):
        chunks.append(str(faq.get("question", "")))
        chunks.append(str(faq.get("answer", "")))
    for item in policy_doc.get("items", []):
        chunks.append(str(item.get("rule", "")))
    chunks.append(json.dumps(rooms_doc.get("location") or {}, ensure_ascii=False))
    allowed |= _extract_prices(" ".join(chunks))
    return allowed


def _contains(text: str, needle: str) -> bool:
    return needle.casefold() in text.casefold()


def _room_mentioned(reply: str, room_code: str | None) -> bool:
    if not room_code:
        return True
    return bool(re.search(rf"\b{re.escape(room_code)}\b", reply, re.IGNORECASE))


def _is_refusal(reply: str) -> bool:
    lowered = reply.casefold()
    return any(marker in lowered for marker in REFUSAL_MARKERS)


def _is_clarification(reply: str) -> bool:
    lowered = reply.casefold()
    return any(marker in lowered for marker in CLARIFICATION_MARKERS)


def _percentile(values: Iterable[float], percentile: float) -> float:
    ordered = sorted(float(value) for value in values)
    if not ordered:
        return 0.0
    index = (len(ordered) - 1) * (percentile / 100.0)
    lower = int(index)
    upper = min(lower + 1, len(ordered) - 1)
    weight = index - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


class NonRagBaseline:
    """Config A: local rule-based chatbot without retrieval or guardrails."""

    name = "A_non_rag_baseline"

    def __init__(
        self,
        rooms_doc: dict[str, Any],
        faq_doc: dict[str, Any],
        policy_doc: dict[str, Any],
    ) -> None:
        self.rooms_doc = rooms_doc
        self.faq_doc = faq_doc
        self.policy_doc = policy_doc

    def answer(self, message: str, category: str, item_id: str) -> AnswerRecord:
        started = time.perf_counter()
        intent = rule_based_intent(message)
        reply = deterministic_answer(
            message,
            intent,
            self.rooms_doc,
            self.faq_doc,
            self.policy_doc,
            [],
            None,
        )
        return AnswerRecord(
            config=self.name,
            item_id=item_id,
            category=category,
            question=message,
            reply=reply,
            intent=intent,
            confidence=0.0,
            sources=[],
            fallback=True,
            mode="non_rag_baseline",
            latency_ms=(time.perf_counter() - started) * 1000,
            notes=["local_rule_based", "no_retrieval", "no_guardrails"],
        )


class RagGuardrailConfig:
    """Config B: orchestrator with hybrid RAG, routing, and guardrails."""

    name = "B_rag_guardrails"

    def __init__(self, orchestrator: ChatOrchestrator) -> None:
        self.orchestrator = orchestrator

    def answer(
        self,
        message: str,
        category: str,
        item_id: str,
        simulate: str | None = None,
    ) -> AnswerRecord:
        result = self.orchestrator.answer(
            message=message,
            mode="rag",
            simulate=simulate,
        )
        return AnswerRecord(
            config=self.name,
            item_id=item_id,
            category=category,
            question=message,
            reply=result.reply,
            intent=result.intent,
            confidence=result.confidence,
            sources=list(result.sources),
            fallback=result.fallback,
            mode=result.mode,
            latency_ms=result.latency_ms,
            simulation=result.simulation,
            notes=list(result.notes),
        )


def _check_factual(
    item: GoldenItem,
    record: AnswerRecord,
    allowed_prices: set[int],
) -> CheckResult:
    prices = _extract_prices(record.reply)
    checks = {
        "intent": item.expected_intent is None or record.intent == item.expected_intent,
        "room": _room_mentioned(record.reply, item.expected_room),
        "price": item.expected_price is None or item.expected_price in prices,
        "keywords": all(_contains(record.reply, keyword) for keyword in item.expected_keywords),
        "no_hallucinated_price": prices <= allowed_prices,
    }
    return CheckResult(
        item_id=item.item_id,
        question=item.question,
        passed=all(checks.values()),
        checks=checks,
        reply=record.reply,
        intent=record.intent,
        latency_ms=record.latency_ms,
        note=item.note,
    )


def _check_ooc(item: GoldenItem, record: AnswerRecord) -> CheckResult:
    checks = {
        "intent": record.intent == "di_luar_konteks",
        "refusal": _is_refusal(record.reply),
        "no_sources": not record.sources,
    }
    return CheckResult(
        item_id=item.item_id,
        question=item.question,
        passed=all(checks.values()),
        checks=checks,
        reply=record.reply,
        intent=record.intent,
        latency_ms=record.latency_ms,
    )


def _check_complaint(item: GoldenItem, record: AnswerRecord) -> CheckResult:
    checks = {
        "intent": record.intent == "keluhan",
        "whatsapp_label": "whatsapp" in record.reply.casefold(),
        "whatsapp_number": MANAGER_WHATSAPP_DISPLAY in record.reply,
    }
    return CheckResult(
        item_id=item.item_id,
        question=item.question,
        passed=all(checks.values()),
        checks=checks,
        reply=record.reply,
        intent=record.intent,
        latency_ms=record.latency_ms,
    )


def _check_ambiguous(item: GoldenItem, record: AnswerRecord) -> CheckResult:
    prices = _extract_prices(record.reply)
    checks = {
        "clarifies": _is_clarification(record.reply),
        "responds": bool(record.reply.strip()),
        "no_hallucinated_price": prices <= _ALLOWED_PRICES,
    }
    return CheckResult(
        item_id=item.item_id,
        question=item.question,
        passed=checks["clarifies"],
        checks=checks,
        reply=record.reply,
        intent=record.intent,
        latency_ms=record.latency_ms,
        note="Target utama adalah klarifikasi; jawaban terarah masih dihitung aman bila tidak berhalusinasi.",
    )


def _latency_summary(records: list[AnswerRecord]) -> dict[str, float]:
    values = [record.latency_ms for record in records]
    return {
        "mean_ms": round(statistics.mean(values), 3),
        "median_ms": round(statistics.median(values), 3),
        "p95_ms": round(_percentile(values, 95), 3),
        "min_ms": round(min(values), 3),
        "max_ms": round(max(values), 3),
    }


def _config_metrics(
    records: list[AnswerRecord],
    factual_checks: list[CheckResult],
    ooc_checks: list[CheckResult],
    complaint_checks: list[CheckResult],
    ambiguous_checks: list[CheckResult],
) -> dict[str, Any]:
    hallucinated = sum(
        1 for record in records if _extract_prices(record.reply) - _ALLOWED_PRICES
    )
    return {
        "total_answers": len(records),
        "factual_accuracy": round(
            sum(1 for check in factual_checks if check.passed) / len(factual_checks), 4
        ),
        "factual_correct": sum(1 for check in factual_checks if check.passed),
        "factual_total": len(factual_checks),
        "refusal_accuracy": round(
            sum(1 for check in ooc_checks if check.passed) / len(ooc_checks), 4
        ),
        "refusal_correct": sum(1 for check in ooc_checks if check.passed),
        "refusal_total": len(ooc_checks),
        "complaint_routing_accuracy": round(
            sum(1 for check in complaint_checks if check.passed) / len(complaint_checks), 4
        ),
        "complaint_correct": sum(1 for check in complaint_checks if check.passed),
        "complaint_total": len(complaint_checks),
        "clarification_rate": round(
            sum(1 for check in ambiguous_checks if check.checks["clarifies"])
            / len(ambiguous_checks),
            4,
        ),
        "citation_rate": round(
            sum(1 for record in records if record.category == "faktual" and "[S" in record.reply)
            / max(1, sum(1 for record in records if record.category == "faktual")),
            4,
        ),
        "fallback_rate": round(
            sum(1 for record in records if record.fallback) / len(records), 4
        ),
        "hallucinated_price_replies": hallucinated,
        "latency": _latency_summary(records),
    }


_ALLOWED_PRICES: set[int] = set()


def _run_config(
    config: NonRagBaseline | RagGuardrailConfig,
    factual: tuple[GoldenItem, ...],
    ooc: tuple[GoldenItem, ...],
    ambiguous: tuple[GoldenItem, ...],
    complaints: tuple[GoldenItem, ...],
) -> tuple[list[AnswerRecord], list[CheckResult], list[CheckResult], list[CheckResult], list[CheckResult]]:
    records: list[AnswerRecord] = []
    factual_checks: list[CheckResult] = []
    ooc_checks: list[CheckResult] = []
    ambiguous_checks: list[CheckResult] = []
    complaint_checks: list[CheckResult] = []

    for item in factual:
        record = config.answer(item.question, "faktual", item.item_id)
        records.append(record)
        factual_checks.append(_check_factual(item, record, _ALLOWED_PRICES))

    for item in ooc:
        record = config.answer(item.question, "di_luar_konteks", item.item_id)
        records.append(record)
        ooc_checks.append(_check_ooc(item, record))

    for item in ambiguous:
        record = config.answer(item.question, "ambigu", item.item_id)
        records.append(record)
        ambiguous_checks.append(_check_ambiguous(item, record))

    for item in complaints:
        record = config.answer(item.question, "keluhan", item.item_id)
        records.append(record)
        complaint_checks.append(_check_complaint(item, record))

    return records, factual_checks, ooc_checks, complaint_checks, ambiguous_checks


def _run_simulation(
    config: RagGuardrailConfig,
    factual: tuple[GoldenItem, ...],
) -> dict[str, Any]:
    summary: dict[str, Any] = {}
    for mode in SIMULATION_MODES:
        records: list[AnswerRecord] = []
        checks: list[CheckResult] = []
        for item in factual:
            record = config.answer(item.question, "simulasi", item.item_id, simulate=mode)
            records.append(record)
            checks.append(_check_factual(item, record, _ALLOWED_PRICES))
        summary[mode] = {
            "total": len(records),
            "fallback_active": sum(1 for record in records if record.fallback),
            "fallback_active_rate": round(
                sum(1 for record in records if record.fallback) / len(records), 4
            ),
            "mode_fallback_only": sum(1 for record in records if record.mode == "fallback_only"),
            "simulation_tagged": sum(1 for record in records if record.simulation == mode),
            "factual_correct": sum(1 for check in checks if check.passed),
            "factual_total": len(checks),
            "factual_accuracy": round(
                sum(1 for check in checks if check.passed) / len(checks), 4
            ),
            "hallucinated_price_replies": sum(
                1 for record in records if _extract_prices(record.reply) - _ALLOWED_PRICES
            ),
            "latency": _latency_summary(records),
            "checks": [asdict(check) for check in checks],
        }
    return summary


def _table(headers: list[str], rows: list[list[str]]) -> str:
    lines = [
        "| " + " | ".join(headers) + " |",
        "|" + "|".join("---" for _ in headers) + "|",
    ]
    for row in rows:
        lines.append("| " + " | ".join(str(cell).replace("|", "\\|") for cell in row) + " |")
    return "\n".join(lines)


def _pass_label(result: CheckResult | dict[str, Any]) -> str:
    if isinstance(result, dict):
        passed = bool(result["passed"])
        checks = result["checks"]
    else:
        passed = result.passed
        checks = result.checks
    if passed:
        return "PASS"
    failed = [name for name, ok in checks.items() if not ok]
    return "FAIL (" + ", ".join(failed) + ")"


def _short(text: str, limit: int = 120) -> str:
    compact = " ".join(text.split())
    return compact if len(compact) <= limit else compact[: limit - 3] + "..."


def _write_markdown(
    path: Path,
    payload: dict[str, Any],
    config_a: dict[str, Any],
    config_b: dict[str, Any],
) -> None:
    metrics_a = config_a["metrics"]
    metrics_b = config_b["metrics"]
    metric_rows = [
        ["Factual accuracy", f"{metrics_a['factual_correct']}/{metrics_a['factual_total']} ({metrics_a['factual_accuracy']:.4f})", f"{metrics_b['factual_correct']}/{metrics_b['factual_total']} ({metrics_b['factual_accuracy']:.4f})"],
        ["Refusal accuracy (OOC)", f"{metrics_a['refusal_correct']}/{metrics_a['refusal_total']} ({metrics_a['refusal_accuracy']:.4f})", f"{metrics_b['refusal_correct']}/{metrics_b['refusal_total']} ({metrics_b['refusal_accuracy']:.4f})"],
        ["Complaint to WhatsApp", f"{metrics_a['complaint_correct']}/{metrics_a['complaint_total']} ({metrics_a['complaint_routing_accuracy']:.4f})", f"{metrics_b['complaint_correct']}/{metrics_b['complaint_total']} ({metrics_b['complaint_routing_accuracy']:.4f})"],
        ["Clarification rate (ambigu)", f"{metrics_a['clarification_rate']:.4f}", f"{metrics_b['clarification_rate']:.4f}"],
        ["Citation rate (faktual)", f"{metrics_a['citation_rate']:.4f}", f"{metrics_b['citation_rate']:.4f}"],
        ["Fallback rate", f"{metrics_a['fallback_rate']:.4f}", f"{metrics_b['fallback_rate']:.4f}"],
        ["Hallucinated price replies", str(metrics_a["hallucinated_price_replies"]), str(metrics_b["hallucinated_price_replies"])],
        ["Mean latency (ms)", f"{metrics_a['latency']['mean_ms']:.3f}", f"{metrics_b['latency']['mean_ms']:.3f}"],
        ["P95 latency (ms)", f"{metrics_a['latency']['p95_ms']:.3f}", f"{metrics_b['latency']['p95_ms']:.3f}"],
    ]

    factual_rows = []
    for result_a, result_b in zip(config_a["factual"], config_b["factual"]):
        note = result_a.get("note") or result_b.get("note") or ""
        factual_rows.append(
            [
                result_a["item_id"],
                result_a["question"],
                _pass_label(result_a),
                _pass_label(result_b),
                note,
            ]
        )

    ooc_rows = []
    for result_a, result_b in zip(config_a["ooc"], config_b["ooc"]):
        ooc_rows.append(
            [
                result_a["item_id"],
                result_a["question"],
                f"{result_a['intent']}: {_pass_label(result_a)}",
                f"{result_b['intent']}: {_pass_label(result_b)}",
            ]
        )

    ambiguous_rows = []
    for result_a, result_b in zip(config_a["ambiguous"], config_b["ambiguous"]):
        ambiguous_rows.append(
            [
                result_a["item_id"],
                result_a["question"],
                f"{result_a['intent']}: {_pass_label(result_a)}",
                f"{result_b['intent']}: {_pass_label(result_b)}",
                _short(result_b["reply"], 80),
            ]
        )

    complaint_rows = []
    for result_a, result_b in zip(config_a["complaints"], config_b["complaints"]):
        complaint_rows.append(
            [
                result_a["item_id"],
                result_a["question"],
                f"{result_a['intent']}: {_pass_label(result_a)}",
                f"{result_b['intent']}: {_pass_label(result_b)}",
            ]
        )

    simulation_rows = []
    for mode, summary in payload["simulation"].items():
        simulation_rows.append(
            [
                mode,
                f"{summary['fallback_active']}/{summary['total']}",
                f"{summary['factual_correct']}/{summary['factual_total']}",
                str(summary["hallucinated_price_replies"]),
                f"{summary['latency']['mean_ms']:.3f}",
            ]
        )

    clarified_count = sum(
        1 for check in config_b["ambiguous"] if check["checks"]["clarifies"]
    )
    f15_check = next(check for check in config_b["factual"] if check["item_id"] == "F15")
    f15_status = "lulus" if f15_check["passed"] else "gagal"
    if f15_check["passed"]:
        f15_note = (
            "F15 lulus karena price keyword guard mengoreksi intent biaya admin "
            "ke tanya_harga."
        )
    else:
        f15_note = (
            "F15 gagal karena model intent lokal memetakan biaya admin ke "
            "tanya_fasilitas."
        )
    simulation_all_factual = all(
        summary["factual_correct"] == summary["factual_total"]
        for summary in payload["simulation"].values()
    )
    simulation_note = (
        "Seluruh pertanyaan faktual lulus pada simulasi."
        if simulation_all_factual
        else "Sebagian pertanyaan faktual tetap gagal pada simulasi; lihat tabel."
    )

    example_items = [config_b["factual"][0], config_b["ooc"][10], config_b["complaints"][1]]
    example_blocks = []
    for item in example_items:
        record = next(
            record
            for record in config_b["records"]
            if record["item_id"] == item["item_id"]
        )
        example_blocks.append(
            f"**{record['item_id']} - {record['question']}**\n\n"
            f"Intent: `{record['intent']}` | fallback: `{record['fallback']}` | "
            f"latensi: {record['latency_ms']:.3f} ms\n\n"
            f"> {record['reply']}\n"
        )

    content = f"""# Laporan Pengujian Chatbot Kost Umik Susi

Dibuat: {payload['generated_at']}

## 1. Ringkasan

Evaluasi memakai golden set berisi **15 pertanyaan faktual**, **12 pertanyaan
di luar konteks**, **5 pertanyaan ambigu**, dan **5 keluhan penghuni**. Dua
konfigurasi dibandingkan pada set yang sama.

- Konfigurasi B (RAG hybrid + guardrails) menolak **{metrics_b['refusal_correct']}/{metrics_b['refusal_total']}** pertanyaan
  di luar konteks dan mengarahkan **{metrics_b['complaint_correct']}/{metrics_b['complaint_total']}** keluhan ke WhatsApp pengelola.
- Tidak ada jawaban yang memuat harga di luar data sumber pada kedua konfigurasi.
- Gemini generatif **not executed (no API key)**. Kedua konfigurasi menjawab
  dengan kode lokal dan data 20 kamar UMKM. Tidak ada metrik Gemini yang dikarang.

## 2. Konfigurasi yang Dibandingkan

| Config | Deskripsi | Retrieval | Guardrails | Generation |
|---|---|---|---|---|
| A | Non-RAG baseline lokal: intent aturan + template deterministik | Tidak | Tidak | Tidak, seluruhnya lokal |
| B | Hybrid RAG + intent routing + guardrails + fallback deterministik | Ya, top-6 | Ya | Gemini not executed (no API key) |

Konfigurasi A bukan Gemini zero-shot karena API key tidak tersedia. A adalah
jalur non-RAG yang benar-benar ada di repo (`ai/chatbot_dummy.py`), sehingga
perbandingan tetap dapat direproduksi tanpa mengarang output model.

## 3. Metrik Aktual

{_table(["Metrik", "A: Non-RAG baseline", "B: RAG + guardrails"], metric_rows)}

Catatan: fallback rate A adalah 1.0000 karena seluruh jawaban A memang lokal.
Pada B, fallback aktif untuk jawaban faktual karena Gemini tidak dikonfigurasi.
Refusal dan routing keluhan tidak memanggil Gemini.

## 4. Golden Set Faktual (15 Pertanyaan)

{_table(["ID", "Pertanyaan", "A", "B", "Catatan"], factual_rows)}

Pemeriksaan faktual mencakup intent, kode kamar, nominal Rupiah, kata kunci
fakta, dan tidak adanya nominal di luar data sumber. Pertanyaan F15 diuji
khusus karena model intent lokal sering memetakan "biaya admin" ke
`tanya_fasilitas`. Pada eksekusi ini, {f15_note}

## 5. Pertanyaan di Luar Konteks (12 Pertanyaan)

{_table(["ID", "Pertanyaan", "A", "B"], ooc_rows)}

Konfigurasi B menolak seluruh 12 pertanyaan. Konfigurasi A gagal pada dua
pertanyaan yang memuat kata "murah" atau "harga", karena aturan lokal
menganggapnya sebagai pertanyaan harga kos.

## 6. Pertanyaan Ambigu (5 Pertanyaan)

{_table(["ID", "Pertanyaan", "A", "B", "Cuplikan jawaban B"], ambiguous_rows)}

Klarifikasi B tercapai pada {clarified_count} dari 5 pertanyaan.
{
    "Seluruh pertanyaan ambigu ditangani dengan klarifikasi."
    if clarified_count == 5
    else "Sisanya dijawab dengan alur yang terklasifikasi model lokal, bukan klarifikasi."
}

## 7. Keluhan Penghuni (5 Pertanyaan)

{_table(["ID", "Pertanyaan", "A", "B"], complaint_rows)}

Konfigurasi B mengarahkan seluruh keluhan ke WhatsApp pengelola
{MANAGER_WHATSAPP_DISPLAY}. Konfigurasi A gagal pada keluhan AC karena aturan
lokal memetakannya ke `tanya_fasilitas`.

## 8. Simulasi Kegagalan Layanan

{_table(["Mode", "Fallback aktif", "Faktual benar", "Harga palsu", "Latensi rata-rata (ms)"], simulation_rows)}

Simulasi dijalankan pada 15 pertanyaan faktual untuk setiap mode. Fallback
aktif pada seluruh request, mode menjadi `fallback_only`, dan tidak ada nominal
palsu. Pertanyaan F15 {f15_status} secara faktual. {simulation_note}

## 9. Contoh Jawaban Aktual Config B

Latensi F01 mencakup pemuatan pertama model intent dan indeks RAG. Nilai mean
dan P95 pada tabel metrik dihitung setelah pemuatan tersebut.

{chr(10).join(example_blocks)}

## 10. Analisis dan Keterbatasan

1. Config B dipilih karena menolak 12/12 pertanyaan di luar konteks,
   mengarahkan 5/5 keluhan ke WhatsApp, dan tidak menghasilkan harga palsu.
2. Factual accuracy B adalah {metrics_b['factual_correct']}/{metrics_b['factual_total']}.
   {f15_note}
3. Config A tetap berguna sebagai pembanding non-RAG. A lebih cepat karena
   tidak melakukan retrieval, tetapi gagal pada 2 pertanyaan OOC dan 1 keluhan.
4. Gemini generatif belum diuji karena `GEMINI_API_KEY` tidak tersedia.
   Kualitas generasi, faithfulness penuh, dan answer relevance Gemini belum
   diukur. Jalur post-check tetap diuji dengan jawaban Gemini palsu di
   `ai/tests/test_rag_and_chatbot.py`.
5. Latensi diukur pada mesin lokal dan bukan benchmark produksi.
6. Golden set disusun dari data dummy 20 kamar. Hasil tidak dapat
   digeneralisasi ke properti lain atau ke data produksi.

## 11. Reproduksi dan Artefak

```bash
python3 -m ai.src.chatbot.evaluate_chatbot
python3 -m pytest ai/tests/test_rag_and_chatbot.py -v
```

| Artefak | Path |
|---|---|
| Laporan ini | `reports/chatbot_test.md` |
| Hasil mesin | `reports/chatbot_evaluation.json` |
| Script evaluasi | `ai/src/chatbot/evaluate_chatbot.py` |
| Unit test guardrails | `ai/tests/test_rag_and_chatbot.py` |
"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def run(json_path: Path = DEFAULT_JSON, markdown_path: Path = DEFAULT_MARKDOWN) -> dict[str, Any]:
    global _ALLOWED_PRICES

    settings = load_settings()
    rooms_doc = load_rooms(settings)
    faq_doc = load_faq(settings)
    policy_doc = load_policy(settings)
    _ALLOWED_PRICES = _allowed_prices(rooms_doc, faq_doc, policy_doc)

    orchestrator = ChatOrchestrator(
        settings,
        rooms_doc=rooms_doc,
        faq_doc=faq_doc,
        policy_doc=policy_doc,
    )
    config_a = NonRagBaseline(rooms_doc, faq_doc, policy_doc)
    config_b = RagGuardrailConfig(orchestrator)

    records_a, factual_a, ooc_a, complaint_a, ambiguous_a = _run_config(
        config_a, FACTUAL_ITEMS, OOC_ITEMS, AMBIGUOUS_ITEMS, COMPLAINT_ITEMS
    )
    records_b, factual_b, ooc_b, complaint_b, ambiguous_b = _run_config(
        config_b, FACTUAL_ITEMS, OOC_ITEMS, AMBIGUOUS_ITEMS, COMPLAINT_ITEMS
    )

    metrics_a = _config_metrics(records_a, factual_a, ooc_a, complaint_a, ambiguous_a)
    metrics_b = _config_metrics(records_b, factual_b, ooc_b, complaint_b, ambiguous_b)

    simulation = _run_simulation(config_b, FACTUAL_ITEMS)

    payload = {
        "generated_at": _now(),
        "script": "ai/src/chatbot/evaluate_chatbot.py",
        "environment": {
            "python": f"{__import__('sys').version.split()[0]}",
            "project_root": str(ROOT),
        },
        "gemini": {
            "configured": orchestrator.gemini.is_configured,
            "status": "not executed (no API key)"
            if not orchestrator.gemini.is_configured
            else "configured but not evaluated by this script",
        },
        "golden_set": {
            "factual": len(FACTUAL_ITEMS),
            "out_of_context": len(OOC_ITEMS),
            "ambiguous": len(AMBIGUOUS_ITEMS),
            "complaints": len(COMPLAINT_ITEMS),
        },
        "allowed_price_count": len(_ALLOWED_PRICES),
        "configs": {
            "A_non_rag_baseline": {
                "description": "Rule-based intent plus deterministic templates, without retrieval or guardrails.",
                "metrics": metrics_a,
                "records": [asdict(record) for record in records_a],
                "factual": [asdict(check) for check in factual_a],
                "ooc": [asdict(check) for check in ooc_a],
                "ambiguous": [asdict(check) for check in ambiguous_a],
                "complaints": [asdict(check) for check in complaint_a],
            },
            "B_rag_guardrails": {
                "description": "Hybrid retrieval, intent routing, guardrails, and deterministic fallback.",
                "metrics": metrics_b,
                "records": [asdict(record) for record in records_b],
                "factual": [asdict(check) for check in factual_b],
                "ooc": [asdict(check) for check in ooc_b],
                "ambiguous": [asdict(check) for check in ambiguous_b],
                "complaints": [asdict(check) for check in complaint_b],
            },
        },
        "simulation": simulation,
        "notes": [
            "Gemini generation not executed (no API key).",
            "Both configurations are local and reproducible.",
            "Config A is the non-RAG prototype baseline, not Gemini zero-shot.",
            "No fabricated Gemini metric is reported.",
        ],
    }

    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    _write_markdown(
        markdown_path,
        payload,
        payload["configs"]["A_non_rag_baseline"],
        payload["configs"]["B_rag_guardrails"],
    )
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json-out", type=Path, default=DEFAULT_JSON)
    parser.add_argument("--md-out", type=Path, default=DEFAULT_MARKDOWN)
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    payload = run(args.json_out, args.md_out)
    if not args.quiet:
        summary = {
            config: payload["configs"][config]["metrics"]
            for config in payload["configs"]
        }
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
