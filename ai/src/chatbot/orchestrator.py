"""End-to-end chatbot orchestration: intent, retrieval, generation, fallback."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any

from ai.chatbot_dummy import classify_intent as rule_based_intent
from ai.config import Settings, load_settings
from ai.data_sources import load_faq, load_policy, load_rooms
from ai.src.knowledge.loader import (
    get_fallback_message,
    is_dynamic_db_connected,
    match_static_faq,
)
from ai.src.chatbot.context_builder import build_context
from ai.src.chatbot.fallback import (
    _PRIVACY_RE,
    clarification_reply,
    complaint_reply,
    deterministic_answer,
    refusal_reply,
)
from ai.src.chatbot.gemini_client import (
    GeminiClient,
    GeminiError,
    GeminiNotConfigured,
    GeminiQuota,
    GeminiTimeout,
)
from ai.src.chatbot.guardrails import (
    GuardrailError,
    complaint_keyword_hint,
    history_contains_injection,
    is_ambiguous_short,
    is_false_complaint_with_room_topic,
    is_valid_greeting,
    keyword_intent_hint,
    obvious_out_of_context,
    post_check,
    pre_check,
    price_intent_hint,
)
from ai.src.chatbot.prompt import (
    SYSTEM_PROMPT,
    build_non_rag_prompt,
    build_prompt,
)
from ai.src.rag.retriever import IndexNotReady, RetrievalHit, Retriever, get_retriever


@dataclass
class ChatbotResult:
    reply: str
    intent: str
    confidence: float
    sources: list[dict[str, Any]] = field(default_factory=list)
    fallback: bool = False
    mode: str = "rag"
    latency_ms: float = 0.0
    simulation: str | None = None
    notes: list[str] = field(default_factory=list)


INTENT_CONFIDENCE = {
    "tanya_harga": 0.86,
    "tanya_fasilitas": 0.84,
    "tanya_ketersediaan": 0.86,
    "tanya_lokasi": 0.82,
    "tanya_aturan": 0.84,
    "keluhan": 0.90,
    "sapaan_umum": 0.80,
    "di_luar_konteks": 0.93,
}


def _title_for_hit(hit: RetrievalHit) -> str:
    return hit.title


class ChatOrchestrator:
    def __init__(
        self,
        settings: Settings | None = None,
        retriever: Retriever | None = None,
        rooms_doc: dict[str, Any] | None = None,
        faq_doc: dict[str, Any] | None = None,
        policy_doc: dict[str, Any] | None = None,
    ) -> None:
        self.settings = settings or load_settings()
        self.rooms_doc = rooms_doc or load_rooms(self.settings)
        self.faq_doc = faq_doc or load_faq(self.settings)
        self.policy_doc = policy_doc or load_policy(self.settings)
        self._retriever = retriever
        self._intent_classifier: Any = None
        self.gemini = GeminiClient(self.settings)

    @property
    def retriever(self) -> Retriever:
        if self._retriever is None:
            self._retriever = get_retriever(self.settings)
        return self._retriever

    def _retrieve(
        self, message: str, room_code: str | None, mode: str
    ) -> tuple[list[dict[str, Any]], str, list[RetrievalHit]]:
        try:
            if mode == "non_rag":
                self.retriever.load()
                hits = [
                    RetrievalHit(
                        doc_id=str(document["doc_id"]),
                        type=str(document.get("type") or "unknown"),
                        title=str(document.get("doc_id")),
                        text=str(document.get("text") or ""),
                        score=0.0,
                        updated_at=document.get("updated_at"),
                        metadata=document.get("metadata") or {},
                    )
                    for document in self.retriever.documents
                ]
                # Konteks penuh untuk prompt, tetapi sitasi yang ditampilkan
                # dibatasi enam dokumen paling relevan agar UI tetap terbaca.
                all_sources = [hit.as_source() for hit in hits]
                context_sources = [hit.as_result() for hit in hits]
                sources = all_sources[:6]
                return sources, build_context(context_sources, max_chars=12000), hits
            hits = self.retriever.search(message, top_k=6, room_code=room_code)
            if room_code:
                pinned = self.retriever.get_document(f"room:{room_code.upper()}")
                if pinned and pinned.get("doc_id") not in {hit.doc_id for hit in hits}:
                    hits.insert(
                        0,
                        RetrievalHit(
                            doc_id=str(pinned["doc_id"]),
                            type=str(pinned.get("type") or "room"),
                            title=f"Kamar {room_code.upper()}",
                            text=str(pinned.get("text") or ""),
                            score=1.0,
                            updated_at=pinned.get("updated_at"),
                            metadata=pinned.get("metadata") or {},
                        ),
                    )
            sources = [hit.as_source() for hit in hits]
            context_sources = [hit.as_result() for hit in hits]
            return sources, build_context(context_sources), hits
        except (IndexNotReady, FileNotFoundError, Exception) as exc:  # noqa: BLE001
            return [], "", []

    def _classify(self, message: str, mode: str) -> tuple[str, float, bool, str]:
        """Return intent, confidence, fallback, engine label."""
        classification_mode = mode if mode in {"local_tfidf", "gemini_zero_shot", "gemini_few_shot"} else "local_tfidf"
        try:
            from ai.src.intent.predict_intent import IntentClassifier  # type: ignore

            classifier = self._intent_classifier
            if classifier is None:
                classifier = IntentClassifier(self.settings)
                self._intent_classifier = classifier
            result = classifier.classify(message, mode=classification_mode, top_k=3)
            if result.get("intent"):
                return (
                    str(result["intent"]),
                    float(result.get("confidence") or 0.0),
                    bool(result.get("fallback", False)),
                    str(result.get("mode") or classification_mode),
                )
        except Exception:  # noqa: BLE001 - fallback rules are the safety net
            pass
        intent = rule_based_intent(message)
        confidence = INTENT_CONFIDENCE.get(intent, 0.55)
        return intent, confidence, True, "local_rules"

    def _pin_room_source(
        self, message: str, room_code: str | None, sources: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        target = room_code.upper() if room_code else None
        if target is None:
            import re

            match = re.search(r"\b([AB](?:[1-9]|1[0-2]))\b", message.upper())
            target = match.group(1) if match else None
        if not target:
            return sources
        room = next(
            (
                item
                for item in self.rooms_doc.get("rooms", [])
                if str(item.get("room_code", "")).upper() == target
            ),
            None,
        )
        if not room:
            return sources
        if any(source.get("doc_id") == f"room:{target}" for source in sources):
            return sources
        price = int(room.get("price_monthly", 0) or 0)
        price_text = "Rp" + f"{price:,}".replace(",", ".")
        facilities = ", ".join(room.get("facilities") or [])
        source = {
            "doc_id": f"room:{target}",
            "type": "room",
            "title": f"Kamar {target}",
            "score": 1.0,
            "updated_at": room.get("updated_at"),
            "metadata": {
                "room_code": target,
                "room_type": room.get("room_type"),
                "price_monthly": room.get("price_monthly"),
                "status": room.get("status"),
                "has_ac": room.get("has_ac"),
            },
            "text": (
                f"Kamar {target} tipe {room.get('room_type')} di rumah {room.get('house')}. "
                f"Status {room.get('status')}. Harga {price_text} per bulan. "
                f"Fasilitas: {facilities}."
            ),
        }
        return [source] + sources

    def answer(
        self,
        message: str,
        history: list[dict[str, Any]] | None = None,
        context: dict[str, Any] | None = None,
        mode: str = "rag",
        simulate: str | None = None,
    ) -> ChatbotResult:
        started = time.perf_counter()
        pre = pre_check(message)
        room_code = (context or {}).get("room_code")
        room_code = str(room_code).upper() if room_code else None

        if pre.injection_detected or history_contains_injection(history):
            return ChatbotResult(
                reply=refusal_reply(),
                intent="di_luar_konteks",
                confidence=0.99,
                sources=[],
                fallback=True,
                mode="fallback_only",
                latency_ms=(time.perf_counter() - started) * 1000,
                notes=[
                    "prompt_injection_blocked"
                    if pre.injection_detected
                    else "history_injection_blocked"
                ],
            )

        intent, confidence, intent_fallback, intent_engine = self._classify(message, mode)
        room_hint = keyword_intent_hint(message)
        if room_hint and (
            intent in {"sapaan_umum", "di_luar_konteks"} or confidence < 0.45
        ):
            intent, confidence, intent_fallback, intent_engine = (
                room_hint,
                0.86,
                intent_fallback,
                "room_keyword_guard",
            )
        price_hint = price_intent_hint(message, intent)
        if price_hint:
            intent, confidence, intent_engine = price_hint, 0.86, "price_keyword_guard"
        ooc = obvious_out_of_context(message)
        if ooc:
            intent, confidence, intent_fallback, intent_engine = (
                "di_luar_konteks",
                0.97,
                False,
                "guardrail_ooc",
            )
        elif complaint_keyword_hint(message) and intent != "keluhan":
            intent, confidence, intent_fallback, intent_engine = (
                "keluhan",
                max(confidence, 0.86),
                intent_fallback,
                "complaint_keyword_guard",
            )
        elif is_false_complaint_with_room_topic(message, intent):
            intent, confidence, intent_fallback, intent_engine = (
                "tanya_fasilitas",
                0.82,
                intent_fallback,
                "false_complaint_topic_guard",
            )
        if is_ambiguous_short(message) and not ooc:
            return ChatbotResult(
                reply=clarification_reply(),
                intent=intent,
                confidence=min(confidence, 0.44),
                sources=[],
                fallback=False,
                mode=mode,
                latency_ms=(time.perf_counter() - started) * 1000,
                notes=[f"intent_engine:{intent_engine}", "ambiguous_short_guard"],
            )

        if _PRIVACY_RE.search(message):
            return ChatbotResult(
                reply=get_fallback_message("privacy_refusal"),
                intent="di_luar_konteks",
                confidence=0.98,
                sources=[],
                fallback=False,
                mode=mode,
                latency_ms=(time.perf_counter() - started) * 1000,
                notes=[f"intent_engine:{intent_engine}", "privacy_guard"],
            )

        if intent == "di_luar_konteks":
            return ChatbotResult(
                reply=refusal_reply(),
                intent=intent,
                confidence=confidence,
                sources=[],
                fallback=False,
                mode=mode,
                latency_ms=(time.perf_counter() - started) * 1000,
                notes=[f"intent_engine:{intent_engine}"],
            )

        if intent == "keluhan":
            return ChatbotResult(
                reply=complaint_reply(message),
                intent=intent,
                confidence=confidence,
                sources=self._pin_room_source(message, room_code, []),
                fallback=False,
                mode=mode,
                latency_ms=(time.perf_counter() - started) * 1000,
                notes=[f"intent_engine:{intent_engine}", "complaint_route"],
            )

        matched_static = match_static_faq(message)
        if intent == "sapaan_umum" and matched_static is None:
            if is_valid_greeting(message):
                return ChatbotResult(
                    reply=deterministic_answer(
                        message, intent, self.rooms_doc, self.faq_doc, self.policy_doc, [], None
                    ),
                    intent=intent,
                    confidence=confidence,
                    sources=[],
                    fallback=False,
                    mode=mode,
                    latency_ms=(time.perf_counter() - started) * 1000,
                    notes=[f"intent_engine:{intent_engine}", "greeting_route"],
                )
            return ChatbotResult(
                reply=clarification_reply(),
                intent=intent,
                confidence=min(confidence, 0.44),
                sources=[],
                fallback=False,
                mode=mode,
                latency_ms=(time.perf_counter() - started) * 1000,
                notes=[f"intent_engine:{intent_engine}", "non_greeting_clarification"],
            )
        if intent == "sapaan_umum" and matched_static is not None:
            intent = str(matched_static.get("intent") or "tanya_aturan")
            confidence = max(confidence, 0.78)

        if confidence < 0.45:
            return ChatbotResult(
                reply=clarification_reply(),
                intent=intent,
                confidence=confidence,
                sources=[],
                fallback=False,
                mode=mode,
                latency_ms=(time.perf_counter() - started) * 1000,
                notes=[f"intent_engine:{intent_engine}", "low_confidence"],
            )

        sources, context_text, _hits = self._retrieve(message, room_code, mode)
        sources = self._pin_room_source(message, room_code, sources)
        if not context_text:
            context_text = build_context(sources)

        dynamic_connected = is_dynamic_db_connected(self.settings)

        # Jika database dinamis belum terhubung dan user menanyakan ketersediaan kamar
        # secara umum (tanpa kode kamar spesifik & tanpa kecocokan FAQ statis seperti booking online),
        # jangan biarkan LLM menyajikan data dummy sebagai ketersediaan aktual.
        if (
            not dynamic_connected
            and intent == "tanya_ketersediaan"
            and not room_code
            and matched_static is None
            and not re.search(r"\b[AB][\-\s]?(?:[1-9]|1[0-2])\b", message, re.IGNORECASE)
        ):
            return ChatbotResult(
                reply=get_fallback_message("dynamic_availability_unavailable"),
                intent=intent,
                confidence=confidence,
                sources=sources,
                fallback=True,
                mode="fallback_only" if simulate in {"timeout", "quota_exceeded"} else mode,
                latency_ms=(time.perf_counter() - started) * 1000,
                simulation=simulate if simulate in {"timeout", "quota_exceeded"} else None,
                notes=[f"intent_engine:{intent_engine}", "dynamic_db_not_connected"],
            )

        if simulate in {"timeout", "quota_exceeded"}:
            reply = deterministic_answer(
                message,
                intent,
                self.rooms_doc,
                self.faq_doc,
                self.policy_doc,
                sources,
                room_code,
                dynamic_db_connected=dynamic_connected,
            )
            return ChatbotResult(
                reply=reply,
                intent=intent,
                confidence=confidence,
                sources=sources,
                fallback=True,
                mode="fallback_only",
                latency_ms=(time.perf_counter() - started) * 1000,
                simulation=simulate,
                notes=[f"intent_engine:{intent_engine}", f"simulated:{simulate}"],
            )

        if mode == "fallback_only" or not self.gemini.is_configured:
            reply = deterministic_answer(
                message,
                intent,
                self.rooms_doc,
                self.faq_doc,
                self.policy_doc,
                sources,
                room_code,
                dynamic_db_connected=dynamic_connected,
            )
            return ChatbotResult(
                reply=reply,
                intent=intent,
                confidence=confidence,
                sources=sources,
                fallback=True,
                mode="fallback_only" if mode == "fallback_only" else mode,
                latency_ms=(time.perf_counter() - started) * 1000,
                notes=[f"intent_engine:{intent_engine}", "deterministic_fallback"],
            )

        try:
            prompt = (
                build_non_rag_prompt(message, context_text)
                if mode == "non_rag"
                else build_prompt(message, context_text, history)
            )
            result = self.gemini.generate(prompt, SYSTEM_PROMPT)
            check = post_check(result.text, context_text)
            if not check.ok:
                reply = deterministic_answer(
                    message,
                    intent,
                    self.rooms_doc,
                    self.faq_doc,
                    self.policy_doc,
                    sources,
                    room_code,
                    dynamic_db_connected=dynamic_connected,
                )
                return ChatbotResult(
                    reply=reply + "\n\nCatatan: jawaban Gemini diganti karena tidak lolos pemeriksaan fakta.",
                    intent=intent,
                    confidence=confidence,
                    sources=sources,
                    fallback=True,
                    mode=mode,
                    latency_ms=(time.perf_counter() - started) * 1000,
                    notes=[f"intent_engine:{intent_engine}", "post_check_failed", *check.reasons],
                )
            return ChatbotResult(
                reply=result.text,
                intent=intent,
                confidence=confidence,
                sources=sources,
                fallback=False,
                mode=mode,
                latency_ms=(time.perf_counter() - started) * 1000,
                notes=[f"intent_engine:{intent_engine}", f"gemini_model:{result.model}"],
            )
        except (GeminiTimeout, GeminiQuota, GeminiNotConfigured, GeminiError) as exc:
            reply = deterministic_answer(
                message,
                intent,
                self.rooms_doc,
                self.faq_doc,
                self.policy_doc,
                sources,
                room_code,
                dynamic_db_connected=dynamic_connected,
            )
            return ChatbotResult(
                reply=reply,
                intent=intent,
                confidence=confidence,
                sources=sources,
                fallback=True,
                mode="fallback_only",
                latency_ms=(time.perf_counter() - started) * 1000,
                notes=[f"intent_engine:{intent_engine}", f"gemini_error:{exc.code}"],
            )

    def health(self) -> dict[str, Any]:
        try:
            self.retriever.load()
            rag = self.retriever.health()
            ready = bool(rag.get("ready"))
        except Exception as exc:  # noqa: BLE001
            rag = {"ready": False, "error": str(exc)}
            ready = False
        return {
            "rooms_total": len(self.rooms_doc.get("rooms", [])),
            "rooms_available": sum(
                1 for room in self.rooms_doc.get("rooms", []) if room.get("status") == "tersedia"
            ),
            "corpus_docs": int(rag.get("doc_count") or 0),
            "index_version": rag.get("index_version"),
            "rag_ready": ready,
            "gemini_configured": self.gemini.is_configured,
        }


_ORCHESTRATOR: ChatOrchestrator | None = None


def get_orchestrator(settings: Settings | None = None) -> ChatOrchestrator:
    global _ORCHESTRATOR
    if _ORCHESTRATOR is None:
        _ORCHESTRATOR = ChatOrchestrator(settings)
    return _ORCHESTRATOR
