"""FastAPI endpoint and Integrated UI checks using TestClient.

The tests start an in-process app, so they do not require a running uvicorn
process. A separate app with a low rate limit is used for the 429 case, and a
separate app with an internal key is used for the optional auth case.
"""

from __future__ import annotations

import json
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from ai.config import load_settings
from ai.src.serving import deps
from ai.src.serving.main import create_app


SETTINGS = replace(
    load_settings(),
    rate_limit_per_minute=1000,
    internal_api_key=None,
    gemini_api_key=None,
)


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(create_app(SETTINGS))


@pytest.fixture(autouse=True)
def reset_rate_limiter() -> None:
    deps.get_rate_limiter(SETTINGS).reset()


def _envelope(response) -> dict:
    body = response.json()
    assert set(body) == {"success", "data", "error", "meta"}
    assert body["meta"]["request_id"].startswith("req_")
    assert body["meta"]["latency_ms"] >= 0
    return body


def _parse_sse(lines: list[str]) -> list[tuple[str | None, dict]]:
    events: list[tuple[str | None, dict]] = []
    event_name: str | None = None
    for raw in lines:
        line = raw.decode("utf-8") if isinstance(raw, bytes) else raw
        if line.startswith("event: "):
            event_name = line[len("event: ") :]
        elif line.startswith("data: "):
            events.append((event_name, json.loads(line[len("data: ") :])))
    return events


