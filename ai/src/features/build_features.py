#!/usr/bin/env python3
"""Skema fitur kanonis, anti-leakage guard, dan mapper 20 kamar UMKM.

Sumber pasar : data/kos_surabaya_clean_v2.parquet (hanya untuk training harga).
Sumber UMKM  : data/dummy/umkm_rooms.json (untuk inference 20 kamar).

Jalankan dari root repo:
    python3 -m ai.src.features.build_features
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, RobustScaler

from ai.config import ROOT, load_settings
from ai.data_sources import load_rooms
from ai.src.data.preprocess import (
    CAMPUSES,
    CITY_CENTER,
    FACILITY_COLUMNS,
    FACILITY_MAP,
    haversine_km,
    normalize_item,
)

CURRENT_YEAR = 2026
FEATURE_SCHEMA_VERSION = "price-features-v2"
UMKM_ROOM_COUNT = 20
SUMMARY_PATH = ROOT / "reports" / "feature_mapping_summary.json"
DATA_DICTIONARY_PATH = ROOT / "reports" / "data_dictionary.csv"

# 11 fitur numerik (termasuk jarak ke median kecamatan).
PRICE_NUMERIC_FEATURES: list[str] = [
    "size_m2",
    "building_year",
    "building_age",
    "facility_total",
    "facility_feature_count",
    "near_facility_count",
    "dist_city_center_km",
    "dist_nearest_campus_km",
    "coord_dist_to_subdistrict_km",
    "latitude",
    "longitude",
]

# 5 fitur kategorik (termasuk status listrik).
PRICE_CATEGORICAL_FEATURES: list[str] = [
    "subdistrict",
    "gender_label",
    "kost_type_bucket",
    "nearest_campus",
    "electricity_included",
]

# 9 boolean inti (6 utama + 3 penanda missing) + seluruh 77 flag fasilitas (termasuk fac_near_*).
CORE_BOOLEAN_FEATURES: list[str] = [
    "size_m2_missing",
    "building_year_missing",
    "kost_type_missing",
    "has_ac",
    "has_private_bathroom",
    "has_wifi",
    "has_hot_water",
    "has_car_parking",
    "is_furnished",
]

FACILITY_BOOLEAN_FEATURES: list[str] = list(FACILITY_COLUMNS)

PRICE_BOOLEAN_FEATURES: list[str] = CORE_BOOLEAN_FEATURES + FACILITY_BOOLEAN_FEATURES

PRICE_FEATURE_COLUMNS: list[str] = (
    PRICE_NUMERIC_FEATURES + PRICE_CATEGORICAL_FEATURES + PRICE_BOOLEAN_FEATURES
)

# Segmentasi kamar: fisik dan fasilitas, tanpa harga dan tanpa status.
CLUSTERING_FEATURES: list[str] = [
    "size_m2",
    "facility_feature_count",
    "near_facility_count",
    "dist_nearest_campus_km",
    "has_ac",
    "has_private_bathroom",
    "has_wifi",
    "has_hot_water",
    "has_car_parking",
    "is_furnished",
    "gender_label",
    "kost_type_bucket",
]

# Kolom yang tidak boleh menjadi fitur harga. Daftar ini sengaja eksplisit;
# reports/data_dictionary.csv tetap dibaca untuk menangkap role leakage baru.
HARDCODED_LEAKAGE_COLUMNS: frozenset[str] = frozenset(
    {
        "listing_id",
        "url",
        "room_title",
        "price_monthly",
        "price_monthly_source",
        "price_yearly",
        "price_quarterly",
        "price_weekly",
        "price_daily",
        "price_semiannual",
        "price_title_time",
        "title_price",
        "title_price_unit",
        "price_remark",
        "price_tag",
        "price_per_m2",
        "offers_yearly",
        "offers_quarterly",
        "offers_weekly",
        "offers_daily",
        "offers_semiannual",
        "flag_price_out_of_range",
        "flag_price_per_m2_extreme",
        "flag_price_title_mismatch",
        "flag_price_any",
        "available_room",
        "rating",
        "review_count",
        "view_count",
        "love_count",
        "booking_type",
        "is_booking",
        "is_mamirooms",
        "goldplus_status",
        "level_name",
        "has_paid_facility",
        "scraped_at",
    }
)

FORBIDDEN_ROLES: frozenset[str] = frozenset({"leakage", "target", "id"})

UMKM_ROOM_TYPE_BUCKET: dict[str, str] = {
    "tipe a": "executive",
    "tipe b": "standar",
    "tipe c": "ekonomi",
}

CAMPUS_COORDINATES: dict[str, tuple[float, float]] = dict(CAMPUSES)


def _load_dictionary_roles(path: Path = DATA_DICTIONARY_PATH) -> dict[str, str]:
    if not path.exists():
        return {}
    frame = pd.read_csv(path)
    if not {"column", "role"}.issubset(frame.columns):
        return {}
    return dict(zip(frame["column"].astype(str), frame["role"].astype(str)))


def leakage_columns() -> set[str]:
    """Gabungan daftar eksplisit dan role dari kamus data mesin."""
    columns = set(HARDCODED_LEAKAGE_COLUMNS)
    for column, role in _load_dictionary_roles().items():
        if role in FORBIDDEN_ROLES:
            columns.add(column)
    return columns


def assert_no_leakage(columns: Iterable[str]) -> None:
    """Lempar ValueError jika ada kolom leakage/target/id pada daftar fitur."""
    roles = _load_dictionary_roles()
    forbidden = leakage_columns()
    offending: dict[str, str] = {}
    for column in columns:
        if column in forbidden:
            role = roles.get(column, "leakage")
            offending[column] = role
        elif roles.get(column) in FORBIDDEN_ROLES:
            offending[column] = roles[column]

    if offending:
        detail = ", ".join(f"{name} ({role})" for name, role in sorted(offending.items()))
        raise ValueError(f"Kolom leakage/target/id tidak boleh menjadi fitur: {detail}")


def _to_float32(values: np.ndarray) -> np.ndarray:
    return np.asarray(values, dtype=np.float32)


def build_price_preprocessor() -> ColumnTransformer:
    """ColumnTransformer anti-leakage untuk model prediksi harga.

    Numerik : median imputer -> RobustScaler.
    Kategorik: constant imputer -> OneHotEncoder(handle_unknown="ignore").
    Boolean : passthrough sebagai float32.
    """
    assert_no_leakage(PRICE_FEATURE_COLUMNS)

    numeric_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", RobustScaler()),
        ]
    )
    categorical_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="constant", fill_value="unknown")),
            (
                "encoder",
                OneHotEncoder(handle_unknown="ignore", sparse_output=False),
            ),
        ]
    )
    boolean_pipeline = Pipeline(
        steps=[("to_float", FunctionTransformer(_to_float32, feature_names_out="one-to-one"))]
    )

    return ColumnTransformer(
        transformers=[
            ("numeric", numeric_pipeline, PRICE_NUMERIC_FEATURES),
            ("categorical", categorical_pipeline, PRICE_CATEGORICAL_FEATURES),
            ("boolean", boolean_pipeline, PRICE_BOOLEAN_FEATURES),
        ],
        remainder="drop",
        verbose_feature_names_out=False,
    )


def _parse_coordinates(rooms_doc: dict[str, Any]) -> tuple[float, float]:
    location = rooms_doc.get("location") or {}
    for lat_key, lon_key in (("latitude", "longitude"), ("lat", "lon")):
        try:
            return float(location[lat_key]), float(location[lon_key])
        except (KeyError, TypeError, ValueError):
            pass

    map_url = str(location.get("map_url") or "")
    match = re.search(r"q=(-?\d+(?:\.\d+)?),\s*(-?\d+(?:\.\d+)?)", map_url)
    if match:
        return float(match.group(1)), float(match.group(2))

    raise ValueError(
        "Koordinat lokasi tidak ditemukan. Isi location.latitude/longitude "
        "atau location.map_url dengan format ?q=lat,lon."
    )


def _nearest_campus(lat: float, lon: float) -> tuple[str, float]:
    distances = {
        name: float(haversine_km(lat, lon, coordinates[0], coordinates[1]))
        for name, coordinates in CAMPUS_COORDINATES.items()
    }
    nearest = min(distances, key=distances.get)
    return nearest, distances[nearest]


def _room_type_bucket(room_type: str, has_ac: bool) -> str:
    key = normalize_item(room_type)
    bucket = UMKM_ROOM_TYPE_BUCKET.get(key)
    if bucket is None:
        return "other"
    # Tipe A sudah ber-AC; tipe lain tidak. Jika data berubah dan tipe non-A
    # ternyata ber-AC, naikkan satu tier agar tetap konsisten dengan fasilitas.
    if has_ac and bucket in {"standar", "ekonomi"}:
        return "executive"
    return bucket


def _normalize_facility_item(item: str) -> str:
    text = normalize_item(item)
    text = re.sub(r"\b(area|di)\s+bersama\b$", "", text).strip()
    text = re.sub(r"\s+bersama$", "", text).strip()
    return text


ROOM_FACILITY_PRECEDENCE = ("facilities_bath", "facilities_room", "facilities_park", "facilities_share")
SHARED_FACILITY_PRECEDENCE = ("facilities_share", "facilities_park")


def _facility_targets(item: str, shared: bool) -> list[str]:
    key = _normalize_facility_item(item)
    aliases = {
        "jemuran": "r. jemur",
        "ruang jemur": "r. jemur",
        "cctv": "cctv",
        "cctv area bersama": "cctv",
        "lemari": "lemari / storage",
        "k. mandi dalam": "k. mandi dalam",
        "k. mandi luar": "k. mandi luar",
        "parkir motor": "parkir motor",
        "wifi": "wifi",
        "tv": "tv",
        "kulkas": "kulkas",
        "dapur bersama": "dapur bersama",
    }
    lookup_key = aliases.get(key, key)
    precedence = SHARED_FACILITY_PRECEDENCE if shared else ROOM_FACILITY_PRECEDENCE
    for category in precedence:
        targets = FACILITY_MAP[category].get(lookup_key)
        if targets:
            return list(targets)
    return []


def _encode_facilities(
    room_facilities: list[str], shared_facilities: list[str]
) -> tuple[pd.Series, int]:
    flags = pd.Series(False, index=FACILITY_COLUMNS, dtype=bool)
    mapped_occurrences = 0

    # Duplikat lintas kategori dihitung pada facility_total, sama seperti data pasar.
    for item in room_facilities:
        targets = _facility_targets(item, shared=False)
        if targets:
            mapped_occurrences += 1
            flags.loc[targets] = True
    for item in shared_facilities:
        targets = _facility_targets(item, shared=True)
        if targets:
            mapped_occurrences += 1
            flags.loc[targets] = True

    return flags, mapped_occurrences


def map_umkm_rooms_to_features(rooms_doc: dict[str, Any]) -> pd.DataFrame:
    """Konversi 20 kamar UMKM menjadi DataFrame dengan skema fitur pasar.

    Kolom keluaran persis PRICE_FEATURE_COLUMNS dan urutannya sama dengan
    `PRICE_FEATURE_COLUMNS`. Urutan baris mengikuti urutan `rooms`.
    """
    rooms = list(rooms_doc.get("rooms") or [])
    if len(rooms) != UMKM_ROOM_COUNT:
        raise ValueError(
            f"Mapper mengharapkan {UMKM_ROOM_COUNT} kamar UMKM, ditemukan {len(rooms)}."
        )

    location = rooms_doc.get("location") or {}
    subdistrict = str(location.get("subdistrict") or "Rungkut").strip()
    if not subdistrict:
        raise ValueError("location.subdistrict wajib diisi.")
    lat, lon = _parse_coordinates(rooms_doc)
    city_distance = float(haversine_km(lat, lon, CITY_CENTER[0], CITY_CENTER[1]))
    nearest_campus, campus_distance = _nearest_campus(lat, lon)
    shared_facilities = list(rooms_doc.get("shared_facilities") or [])

    rows: list[dict[str, Any]] = []
    for room in rooms:
        facilities = [str(item) for item in room.get("facilities") or []]
        flags, facility_total = _encode_facilities(facilities, shared_facilities)
        gender = normalize_item(str(room.get("gender") or "campur"))
        if gender not in {"putra", "putri", "campur"}:
            raise ValueError(f"Gender tidak dikenal pada kamar {room.get('room_code')}: {gender}")

        size_m2 = pd.to_numeric(pd.Series([room.get("size_m2")]), errors="coerce").iloc[0]
        has_ac = bool(room.get("has_ac", flags.get("fac_room_ac", False)))
        non_near_cols = [c for c in FACILITY_BOOLEAN_FEATURES if not c.startswith("fac_near_")]
        near_cols = [c for c in FACILITY_BOOLEAN_FEATURES if c.startswith("fac_near_")]
        row: dict[str, Any] = {
            "size_m2": float(size_m2) if pd.notna(size_m2) else np.nan,
            "building_year": np.nan,
            "building_age": np.nan,
            "facility_total": int(facility_total),
            "facility_feature_count": int(flags[non_near_cols].sum()),
            "near_facility_count": int(flags[near_cols].sum()),
            "dist_city_center_km": city_distance,
            "dist_nearest_campus_km": campus_distance,
            "coord_dist_to_subdistrict_km": 0.0,
            "latitude": lat,
            "longitude": lon,
            "subdistrict": subdistrict,
            "gender_label": gender,
            "kost_type_bucket": _room_type_bucket(str(room.get("room_type") or ""), has_ac),
            "nearest_campus": nearest_campus,
            "electricity_included": str(room.get("electricity_included") or "termasuk"),
            "size_m2_missing": bool(pd.isna(size_m2)),
            "building_year_missing": True,
            "kost_type_missing": not bool(str(room.get("room_type") or "").strip()),
            "has_ac": has_ac,
            "has_private_bathroom": bool(flags.get("fac_bath_k_mandi_dalam", False)),
            "has_wifi": bool(flags.get("fac_room_wifi", False) or flags.get("fac_share_wifi", False)),
            "has_hot_water": bool(
                flags.get("fac_room_water_heater", False) or flags.get("fac_bath_air_panas", False)
            ),
            "has_car_parking": bool(flags.get("fac_park_parkir_mobil", False)),
            "is_furnished": bool(
                flags.get("fac_room_kasur", False) and flags.get("fac_room_lemari_storage", False)
            ),
        }
        for column in FACILITY_BOOLEAN_FEATURES:
            row[column] = bool(flags[column])
        rows.append(row)

    frame = pd.DataFrame(rows)
    frame = frame.reindex(columns=PRICE_FEATURE_COLUMNS)
    return frame


def umkm_room_codes(rooms_doc: dict[str, Any]) -> list[str]:
    """Kode kamar dengan urutan sama seperti baris mapper."""
    return [str(room.get("room_code")) for room in rooms_doc.get("rooms") or []]


def load_market_frame(settings=None) -> pd.DataFrame:
    settings = settings or load_settings()
    path = settings.clean_market_parquet_path
    if not path.exists():
        raise FileNotFoundError(f"Dataset pasar tidak ditemukan: {path}")
    return pd.read_parquet(path)


def market_training_mask(frame: pd.DataFrame) -> pd.Series:
    return (
        ~frame["flag_out_of_scope"].astype(bool)
        & ~frame["is_kontrakan"].astype(bool)
        & ~frame["flag_coord_invalid"].astype(bool)
        & ~frame["flag_size_invalid"].astype(bool)
    )


def run() -> dict[str, Any]:
    settings = load_settings()
    market = load_market_frame(settings)
    mask = market_training_mask(market)
    market_train = market.loc[mask].copy()

    assert_no_leakage(PRICE_FEATURE_COLUMNS)
    missing_columns = [column for column in PRICE_FEATURE_COLUMNS if column not in market.columns]
    if missing_columns:
        raise ValueError(f"Kolom fitur tidak ada di dataset pasar: {missing_columns}")

    rooms_doc = load_rooms(settings)
    umkm = map_umkm_rooms_to_features(rooms_doc)

    if list(umkm.columns) != PRICE_FEATURE_COLUMNS:
        raise AssertionError("Urutan kolom UMKM tidak identik dengan skema fitur.")
    if len(umkm) != UMKM_ROOM_COUNT:
        raise AssertionError(f"Mapper menghasilkan {len(umkm)} baris, seharusnya 20.")

    preprocessor = build_price_preprocessor()
    transformed_market = preprocessor.fit_transform(market_train[PRICE_FEATURE_COLUMNS])
    transformed_umkm = preprocessor.transform(umkm)
    if transformed_umkm.shape[0] != UMKM_ROOM_COUNT:
        raise AssertionError("Hasil transformasi UMKM bukan 20 baris.")
    if not np.isfinite(transformed_umkm).all():
        raise AssertionError("Hasil transformasi UMKM mengandung NaN/inf.")

    codes = umkm_room_codes(rooms_doc)
    summary = {
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "market_dataset": str(settings.clean_market_parquet_path.relative_to(ROOT)),
        "market_rows_total": int(len(market)),
        "market_rows_training": int(len(market_train)),
        "price_feature_count": len(PRICE_FEATURE_COLUMNS),
        "price_numeric_features": len(PRICE_NUMERIC_FEATURES),
        "price_categorical_features": len(PRICE_CATEGORICAL_FEATURES),
        "price_boolean_features": len(PRICE_BOOLEAN_FEATURES),
        "clustering_feature_count": len(CLUSTERING_FEATURES),
        "leakage_columns_checked": len(leakage_columns()),
        "market_transformed_dim": int(transformed_market.shape[1]),
        "umkm_rows": int(len(umkm)),
        "umkm_transformed_dim": int(transformed_umkm.shape[1]),
        "umkm_columns_identical": list(umkm.columns) == PRICE_FEATURE_COLUMNS,
        "umkm_room_codes": codes,
        "umkm_price_range": [
            int(min(room["price_monthly"] for room in rooms_doc["rooms"])),
            int(max(room["price_monthly"] for room in rooms_doc["rooms"])),
        ],
        "umkm_status_counts": pd.Series(
            [room.get("status") for room in rooms_doc["rooms"]]
        ).value_counts().to_dict(),
        "umkm_missing_values": {
            column: int(umkm[column].isna().sum())
            for column in PRICE_NUMERIC_FEATURES
            if umkm[column].isna().any()
        },
        "umkm_has_ac_count": int(umkm["has_ac"].sum()),
        "umkm_private_bathroom_count": int(umkm["has_private_bathroom"].sum()),
        "umkm_nearest_campus": umkm["nearest_campus"].iloc[0],
        "umkm_dist_city_center_km": round(float(umkm["dist_city_center_km"].iloc[0]), 4),
        "umkm_dist_nearest_campus_km": round(float(umkm["dist_nearest_campus_km"].iloc[0]), 4),
    }

    SUMMARY_PATH.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY_PATH.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return summary


def main() -> int:
    run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
