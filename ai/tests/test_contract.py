"""Contract tests that do not require trained models or a running server."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from ai.src.serving.deps import RateLimiter
from ai.src.serving.envelope import ApiError, failure, new_request_id, success
from ai.src.serving.schemas import ChatRequest, ClassifyIntentRequest, PredictPriceRequest


def test_success_envelope_shape() -> None:
    body = success({"status": "ok"}, new_request_id(), 0.0)
    assert set(body) == {"success", "data", "error", "meta"}
    assert body["success"] is True
    assert body["error"] is None
    assert body["meta"]["request_id"].startswith("req_")
    assert body["meta"]["latency_ms"] >= 0


def test_failure_envelope_shape() -> None:
    response = failure("INVALID_INPUT", "Pesan kosong.", new_request_id(), 0.0)
    assert response.status_code == 400
    payload = response.body.decode()
    assert '"success":false' in payload
    assert '"code":"INVALID_INPUT"' in payload


def test_chat_request_trims_and_validates_room() -> None:
    request = ChatRequest(message="  Ada kamar AC?  ", context={"room_code": "A1"})
    assert request.message == "Ada kamar AC?"
    with pytest.raises(ValidationError):
        ChatRequest(message="   ")
    with pytest.raises(ValidationError):
        ChatRequest(message="Halo", context={"room_code": "Z9"})


def test_classify_request_rejects_blank() -> None:
    with pytest.raises(ValidationError):
        ClassifyIntentRequest(text="  ")


def test_predict_price_bounds() -> None:
    with pytest.raises(ValidationError):
        PredictPriceRequest(subdistrict="Sukolilo", size_m2=2)
    with pytest.raises(ValidationError):
        PredictPriceRequest(subdistrict="Sukolilo", size_m2=12, building_year=1800)


def test_rate_limiter_raises_contract_error() -> None:
    limiter = RateLimiter(per_minute=2)
    limiter.check("demo")
    limiter.check("demo")
    with pytest.raises(ApiError) as exc:
        limiter.check("demo")
    assert exc.value.code == "RATE_LIMITED"
    assert exc.value.status_code == 429
