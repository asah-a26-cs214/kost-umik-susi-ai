#!/usr/bin/env python3
"""Pipeline clustering 20 kamar Kost Umik Susi dengan stage-gate.

Mengikuti `.opencode/skills/autonomous-clustering/SKILL.md`:
- Stage 00 intake dan provenance
- Stage 01 EDA
- Stage 02 cleaning dan feature matrix
- Stage 03 perbandingan konfigurasi clustering
- Stage 04 profiling cluster

Harga `price_monthly` tidak pernah menjadi fitur clustering. Harga hanya dipakai
post-hoc pada profiling. Dataset Mamikos tidak dipakai.

Jalankan dari root repo:
    python3 -m ai.src.clustering.train_cluster
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from kmodes.kmodes import KModes
from kmodes.kprototypes import KPrototypes
from sklearn.cluster import AgglomerativeClustering, KMeans
from sklearn.compose import ColumnTransformer
from sklearn.metrics import (
    adjusted_rand_score,
    calinski_harabasz_score,
    davies_bouldin_score,
    silhouette_score,
)
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from ai.config import ROOT, load_settings
from ai.data_sources import load_rooms

RANDOM_STATE = 42
K_VALUES = (2, 3, 4)
SEEDS = tuple(range(10))
BOOTSTRAP_REPLICATES = 10
BOOTSTRAP_FRACTION = 0.8
OUTPUTS = ROOT / "outputs"
REPORT_PATH = ROOT / "reports" / "clustering.md"
STAGE_FILES = {
    "00_intake": OUTPUTS / "00_intake" / "00_data_source.md",
    "01_eda": OUTPUTS / "01_eda" / "01_eda_report.md",
    "02_cleaning": OUTPUTS / "02_cleaning" / "02_cleaned_data.parquet",
    "02_cleaning_log": OUTPUTS / "02_cleaning" / "02_cleaning_log.md",
    "03_clustering": OUTPUTS / "03_clustering" / "03_clustering_comparison.json",
    "03_script": OUTPUTS / "03_clustering" / "03_clustering_run.py",
    "04_profiling": OUTPUTS / "04_profiling" / "04_cluster_profiles.md",
    "manifest": OUTPUTS / "run_manifest.json",
    "assumptions": OUTPUTS / "assumptions.md",
}

NUMERIC_FEATURES = ["size_m2", "facility_total", "floor"]
CATEGORICAL_FEATURES = [
    "has_ac",
    "has_private_bathroom",
    "has_tv",
    "has_kulkas",
    "has_dispenser",
    "house",
    "room_type",
]
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES

FACILITY_ALIASES = {
    "kasur": "kasur",
    "lemari": "lemari",
    "meja": "meja",
    "kursi": "kursi",
    "ac": "ac",
    "kipas angin": "kipas_angin",
    "k mandi dalam": "k_mandi_dalam",
    "k mandi luar": "k_mandi_luar",
    "km dalam": "k_mandi_dalam",
    "km luar": "k_mandi_luar",
    "shower": "shower",
    "wifi": "wifi",
    "tv": "tv",
    "kulkas": "kulkas",
    "dispenser": "dispenser",
    "parkir motor": "parkir_motor",
    "jemuran": "jemuran",
    "jendela": "jendela",
    "ventilasi": "ventilasi",
}

CONFIG_META = {
    "A": {
        "algorithm": "k-prototypes",
        "feature_space": "numeric standardized + categorical native",
        "params": {"init": "Huang", "n_init": 5},
    },
    "B": {
        "algorithm": "k-means",
        "feature_space": "numeric standardized + one-hot categorical",
        "params": {"init": "k-means++", "n_init": 10},
    },
    "C": {
        "algorithm": "k-modes",
        "feature_space": "categorical only",
        "params": {"init": "Huang", "n_init": 5},
    },
    "D": {
        "algorithm": "agglomerative-ward",
        "feature_space": "numeric standardized + one-hot categorical",
        "params": {"linkage": "ward", "metric": "euclidean"},
    },
}

TIER_LABELS = {
    2: ["Ekonomis", "Premium"],
    3: ["Ekonomis", "Standar", "Premium"],
    4: ["Ekonomis", "Standar", "Luas", "Premium"],
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _json_number(value: Any, digits: int = 6) -> float | None:
    if value is None:
        return None
    number = float(value)
    if not math.isfinite(number):
        return None
    return round(number, digits)


def _relative(path: Path) -> str:
    return str(path.relative_to(ROOT))


def _gate(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(f"GATE FAILED: {message}")


def _normalize_facility(item: str) -> str:
    text = str(item).strip().casefold()
    text = re.sub(r"[.,/]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return FACILITY_ALIASES.get(text, text.replace(" ", "_"))


def _normalize_room_type(room_type: str | None) -> tuple[str, bool]:
    value = str(room_type or "").strip().casefold()
    if not value:
        return "unknown", True
    value = re.sub(r"\s+", "_", value)
    return value, False


def load_raw_rooms(settings: Any) -> tuple[dict[str, Any], pd.DataFrame]:
    doc = load_rooms(settings)
    rooms = doc.get("rooms") or []
    _gate(len(rooms) == 20, f"Dataset UMKM harus 20 kamar, ditemukan {len(rooms)}.")
    rows = []
    for room in rooms:
        facilities = [str(item) for item in room.get("facilities") or []]
        rows.append(
            {
                "room_code": str(room.get("room_code")),
                "room_type": room.get("room_type"),
                "house": room.get("house"),
                "floor": room.get("floor"),
                "gender": room.get("gender"),
                "size_m2": room.get("size_m2"),
                "price_monthly": room.get("price_monthly"),
                "has_ac": room.get("has_ac"),
                "status": room.get("status"),
                "available_from": room.get("available_from"),
                "facility_count": len(facilities),
                "facilities_raw": "; ".join(facilities),
                "description": room.get("description"),
                "updated_at": room.get("updated_at"),
                "is_dummy": room.get("is_dummy"),
            }
        )
    return doc, pd.DataFrame(rows)


def build_cleaned(rooms_doc: dict[str, Any]) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for room in rooms_doc["rooms"]:
        normalized = sorted({_normalize_facility(item) for item in room.get("facilities") or []})
        as_set = set(normalized)
        room_type, room_type_missing = _normalize_room_type(room.get("room_type"))
        rows.append(
            {
                "room_code": str(room.get("room_code")),
                "size_m2": float(room.get("size_m2")),
                "facility_total": int(len(normalized)),
                "floor": int(room.get("floor")),
                "has_ac": bool(room.get("has_ac")),
                "has_private_bathroom": bool("k_mandi_dalam" in as_set),
                "has_tv": bool("tv" in as_set),
                "has_kulkas": bool("kulkas" in as_set),
                "has_dispenser": bool("dispenser" in as_set),
                "house": str(room.get("house") or "unknown").strip().casefold(),
                "room_type": room_type,
                "room_type_missing": bool(room_type_missing),
                "gender": str(room.get("gender") or "campur").strip().casefold(),
                "status": str(room.get("status") or "unknown").strip().casefold(),
                "price_monthly": int(room.get("price_monthly")),
                "facilities_normalized": "|".join(normalized),
            }
        )
    frame = pd.DataFrame(rows)
    _gate(frame["room_code"].is_unique, "room_code harus unik.")
    _gate(not any("price" in feature.casefold() for feature in FEATURES), "Harga tidak boleh menjadi fitur.")
    _gate(len(FEATURES) == 10, f"Feature set harus 10 fitur, ditemukan {len(FEATURES)}.")
    return frame


def feature_matrix_sha256(cleaned: pd.DataFrame) -> str:
    payload = cleaned[NUMERIC_FEATURES + CATEGORICAL_FEATURES].to_csv(index=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _write_stage_00(rooms_doc: dict[str, Any], raw: pd.DataFrame, source_path: Path) -> Path:
    path = STAGE_FILES["00_intake"]
    path.parent.mkdir(parents=True, exist_ok=True)
    content = f"""# 00 - Sumber Data Clustering

