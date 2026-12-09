"""FastAPI service for Kost Umik Susi AI.

Run locally:
    uvicorn ai.src.serving.main:app --reload --port 8000
"""

from __future__ import annotations

import json
import time
import traceback
from pathlib import Path
from typing import Any, AsyncIterator

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from ai.chatbot_dummy import classify_intent as rule_based_intent
from ai.config import Settings, load_settings
from ai.data_sources import load_rooms
from ai.src.chatbot.guardrails import (
    GuardrailError,
    is_ambiguous_short,
    keyword_intent_hint,
    obvious_out_of_context,
    price_intent_hint,
)
from ai.src.chatbot.orchestrator import ChatOrchestrator, get_orchestrator
from ai.src.regression.predict_price import load_bundle, predict_price
from ai.src.regression.region_catalog import build_price_options
from ai.src.serving.deps import rate_limit, require_internal_key
from ai.src.serving.envelope import (
    ApiError,
    failure,
    new_request_id,
    request_id_from,
    success,
)
from ai.src.serving.schemas import (
    ChatData,
    ChatRequest,
    ClassifyIntentData,
    ClassifyIntentRequest,
    IntentScore,
    PredictPriceData,
    PredictPriceRequest,
    PriceContribution,
    PriceRange,
    RetrieveData,
    RetrieveRequest,
    RoomAnalysisItem,
    RoomsAnalysisData,
    RoomsAnalysisMeta,
    SourceItem,
)
from ai.src.serving.ui.router import router as ui_router

