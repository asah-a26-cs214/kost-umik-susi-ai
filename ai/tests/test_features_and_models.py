"""Feature, price model, clustering, and intent model checks.

These tests read the persisted artifacts only. They never retrain a model or
rebuild the vector index.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from ai.config import ROOT, load_settings
from ai.data_sources import load_rooms
from ai.src.clustering.train_cluster import FEATURES as CLUSTERING_FEATURES
from ai.src.features.build_features import (
    PRICE_FEATURE_COLUMNS,
    assert_no_leakage,
    leakage_columns,
    map_umkm_rooms_to_features,
)
from ai.src.intent.predict_intent import IntentClassifier
from ai.src.regression.predict_price import load_bundle, predict_price


SETTINGS = load_settings()
MODEL_DIR = Path(SETTINGS.model_dir)
REPORT_DIR = ROOT / "reports"


@pytest.fixture(scope="module")
def rooms_doc() -> dict:
    return load_rooms(SETTINGS)


def test_price_feature_schema_has_no_leakage() -> None:
    assert_no_leakage(PRICE_FEATURE_COLUMNS)

    forbidden = leakage_columns()
    assert "price_monthly" in forbidden
    assert "listing_id" in forbidden
    assert "url" in forbidden
    assert "room_title" in forbidden
    assert "available_room" in forbidden

    assert not [column for column in PRICE_FEATURE_COLUMNS if "price" in column.casefold()]
    assert not [column for column in PRICE_FEATURE_COLUMNS if column in forbidden]

    for column in ("price_monthly", "listing_id", "url", "room_title", "available_room"):
        with pytest.raises(ValueError):
            assert_no_leakage([column])


def test_umkm_mapper_returns_exactly_20_clean_rows(rooms_doc: dict) -> None:
    frame = map_umkm_rooms_to_features(rooms_doc)

    assert len(frame) == 20
    assert list(frame.columns) == PRICE_FEATURE_COLUMNS
    assert frame["size_m2"].notna().all()
    assert frame["facility_total"].notna().all()
    assert frame["dist_city_center_km"].notna().all()
    assert frame["dist_nearest_campus_km"].notna().all()
    assert frame["latitude"].notna().all()
    assert frame["longitude"].notna().all()

    # building_year memang tidak tersedia pada data UMKM dan diimputasi oleh
    # pipeline. Penanda missing harus konsisten.
    assert frame["building_year"].isna().all()
    assert frame["building_age"].isna().all()
    assert bool(frame["building_year_missing"].all())

    assert int(frame["has_ac"].sum()) == 4
    assert int(frame["has_private_bathroom"].sum()) >= 1

    codes = [str(room["room_code"]) for room in rooms_doc["rooms"]]
    assert len(codes) == 20
    assert len(set(codes)) == 20


def test_price_prediction_is_valid_for_all_20_rooms(rooms_doc: dict) -> None:
    bundle = load_bundle(SETTINGS)
    location = rooms_doc.get("location") or {}
    subdistrict = location.get("subdistrict", "Rungkut")

    for room in rooms_doc["rooms"]:
        result = predict_price(
            {
                "size_m2": room["size_m2"],
                "room_type": room.get("room_type"),
                "gender": room.get("gender", "campur"),
                "subdistrict": subdistrict,
                "facilities": list(room.get("facilities") or []),
                "shared_facilities": list(rooms_doc.get("shared_facilities") or []),
            },
            SETTINGS,
            bundle,
        )
        assert isinstance(result["predicted_price"], int)
        assert result["predicted_price"] > 0
        assert result["range"]["low"] <= result["predicted_price"]
        assert result["predicted_price"] <= result["range"]["high"]
        assert result["currency"] == "IDR"
        assert result["model_version"] == "price-ensemble-v2"
        assert "bukan harga resmi" in result["disclaimer"]
        assert "Mamikos" in result["disclaimer"]


def test_cluster_artifacts_cover_20_rooms_without_price_features(rooms_doc: dict) -> None:
    assignments = json.loads((MODEL_DIR / "cluster_assignments.json").read_text(encoding="utf-8"))
    meta = json.loads((MODEL_DIR / "cluster_meta.json").read_text(encoding="utf-8"))
    manifest = json.loads((ROOT / "outputs" / "run_manifest.json").read_text(encoding="utf-8"))

    assert len(assignments) == 20
    room_codes = {str(room["room_code"]) for room in rooms_doc["rooms"]}
    assert {str(row["room_code"]) for row in assignments} == room_codes
    assert len({int(row["cluster_id"]) for row in assignments}) == 4
    assert {str(row["cluster_label"]) for row in assignments} == {
        "Premium AC",
        "Luas Non-AC",
        "Ekonomis Non-AC",
        "Standar Non-AC",
    }

    features = list(meta["features"])
    assert len(features) == 10
    assert not [feature for feature in features if "price" in feature.casefold()]
    assert all("price_monthly" not in row for row in assignments)

    assert len(CLUSTERING_FEATURES) == 10
    assert not [feature for feature in CLUSTERING_FEATURES if "price" in feature.casefold()]

    assert all(stage["status"] == "passed" for stage in manifest["stages"].values())
    assert manifest["dataset"]["mamikos_used"] is False
    assert manifest["dataset"]["n_samples"] == 20
    assert abs(float(manifest["selection"]["metrics"]["silhouette"]) - 0.624696) < 1e-9


def test_intent_classifier_predicts_all_8_classes() -> None:
    classifier = IntentClassifier(SETTINGS)
    expected_classes = {
        "tanya_harga",
        "tanya_fasilitas",
        "tanya_ketersediaan",
        "tanya_lokasi",
        "tanya_aturan",
        "keluhan",
        "sapaan_umum",
        "di_luar_konteks",
    }
    assert set(classifier.classes) == expected_classes

    samples = {
        "tanya_harga": "Berapa harga kamar AC per bulan?",
        "tanya_fasilitas": "Apakah ada AC?",
        "tanya_ketersediaan": "Apakah ada kamar yang masih kosong?",
        "tanya_lokasi": "Lokasi kos ini di mana?",
        "tanya_aturan": "Jam malam tutup jam berapa?",
        "keluhan": "Kamar saya bocor dan berisik sekali",
        "sapaan_umum": "Halo selamat pagi",
        "di_luar_konteks": "Bagaimana resep nasi goreng spesial?",
    }

    predicted = set()
    for expected, text in samples.items():
        result = classifier.classify(text, mode="local_tfidf", top_k=3)
        assert result["intent"] == expected, (expected, result)
        assert 0.0 <= float(result["confidence"]) <= 1.0
        assert result["mode"] == "local_tfidf"
        assert result["fallback"] is True
        assert len(result["top_k"]) == 3
        assert result["top_k"][0]["intent"] == expected
        predicted.add(result["intent"])

    assert predicted == expected_classes


def test_gemini_intent_mode_reports_not_configured() -> None:
    no_key = replace(SETTINGS, gemini_api_key=None)
    classifier = IntentClassifier(no_key)
    result = classifier.classify("Berapa harga kamar?", mode="gemini_zero_shot")
    assert result["intent"] is None
    assert result["executed"] is False
    assert result["status"] == "not_configured"
    assert result["reason"] == "not executed (no API key)"


def test_price_report_has_actual_holdout_metrics() -> None:
    report = (REPORT_DIR / "price_prediction.md").read_text(encoding="utf-8")
    assert "R2" in report or "R²" in report
    assert "0.7448" in report
    assert "Target R2 > 0.80 tidak tercapai" in report
    assert "HistGradientBoosting" in report

    meta = json.loads((MODEL_DIR / "price_model_meta.json").read_text(encoding="utf-8"))
    best = meta["best_model"]
    assert best["name"] == "VotingEnsemble"
    assert abs(float(best["holdout"]["r2"]) - 0.7448) < 1e-4
    assert float(best["holdout"]["mae"]) > 0
    assert float(best["holdout"]["rmse"]) > 0
    assert float(best["holdout"]["mape_pct"]) > 0