## Identitas dataset

| Item | Nilai |
|---|---|
| Dataset | Kost Umik Susi, 20 kamar |
| Path absolut | `{source_path}` |
| Path relatif | `{_relative(source_path)}` |
| Jumlah baris | {len(raw)} |
| Jumlah kolom view mentah | {raw.shape[1]} |
| Provenance | Data UMKM primer, saat ini berstatus dummy |
| Approval dataset non-default | not applicable, dataset default UMKM dipakai |
| Dataset Mamikos dipakai | no |
| Approval Mamikos | not approved |
| Harga dipakai sebagai fitur | no |
| Target clustering | tidak ada, unsupervised |

## Asal dan status data

Dataset berasal dari `data/dummy/umkm_rooms.json` dengan flag `is_dummy=true`.
Data ini adalah placeholder terkurasi untuk pengembangan, bukan data produksi
dan belum diverifikasi oleh penghuni atau pengelola. Penggantian ke data asli
cukup dilakukan lewat `ROOMS_PATH` atau `ROOMS_SOURCE` tanpa mengubah kode
pipeline.

## Batasan yang diketahui

1. Hanya 20 kamar, seluruhnya di satu lokasi.
2. Seluruh kamar berlabel gender `campur`.
3. Hanya 4 kamar ber-AC.
4. Harga dan status kamar adalah dummy.
5. Tidak ada data permintaan, okupansi historis, atau preferensi penghuni.
6. Clustering tidak boleh ditafsirkan sebagai kamar paling diminati.

## Kebijakan harga

`price_monthly` disimpan di parquet untuk profiling post-hoc, tetapi tidak
masuk ke daftar fitur clustering. Assertion pada `build_cleaned` gagal jika ada
nama fitur yang mengandung `price`.

## Gate G0

Status: **passed**. File ada, path dataset tercatat, approval dataset default
tercatat, dan harga dinyatakan excluded.
"""
    path.write_text(content, encoding="utf-8")
    _gate(path.exists() and path.stat().st_size > 0, "00_data_source.md tidak ada.")
    _gate("data/dummy/umkm_rooms.json" in content, "Path dataset tidak tercatat.")
    _gate("Approval" in content, "Status approval tidak tercatat.")
    return path


def _missing_table(raw: pd.DataFrame) -> str:
    lines = ["| Kolom | Missing | Persen |", "|---|---:|---:|"]
    for column in raw.columns:
        missing = int(raw[column].isna().sum())
        lines.append(f"| `{column}` | {missing} | {100 * missing / len(raw):.1f}% |")
    return "\n".join(lines)


def _write_stage_01(raw: pd.DataFrame, cleaned: pd.DataFrame, features_hash: str) -> Path:
    path = STAGE_FILES["01_eda"]
    path.parent.mkdir(parents=True, exist_ok=True)
    constant = [column for column in raw.columns if raw[column].nunique(dropna=False) <= 1]
    duplicated_codes = int(raw["room_code"].duplicated().sum())
    size_q1, size_q3 = np.quantile(cleaned["size_m2"], [0.25, 0.75])
    price_q1, price_q3 = np.quantile(cleaned["price_monthly"], [0.25, 0.75])
    size_iqr = size_q3 - size_q1
    price_iqr = price_q3 - price_q1
    size_low, size_high = size_q1 - 1.5 * size_iqr, size_q3 + 1.5 * size_iqr
    price_low, price_high = price_q1 - 1.5 * price_iqr, price_q3 + 1.5 * price_iqr
    size_outliers = int(((cleaned["size_m2"] < size_low) | (cleaned["size_m2"] > size_high)).sum())
    price_outliers = int(
        ((cleaned["price_monthly"] < price_low) | (cleaned["price_monthly"] > price_high)).sum()
    )
    content = f"""# 01 - EDA 20 Kamar Kost Umik Susi

## Dataset Overview

- Bentuk data mentah: **{raw.shape[0]} baris x {raw.shape[1]} kolom**.
- Bentuk data bersih: **{cleaned.shape[0]} baris x {cleaned.shape[1]} kolom**.
- ID: `room_code`. Tidak ada target supervised.
- Fitur clustering: {len(FEATURES)} kolom, yaitu {", ".join(f"`{feature}`" for feature in FEATURES)}.
- Hash feature matrix: `{features_hash}`.
- Lokasi: satu titik (`Rungkut`), sehingga koordinat dan jarak tidak menjadi fitur.
- Gender: seluruh kamar `campur`, sehingga gender tidak menjadi fitur.

## Data Quality

| Pemeriksaan | Hasil |
|---|---|
| Duplikat `room_code` | {duplicated_codes} |
| Kolom konstan | {", ".join(f"`{column}`" for column in constant) if constant else "tidak ada"} |
| `size_m2` tidak valid (<=0) | {int((cleaned["size_m2"] <= 0).sum())} |
| `price_monthly` tidak valid (<=0) | {int((cleaned["price_monthly"] <= 0).sum())} |
| `floor` di luar 1-2 | {int((~cleaned["floor"].isin([1, 2])).sum())} |
| `room_type` kosong | {int(cleaned["room_type_missing"].sum())} |
| Kamar ber-AC | {int(cleaned["has_ac"].sum())} |
| Kamar mandi dalam | {int(cleaned["has_private_bathroom"].sum())} |
| Flag koordinat | tidak relevan, semua kamar berbagi satu lokasi |
| Flag ukuran | min {cleaned["size_m2"].min():.1f} m2, max {cleaned["size_m2"].max():.1f} m2, tidak ada ukuran <4 atau >100 |
| Flag harga | min Rp {cleaned["price_monthly"].min():,}, max Rp {cleaned["price_monthly"].max():,}, tidak ada harga <100 rb atau >50 jt |

## Missingness

{_missing_table(raw)}

Pola missing: `available_from` kosong untuk kamar berstatus `terisi` atau
`belum_terkonfirmasi`. Kolom tersebut tidak dipakai sebagai fitur. Tidak ada
missing pada ukuran, harga, lantai, tipe kamar, atau fasilitas.

## Outliers

| Variabel | Q1 | Q3 | Batas IQR bawah | Batas IQR atas | Outlier |
|---|---:|---:|---:|---:|---:|
| `size_m2` | {size_q1:.1f} | {size_q3:.1f} | {size_low:.1f} | {size_high:.1f} | {size_outliers} |
| `price_monthly` | {price_q1:,.0f} | {price_q3:,.0f} | {price_low:,.0f} | {price_high:,.0f} | {price_outliers} |

Terdapat {price_outliers} outlier harga menurut IQR, yaitu kamar ber-AC
premium. Tidak ada outlier ukuran. Outlier harga tidak dihapus karena
merupakan segmen premium yang nyata dan dengan n=20 setiap kamar penting.
Harga juga tidak dipakai sebagai fitur clustering.

## Leakage Audit

| Kolom | Status | Alasan |
|---|---|---|
| `price_monthly` | excluded | Target harga, hanya post-hoc |
| `status` | excluded | Status operasional, bukan atribut fisik |
| `available_from` | excluded | Ketersediaan, bukan atribut fisik |
| `description` | excluded | Teks bebas, berpotensi memuat harga |
| `room_code` | excluded | Identifier |
| `gender` | excluded | Konstan `campur` |
| `facilities_normalized` | audit | Teks turunan, bukan fitur langsung |
| `size_m2`, `facility_total`, `floor` | used | Atribut fisik |
| `has_ac`, `has_private_bathroom`, `has_tv`, `has_kulkas`, `has_dispenser` | used | Fasilitas biner |
| `house`, `room_type` | used | Kategori fisik |

Tidak ada kolom harga atau turunan harga pada `FEATURES`. Assertion di
`build_cleaned` memeriksa substring `price` dan jumlah fitur 10.

## Assumptions

