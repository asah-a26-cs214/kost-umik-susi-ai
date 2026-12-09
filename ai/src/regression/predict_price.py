#!/usr/bin/env python3
"""Inference cepat model harga pasar untuk satu kamar atau 20 kamar UMKM.

Modul ini memuat `ai/models/price_model.joblib`, memvalidasi input atribut kamar,
menghitung estimasi harga pada skala Rupiah dengan `expm1`, dan memberi rentang
P10-P90 dari residual holdout.

Contoh:
    python3 -m ai.src.regression.predict_price --room-code A1
    python3 -m ai.src.regression.predict_price --size-m2 10 --room-type "Tipe B" \\
        --facilities "Kasur,Lemari,WiFi,K. Mandi Dalam" --subdistrict Rungkut
    python3 -m ai.src.regression.predict_price --all
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from ai.config import ROOT, load_settings
from ai.data_sources import load_rooms
from ai.src.data.preprocess import CAMPUSES
from ai.src.features.build_features import (
    FACILITY_BOOLEAN_FEATURES,
    PRICE_FEATURE_COLUMNS,
    map_umkm_rooms_to_features,
)
from ai.src.regression.region_catalog import (
    FACILITY_LABELS,
    resolve_subdistrict_info,
)

ALLOWED_GENDERS = {"putra", "putri", "campur"}
ALLOWED_KOST_TYPES = {"unknown", "other", "ekonomi", "standar", "executive", "vip", "premium", "non_ac"}
ALLOWED_ELECTRICITY = {"termasuk", "tidak", "tidak_diketahui"}
ALLOWED_CAMPUSES = set(CAMPUSES.keys())
ALLOWED_FACILITY_FLAGS = frozenset(FACILITY_BOOLEAN_FEATURES)
NEAR_LEGACY_ALIAS = {
    "near_minimarket": "fac_near_mini_market_warung_kelontong",
    "near_warung_makan": "fac_near_warung_makan_rumah_makan",
    "near_kampus": "fac_near_kampus_sekolah",
    "near_masjid": "fac_near_masjid",
    "near_atm_bank": "fac_near_atm_bank",
    "near_apotek_klinik": "fac_near_apotek_klinik",
    "near_halte_ojek": "fac_near_halte_bus_pos_ojek",
    "near_mall": "fac_near_pusat_belanja_mall",
}
DISCLAIMER = (
    "Estimasi harga pasar berbasis listing Mamikos Surabaya. Ini bukan harga "
    "resmi Kost Umik Susi dan bukan jaminan harga sewa."
)


def _model_paths(settings: Any) -> tuple[Path, Path]:
    return settings.model_dir / "price_model.joblib", settings.model_dir / "price_model_meta.json"


def load_bundle(settings: Any | None = None) -> tuple[Any, dict[str, Any]]:
    settings = settings or load_settings()
    model_path, meta_path = _model_paths(settings)
    if not model_path.exists():
        raise FileNotFoundError(
            f"Model harga belum ada: {model_path}. Jalankan "
            "`python3 -m ai.src.regression.train_price` lebih dulu."
        )
    if not meta_path.exists():
        raise FileNotFoundError(f"Metadata model harga belum ada: {meta_path}.")
    return joblib.load(model_path), json.loads(meta_path.read_text(encoding="utf-8"))


def _synthetic_room_document(
    settings: Any,
    facilities: list[str],
    room_type: str,
    gender: str,
    size_m2: float,
    shared_facilities: list[str] | None = None,
) -> dict[str, Any]:
    base = load_rooms(settings)
    room = {
        "room_code": "PREDICT",
        "room_type": room_type,
        "house": "depan",
        "floor": 1,
        "gender": gender,
        "size_m2": float(size_m2),
        "price_monthly": 0,
        "facilities": facilities,
        "has_ac": any(item.strip().casefold() == "ac" for item in facilities),
        "status": "tersedia",
        "available_from": None,
        "description": "synthetic inference input",
        "updated_at": None,
        "is_dummy": True,
    }
    # Mapper kanonis meminta tepat 20 baris. Semua baris identik dan hanya
    # baris pertama yang dipakai, sehingga tidak ada duplikasi logika mapping.
    return {
        "location": base.get("location") or {},
        "shared_facilities": list(shared_facilities or []),
        "rooms": [dict(room) for _ in range(20)],
    }


def build_feature_frame(payload: dict[str, Any], settings: Any | None = None) -> pd.DataFrame:
    """Bangun satu baris fitur kanonis dari input API (kompatibel lama & detail 92 fitur).

    Mendukung:
    - Input dimensi: `size_m2` atau (`length_m` x `width_m`)
    - Input wilayah: `subdistrict` (otomatis mengisi koordinat & jarak median dari dataset),
      plus override opsional `nearest_campus`, `dist_nearest_campus_km`
    - Input fasilitas: `facilities` (list nama), `shared_facilities` (list nama),
      `facility_flags` (dict kolom `fac_*` biner allowlist), `near_facilities` (list sekitar)
    - Override boolean inti: `has_ac`, `has_private_bathroom`, `has_wifi`, `has_hot_water`,
      `has_car_parking`, `is_furnished`
    """
    settings = settings or load_settings()

    length_m = payload.get("length_m")
    width_m = payload.get("width_m")
    raw_size = payload.get("size_m2")
    if raw_size is None and length_m is not None and width_m is not None:
        raw_size = float(length_m) * float(width_m)
    if raw_size is None:
        raise ValueError("size_m2 (atau pasangan length_m dan width_m) wajib diisi.")
    size_m2 = float(raw_size)
    if not 1.0 <= size_m2 <= 200.0:
        raise ValueError("size_m2 harus di antara 1 dan 200 meter persegi.")

    gender = str(payload.get("gender") or payload.get("gender_label") or "campur").strip().lower()
    if gender not in ALLOWED_GENDERS:
        raise ValueError(f"gender harus salah satu dari {sorted(ALLOWED_GENDERS)}.")

    room_type = str(payload.get("room_type", "Tipe B")).strip()
    raw_facilities = payload.get("facilities") or []
    if not isinstance(raw_facilities, list):
        raise ValueError("facilities harus berupa list nama fasilitas.")
    facilities = [str(item).strip() for item in raw_facilities if str(item).strip()]

    raw_shared = payload.get("shared_facilities") or []
    if not isinstance(raw_shared, list):
        raise ValueError("shared_facilities harus berupa list nama fasilitas bersama.")
    shared_facilities = [str(item).strip() for item in raw_shared if str(item).strip()]

    raw_flags = payload.get("facility_flags") or {}
    if not isinstance(raw_flags, dict):
        raise ValueError("facility_flags harus berupa objek key-boolean.")
    invalid_flags = sorted(set(raw_flags.keys()) - ALLOWED_FACILITY_FLAGS)
    if invalid_flags:
        raise ValueError(
            f"Kolom facility_flags tidak didukung model: {', '.join(invalid_flags[:8])}."
        )
    active_flag_keys = [k for k, v in raw_flags.items() if bool(v)]

    if not facilities and not shared_facilities and not active_flag_keys:
        raise ValueError("Minimal satu fasilitas (facilities atau facility_flags) wajib dipilih.")

    building_year = payload.get("building_year")
    if building_year is not None:
        building_year = float(building_year)
        if not 1900 <= building_year <= 2030:
            raise ValueError("building_year harus di antara 1900 dan 2030.")

    subdistrict_raw = str(payload.get("subdistrict", "")).strip()
    if not subdistrict_raw:
        raise ValueError("subdistrict wajib diisi.")
    sub_info = resolve_subdistrict_info(subdistrict_raw, settings)
    subdistrict = str(sub_info["name"]) if sub_info else subdistrict_raw

    doc = _synthetic_room_document(
        settings,
        facilities,
        room_type,
        gender,
        size_m2,
        shared_facilities=shared_facilities,
    )
    frame = map_umkm_rooms_to_features(doc).iloc[[0]].copy()
    frame["subdistrict"] = subdistrict
    frame["gender_label"] = gender

    # Sinkronkan koordinat, jarak pusat kota, dan kampus terdekat berdasarkan kecamatan terpilih.
    if sub_info:
        frame["latitude"] = float(sub_info["latitude"])
        frame["longitude"] = float(sub_info["longitude"])
        frame["dist_city_center_km"] = float(sub_info["dist_city_center_km"])
        frame["nearest_campus"] = str(sub_info["nearest_campus"])
        frame["dist_nearest_campus_km"] = float(sub_info["dist_nearest_campus_km"])
        frame["coord_dist_to_subdistrict_km"] = 0.0

    electricity = payload.get("electricity_included")
    if electricity is not None:
        elec_norm = str(electricity).strip().lower()
        if elec_norm not in ALLOWED_ELECTRICITY:
            raise ValueError(
                f"electricity_included harus salah satu dari {sorted(ALLOWED_ELECTRICITY)}."
            )
        frame["electricity_included"] = elec_norm
    else:
        frame["electricity_included"] = "tidak_diketahui"

    if payload.get("nearest_campus"):
        campus = str(payload["nearest_campus"]).strip()
        if campus not in ALLOWED_CAMPUSES:
            raise ValueError(f"nearest_campus harus salah satu dari {sorted(ALLOWED_CAMPUSES)}.")
        frame["nearest_campus"] = campus

    if payload.get("dist_nearest_campus_km") is not None:
        dist_campus = float(payload["dist_nearest_campus_km"])
        if not 0.0 <= dist_campus <= 30.0:
            raise ValueError("dist_nearest_campus_km harus di antara 0 dan 30 km.")
        frame["dist_nearest_campus_km"] = dist_campus

    # Terapkan facility_flags biner langsung ke 69 kolom model.
    for flag_key, flag_val in raw_flags.items():
        frame[flag_key] = bool(flag_val)

    # Terapkan override boolean inti bila dikirim secara eksplisit.
    if payload.get("has_ac") is not None:
        frame["has_ac"] = bool(payload["has_ac"])
        frame["fac_room_ac"] = bool(payload["has_ac"])
    elif bool(frame["fac_room_ac"].iloc[0]):
        frame["has_ac"] = True

    if payload.get("has_private_bathroom") is not None:
        priv = bool(payload["has_private_bathroom"])
        frame["has_private_bathroom"] = priv
        frame["fac_bath_k_mandi_dalam"] = priv
        if priv:
            frame["fac_bath_k_mandi_luar"] = False
            frame["fac_share_k_mandi_luar"] = False
        elif "fac_bath_k_mandi_luar" not in raw_flags:
            frame["fac_bath_k_mandi_luar"] = True
            frame["fac_share_k_mandi_luar"] = True
    elif bool(frame["fac_bath_k_mandi_dalam"].iloc[0]):
        frame["has_private_bathroom"] = True
        frame["fac_bath_k_mandi_luar"] = False
        frame["fac_share_k_mandi_luar"] = False

    if payload.get("has_wifi") is not None:
        wifi_val = bool(payload["has_wifi"])
        frame["has_wifi"] = wifi_val
        if wifi_val and not (bool(frame["fac_room_wifi"].iloc[0]) or bool(frame["fac_share_wifi"].iloc[0])):
            frame["fac_share_wifi"] = True
    else:
        frame["has_wifi"] = bool(frame["fac_room_wifi"].iloc[0] or frame["fac_share_wifi"].iloc[0])

    if payload.get("has_hot_water") is not None:
        hot_val = bool(payload["has_hot_water"])
        frame["has_hot_water"] = hot_val
        if hot_val and not (bool(frame["fac_room_water_heater"].iloc[0]) or bool(frame["fac_bath_air_panas"].iloc[0])):
            frame["fac_bath_air_panas"] = True
    else:
        frame["has_hot_water"] = bool(
            frame["fac_room_water_heater"].iloc[0] or frame["fac_bath_air_panas"].iloc[0]
        )

    if payload.get("has_car_parking") is not None:
        car_val = bool(payload["has_car_parking"])
        frame["has_car_parking"] = car_val
        frame["fac_park_parkir_mobil"] = car_val
    else:
        frame["has_car_parking"] = bool(frame["fac_park_parkir_mobil"].iloc[0])

    if payload.get("is_furnished") is not None:
        frame["is_furnished"] = bool(payload["is_furnished"])
    else:
        frame["is_furnished"] = bool(
            frame["fac_room_kasur"].iloc[0] and frame["fac_room_lemari_storage"].iloc[0]
        )

    # Hitung near_facility_count & set kolom fac_near_* secara akurat.
    raw_near = payload.get("near_facilities") or []
    if not isinstance(raw_near, list):
        raise ValueError("near_facilities harus berupa list.")
    for item in raw_near:
        key = str(item).strip()
        mapped = NEAR_LEGACY_ALIAS.get(key.lower(), key)
        if mapped in ALLOWED_FACILITY_FLAGS and mapped.startswith("fac_near_"):
            frame[mapped] = True

    near_cols = [c for c in FACILITY_BOOLEAN_FEATURES if c.startswith("fac_near_")]
    non_near_cols = [c for c in FACILITY_BOOLEAN_FEATURES if not c.startswith("fac_near_")]
    near_count = int(sum(bool(frame[col].iloc[0]) for col in near_cols))
    active_binary_count = int(sum(bool(frame[col].iloc[0]) for col in non_near_cols))
    frame["near_facility_count"] = near_count
    frame["facility_feature_count"] = active_binary_count
    frame["facility_total"] = max(int(frame["facility_total"].iloc[0]), active_binary_count + near_count)

    if building_year is None:
        frame["building_year"] = np.nan
        frame["building_age"] = np.nan
        frame["building_year_missing"] = True
    else:
        frame["building_year"] = building_year
        frame["building_age"] = 2026.0 - building_year
        frame["building_year_missing"] = False

    bucket = payload.get("kost_type_bucket")
    if bucket is not None:
        bucket = str(bucket).strip().lower()
        if bucket not in ALLOWED_KOST_TYPES:
            raise ValueError(f"kost_type_bucket harus salah satu dari {sorted(ALLOWED_KOST_TYPES)}.")
        frame["kost_type_bucket"] = bucket
        frame["kost_type_missing"] = bucket == "unknown"

    frame = frame.reindex(columns=PRICE_FEATURE_COLUMNS)
    if list(frame.columns) != PRICE_FEATURE_COLUMNS:
        raise AssertionError("Urutan fitur inference tidak sesuai skema kanonis.")
    return frame


def _compute_feature_contributions(
    pipeline: Any, features: pd.DataFrame, base_estimate: float
) -> list[dict[str, Any]]:
    """Estimasi dampak marginal per fitur (dalam IDR) dengan sekali batch predict."""
    candidates: list[tuple[str, pd.DataFrame]] = []

    def _toggle(label: str, updates: dict[str, Any]) -> None:
        cf = features.copy()
        for col, val in updates.items():
            cf[col] = val
        candidates.append((label, cf))

    if bool(features["has_ac"].iloc[0]):
        _toggle("AC", {"has_ac": False, "fac_room_ac": False})
    if bool(features["has_private_bathroom"].iloc[0]):
        _toggle(
            "Kamar mandi dalam",
            {
                "has_private_bathroom": False,
                "fac_bath_k_mandi_dalam": False,
                "fac_bath_k_mandi_luar": True,
                "fac_share_k_mandi_luar": True,
            },
        )
    if bool(features["has_hot_water"].iloc[0]):
        _toggle(
            "Air panas / Water heater",
            {"has_hot_water": False, "fac_bath_air_panas": False, "fac_room_water_heater": False},
        )
    if bool(features["has_car_parking"].iloc[0]):
        _toggle("Parkir mobil", {"has_car_parking": False, "fac_park_parkir_mobil": False})
    if bool(features["has_wifi"].iloc[0]):
        _toggle("Wi-Fi", {"has_wifi": False, "fac_room_wifi": False, "fac_share_wifi": False})
    if float(features["size_m2"].iloc[0]) != 9.0:
        _toggle(f"Luas kamar ({features['size_m2'].iloc[0]:.1f} m2 vs 9 m2)", {"size_m2": 9.0})
    if bool(features["fac_bath_shower"].iloc[0]):
        _toggle(FACILITY_LABELS["fac_bath_shower"], {"fac_bath_shower": False})
    if bool(features["fac_bath_kloset_duduk"].iloc[0]):
        _toggle(FACILITY_LABELS["fac_bath_kloset_duduk"], {"fac_bath_kloset_duduk": False})

    if not candidates:
        return []

    batch = pd.concat([cf for _, cf in candidates], ignore_index=True)
    cf_preds = np.clip(np.expm1(pipeline.predict(batch)), 1.0, None)
    contributions = []
    for (label, _), cf_price in zip(candidates, cf_preds):
        delta = int(round(base_estimate - float(cf_price)))
        if abs(delta) >= 5000:
            contributions.append({"feature": label, "impact": delta})
    contributions.sort(key=lambda item: abs(item["impact"]), reverse=True)
    return contributions[:8]


def predict_price(
    payload: dict[str, Any],
    settings: Any | None = None,
    bundle: tuple[Any, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    settings = settings or load_settings()
    pipeline, meta = bundle or load_bundle(settings)
    features = build_feature_frame(payload, settings)
    log_prediction = float(pipeline.predict(features)[0])
    estimate = float(np.clip(np.expm1(log_prediction), 1.0, None))
    interval = meta["prediction_interval"]
    low = max(0.0, estimate + float(interval["p10_residual"]))
    high = max(0.0, estimate + float(interval["p90_residual"]))

    top_features = [
        item["feature"] for item in meta.get("permutation_importance", [])[:5]
    ]
    contributions = _compute_feature_contributions(pipeline, features, estimate)
    active_facility_count = int(features["facility_feature_count"].iloc[0])
    assumed_absent_count = len(FACILITY_BOOLEAN_FEATURES) - active_facility_count

    warnings: list[str] = []
    if payload.get("building_year") is None:
        warnings.append(
            "building_year tidak diisi, pipeline mengimputasi median dari data training."
        )

    return {
        "predicted_price": int(round(estimate)),
        "range": {
            "low": int(round(low)),
            "high": int(round(high)),
            "method": "residual P10-P90 holdout",
        },
        "model_version": meta["model_version"],
        "currency": "IDR",
        "period": "monthly",
        "disclaimer": DISCLAIMER,
        "global_top_features": top_features,
        "feature_contributions": contributions,
        "resolved_region": {
            "province": str(payload.get("province") or "Jawa Timur"),
            "city": str(payload.get("city") or "Kota Surabaya"),
            "subdistrict": str(features["subdistrict"].iloc[0]),
            "nearest_campus": str(features["nearest_campus"].iloc[0]),
            "dist_nearest_campus_km": round(float(features["dist_nearest_campus_km"].iloc[0]), 2),
        },
        "active_feature_count": active_facility_count,
        "assumed_absent_count": assumed_absent_count,
        "warnings": warnings,
    }


def predict_room_code(room_code: str, settings: Any | None = None) -> dict[str, Any]:
    settings = settings or load_settings()
    rooms_doc = load_rooms(settings)
    rooms = {str(room["room_code"]): room for room in rooms_doc["rooms"]}
    key = room_code.strip().upper()
    if key not in rooms:
        raise ValueError(f"room_code tidak ditemukan: {room_code}.")
    room = rooms[key]
    payload = {
        "size_m2": room["size_m2"],
        "room_type": room.get("room_type"),
        "gender": room.get("gender", "campur"),
        "subdistrict": (rooms_doc.get("location") or {}).get("subdistrict", "Rungkut"),
        "facilities": list(room.get("facilities") or []),
        "shared_facilities": list(rooms_doc.get("shared_facilities") or []),
    }
    result = predict_price(payload, settings)
    result["room_code"] = key
    result["room_type"] = room.get("room_type")
    result["actual_dummy_price"] = int(room.get("price_monthly") or 0)
    return result


def _print_all(settings: Any) -> None:
    rooms_doc = load_rooms(settings)
    bundle = load_bundle(settings)
    rows = []
    for room in rooms_doc["rooms"]:
        result = predict_price(
            {
                "size_m2": room["size_m2"],
                "room_type": room.get("room_type"),
                "gender": room.get("gender", "campur"),
                "subdistrict": (rooms_doc.get("location") or {}).get("subdistrict", "Rungkut"),
                "facilities": list(room.get("facilities") or []),
                "shared_facilities": list(rooms_doc.get("shared_facilities") or []),
            },
            settings,
            bundle,
        )
        rows.append(
            {
                "room_code": room["room_code"],
                "predicted_market_price": result["predicted_price"],
                "low": result["range"]["low"],
                "high": result["range"]["high"],
            }
        )
    print(json.dumps(rows, indent=2, ensure_ascii=False))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--room-code", help="Kode kamar UMKM, misalnya A1.")
    parser.add_argument("--all", action="store_true", help="Prediksi seluruh 20 kamar.")
    parser.add_argument("--size-m2", type=float, default=None)
    parser.add_argument("--room-type", default="Tipe B")
    parser.add_argument("--gender", default="campur")
    parser.add_argument("--subdistrict", default="Rungkut")
    parser.add_argument("--building-year", type=float, default=None)
    parser.add_argument(
        "--facilities",
        default="Kasur,Lemari,Meja,Kursi,Kipas Angin,K. Mandi Luar,WiFi",
        help="Daftar fasilitas dipisah koma.",
    )
    args = parser.parse_args()

    settings = load_settings()
    if args.all:
        _print_all(settings)
        return 0
    if args.room_code:
        result = predict_room_code(args.room_code, settings)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    if args.size_m2 is None:
        parser.error("isi --size-m2, --room-code, atau --all")
    payload = {
        "size_m2": args.size_m2,
        "room_type": args.room_type,
        "gender": args.gender,
        "subdistrict": args.subdistrict,
        "building_year": args.building_year,
        "facilities": [item.strip() for item in args.facilities.split(",") if item.strip()],
    }
    print(json.dumps(predict_price(payload, settings), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