APP_VERSION = "1.0.0"
UI_STATIC = Path(__file__).resolve().parent / "ui" / "static"
PRICE_PREDICTIONS_PATH = Path(__file__).resolve().parents[3] / "reports" / "umkm_20_rooms_price_predictions.csv"


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or load_settings()
    app = FastAPI(
        title="Kost Umik Susi AI Service",
        version=APP_VERSION,
        description=(
            "API chatbot RAG, klasifikasi intent, prediksi harga pasar, dan "
            "analisis 20 kamar Kost Umik Susi. Semua respons memakai envelope "
            "success/data/error/meta."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    origins = [item.strip() for item in settings.cors_origins.split(",") if item.strip()]
    if origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_credentials=False,
            allow_methods=["GET", "POST", "OPTIONS"],
            allow_headers=["Content-Type", "X-Internal-Key"],
        )

    @app.middleware("http")
    async def attach_request_id(request: Request, call_next):  # type: ignore[no-untyped-def]
        request.state.request_id = new_request_id()
        request.state.started = time.perf_counter()
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        return response

    @app.exception_handler(ApiError)
    async def api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
        return failure(
            exc.code,
            exc.message,
            request_id_from(request),
            getattr(request.state, "started", time.perf_counter()),
            exc.details,
            exc.status_code,
        )

    @app.exception_handler(GuardrailError)
    async def guardrail_handler(request: Request, exc: GuardrailError) -> JSONResponse:
        return failure(
            exc.code,
            exc.message,
            request_id_from(request),
            getattr(request.state, "started", time.perf_counter()),
            [],
            exc.status_code,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        details = []
        input_error = False
        input_fields = {
            "message",
            "text",
            "size_m2",
            "building_year",
            "subdistrict",
            "facilities",
            "query",
            "top_k",
        }
        schema_types = {
            "missing",
            "string_type",
            "int_type",
            "float_type",
            "bool_type",
            "list_type",
            "dict_type",
        }
        for item in exc.errors():
            location = [str(part) for part in item.get("loc", [])]
            details.append(
                {
                    "loc": location,
                    "msg": item.get("msg", "invalid"),
                    "type": item.get("type", "value_error"),
                }
            )
            if (
                location
                and location[-1] in input_fields
                and item.get("type") not in schema_types
            ):
                input_error = True
        code = "INVALID_INPUT" if input_error else "VALIDATION_ERROR"
        message = (
            "Nilai input tidak masuk akal atau kosong."
            if input_error
            else "Input tidak sesuai schema."
        )
        return failure(
            code,
            message,
            request_id_from(request),
            getattr(request.state, "started", time.perf_counter()),
            details,
            400 if input_error else 422,
        )

    @app.exception_handler(Exception)
    async def unhandled_handler(request: Request, exc: Exception) -> JSONResponse:
        traceback.print_exc()
        return failure(
            "INTERNAL_ERROR",
            "Terjadi kesalahan internal.",
            request_id_from(request),
            getattr(request.state, "started", time.perf_counter()),
            [],
            500,
        )

    app.mount("/ui/static", StaticFiles(directory=str(UI_STATIC)), name="ui-static")
    app.include_router(ui_router)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def orchestrator() -> ChatOrchestrator:
        return get_orchestrator(settings)

    def started_of(request: Request) -> float:
        return getattr(request.state, "started", time.perf_counter())

    def read_cluster_assignments() -> dict[str, dict[str, Any]]:
        path = settings.model_dir / "cluster_assignments.json"
        if not path.exists():
            return {}
        try:
            rows = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}
        return {str(row.get("room_code")): row for row in rows if row.get("room_code")}

    def read_price_predictions() -> dict[str, dict[str, Any]]:
        if not PRICE_PREDICTIONS_PATH.exists():
            return {}
        import csv

        with PRICE_PREDICTIONS_PATH.open(encoding="utf-8", newline="") as handle:
            return {row["room_code"]: row for row in csv.DictReader(handle)}

    def _intent_result(text: str, mode: str) -> dict[str, Any]:
        if obvious_out_of_context(text):
            return {
                "intent": "di_luar_konteks",
                "confidence": 0.97,
                "reason": "Guardrail menandai topik yang jelas di luar konteks kos.",
                "top_k": [
                    {"intent": "di_luar_konteks", "score": 0.97},
                    {"intent": "sapaan_umum", "score": 0.03},
                ],
                "fallback": False,
                "mode": mode,
            }
        try:
            from ai.src.intent.predict_intent import IntentClassifier  # type: ignore

            classifier = getattr(_intent_result, "_classifier", None)
            if classifier is None:
                classifier = IntentClassifier(settings)
                _intent_result._classifier = classifier  # type: ignore[attr-defined]
            requested = mode
            result = classifier.classify(text, mode=mode, top_k=8)
            hint = keyword_intent_hint(text)
            if hint and result.get("intent") in {"sapaan_umum", "di_luar_konteks", None}:
                return {
                    "intent": hint,
                    "confidence": 0.86,
                    "reason": "Guardrail kode kamar dan kata topik mengoreksi intent pembuka.",
                    "top_k": [{"intent": hint, "score": 0.86}],
                    "fallback": True,
                    "mode": result.get("mode") or mode,
                }
            price_hint = price_intent_hint(text, str(result.get("intent") or ""))
            if price_hint:
                return {
                    "intent": price_hint,
                    "confidence": 0.86,
                    "reason": "Guardrail topik biaya mengoreksi intent fasilitas atau ketersediaan.",
                    "top_k": [{"intent": price_hint, "score": 0.86}],
                    "fallback": True,
                    "mode": result.get("mode") or mode,
                }
            if is_ambiguous_short(text):
                result["confidence"] = min(float(result.get("confidence") or 0.0), 0.44)
                result["reason"] = (
                    "Pertanyaan terlalu pendek untuk dipetakan ke satu topik. "
                    + str(result.get("reason") or "")
                )
            if not result.get("intent"):
                local = classifier.classify(text, mode="local_tfidf", top_k=8)
                local["fallback"] = True
                local["reason"] = (
                    f"{result.get('reason', 'Mode Gemini tidak tersedia.')} "
                    "Jawaban memakai model lokal."
                )
                local["requested_mode"] = requested
                local["top_k"] = [
                    {"intent": item.get("intent"), "score": item.get("confidence", 0.0)}
                    for item in local.get("top_k", [])
                ]
                return local
            result["top_k"] = [
                {"intent": item.get("intent"), "score": item.get("confidence", 0.0)}
                for item in result.get("top_k", [])
            ]
            return result
        except Exception:  # noqa: BLE001 - rule fallback keeps the endpoint usable
            pass
        intent = rule_based_intent(text)
        confidence = {
            "di_luar_konteks": 0.93,
            "keluhan": 0.88,
            "sapaan_umum": 0.80,
        }.get(intent, 0.72)
        return {
            "intent": intent,
            "confidence": confidence,
            "reason": "Klasifikasi aturan lokal karena model intent belum tersedia.",
            "top_k": [
                {"intent": intent, "score": confidence},
                {"intent": "di_luar_konteks" if intent != "di_luar_konteks" else "sapaan_umum", "score": round(1 - confidence, 4)},
            ],
            "fallback": True,
            "mode": "local_rules",
        }

    # ------------------------------------------------------------------
    # Health
    # ------------------------------------------------------------------
    @app.get("/api/v1/health", tags=["system"])
    def health(request: Request) -> JSONResponse:
        started = started_of(request)
        bot = orchestrator()
        base = bot.health()
        price_meta = settings.model_dir / "price_model_meta.json"
        intent_meta = settings.model_dir / "intent_meta.json"
        cluster_meta = settings.model_dir / "cluster_meta.json"
        price_version = None
        intent_version = None
        cluster_version = None
        if price_meta.exists():
            try:
                price_version = json.loads(price_meta.read_text(encoding="utf-8")).get("model_version")
            except json.JSONDecodeError:
                pass
        if intent_meta.exists():
            try:
                intent_version = json.loads(intent_meta.read_text(encoding="utf-8")).get("model_version")
            except json.JSONDecodeError:
                pass
        if cluster_meta.exists():
            try:
                cluster_version = json.loads(cluster_meta.read_text(encoding="utf-8")).get("model_version")
            except json.JSONDecodeError:
                pass
        checks = {
            "price_model": price_meta.exists(),
            "intent_model": intent_meta.exists(),
            "cluster_model": cluster_meta.exists(),
            "rag_index": bool(base["rag_ready"]),
        }
        data = {
            "status": "ok" if all(checks.values()) else "degraded",
            "service": "kost-umik-susi-ai",
            "version": APP_VERSION,
            "price_model_version": price_version,
            "intent_model_version": intent_version,
            "cluster_model_version": cluster_version,
            "index_version": base["index_version"],
            "gemini_configured": base["gemini_configured"],
            "rooms_total": base["rooms_total"],
            "rooms_available": base["rooms_available"],
            "corpus_docs": base["corpus_docs"],
            "checks": checks,
        }
        return JSONResponse(success(data, request_id_from(request), started))

    # ------------------------------------------------------------------
    # Chat
    # ------------------------------------------------------------------
    def run_chat(request: Request, payload: ChatRequest) -> ChatData:
        rate_limit(request, settings, payload.session_id)
        require_internal_key(settings, request.headers.get("X-Internal-Key"))
        context = payload.context.model_dump() if payload.context else None
        result = orchestrator().answer(
            message=payload.message,
            history=[item.model_dump() for item in payload.history],
            context=context,
            mode=payload.mode,
            simulate=payload.simulate,
        )
        return ChatData(
            reply=result.reply,
            intent=result.intent,
            confidence=round(max(0.0, min(1.0, result.confidence)), 4),
            sources=[SourceItem(**source) for source in result.sources],
            fallback=result.fallback,
            mode=result.mode,  # type: ignore[arg-type]
            latency_ms=round(result.latency_ms, 2),
            request_id=request_id_from(request),
        )

    @app.post("/api/v1/chat", tags=["chat"])
    def chat_endpoint(request: Request, payload: ChatRequest) -> JSONResponse:
        started = started_of(request)
        data = run_chat(request, payload)
        return JSONResponse(success(data.model_dump(), request_id_from(request), started))

    @app.post("/api/v1/chat/stream", tags=["chat"])
    def chat_stream_endpoint(request: Request, payload: ChatRequest) -> Any:
        started = started_of(request)
        data = run_chat(request, payload)
        request_id = request_id_from(request)

        def events() -> AsyncIterator[bytes]:
            def frame(event: str, body: dict[str, Any]) -> bytes:
                return f"event: {event}\ndata: {json.dumps(body, ensure_ascii=False)}\n\n".encode("utf-8")

            yield frame(
                "meta",
                {
                    "request_id": request_id,
                    "mode": data.mode,
                    "session_id": payload.session_id,
                },
            )
            # Chunk the final answer so the browser sees a streaming pattern
            # without pretending that tokens came from Gemini.
            words = data.reply.split(" ")
            buffer: list[str] = []
            for word in words:
                buffer.append(word)
                if len(" ".join(buffer)) >= 18:
                    yield frame("token", {"text": " ".join(buffer) + " "})
                    buffer = []
            if buffer:
                yield frame("token", {"text": " ".join(buffer)})
            yield frame(
                "sources",
                {
                    "sources": [source.model_dump() for source in data.sources],
                    "intent": data.intent,
                    "confidence": data.confidence,
                    "fallback": data.fallback,
                    "mode": data.mode,
                },
            )
            yield frame(
                "done",
                {"latency_ms": round((time.perf_counter() - started) * 1000, 2)},
            )

        return StreamingResponse(
            events(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
                "X-Request-ID": request_id,
            },
        )

    # ------------------------------------------------------------------
    # Intent
    # ------------------------------------------------------------------
    @app.post("/api/v1/classify-intent", tags=["intent"])
    def classify_endpoint(request: Request, payload: ClassifyIntentRequest) -> JSONResponse:
        started = started_of(request)
        rate_limit(request, settings)
        require_internal_key(settings, request.headers.get("X-Internal-Key"))
        result = _intent_result(payload.text, payload.mode)
        top_k = [
            IntentScore(intent=str(item.get("intent")), score=float(item.get("score", 0)))
            for item in result.get("top_k", [])
            if item.get("intent")
        ][:8]
        data = ClassifyIntentData(
            intent=str(result.get("intent") or "di_luar_konteks"),
            confidence=max(0.0, min(1.0, float(result.get("confidence") or 0))),
            reason=str(result.get("reason") or ""),
            top_k=top_k,
            fallback=bool(result.get("fallback", True)),
            mode=result.get("mode") if result.get("mode") in {"local_tfidf", "gemini_zero_shot", "gemini_few_shot"} else payload.mode,
            latency_ms=round((time.perf_counter() - started) * 1000, 2),
        )
        return JSONResponse(success(data.model_dump(), request_id_from(request), started))

    # ------------------------------------------------------------------
    # Price
    # ------------------------------------------------------------------
    @app.get("/api/v1/price-options", tags=["price"])
    def price_options_endpoint(request: Request) -> JSONResponse:
        started = started_of(request)
        rate_limit(request, settings)
        require_internal_key(settings, request.headers.get("X-Internal-Key"))
        return JSONResponse(success(build_price_options(settings), request_id_from(request), started))

    @app.post("/api/v1/predict-price", tags=["price"])
    def predict_endpoint(request: Request, payload: PredictPriceRequest) -> JSONResponse:
        started = started_of(request)
        rate_limit(request, settings)
        require_internal_key(settings, request.headers.get("X-Internal-Key"))
        inference_payload = {
            "province": payload.province,
            "city": payload.city,
            "size_m2": payload.size_m2,
            "length_m": payload.length_m,
            "width_m": payload.width_m,
            "facilities": payload.facilities,
            "shared_facilities": payload.shared_facilities,
            "near_facilities": payload.near_facilities,
            "facility_flags": payload.facility_flags,
            "subdistrict": payload.subdistrict,
            "nearest_campus": payload.nearest_campus,
            "dist_nearest_campus_km": payload.dist_nearest_campus_km,
            "gender": payload.gender_label,
            "kost_type_bucket": payload.kost_type_bucket,
            "electricity_included": payload.electricity_included,
            "building_year": payload.building_year,
            "has_ac": payload.has_ac,
            "has_private_bathroom": payload.has_private_bathroom,
            "has_wifi": payload.has_wifi,
            "has_hot_water": payload.has_hot_water,
            "has_car_parking": payload.has_car_parking,
            "is_furnished": payload.is_furnished,
            "room_type": "Tipe B",
        }
        try:
            bundle = load_bundle(settings)
            result = predict_price(inference_payload, settings, bundle)
        except FileNotFoundError as exc:
            raise ApiError("AI_UNAVAILABLE", str(exc), 503) from exc
        except ValueError as exc:
            raise ApiError("INVALID_INPUT", str(exc), 400) from exc
        contributions = [
            PriceContribution(feature=str(item["feature"]), impact=int(item["impact"]))
            for item in result.get("feature_contributions") or []
        ]
        resolved_region = result.get("resolved_region")
        data = PredictPriceData(
            predicted_price=int(result["predicted_price"]),
            range=PriceRange(low=int(result["range"]["low"]), high=int(result["range"]["high"])),
            model_version=str(result["model_version"]),
            feature_contributions=contributions,
            disclaimer=str(result["disclaimer"]),
            resolved_region=resolved_region,
            active_feature_count=result.get("active_feature_count"),
            assumed_absent_count=result.get("assumed_absent_count"),
        )
        return JSONResponse(success(data.model_dump(), request_id_from(request), started))

    # ------------------------------------------------------------------
    # Rooms analysis
    # ------------------------------------------------------------------
    @app.get("/api/v1/rooms-analysis", tags=["price"])
    def rooms_endpoint(request: Request) -> JSONResponse:
        started = started_of(request)
        rate_limit(request, settings)
        require_internal_key(settings, request.headers.get("X-Internal-Key"))
        rooms_doc = load_rooms(settings)
        clusters = read_cluster_assignments()
        predictions = read_price_predictions()
        items: list[RoomAnalysisItem] = []
        for room in rooms_doc.get("rooms", []):
            code = str(room["room_code"])
            prediction = predictions.get(code, {})
            cluster = clusters.get(code, {})
            actual = int(round(float(room.get("price_monthly") or 0)))
            predicted = prediction.get("predicted_market_price")
            predicted_int = int(round(float(predicted))) if predicted not in (None, "") else None
            diff = prediction.get("price_diff")
            diff_int = int(round(float(diff))) if diff not in (None, "") else None
            items.append(
                RoomAnalysisItem(
                    room_code=code,
                    room_type=str(room.get("room_type") or ""),
                    house=str(room.get("house") or ""),
                    floor=int(room.get("floor") or 0),
                    gender=str(room.get("gender") or "campur"),
                    size_m2=float(room.get("size_m2") or 0),
                    status=str(room.get("status") or "belum_terkonfirmasi"),  # type: ignore[arg-type]
                    has_ac=bool(room.get("has_ac")),
                    facilities=[str(item) for item in room.get("facilities") or []],
                    actual_dummy_price=actual,
                    predicted_market_price=predicted_int,
                    price_diff=diff_int,
                    market_positioning=prediction.get("market_positioning"),
                    cluster_label=cluster.get("cluster_label"),
                    cluster_id=int(cluster["cluster_id"]) if cluster.get("cluster_id") is not None else None,
                    is_dummy=bool(room.get("is_dummy", True)),
                    updated_at=room.get("updated_at"),
                )
            )
        data = RoomsAnalysisData(
            rooms=items,
            meta=RoomsAnalysisMeta(
                rooms_total=len(items),
                rooms_available=sum(1 for item in items if item.status == "tersedia"),
                is_dummy=bool(rooms_doc.get("is_dummy", True)),
                price_model_version=json.loads((settings.model_dir / "price_model_meta.json").read_text(encoding="utf-8")).get("model_version")
                if (settings.model_dir / "price_model_meta.json").exists()
                else None,
                cluster_model_version=json.loads((settings.model_dir / "cluster_meta.json").read_text(encoding="utf-8")).get("model_version")
                if (settings.model_dir / "cluster_meta.json").exists()
                else None,
            ),
        )
        return JSONResponse(success(data.model_dump(), request_id_from(request), started))

    # ------------------------------------------------------------------
    # Retrieval inspector
    # ------------------------------------------------------------------
    @app.post("/api/v1/retrieve", tags=["rag"])
    def retrieve_endpoint(request: Request, payload: RetrieveRequest) -> JSONResponse:
        started = started_of(request)
        rate_limit(request, settings)
        require_internal_key(settings, request.headers.get("X-Internal-Key"))
        try:
            hits = orchestrator().retriever.search(payload.query, top_k=payload.top_k)
        except Exception as exc:  # noqa: BLE001
            raise ApiError("AI_UNAVAILABLE", f"Indeks RAG belum siap: {exc}", 503) from exc
        data = RetrieveData(
            query=payload.query,
            results=[
                {
                    "doc_id": hit.doc_id,
                    "type": hit.type,
                    "title": hit.title,
                    "text": hit.text,
                    "score": hit.score,
                    "metadata": hit.metadata,
                }
                for hit in hits
            ],
        )
        return JSONResponse(success(data.model_dump(), request_id_from(request), started))

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("ai.src.serving.main:app", host="127.0.0.1", port=8000, reload=False)