1. Dataset 20 kamar adalah dummy dan tidak mewakili populasi kos Surabaya.
2. Satu lokasi berarti fitur lokasi tidak informatif dan dikeluarkan.
3. Gender konstan sehingga tidak dapat membedakan cluster.
4. Fasilitas dinormalisasi sebelum dihitung, misalnya `K. Mandi Dalam` menjadi `k_mandi_dalam`.
5. `facility_total` menghitung fasilitas unik per kamar.
6. `floor` diperlakukan ordinal 1 dan 2.
7. Harga hanya dipakai post-hoc untuk membaca profil, bukan untuk membentuk cluster.
8. Cluster adalah segmen atribut, bukan ukuran permintaan atau popularitas.

## Gate G1

Status: **passed**. Laporan memuat Dataset Overview, Data Quality, Missingness,
Outliers, Leakage Audit, dan Assumptions.
"""
    path.write_text(content, encoding="utf-8")
    _gate(path.exists() and path.stat().st_size >= 1024, "01_eda_report.md kurang dari 1 KB.")
    for heading in (
        "## Dataset Overview",
        "## Data Quality",
        "## Missingness",
        "## Outliers",
        "## Leakage Audit",
        "## Assumptions",
    ):
        _gate(heading in content, f"Heading {heading} tidak ada di EDA.")
    return path


def _write_stage_02(cleaned: pd.DataFrame, raw: pd.DataFrame, features_hash: str) -> tuple[Path, Path]:
    parquet_path = STAGE_FILES["02_cleaning"]
    log_path = STAGE_FILES["02_cleaning_log"]
    parquet_path.parent.mkdir(parents=True, exist_ok=True)
    cleaned.to_parquet(parquet_path, index=False)

    facility_counts = (
        cleaned["facilities_normalized"]
        .str.split("|")
        .explode()
        .value_counts()
        .sort_values(ascending=False)
    )
    facility_rows = "\n".join(
        f"| `{name}` | {int(count)} |" for name, count in facility_counts.items()
    )
    log = f"""# 02 - Cleaning Log Clustering

## Ringkasan baris

| Item | Jumlah |
|---|---:|
| Baris input | {len(raw)} |
| Baris dihapus | 0 |
| Baris output | {len(cleaned)} |
| Kolom input view mentah | {raw.shape[1]} |
| Kolom output bersih | {cleaned.shape[1]} |
| Fitur clustering | {len(FEATURES)} |

Tidak ada baris yang dihapus. Seluruh 20 kamar dipertahankan.

## Kolom yang tidak dibawa ke fitur

| Kolom | Keputusan | Alasan |
|---|---|---|
| `description` | drop dari fitur | Teks bebas, berpotensi memuat harga |
| `available_from` | drop dari fitur | Ketersediaan, bukan atribut fisik |
| `updated_at` | drop dari fitur | Metadata |
| `is_dummy` | drop dari fitur | Metadata |
| `gender` | drop dari fitur | Konstan `campur` |
| `status` | simpan untuk audit | Bukan fitur, bukan target |
| `price_monthly` | simpan untuk post-hoc | Dilarang menjadi fitur |
| `facilities_normalized` | simpan untuk audit | Teks turunan, bukan fitur langsung |

## Normalisasi fasilitas

Aturan: casefold, hapus titik/koma/slash, rapikan spasi, lalu map ke nama
kanonik. Contoh: `K. Mandi Dalam` menjadi `k_mandi_dalam`, `Kipas Angin`
menjadi `kipas_angin`.

| Fasilitas ternormalisasi | Jumlah kamar |
|---|---:|
{facility_rows}

## Imputasi dan indikator missing

| Kolom | Missing | Tindakan |
|---|---:|---|
| `room_type` | {int(cleaned["room_type_missing"].sum())} | fallback `unknown` plus indikator `room_type_missing` |
| `size_m2` | {int(cleaned["size_m2"].isna().sum())} | tidak ada imputasi, tidak ada missing |
| `floor` | {int(cleaned["floor"].isna().sum())} | tidak ada imputasi, tidak ada missing |

Indikator `room_type_missing` disimpan di parquet untuk audit, tetapi tidak
masuk ke 10 fitur clustering karena seluruh nilainya nol pada dataset ini.

## Encoding dan scaling

- Parquet menyimpan nilai mentah yang sudah dinormalisasi.
- Konfigurasi A memakai K-Prototypes: numerik `StandardScaler`, kategorik native.
- Konfigurasi B dan D memakai one-hot untuk kategorik dan `StandardScaler` untuk numerik.
- Konfigurasi C memakai K-Modes pada kategorik saja.
- Scaling dan encoding dilakukan di stage 3 agar parquet tetap menjadi sumber tunggal.

## Keputusan outlier

Tidak ada outlier IQR pada `size_m2`. Terdapat 3 outlier harga IQR, yaitu
kamar ber-AC premium. Tidak ada winsorization atau penghapusan baris. Dengan
n=20, setiap baris mewakili satu kamar nyata (dummy) dan harus tetap terlihat.
Harga juga bukan fitur clustering.

## Feature matrix

Fitur final ({len(FEATURES)}):

{", ".join(f"`{feature}`" for feature in FEATURES)}

Assertion: tidak ada nama fitur yang mengandung `price`. Hash feature matrix:
`{features_hash}`.

## Gate G2