def test_health_envelope_and_versions(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.headers["X-Request-ID"].startswith("req_")

    body = _envelope(response)
    assert body["success"] is True
    assert body["error"] is None
    data = body["data"]
    assert data["status"] == "ok"
    assert data["service"] == "kost-umik-susi-ai"
    assert data["version"] == "1.0.0"
    assert data["price_model_version"] == "price-ensemble-v2"
    assert data["intent_model_version"] == "intent-tfidf-linearsvc-v1"
    assert data["index_version"]
    assert data["rooms_total"] == 20
    assert data["rooms_available"] == 12
    assert data["corpus_docs"] == 88
    assert data["gemini_configured"] == bool(SETTINGS.gemini_api_key)
    assert all(data["checks"].values())
    assert body["meta"]["request_id"] == response.headers["X-Request-ID"]


def test_root_ui_loads_html_with_title(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    html = response.text
    assert "<html" in html
    assert "<title>Ruang Uji Internal | Kost Umik Susi</title>" in html
    assert "Katalog dan chatbot" in html
    assert "GEMINI_API_KEY" not in html
    assert "INTERNAL_API_KEY" not in html
    assert "AIza" not in html


def test_static_ui_assets_do_not_leak_keys(client: TestClient) -> None:
    for path in ("/ui/static/js/app.js", "/ui/static/js/api.js"):
        response = client.get(path)
        assert response.status_code == 200
        text = response.text
        assert "GEMINI_API_KEY" not in text
        assert "INTERNAL_API_KEY" not in text
        assert "AIza" not in text


def test_openapi_and_swagger_are_available(client: TestClient) -> None:
    docs = client.get("/docs")
    assert docs.status_code == 200
    assert "swagger-ui" in docs.text.casefold()

    schema = client.get("/openapi.json")
    assert schema.status_code == 200
    paths = schema.json()["paths"]
    for path in (
        "/api/v1/health",
        "/api/v1/chat",
        "/api/v1/chat/stream",
        "/api/v1/classify-intent",
        "/api/v1/predict-price",
        "/api/v1/rooms-analysis",
        "/api/v1/retrieve",
    ):
        assert path in paths


def test_chat_endpoint_returns_grounded_answer(client: TestClient) -> None:
    response = client.post(
        "/api/v1/chat",
        json={
            "session_id": "test-chat",
            "message": "Berapa harga kamar A1 per bulan?",
            "history": [],
            "mode": "rag",
        },
    )
    assert response.status_code == 200
    body = _envelope(response)
    assert body["success"] is True
    data = body["data"]
    assert "Rp1.500.000" in data["reply"]
    assert data["intent"] == "tanya_harga"
    assert 0 <= data["confidence"] <= 1
    assert data["sources"]
    assert data["sources"][0]["doc_id"] == "room:A1"
    assert data["mode"] == "rag"
    assert data["request_id"] == body["meta"]["request_id"]
    assert isinstance(data["fallback"], bool)
    if SETTINGS.gemini_api_key is None:
        assert data["fallback"] is True


def test_chat_rejects_empty_and_invalid_room_with_400_and_422(client: TestClient) -> None:
    empty = client.post("/api/v1/chat", json={"message": "   "})
    assert empty.status_code == 400
    body = _envelope(empty)
    assert body["success"] is False
    assert body["data"] is None
    assert body["error"]["code"] == "INVALID_INPUT"
    assert body["error"]["details"]

    bad_room = client.post(
        "/api/v1/chat",
        json={"message": "Halo", "context": {"room_code": "Z9"}},
    )
    assert bad_room.status_code == 422
    assert _envelope(bad_room)["error"]["code"] == "VALIDATION_ERROR"


def test_chat_stream_emits_meta_token_sources_done(client: TestClient) -> None:
    with client.stream(
        "POST",
        "/api/v1/chat/stream",
        json={
            "session_id": "test-stream",
            "message": "Berapa harga kamar A1 per bulan?",
            "mode": "rag",
        },
    ) as response:
        assert response.status_code == 200
        assert "text/event-stream" in response.headers["content-type"]
        events = _parse_sse(list(response.iter_lines()))

    names = [name for name, _ in events]
    assert names[0] == "meta"
    assert names[-1] == "done"
    assert "token" in names
    assert "sources" in names

    payloads = {name: payload for name, payload in events}
    assert payloads["meta"]["request_id"].startswith("req_")
    assert payloads["meta"]["mode"] == "rag"
    assert payloads["sources"]["intent"] == "tanya_harga"
    assert payloads["sources"]["sources"]
    assert payloads["done"]["latency_ms"] >= 0

    streamed_text = "".join(payload["text"] for name, payload in events if name == "token")
    assert "Rp1.500.000" in streamed_text


def test_classify_intent_local(client: TestClient) -> None:
    response = client.post(
        "/api/v1/classify-intent",
        json={"text": "Jam malam tutup jam berapa?", "mode": "local_tfidf"},
    )
    assert response.status_code == 200
    body = _envelope(response)
    data = body["data"]
    assert data["intent"] == "tanya_aturan"
    assert data["mode"] == "local_tfidf"
    assert data["fallback"] is True
    assert data["top_k"]
    assert all(0 <= item["score"] <= 1 for item in data["top_k"])


def test_classify_intent_gemini_mode_falls_back_without_key(client: TestClient) -> None:
    if SETTINGS.gemini_api_key:
        pytest.skip("GEMINI_API_KEY terisi; uji fallback tanpa key tidak berlaku.")

    response = client.post(
        "/api/v1/classify-intent",
        json={"text": "Berapa harga kamar AC?", "mode": "gemini_zero_shot"},
    )
    assert response.status_code == 200
    data = _envelope(response)["data"]
    assert data["fallback"] is True
    assert data["mode"] == "local_tfidf"
    assert "not executed (no API key)" in data["reason"]


def test_predict_price_endpoint(client: TestClient) -> None:
    response = client.post(
        "/api/v1/predict-price",
        json={
            "subdistrict": "Sukolilo",
            "gender_label": "putri",
            "kost_type_bucket": "standar",
            "size_m2": 12.0,
            "building_year": 2018,
            "facilities": ["AC", "Kasur", "WiFi", "K. Mandi Dalam"],
            "has_ac": True,
            "has_private_bathroom": True,
            "has_wifi": True,
        },
    )
    assert response.status_code == 200
    data = _envelope(response)["data"]
    assert isinstance(data["predicted_price"], int)
    assert data["predicted_price"] > 0
    assert data["range"]["low"] <= data["predicted_price"] <= data["range"]["high"]
    assert data["currency"] == "IDR"
    assert data["model_version"] == "price-ensemble-v2"
    assert "bukan harga resmi" in data["disclaimer"]


def test_predict_price_invalid_payload_returns_400(client: TestClient) -> None:
    empty_facilities = client.post(
        "/api/v1/predict-price",
        json={
            "subdistrict": "Sukolilo",
            "size_m2": 12.0,
            "facilities": [],
        },
    )
    assert empty_facilities.status_code == 400
    body = _envelope(empty_facilities)
    assert body["success"] is False
    assert body["data"] is None
    assert body["error"]["code"] == "INVALID_INPUT"

    bad_gender = client.post(
        "/api/v1/predict-price",
        json={
            "subdistrict": "Sukolilo",
            "gender_label": "alien",
            "size_m2": 12.0,
            "facilities": ["AC", "Kasur"],
        },
    )
    assert bad_gender.status_code == 400
    assert _envelope(bad_gender)["error"]["code"] == "INVALID_INPUT"


def test_rooms_analysis_endpoint(client: TestClient) -> None:
    response = client.get("/api/v1/rooms-analysis")
    assert response.status_code == 200
    data = _envelope(response)["data"]

    assert len(data["rooms"]) == 20
    assert data["meta"]["rooms_total"] == 20
    assert data["meta"]["rooms_available"] == 12
    assert data["meta"]["is_dummy"] is True
    assert data["meta"]["price_model_version"] == "price-ensemble-v2"
    assert data["meta"]["cluster_model_version"] == "cluster-d-k4-v1"

    room = next(item for item in data["rooms"] if item["room_code"] == "A1")
    assert room["actual_dummy_price"] == 1500000
    assert room["predicted_market_price"] == 1632791
    assert room["cluster_label"] == "Premium AC"
    assert room["is_dummy"] is True
    assert room["status"] == "tersedia"

    for item in data["rooms"]:
        assert item["predicted_market_price"] is not None
        assert item["cluster_label"] is not None


def test_retrieve_endpoint(client: TestClient) -> None:
    response = client.post(
        "/api/v1/retrieve",
        json={"query": "Kamar A1 harganya berapa?", "top_k": 5},
    )
    assert response.status_code == 200
    data = _envelope(response)["data"]
    assert data["query"] == "Kamar A1 harganya berapa?"
    assert len(data["results"]) == 5
    assert data["results"][0]["doc_id"] == "room:A1"
    assert data["results"][0]["text"]
    assert data["results"][0]["metadata"]["room_code"] == "A1"
    scores = [item["score"] for item in data["results"]]
    assert scores == sorted(scores, reverse=True)


def test_rate_limit_returns_429_envelope() -> None:
    limited_settings = replace(
        load_settings(),
        rate_limit_per_minute=2,
        internal_api_key=None,
    )
    limited = TestClient(create_app(limited_settings))

    payload = {"session_id": "rate-limit-test", "message": "Halo"}
    assert limited.post("/api/v1/chat", json=payload).status_code == 200
    assert limited.post("/api/v1/chat", json=payload).status_code == 200
    response = limited.post("/api/v1/chat", json=payload)
    assert response.status_code == 429
    body = _envelope(response)
    assert body["success"] is False
    assert body["error"]["code"] == "RATE_LIMITED"


def test_internal_key_is_optional_and_enforced_when_configured() -> None:
    auth_settings = replace(
        load_settings(),
        rate_limit_per_minute=1000,
        internal_api_key="test-internal-key",
    )
    secured = TestClient(create_app(auth_settings))

    payload = {"session_id": "auth-test", "message": "Halo"}
    assert secured.post("/api/v1/chat", json=payload).status_code == 401
    assert (
        secured.post(
            "/api/v1/chat",
            json=payload,
            headers={"X-Internal-Key": "wrong-key"},
        ).status_code
        == 401
    )
    allowed = secured.post(
        "/api/v1/chat",
        json=payload,
        headers={"X-Internal-Key": "test-internal-key"},
    )
    assert allowed.status_code == 200
    assert _envelope(allowed)["success"] is True

    # Health remains public for monitoring.
    assert secured.get("/api/v1/health").status_code == 200
