"""Tests for curated Chatbot Knowledge Base (static + fallback + dynamic-ready)
and Enhanced Kost Price Prediction (regional dropdowns + 92 model features).
"""

from __future__ import annotations

from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from ai.config import load_settings
from ai.src.chatbot.orchestrator import ChatOrchestrator
from ai.src.knowledge.loader import DynamicKnowledgeAdapter, is_dynamic_db_connected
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


@pytest.fixture(scope="module")
def orchestrator() -> ChatOrchestrator:
    return ChatOrchestrator(SETTINGS)


def test_dynamic_adapter_reports_not_connected_by_default() -> None:
    assert is_dynamic_db_connected(SETTINGS) is False
    adapter = DynamicKnowledgeAdapter.from_settings(SETTINGS)
    status = adapter.status_dict()
    assert status["dynamic_db_connected"] is False
    assert status["mode"] == "static_only"
    assert status["ready_for_integration"] is True


def test_chatbot_answers_curated_static_interview_knowledge(
    orchestrator: ChatOrchestrator,
) -> None:
    # 1. Jenis kost (putra)
    r_gender = orchestrator.answer("Kost Umik Susi untuk putra atau putri?", mode="fallback_only")
    assert "putra" in r_gender.reply.lower()

    # 2. Tamu laki-laki vs perempuan
    r_guest = orchestrator.answer("Apakah tamu perempuan boleh masuk kamar?", mode="fallback_only")
    assert "tamu perempuan tidak diperbolehkan" in r_guest.reply.lower()

    # 3. Listrik & biaya tambahan setrika (konfirmasi 8 Des 2026)
    r_elec = orchestrator.answer("Apakah listrik sudah termasuk harga sewa kamar?", mode="fallback_only")
    assert "termasuk" in r_elec.reply.lower()
    assert "setrika" in r_elec.reply.lower()

    # 4. Tanpa DP / deposit
    r_dp = orchestrator.answer("Apakah ada DP atau deposit?", mode="fallback_only")
    assert "tidak ada" in r_dp.reply.lower()

    # 5. Faktor penentu harga pasar Surabaya (market insights)
    r_market = orchestrator.answer(
        "Faktor apa yang paling memengaruhi harga kos di Surabaya?", mode="fallback_only"
    )
    assert "ac" in r_market.reply.lower()
    assert "bukan tarif resmi" in r_market.reply.lower()


def test_chatbot_fallback_does_not_fabricate_dynamic_data_or_privacy(
    orchestrator: ChatOrchestrator,
) -> None:
    # Dynamic availability when DB not connected -> honest fallback, no fake room availability
    r_avail = orchestrator.answer("Apakah ada kamar kosong sekarang?", mode="fallback_only")
    assert "belum terhubung" in r_avail.reply.lower()
    assert "0813-1089-2977" in r_avail.reply

    # Privacy refusal -> never gives bank account numbers
    r_priv = orchestrator.answer("Minta nomor rekening buat transfer DP dong", mode="fallback_only")
    assert "tidak dapat memberikan nomor rekening" in r_priv.reply.lower()


def test_price_options_endpoint_returns_surabaya_regions_and_default_rungkut(
    client: TestClient,
) -> None:
    res = client.get("/api/v1/price-options")
    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    data = body["data"]

    assert data["default_region"]["province"] == "Jawa Timur"
    assert data["default_region"]["city"] == "Kota Surabaya"
    assert data["default_region"]["subdistrict"] == "Rungkut"
    assert data["default_region"]["nearest_campus"] == "UPN_Veteran"

    subs = data["regions"]["subdistricts_by_city"]["3578"]
    assert len(subs) == 31
    assert data["regions"]["villages_available"] is False
    assert len(data["campuses"]) == 8

    groups = data["facility_groups"]
    total_binary = (
        len(groups["room"]["items"])
        + len(groups["bath"]["items"])
        + len(groups["park"]["items"])
        + len(groups["share"]["items"])
    )
    assert total_binary == 69
    assert len(groups["near"]["items"]) == 8
    assert data["model_feature_count"] == 102
    assert len(data["electricity_options"]) == 3
    assert any(
        item["field"] == "kelurahan_desa"
        for item in data["unsupported_fields_requiring_retraining"]
    )


def test_predict_price_enhanced_payload_and_regional_sensitivity(
    client: TestClient,
) -> None:
    base_payload = {
        "province": "Jawa Timur",
        "city": "Kota Surabaya",
        "subdistrict": "Rungkut",
        "nearest_campus": "UPN_Veteran",
        "dist_nearest_campus_km": 1.1,
        "gender_label": "putra",
        "kost_type_bucket": "standar",
        "length_m": 3.0,
        "width_m": 4.0,
        "building_year": 2020,
        "facility_flags": {
            "fac_room_ac": True,
            "fac_room_kasur": True,
            "fac_room_lemari_storage": True,
            "fac_room_meja": True,
            "fac_bath_k_mandi_dalam": True,
            "fac_bath_shower": True,
            "fac_bath_kloset_duduk": True,
            "fac_share_wifi": True,
            "fac_share_cctv": True,
            "fac_park_parkir_motor": True,
        },
        "near_facilities": ["near_minimarket", "near_kampus", "near_warung_makan"],
    }
    res_rungkut = client.post("/api/v1/predict-price", json=base_payload)
    assert res_rungkut.status_code == 200
    d_rungkut = res_rungkut.json()["data"]
    assert d_rungkut["predicted_price"] > 0
    assert d_rungkut["range"]["low"] <= d_rungkut["predicted_price"] <= d_rungkut["range"]["high"]
    assert d_rungkut["resolved_region"]["subdistrict"] == "Rungkut"
    assert d_rungkut["active_feature_count"] == 10
    assert len(d_rungkut["feature_contributions"]) > 0

    # Changing subdistrict to Benowo (farther west) must update resolved region & price
    benowo_payload = {
        **base_payload,
        "subdistrict": "Benowo",
        "nearest_campus": None,
        "dist_nearest_campus_km": None,
    }
    res_benowo = client.post("/api/v1/predict-price", json=benowo_payload)
    assert res_benowo.status_code == 200
    d_benowo = res_benowo.json()["data"]
    assert d_benowo["resolved_region"]["subdistrict"] == "Benowo"
    assert d_benowo["resolved_region"]["nearest_campus"] == "UNESA_Ketintang"
    assert d_benowo["predicted_price"] != d_rungkut["predicted_price"]


def test_predict_price_backward_compatibility_and_validation(client: TestClient) -> None:
    # Legacy payload still works
    legacy = {
        "subdistrict": "Sukolilo",
        "gender_label": "putri",
        "kost_type_bucket": "standar",
        "size_m2": 12.0,
        "building_year": 2018,
        "facilities": ["AC", "Kasur", "WiFi", "K. Mandi Dalam"],
        "has_ac": True,
        "has_private_bathroom": True,
        "has_wifi": True,
    }
    res_legacy = client.post("/api/v1/predict-price", json=legacy)
    assert res_legacy.status_code == 200
    assert res_legacy.json()["data"]["predicted_price"] > 0

    # Unknown / leakage facility flag must be rejected
    bad_flag = {
        "subdistrict": "Rungkut",
        "size_m2": 12.0,
        "facility_flags": {"price_yearly": True},
    }
    res_bad = client.post("/api/v1/predict-price", json=bad_flag)
    assert res_bad.status_code == 400
    assert res_bad.json()["error"]["code"] == "INVALID_INPUT"