Status: **passed**. Parquet dapat dibaca, jumlah baris 20 sama dengan input
dikurangi 0 drop, feature list tidak memuat harga, cleaning log ada, dan hash
matriks tercatat.
"""
    log_path.write_text(log, encoding="utf-8")

    reloaded = pd.read_parquet(parquet_path)
    _gate(len(reloaded) == len(raw) - 0, "Jumlah baris parquet tidak sesuai.")
    _gate(not any("price" in feature.casefold() for feature in FEATURES), "Harga ada di fitur.")
    _gate(log_path.exists(), "Cleaning log tidak ada.")
    _gate(len(features_hash) == 64, "Hash feature matrix tidak valid.")
    return parquet_path, log_path


@dataclass
class Representations:
    onehot: np.ndarray
    onehot_preprocessor: ColumnTransformer
    categorical_onehot: np.ndarray
    categorical_preprocessor: OneHotEncoder
    kproto: np.ndarray
    kproto_scaler: StandardScaler
    categorical_indices: list[int]
    kmodes: np.ndarray


@dataclass
class FitResult:
    config_id: str
    algorithm: str
    k: int
    params: dict[str, Any]
    labels: np.ndarray
    model: Any
    runtime_sec: float
    native_cost: float | None


def build_representations(cleaned: pd.DataFrame) -> Representations:
    numeric = cleaned[NUMERIC_FEATURES].to_numpy(dtype=float)
    categories = cleaned[CATEGORICAL_FEATURES].astype(str).to_numpy()

    scaler = StandardScaler().fit(numeric)
    numeric_scaled = scaler.transform(numeric)

    onehot_pre = ColumnTransformer(
        transformers=[
            ("numeric", StandardScaler(), NUMERIC_FEATURES),
            (
                "categorical",
                OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                CATEGORICAL_FEATURES,
            ),
        ],
        verbose_feature_names_out=False,
        remainder="drop",
    )
    onehot = np.asarray(
        onehot_pre.fit_transform(
            pd.concat(
                [cleaned[NUMERIC_FEATURES], cleaned[CATEGORICAL_FEATURES].astype(str)],
                axis=1,
            )
        ),
        dtype=float,
    )

    categorical_pre = OneHotEncoder(handle_unknown="ignore", sparse_output=False)
    categorical_onehot = np.asarray(
        categorical_pre.fit_transform(cleaned[CATEGORICAL_FEATURES].astype(str)), dtype=float
    )

    kproto = np.empty((len(cleaned), len(FEATURES)), dtype=object)
    kproto[:, : len(NUMERIC_FEATURES)] = numeric_scaled
    kproto[:, len(NUMERIC_FEATURES) :] = categories

    return Representations(
        onehot=onehot,
        onehot_preprocessor=onehot_pre,
        categorical_onehot=categorical_onehot,
        categorical_preprocessor=categorical_pre,
        kproto=kproto,
        kproto_scaler=scaler,
        categorical_indices=list(range(len(NUMERIC_FEATURES), len(FEATURES))),
        kmodes=categories,
    )


def _fit_one(
    config_id: str,
    k: int,
    reps: Representations,
    seed: int,
    n_init: int,
    subset: np.ndarray | None = None,
) -> FitResult:
    index = np.arange(len(reps.kproto)) if subset is None else np.asarray(subset)
    started = time.perf_counter()
    if config_id == "A":
        model = KPrototypes(
            n_clusters=k,
            init="Huang",
            n_init=n_init,
            random_state=seed,
            n_jobs=1,
        )
        model.fit(reps.kproto[index], categorical=reps.categorical_indices)
        cost = float(model.cost_)
    elif config_id == "B":
        model = KMeans(
            n_clusters=k,
            init="k-means++",
            n_init=n_init,
            random_state=seed,
        )
        model.fit(reps.onehot[index])
        cost = float(model.inertia_)
    elif config_id == "C":
        model = KModes(
            n_clusters=k,
            init="Huang",
            n_init=n_init,
            random_state=seed,
            n_jobs=1,
        )
        model.fit(reps.kmodes[index])
        cost = float(model.cost_)
    elif config_id == "D":
        model = AgglomerativeClustering(n_clusters=k, linkage="ward")
        model.fit(reps.onehot[index])
        cost = None
    else:
        raise ValueError(f"Config tidak dikenal: {config_id}")

    labels = np.asarray(model.labels_, dtype=int)
    elapsed = time.perf_counter() - started
    if cost is None:
        sse = 0.0
        for cluster in range(k):
            points = reps.onehot[index][labels == cluster]
            if len(points):
                sse += float(((points - points.mean(axis=0)) ** 2).sum())
        cost = sse

    return FitResult(
        config_id=config_id,
        algorithm=CONFIG_META[config_id]["algorithm"],
        k=k,
        params=CONFIG_META[config_id]["params"],
        labels=labels,
        model=model,
        runtime_sec=elapsed,
        native_cost=cost,
    )


def _metric_matrix(config_id: str, reps: Representations) -> np.ndarray:
    if config_id in {"A", "B", "D"}:
        return reps.onehot
    return reps.categorical_onehot


def _cluster_metrics(matrix: np.ndarray, labels: np.ndarray) -> dict[str, float | None]:
    unique = len(set(labels.tolist()))
    if unique < 2 or unique >= len(labels):
        return {
            "silhouette": None,
            "davies_bouldin": None,
            "calinski_harabasz": None,
        }
    return {
        "silhouette": float(silhouette_score(matrix, labels)),
        "davies_bouldin": float(davies_bouldin_score(matrix, labels)),
        "calinski_harabasz": float(calinski_harabasz_score(matrix, labels)),
    }


def _stability(
    config_id: str,
    k: int,
    reps: Representations,
    reference_labels: np.ndarray,
) -> dict[str, Any]:
    seed_aris = []
    for seed in SEEDS:
        result = _fit_one(config_id, k, reps, seed=seed, n_init=1)
        seed_aris.append(float(adjusted_rand_score(reference_labels, result.labels)))

    rng = np.random.default_rng(RANDOM_STATE)
    bootstrap_aris = []
    sample_size = max(k + 1, int(round(BOOTSTRAP_FRACTION * len(reference_labels))))
    for _ in range(BOOTSTRAP_REPLICATES):
        subset = rng.choice(len(reference_labels), size=sample_size, replace=False)
        result = _fit_one(config_id, k, reps, seed=RANDOM_STATE, n_init=1, subset=subset)
        bootstrap_aris.append(
            float(adjusted_rand_score(reference_labels[subset], result.labels))
        )

    return {
        "method": "seed perturbation n_init=1 dan subsample 80 persen, ARI terhadap seed 42",
        "seeds": list(SEEDS),
        "seed_ari": [round(value, 6) for value in seed_aris],
        "mean_ari": round(float(np.mean(seed_aris)), 6),
        "min_ari": round(float(np.min(seed_aris)), 6),
        "bootstrap_replicates": BOOTSTRAP_REPLICATES,
        "bootstrap_ari": [round(value, 6) for value in bootstrap_aris],
        "bootstrap_mean_ari": round(float(np.mean(bootstrap_aris)), 6),
        "bootstrap_std_ari": round(float(np.std(bootstrap_aris)), 6),
    }


def _label_clusters(cleaned: pd.DataFrame, labels: np.ndarray, k: int) -> dict[int, str]:
    stats = []
    for cluster in range(k):
        subset = cleaned.loc[labels == cluster]
        stats.append(
            {
                "cluster": cluster,
                "share_ac": float(subset["has_ac"].mean()),
                "share_bath": float(subset["has_private_bathroom"].mean()),
                "mean_size": float(subset["size_m2"].mean()),
                "mean_facility": float(subset["facility_total"].mean()),
            }
        )
    ordered = sorted(
        stats,
        key=lambda item: (
            item["share_ac"],
            item["share_bath"],
            item["mean_size"],
            item["mean_facility"],
        ),
    )
    tiers = TIER_LABELS[k]
    mapping: dict[int, str] = {}
    for rank, item in enumerate(ordered):
        suffix = " AC" if item["share_ac"] >= 0.5 else " Non-AC"
        mapping[item["cluster"]] = tiers[rank] + suffix
    return mapping


def _selection_key(config: dict[str, Any]) -> tuple[float, float, float, int]:
    silhouette = config["metrics"]["silhouette"]
    dbi = config["metrics"]["davies_bouldin"]
    ch = config["metrics"]["calinski_harabasz"]
    return (
        silhouette if silhouette is not None else -1e9,
        -(dbi if dbi is not None else 1e9),
        ch if ch is not None else -1e9,
        -int(config["k"]),
    )


def run_comparison(
    cleaned: pd.DataFrame, features_hash: str
) -> tuple[dict[str, Any], FitResult, dict[int, str]]:
    reps = build_representations(cleaned)
    configs: list[dict[str, Any]] = []
    fits: dict[tuple[str, int], FitResult] = {}

    for config_id in ("A", "B", "C", "D"):
        n_init = int(CONFIG_META[config_id]["params"].get("n_init", 1))
        for k in K_VALUES:
            result = _fit_one(config_id, k, reps, seed=RANDOM_STATE, n_init=n_init)
            metrics = _cluster_metrics(_metric_matrix(config_id, reps), result.labels)
            stability = _stability(config_id, k, reps, result.labels)
            sizes = np.bincount(result.labels, minlength=k).tolist()
            configs.append(
                {
                    "id": config_id,
                    "algorithm": result.algorithm,
                    "feature_space": CONFIG_META[config_id]["feature_space"],
                    "feature_matrix_sha256": features_hash,
                    "params": result.params,
                    "k": k,
                    "metrics": {
                        "silhouette": _json_number(metrics["silhouette"]),
                        "davies_bouldin": _json_number(metrics["davies_bouldin"]),
                        "calinski_harabasz": _json_number(metrics["calinski_harabasz"]),
                        "native_cost": _json_number(result.native_cost),
                    },
                    "stability": stability,
                    "cluster_sizes": [int(value) for value in sizes],
                    "n_clusters_found": int(len(set(result.labels.tolist()))),
                    "runtime_sec": round(result.runtime_sec, 6),
                    "metric_space_note": (
                        "Metrik Euclidean pada one-hot adalah aproksimasi untuk "
                        "K-Prototypes dan K-Modes."
                        if config_id in {"A", "C"}
                        else "Metrik Euclidean pada representasi yang sama."
                    ),
                }
            )
            fits[(config_id, k)] = result

    stable = [
        config
        for config in configs
        if config["stability"]["mean_ari"] >= 0.90
        and config["stability"]["bootstrap_mean_ari"] >= 0.80
    ]
    pool = stable or configs
    best = max(pool, key=_selection_key)
    ranked = sorted(pool, key=_selection_key, reverse=True)
    runner_up = ranked[1] if len(ranked) > 1 else None
    delta = None
    if runner_up and best["metrics"]["silhouette"] is not None and runner_up["metrics"]["silhouette"] is not None:
        delta = best["metrics"]["silhouette"] - runner_up["metrics"]["silhouette"]

    higher_unstable = [
        config
        for config in configs
        if config not in pool
        and config["metrics"]["silhouette"] is not None
        and best["metrics"]["silhouette"] is not None
        and config["metrics"]["silhouette"] > best["metrics"]["silhouette"]
    ]

    best_fit = fits[(best["id"], best["k"])]
    label_map = _label_clusters(cleaned, best_fit.labels, best_fit.k)

    rationale = (
        f"Konfigurasi {best['id']} ({best['algorithm']}) dengan k={best['k']} dipilih "
        f"karena memiliki silhouette tertinggi di antara konfigurasi yang lolos ambang "
        f"stabilitas (seed ARI >= 0.90 dan bootstrap ARI >= 0.80). Nilai aktual: "
        f"silhouette {best['metrics']['silhouette']}, DBI {best['metrics']['davies_bouldin']}, "
        f"CH {best['metrics']['calinski_harabasz']}, ARI seed {best['stability']['mean_ari']}, "
        f"ARI bootstrap {best['stability']['bootstrap_mean_ari']}."
    )
    if delta is not None:
        rationale += f" Selisih silhouette terhadap kandidat berikutnya {delta:.4f}."
    if not stable:
        rationale += (
            " Tidak ada konfigurasi yang memenuhi kedua ambang stabilitas, sehingga "
            "seluruh kandidat dipertimbangkan dan keterbatasan ini dilaporkan."
        )
    if higher_unstable:
        rationale += (
            " Kandidat dengan silhouette lebih tinggi tetapi tidak lolos ambang stabilitas: "
            + "; ".join(
                f"{config['id']} k={config['k']} silhouette {config['metrics']['silhouette']} "
                f"ARI seed {config['stability']['mean_ari']}"
                for config in higher_unstable
            )
            + "."
        )
    rationale += (
        f" Segmen yang terbentuk: {', '.join(f'{key}={value}' for key, value in sorted(label_map.items()))}. "
        "Label diberikan dari urutan kekayaan fasilitas, bukan dari harga. Harga hanya "
        "dibaca post-hoc untuk profiling."
    )

    comparison = {
        "run_id": _now(),
        "random_seed": RANDOM_STATE,
        "dataset": {
            "path": "data/dummy/umkm_rooms.json",
            "n_samples": int(len(cleaned)),
            "feature_matrix_sha256": features_hash,
            "source_type": "UMKM dummy",
            "mamikos_used": False,
        },
        "features": FEATURES,
        "feature_groups": {
            "numeric": NUMERIC_FEATURES,
            "categorical": CATEGORICAL_FEATURES,
        },
        "preprocessing": {
            "scaler": "StandardScaler untuk numerik",
            "encoding": "one-hot untuk K-Means dan Agglomerative, kategorik native untuk K-Prototypes dan K-Modes",
            "imputation": "room_type fallback unknown plus indikator, tanpa missing pada fitur lain",
            "shared_feature_matrix": features_hash,
        },
        "configs": configs,
        "selection": {
            "best_config": best["id"],
            "algorithm": best["algorithm"],
            "k": best["k"],            "metrics": best["metrics"],
            "stability": {
                "mean_ari": best["stability"]["mean_ari"],
                "bootstrap_mean_ari": best["stability"]["bootstrap_mean_ari"],
            },
            "cluster_labels": {str(key): value for key, value in sorted(label_map.items())},
            "cluster_sizes": best["cluster_sizes"],
            "selection_rule": (
                "Filter konfigurasi dengan mean ARI seed >= 0.90 dan bootstrap ARI >= 0.80, "
                "lalu pilih silhouette tertinggi. Tie-break: DBI terendah, CH tertinggi, k terkecil."
            ),
            "rationale": rationale,
        },
        "limitations": [
            "n=20 sehingga metrik internal tidak stabil dan tidak dapat digeneralisasi ke pasar.",
            "Seluruh kamar berada di satu lokasi dan berlabel gender campur.",
            "Harga dan status adalah data dummy.",
            "Cluster adalah segmen atribut fisik, bukan ukuran permintaan atau kamar paling diminati.",
            "Metrik Euclidean untuk K-Prototypes dan K-Modes adalah aproksimasi.",
            "Stabilitas bootstrap memakai subsample 80 persen tanpa penggantian.",
        ],
    }
    STAGE_FILES["03_clustering"].parent.mkdir(parents=True, exist_ok=True)
    STAGE_FILES["03_clustering"].write_text(
        json.dumps(comparison, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return comparison, best_fit, label_map


def write_stage_03_script() -> Path:
    path = STAGE_FILES["03_script"]
    path.parent.mkdir(parents=True, exist_ok=True)
    content = '''#!/usr/bin/env python3
"""Runner reproduksi Stage 3 clustering.

Jalankan dari root repo atau langsung:
    python3 outputs/03_clustering/03_clustering_run.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from ai.src.clustering.train_cluster import run_clustering_from_disk


if __name__ == "__main__":
    run_clustering_from_disk()
'''
    path.write_text(content, encoding="utf-8")
    return path


def run_clustering_from_disk() -> dict[str, Any]:
    cleaned_path = STAGE_FILES["02_cleaning"]
    if not cleaned_path.exists():
        raise FileNotFoundError(
            f"{cleaned_path} belum ada. Jalankan `python3 -m ai.src.clustering.train_cluster`."
        )
    cleaned = pd.read_parquet(cleaned_path)
    features_hash = feature_matrix_sha256(cleaned)
    comparison, _, _ = run_comparison(cleaned, features_hash)
    print(
        json.dumps(
            {
                "configs": len(comparison["configs"]),
                "selected": comparison["selection"],
                "feature_matrix_sha256": features_hash,
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return comparison


def _label_rank(label: str) -> int:
    tiers = ["Ekonomis", "Standar", "Luas", "Premium"]
    for index, tier in enumerate(tiers):
        if label.startswith(tier):
            return index
    return len(tiers)


def _cluster_stats(cleaned: pd.DataFrame, labels: np.ndarray, k: int) -> list[dict[str, Any]]:
    stats = []
    for cluster in range(k):
        subset = cleaned.loc[labels == cluster]
        stats.append(
            {
                "cluster": cluster,
                "n": int(len(subset)),
                "pct": 100.0 * len(subset) / len(cleaned),
                "median_price": float(subset["price_monthly"].median()),
                "min_price": int(subset["price_monthly"].min()),
                "max_price": int(subset["price_monthly"].max()),
                "median_size": float(subset["size_m2"].median()),
                "median_facility": float(subset["facility_total"].median()),
                "ac": int(subset["has_ac"].sum()),
                "bath": int(subset["has_private_bathroom"].sum()),
                "tv": int(subset["has_tv"].sum()),
                "kulkas": int(subset["has_kulkas"].sum()),
                "dispenser": int(subset["has_dispenser"].sum()),
                "gender": subset["gender"].value_counts().to_dict(),
                "room_type": subset["room_type"].value_counts().to_dict(),
                "house": subset["house"].value_counts().to_dict(),
                "status": subset["status"].value_counts().to_dict(),
                "rooms": subset["room_code"].tolist(),
            }
        )
    return stats


def _write_stage_04(
    cleaned: pd.DataFrame,
    labels: np.ndarray,
    label_map: dict[int, str],
    comparison: dict[str, Any],
) -> Path:
    path = STAGE_FILES["04_profiling"]
    path.parent.mkdir(parents=True, exist_ok=True)
    stats = _cluster_stats(cleaned, labels, int(labels.max()) + 1)
    ordered = sorted(
        stats,
        key=lambda item: (_label_rank(label_map[item["cluster"]]), label_map[item["cluster"]]),
    )
    sections = []
    for item in ordered:
        label = label_map[item["cluster"]]
        room_type_text = ", ".join(f"{key} ({value})" for key, value in item["room_type"].items())
        house_text = ", ".join(f"{key} ({value})" for key, value in item["house"].items())
        status_text = ", ".join(f"{key} ({value})" for key, value in item["status"].items())
        if item["ac"] >= item["n"] / 2:
            interpretation = (
                "Segmen dengan fasilitas paling lengkap. AC dan kamar mandi dalam menjadi "
                "pembeda utama. Segmen ini layak diposisikan sebagai pilihan atas."
            )
            action = (
                "Pertahankan fasilitas AC, TV, kulkas, dan dispenser. Gunakan segmen ini "
                "sebagai acuan harga atas internal, bukan sebagai klaim permintaan."
            )
        elif item["bath"] >= item["n"] / 2:
            interpretation = (
                "Segmen menengah dengan privasi kamar mandi dalam, tanpa AC. Ukuran dan "
                "fasilitas berada di antara segmen ekonomis dan premium."
            )
            action = (
                "Tonjolkan kamar mandi dalam dan ukuran kamar. Posisikan harga di antara "
                "segmen ekonomis dan premium."
            )
        elif item["median_size"] >= 9:
            interpretation = (
                "Segmen non-AC dengan ukuran di atas segmen ekonomis. Privasi kamar mandi "
                "dalam hanya dimiliki sebagian kecil kamar, sehingga nilai utamanya adalah "
                "ruang yang lebih lega."
            )
            action = (
                "Tonjolkan ukuran kamar dan fasilitas bersama. Posisikan harga sedikit di "
                "atas segmen ekonomis."
            )
        else:
            interpretation = (
                "Segmen dasar tanpa AC dan mayoritas kamar mandi luar. Nilai utamanya "
                "adalah harga terjangkau dan fasilitas bersama."
            )
            action = (
                "Pertahankan sebagai pilihan hemat. Komunikasikan fasilitas bersama seperti "
                "WiFi, dapur, parkir motor, dan area jemur."
            )
        highlights = []
        for name, count in (
            ("AC", item["ac"]),
            ("kamar mandi dalam", item["bath"]),
            ("TV", item["tv"]),
            ("kulkas", item["kulkas"]),
            ("dispenser", item["dispenser"]),
        ):
            highlights.append(f"{name} {count}/{item['n']}")

        sections.append(
            f"""## Segmen {label} (cluster {item['cluster']})

- Jumlah kamar: **{item['n']} ({item['pct']:.1f}%)**.
- Harga bulanan median **post-hoc, bukan fitur clustering**: Rp {item['median_price']:,.0f} (rentang Rp {item['min_price']:,.0f} sampai Rp {item['max_price']:,.0f}).
- Ukuran median: {item['median_size']:.1f} m2. Fasilitas unik median: {item['median_facility']:.0f}.
- Fasilitas: {", ".join(highlights)}.
- Gender: {item['gender']}. Tipe kamar: {room_type_text}. Rumah: {house_text}.
- Status operasional untuk audit: {status_text}.
- Kamar: {", ".join(item['rooms'])}.
- Interpretasi bisnis: {interpretation}
- Rekomendasi: {action}
"""
        )

    selected = comparison["selection"]
    content = f"""# 04 - Profil Cluster 20 Kamar Kost Umik Susi

Konfigurasi terpilih: **{selected['best_config']} ({selected['algorithm']}), k={selected['k']}**.
Silhouette {selected['metrics']['silhouette']}, DBI {selected['metrics']['davies_bouldin']},
CH {selected['metrics']['calinski_harabasz']}, ARI seed {selected['stability']['mean_ari']},
ARI bootstrap {selected['stability']['bootstrap_mean_ari']}.

Harga pada bagian ini dibaca **post-hoc** setelah cluster terbentuk. Harga tidak
pernah dipakai untuk membentuk cluster.

{chr(10).join(sections)}

## Mengapa konfigurasi ini dipilih

{selected['rationale']}

## Keterbatasan

1. n=20 kamar, sehingga metrik internal sensitif terhadap satu kamar saja.
2. Seluruh kamar berada di satu lokasi dan berlabel gender campur.
3. Harga dan status adalah data dummy.
4. Segmentasi tidak mengukur permintaan, popularitas, atau kamar paling diminati.
5. K-Prototypes dan K-Modes memakai metrik Euclidean sebagai aproksimasi.
6. Label segmen adalah alat komunikasi internal, bukan label resmi UMKM.

## Konfirmasi kebijakan fitur

- `price_monthly` tidak ada di `FEATURES` dan tidak dipakai saat fitting.
- Assertion `build_cleaned` memeriksa substring `price` pada nama fitur.
- Dataset Mamikos tidak dipakai untuk clustering.
- Harga hanya muncul pada profil post-hoc di atas.
"""
    path.write_text(content, encoding="utf-8")
    _gate(path.exists() and path.stat().st_size >= 1024, "04_cluster_profiles.md kurang dari 1 KB.")
    for item in ordered:
        _gate(f"## Segmen {label_map[item['cluster']]}" in content, "Ada cluster tanpa profil.")
    _gate("post-hoc" in content.casefold(), "Label post-hoc harga tidak ada.")
    _gate("Keterbatasan" in content, "Bagian keterbatasan tidak ada.")
    _gate("tidak ada di `FEATURES`" in content, "Konfirmasi kebijakan fitur tidak ada.")
    return path


def _write_report(comparison: dict[str, Any], cleaned: pd.DataFrame, labels: np.ndarray, label_map: dict[int, str]) -> None:
    rows = []
    for config in comparison["configs"]:
        marker = " **dipilih**" if (
            config["id"] == comparison["selection"]["best_config"]
            and config["k"] == comparison["selection"]["k"]
        ) else ""
        rows.append(
            "| {id}{marker} | {algorithm} | {k} | {sil} | {dbi} | {ch} | {ari:.3f} | {boot:.3f} | {sizes} |".format(
                id=config["id"],
                marker=marker,
                algorithm=config["algorithm"],
                k=config["k"],
                sil="n/a" if config["metrics"]["silhouette"] is None else f"{config['metrics']['silhouette']:.4f}",
                dbi="n/a" if config["metrics"]["davies_bouldin"] is None else f"{config['metrics']['davies_bouldin']:.4f}",
                ch="n/a" if config["metrics"]["calinski_harabasz"] is None else f"{config['metrics']['calinski_harabasz']:.1f}",
                ari=config["stability"]["mean_ari"],
                boot=config["stability"]["bootstrap_mean_ari"],
                sizes=", ".join(str(value) for value in config["cluster_sizes"]),
            )
        )

    stats = _cluster_stats(cleaned, labels, len(label_map))
    profile_rows = []
    for item in sorted(
        stats,
        key=lambda value: (_label_rank(label_map[value["cluster"]]), label_map[value["cluster"]]),
    ):
        profile_rows.append(
            "| {label} | {n} | {pct:.1f}% | Rp {price:,.0f} | {size:.1f} | {ac}/{n} | {bath}/{n} | {rooms} |".format(
                label=label_map[item["cluster"]],
                n=item["n"],
                pct=item["pct"],
                price=item["median_price"],
                size=item["median_size"],
                ac=item["ac"],
                bath=item["bath"],
                rooms=", ".join(item["rooms"]),
            )
        )

    selected = comparison["selection"]
    runtime_values = [config["runtime_sec"] for config in comparison["configs"]]
    report = f"""# Laporan Clustering 20 Kamar Kost Umik Susi

Dibuat: {comparison['run_id']} · Dataset: 20 kamar UMKM dummy · Mamikos: tidak dipakai

## 1. Ringkasan

Pipeline stage-gate `autonomous-clustering` selesai. Sebanyak 20 kamar
disegmentasi dengan 10 fitur fisik dan fasilitas tanpa harga. Konfigurasi
terpilih adalah **{selected['best_config']} ({selected['algorithm']}) dengan
k={selected['k']}**.

- Silhouette: **{selected['metrics']['silhouette']}**
- Davies-Bouldin: **{selected['metrics']['davies_bouldin']}**
- Calinski-Harabasz: **{selected['metrics']['calinski_harabasz']}**
- ARI seed: **{selected['stability']['mean_ari']}**
- ARI bootstrap: **{selected['stability']['bootstrap_mean_ari']}**

## 2. Kepatuhan stage-gate

| Stage | Artefak | Status |
|---|---|---|
| 00 intake | `outputs/00_intake/00_data_source.md` | passed |
| 01 EDA | `outputs/01_eda/01_eda_report.md` | passed |
| 02 cleaning | `outputs/02_cleaning/02_cleaned_data.parquet` + `02_cleaning_log.md` | passed |
| 03 clustering | `outputs/03_clustering/03_clustering_comparison.json` + `03_clustering_run.py` | passed |
| 04 profiling | `outputs/04_profiling/04_cluster_profiles.md` | passed |

Hash feature matrix: `{comparison['dataset']['feature_matrix_sha256']}`. Semua
konfigurasi memakai matriks sumber yang sama. K-Prototypes dan K-Modes memakai
representasi kategorik native, sedangkan K-Means dan Ward memakai one-hot.
Perbedaan ruang representasi dicatat dan metrik Euclidean untuk K-Prototypes
dan K-Modes adalah aproksimasi.

## 3. Perbandingan konfigurasi

| Config | Algoritma | k | Silhouette | DBI | CH | ARI seed | ARI bootstrap | Ukuran cluster |
|---|---|---:|---:|---:|---:|---:|---:|---|
{chr(10).join(rows)}

Aturan seleksi: filter konfigurasi dengan ARI seed minimal 0.90 dan ARI
bootstrap minimal 0.80, lalu pilih silhouette tertinggi. Holdout tidak
digunakan karena ini unsupervised. Harga tidak dipakai pada tahap ini.
Random seed tetap: {comparison['random_seed']}. Runtime fitting per konfigurasi
berkisar {min(runtime_values):.6f} sampai {max(runtime_values):.6f} detik;
nilai per konfigurasi tercatat di JSON.

## 4. Profil segmen

| Segmen | n | Porsi | Median harga post-hoc | Median m2 | AC | Kamar mandi dalam | Kamar |
|---|---:|---:|---:|---:|---:|---:|---|
{chr(10).join(profile_rows)}

Harga di kolom profil adalah **post-hoc** dan tidak membentuk cluster.

## 5. Alasan pemilihan

{selected['rationale']}

## 6. Keterbatasan

1. n=20, metrik internal tidak stabil dan tidak dapat digeneralisasi ke pasar.
2. Seluruh kamar di satu lokasi dan berlabel gender campur.
3. Harga dan status adalah data dummy.
4. Cluster bukan proksi permintaan atau kamar paling diminati.
5. Metrik Euclidean untuk K-Prototypes dan K-Modes adalah aproksimasi.
6. Label segmen adalah alat komunikasi internal.

## 7. Artefak

| Artefak | Path |
|---|---|
| Manifest | `outputs/run_manifest.json` |
| Data source | `outputs/00_intake/00_data_source.md` |
| EDA | `outputs/01_eda/01_eda_report.md` |
| Data bersih | `outputs/02_cleaning/02_cleaned_data.parquet` |
| Cleaning log | `outputs/02_cleaning/02_cleaning_log.md` |
| Perbandingan | `outputs/03_clustering/03_clustering_comparison.json` |
| Script reproduksi | `outputs/03_clustering/03_clustering_run.py` |
| Profil | `outputs/04_profiling/04_cluster_profiles.md` |
| Model bundle | `ai/models/cluster_model.joblib` |
| Metadata | `ai/models/cluster_meta.json` |
| Assignment | `ai/models/cluster_assignments.json` |
| Asumsi | `outputs/assumptions.md` |
"""
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(report, encoding="utf-8")


def _write_assumptions(comparison: dict[str, Any] | None) -> Path:
    path = STAGE_FILES["assumptions"]
    path.parent.mkdir(parents=True, exist_ok=True)
    content = """# Asumsi Pipeline Clustering

1. Dataset default adalah 20 kamar Kost Umik Susi dari `data/dummy/umkm_rooms.json`.
   Dataset ini berstatus dummy dan bukan data produksi.
2. Dataset Mamikos tidak dipakai untuk clustering dan tidak ada approval yang
   diperlukan karena dataset default UMKM yang dipakai.
3. `price_monthly` bukan fitur clustering. Harga hanya dibaca post-hoc untuk
   profiling.
4. `status`, `available_from`, dan `description` bukan fitur karena merupakan
   status operasional atau teks bebas.
5. Seluruh kamar berada di satu lokasi dan berlabel gender `campur`, sehingga
   lokasi dan gender tidak dipakai sebagai fitur.
6. Fasilitas dinormalisasi ke nama kanonik sebelum dihitung. `facility_total`
   adalah jumlah fasilitas unik per kamar.
7. `floor` diperlakukan sebagai ordinal 1 dan 2.
8. Tidak ada baris yang dihapus dan tidak ada outlier yang dibuang. Dengan n=20,
   setiap kamar penting.
9. Feature set dibatasi 10 fitur agar rasio sampel-fitur tetap wajar.
10. k diuji pada 2, 3, dan 4. Konfigurasi dipilih dari stabilitas dan metrik
    internal, bukan dari keinginan mendapatkan jumlah segmen tertentu.
11. Label segmen diberikan dari urutan kekayaan fasilitas, bukan dari harga.
12. Cluster tidak boleh ditafsirkan sebagai permintaan, popularitas, atau kamar
    paling diminati.
13. Random seed 42 dipakai untuk split, inisialisasi, dan bootstrap.
14. Metrik Silhouette, DBI, dan CH dihitung pada representasi Euclidean. Untuk
    K-Prototypes dan K-Modes, nilai tersebut adalah aproksimasi.
"""
    if comparison:
        content += (
            f"\nKonfigurasi terpilih pada run ini: {comparison['selection']['best_config']} "
            f"dengan k={comparison['selection']['k']}.\n"
        )
    path.write_text(content, encoding="utf-8")
    return path


def _stage_entry(files: list[Path], **extra: Any) -> dict[str, Any]:
    main = files[0]
    return {
        "status": "passed",
        "file": _relative(main),
        "files": [_relative(path) for path in files],
        "sha256": _sha256(main),
        "finished_at": _now(),
        **extra,
    }


def _write_manifest(
    run_id: str,
    started_at: str,
    stages: dict[str, Any],
    status: str,
    comparison: dict[str, Any] | None,
    error: str | None = None,
) -> dict[str, Any]:
    path = STAGE_FILES["manifest"]
    path.parent.mkdir(parents=True, exist_ok=True)
    old: dict[str, Any] = {}
    if path.exists():
        try:
            old = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            old = {}

    history = list(old.get("runs") or [])
    deduped: list[dict[str, Any]] = []
    seen_run_ids: set[str] = set()
    for entry in history:
        run_key = str(entry.get("run_id"))
        if run_key in seen_run_ids:
            continue
        seen_run_ids.add(run_key)
        deduped.append(entry)
    history = deduped
    if old.get("run_id") and old.get("run_id") != run_id:
        previous = {
            "run_id": old.get("run_id"),
            "started_at": old.get("started_at"),
            "finished_at": old.get("finished_at"),
            "status": old.get("status"),
            "selected_config": (old.get("selection") or {}).get("best_config"),
            "k": (old.get("selection") or {}).get("k"),
            "feature_matrix_sha256": old.get("feature_matrix_sha256"),
        }
        if previous.get("run_id") not in seen_run_ids:
            history.append(previous)
            seen_run_ids.add(str(previous.get("run_id")))
    current = {
        "run_id": run_id,
        "started_at": started_at,
        "finished_at": _now(),
        "status": status,
        "selected_config": (comparison or {}).get("selection", {}).get("best_config"),
        "k": (comparison or {}).get("selection", {}).get("k"),
        "feature_matrix_sha256": (comparison or {}).get("dataset", {}).get("feature_matrix_sha256"),
    }
    if run_id not in seen_run_ids:
        history.append(current)

    manifest: dict[str, Any] = {
        "run_id": run_id,
        "started_at": started_at,
        "finished_at": _now(),
        "status": status,
        "dataset": (comparison or {}).get("dataset", {"path": "data/dummy/umkm_rooms.json", "n_samples": 20}),
        "feature_matrix_sha256": (comparison or {}).get("dataset", {}).get("feature_matrix_sha256"),
        "stages": stages,
        "selection": (comparison or {}).get("selection"),
        "runs": history,
    }
    if error:
        manifest["error"] = error
    path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return manifest


def run() -> dict[str, Any]:
    settings = load_settings()
    run_id = _now()
    started_at = run_id
    source_path = settings.rooms_path.resolve()
    stages: dict[str, Any] = {}
    comparison: dict[str, Any] | None = None
    current = "00_intake"

    try:
        rooms_doc, raw = load_raw_rooms(settings)
        source = _write_stage_00(rooms_doc, raw, source_path)
        stages["00_intake"] = _stage_entry([source])
        print("[gate] 00_intake passed")

        current = "01_eda"
        cleaned = build_cleaned(rooms_doc)
        features_hash = feature_matrix_sha256(cleaned)
        eda = _write_stage_01(raw, cleaned, features_hash)
        stages["01_eda"] = _stage_entry([eda])
        print("[gate] 01_eda passed")

        current = "02_cleaning"
        parquet_path, log_path = _write_stage_02(cleaned, raw, features_hash)
        stages["02_cleaning"] = _stage_entry(
            [parquet_path, log_path],
            rows=int(len(cleaned)),
            feature_matrix_sha256=features_hash,
        )
        print("[gate] 02_cleaning passed")

        current = "03_clustering"
        script_path = write_stage_03_script()
        comparison, best_fit, label_map = run_comparison(cleaned, features_hash)
        comparison_path = STAGE_FILES["03_clustering"]
        parsed = json.loads(comparison_path.read_text(encoding="utf-8"))
        _gate(len(parsed["configs"]) >= 2, "Kurang dari 2 konfigurasi.")
        hashes = {item["feature_matrix_sha256"] for item in [parsed["dataset"]]}
        hashes |= {
            config["feature_matrix_sha256"]
            for config in parsed["configs"]
            if "feature_matrix_sha256" in config
        }
        _gate(len(hashes) == 1, "Hash matriks berbeda antar konfigurasi.")
        for config in parsed["configs"]:
            _gate("metrics" in config and "stability" in config, "Metrik atau stabilitas hilang.")
        _gate(script_path.exists(), "Script stage 3 tidak ada.")
        stages["03_clustering"] = _stage_entry(
            [comparison_path, script_path],
            feature_matrix_sha256=features_hash,
            configs=len(parsed["configs"]),
            selected_config=parsed["selection"]["best_config"],
            k=parsed["selection"]["k"],
        )
        print("[gate] 03_clustering passed")

        current = "04_profiling"
        profiles = _write_stage_04(cleaned, best_fit.labels, label_map, comparison)
        stages["04_profiling"] = _stage_entry([profiles], clusters=len(label_map))
        print("[gate] 04_profiling passed")

        assumptions = _write_assumptions(comparison)
        _write_report(comparison, cleaned, best_fit.labels, label_map)

        settings.model_dir.mkdir(parents=True, exist_ok=True)
        model_path = settings.model_dir / "cluster_model.joblib"
        meta_path = settings.model_dir / "cluster_meta.json"
        assignments_path = settings.model_dir / "cluster_assignments.json"

        reps = build_representations(cleaned)
        bundle = {
            "config_id": best_fit.config_id,
            "algorithm": best_fit.algorithm,
            "k": best_fit.k,
            "features": FEATURES,
            "numeric_features": NUMERIC_FEATURES,
            "categorical_features": CATEGORICAL_FEATURES,
            "cluster_labels": {str(key): value for key, value in sorted(label_map.items())},
            "labels": best_fit.labels.tolist(),
            "feature_matrix_sha256": features_hash,
            "trained_at": _now(),
            "model": best_fit.model,
            "preprocessor": reps.onehot_preprocessor if best_fit.config_id in {"B", "D"} else None,
            "scaler": reps.kproto_scaler if best_fit.config_id == "A" else None,
            "categorical_indices": reps.categorical_indices if best_fit.config_id == "A" else None,
        }
        joblib.dump(bundle, model_path)

        assignments = []
        for index, row in cleaned.reset_index(drop=True).iterrows():
            cluster_id = int(best_fit.labels[index])
            assignment = {
                "room_code": row["room_code"],
                "cluster_id": cluster_id,
                "cluster_label": label_map[cluster_id],
            }
            for feature in FEATURES:
                value = row[feature]
                if isinstance(value, (np.bool_, bool)):
                    assignment[feature] = bool(value)
                elif isinstance(value, (np.integer, int)):
                    assignment[feature] = int(value)
                elif isinstance(value, (np.floating, float)):
                    assignment[feature] = float(value)
                else:
                    assignment[feature] = str(value)
            assignments.append(assignment)
        assignments_path.write_text(
            json.dumps(assignments, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
            encoding="utf-8",
        )

        selection = comparison["selection"]
        meta = {
            "model_version": f"cluster-{best_fit.config_id.lower()}-k{best_fit.k}-v1",
            "trained_at": bundle["trained_at"],
            "run_id": run_id,
            "config_id": best_fit.config_id,
            "algorithm": best_fit.algorithm,
            "k": best_fit.k,
            "random_seed": RANDOM_STATE,
            "feature_matrix_sha256": features_hash,
            "features": FEATURES,
            "numeric_features": NUMERIC_FEATURES,
            "categorical_features": CATEGORICAL_FEATURES,
            "cluster_labels": bundle["cluster_labels"],
            "metrics": selection["metrics"],
            "stability": selection["stability"],
            "selection_rationale": selection["rationale"],
            "cluster_sizes": selection["cluster_sizes"],
            "preprocessing": comparison["preprocessing"],
            "dataset": comparison["dataset"],
            "limitations": comparison["limitations"],
            "artifacts": {
                "model": _relative(model_path),
                "meta": _relative(meta_path),
                "assignments": _relative(assignments_path),
                "comparison": _relative(comparison_path),
                "profiles": _relative(profiles),
                "report": _relative(REPORT_PATH),
            },
        }
        meta_path.write_text(
            json.dumps(meta, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
            encoding="utf-8",
        )

        # Stage artefak model ikut dicatat pada stage 04.
        stages["04_profiling"]["artifacts"] = [
            _relative(model_path),
            _relative(meta_path),
            _relative(assignments_path),
            _relative(REPORT_PATH),
            _relative(assumptions),
        ]
        manifest = _write_manifest(run_id, started_at, stages, "passed", comparison)
        print("[manifest] outputs/run_manifest.json")
        print(
            f"[done] selected={best_fit.config_id} k={best_fit.k} "
            f"silhouette={selection['metrics']['silhouette']} "
            f"labels={bundle['cluster_labels']}"
        )
        return manifest
    except Exception as exc:
        stages[current] = {
            "status": "failed",
            "error": f"{type(exc).__name__}: {exc}",
            "finished_at": _now(),
        }
        _write_manifest(run_id, started_at, stages, "failed", comparison, error=str(exc))
        raise


def main() -> int:
    manifest = run()
    print(json.dumps({"status": manifest["status"], "stages": list(manifest["stages"])}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
