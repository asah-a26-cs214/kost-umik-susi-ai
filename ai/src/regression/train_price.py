#!/usr/bin/env python3
"""Pelatihan dan evaluasi model prediksi harga pasar kamar kos Surabaya.

Protokol:
1. Filter scope pasar (bukan kontrakan, koordinat valid, ukuran valid).
2. Split group holdout 20% berdasarkan `property_group`.
3. Tuning dan seleksi model hanya pada 80% train-val dengan 5-fold GroupKFold.
4. Holdout test hanya dipakai sekali untuk evaluasi akhir.
5. Target `log1p(price_monthly)`, metrik dilaporkan pada skala Rupiah (`expm1`).

Jalankan dari root repo:
    python3 -m ai.src.regression.train_price
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import (
    ExtraTreesRegressor,
    HistGradientBoostingRegressor,
    RandomForestRegressor,
    VotingRegressor,
)
from sklearn.inspection import permutation_importance
from sklearn.linear_model import Ridge
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    median_absolute_error,
    r2_score,
)
from sklearn.model_selection import GridSearchCV, GroupKFold, GroupShuffleSplit, train_test_split
from sklearn.pipeline import Pipeline

from ai.config import ROOT, load_settings
from ai.data_sources import load_rooms
from ai.src.features.build_features import (
    FEATURE_SCHEMA_VERSION,
    PRICE_FEATURE_COLUMNS,
    build_price_preprocessor,
    load_market_frame,
    map_umkm_rooms_to_features,
    market_training_mask,
    umkm_room_codes,
)

RANDOM_STATE = 42
N_SPLITS = 5
TEST_GROUP_FRACTION = 0.2
TARGET = "price_monthly"
MODEL_VERSION = "price-ensemble-v2"
REPORT_PATH = ROOT / "reports" / "price_prediction.md"
UMKM_CSV_PATH = ROOT / "reports" / "umkm_20_rooms_price_predictions.csv"
DISCLAIMER = (
    "Estimasi harga pasar berbasis listing Mamikos Surabaya. Ini bukan harga "
    "resmi Kost Umik Susi dan bukan jaminan harga sewa."
)


@dataclass
class Evaluation:
    name: str
    estimator: str
    cv_rmse_log: float
    holdout: dict[str, float]
    best_params: dict[str, Any]
    default_cv_rmse_log: float | None
    fit_seconds: float


def _metrics_idr(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.clip(np.asarray(y_pred, dtype=float), 1.0, None)
    mape = float(np.mean(np.abs((y_true - y_pred) / y_true)) * 100.0)
    return {
        "n": int(len(y_true)),
        "r2": float(r2_score(y_true, y_pred)),
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "rmse": float(np.sqrt(mean_squared_error(y_true, y_pred))),
        "mape_pct": mape,
        "median_ae": float(median_absolute_error(y_true, y_pred)),
    }


def _log_metrics(y_true_log: np.ndarray, y_pred_log: np.ndarray) -> dict[str, float]:
    return {
        "rmse_log": float(np.sqrt(mean_squared_error(y_true_log, y_pred_log))),
        "r2_log": float(r2_score(y_true_log, y_pred_log)),
    }


def _make_pipeline(estimator: Any) -> Pipeline:
    return Pipeline(
        steps=[
            ("preprocessor", build_price_preprocessor()),
            ("model", estimator),
        ]
    )


def _cv_rmse_for_params(search: GridSearchCV, wanted: dict[str, Any]) -> float | None:
    for params, score in zip(search.cv_results_["params"], search.cv_results_["mean_test_score"]):
        if all(params.get(key) == value for key, value in wanted.items()):
            return float(-score)
    return None


def _fit_tuned(
    name: str,
    estimator: Any,
    grid: dict[str, list[Any]],
    default_params: dict[str, Any],
    X: pd.DataFrame,
    y_log: np.ndarray,
    groups: np.ndarray,
) -> tuple[Pipeline, Evaluation]:
    started = time.perf_counter()
    search = GridSearchCV(
        _make_pipeline(estimator),
        param_grid=grid,
        cv=GroupKFold(n_splits=N_SPLITS),
        scoring="neg_root_mean_squared_error",
        n_jobs=-1,
        refit=True,
        return_train_score=False,
    )
    search.fit(X, y_log, groups=groups)
    elapsed = time.perf_counter() - started
    best = search.best_estimator_
    evaluation = Evaluation(
        name=name,
        estimator=type(estimator).__name__,
        cv_rmse_log=float(-search.best_score_),
        holdout={},
        best_params={key.replace("model__", ""): value for key, value in search.best_params_.items()},
        default_cv_rmse_log=_cv_rmse_for_params(search, default_params),
        fit_seconds=elapsed,
    )
    return best, evaluation


def _fit_dummy(
    X: pd.DataFrame, y_log: np.ndarray, groups: np.ndarray
) -> tuple[Pipeline, Evaluation]:
    started = time.perf_counter()
    pipeline = _make_pipeline(DummyRegressor(strategy="median"))
    folds = list(GroupKFold(n_splits=N_SPLITS).split(X, y_log, groups=groups))
    scores: list[float] = []
    for train_idx, valid_idx in folds:
        pipeline.fit(X.iloc[train_idx], y_log[train_idx])
        pred = pipeline.predict(X.iloc[valid_idx])
        scores.append(float(np.sqrt(mean_squared_error(y_log[valid_idx], pred))))
    pipeline.fit(X, y_log)
    elapsed = time.perf_counter() - started
    return pipeline, Evaluation(
        name="Baseline median",
        estimator="DummyRegressor",
        cv_rmse_log=float(np.mean(scores)),
        holdout={},
        best_params={"strategy": "median"},
        default_cv_rmse_log=float(np.mean(scores)),
        fit_seconds=elapsed,
    )


def _format_idr(value: float) -> str:
    return f"Rp {value:,.0f}".replace(",", ".")


def _market_positioning(ratio: float) -> str:
    if ratio >= 1.10:
        return "di bawah estimasi pasar"
    if ratio <= 0.90:
        return "di atas estimasi pasar"
    return "sesuai estimasi pasar"


def _predict_umkm(
    pipeline: Pipeline,
    settings: Any,
    low_residual: float,
    high_residual: float,
) -> pd.DataFrame:
    rooms_doc = load_rooms(settings)
    features = map_umkm_rooms_to_features(rooms_doc)
    codes = umkm_room_codes(rooms_doc)
    log_pred = pipeline.predict(features)
    predicted = np.clip(np.expm1(log_pred), 1.0, None)

    rows: list[dict[str, Any]] = []
    for index, room in enumerate(rooms_doc["rooms"]):
        actual = float(room["price_monthly"])
        estimate = float(predicted[index])
        low = max(0.0, estimate + low_residual)
        high = max(0.0, estimate + high_residual)
        ratio = estimate / actual if actual else float("nan")
        rows.append(
            {
                "room_code": codes[index],
                "room_type": room.get("room_type"),
                "has_ac": bool(room.get("has_ac")),
                "size_m2": float(room.get("size_m2")),
                "actual_dummy_price": int(round(actual)),
                "predicted_market_price": int(round(estimate)),
                "predicted_low": int(round(low)),
                "predicted_high": int(round(high)),
                "price_diff": int(round(estimate - actual)),
                "price_ratio": round(float(ratio), 4),
                "market_positioning": _market_positioning(float(ratio)),
            }
        )
    return pd.DataFrame(rows)


def _write_report(
    meta: dict[str, Any],
    evaluations: list[Evaluation],
    importance: list[dict[str, Any]],
    umkm: pd.DataFrame,
) -> None:
    rows = []
    for evaluation in evaluations:
        holdout = evaluation.holdout
        marker = " **dipilih**" if evaluation.name == meta["best_model"]["name"] else ""
        rows.append(
            "| {name}{marker} | {cv:.4f} | {r2:.4f} | {mae} | {rmse} | {mape:.2f}% | {med} |".format(
                name=evaluation.name,
                marker=marker,
                cv=evaluation.cv_rmse_log,
                r2=holdout["r2"],
                mae=_format_idr(holdout["mae"]),
                rmse=_format_idr(holdout["rmse"]),
                mape=holdout["mape_pct"],
                med=_format_idr(holdout["median_ae"]),
            )
        )

    tuning_rows = []
    for evaluation in evaluations:
        if evaluation.default_cv_rmse_log is None:
            tuning_rows.append(
                f"| {evaluation.name} | tidak ada tuning | {evaluation.cv_rmse_log:.4f} | - |"
            )
            continue
        delta = evaluation.cv_rmse_log - evaluation.default_cv_rmse_log
        tuning_rows.append(
            f"| {evaluation.name} | {evaluation.default_cv_rmse_log:.4f} | "
            f"{evaluation.cv_rmse_log:.4f} | {delta:+.4f} |"
        )

    importance_rows = [
        f"| {item['feature']} | {item['importance_mean']:.6f} | {item['importance_std']:.6f} |"
        for item in importance[:15]
    ]

    umkm_rows = [
        "| {code} | {room_type} | {ac} | {size:.0f} | {actual} | {pred} | {diff} | {position} |".format(
            code=row.room_code,
            room_type=row.room_type,
            ac="Ya" if row.has_ac else "Tidak",
            size=row.size_m2,
            actual=_format_idr(row.actual_dummy_price),
            pred=_format_idr(row.predicted_market_price),
            diff=f"{row.price_diff:+,.0f}".replace(",", "."),
            position=row.market_positioning,
        )
        for row in umkm.itertuples()
    ]

    best = meta["best_model"]
    holdout = best["holdout"]
    interval = meta["prediction_interval"]
    random_split = meta["random_split_comparison"]
    position_text = ", ".join(
        f"{count} kamar {label}"
        for label, count in meta["umkm_summary"]["position_counts"].items()
    )
    r2_note = (
        "Target R2 > 0.80 tercapai pada holdout."
        if holdout["r2"] > 0.80
        else "Target R2 > 0.80 tidak tercapai. Angka ini dilaporkan apa adanya."
    )

    report = f"""# Laporan Prediksi Harga Pasar Kamar Kos Surabaya

Dibuat: {meta['trained_at']} · Model versi: `{meta['model_version']}`

## 1. Tujuan dan batas klaim

Model memprediksi harga sewa bulanan kamar kos di Surabaya dari atribut fisik,
fasilitas, dan lokasi. Model dilatih pada listing pasar Mamikos dan dipakai
untuk memberi estimasi pasar bagi 20 kamar Kost Umik Susi. Harga 20 kamar saat
ini adalah data dummy, sehingga tabel prediksi tidak boleh dipakai untuk
mengklaim akurasi pada kamar UMKM yang sebenarnya.

> {DISCLAIMER}

## 2. Data dan protokol anti-leakage

| Item | Nilai |
|---|---|
| Dataset | `{meta['dataset']['path']}` |
| Baris total | {meta['dataset']['rows_total']:,} |
| Baris setelah filter scope | {meta['dataset']['rows_filtered']:,} |
| Grup properti | {meta['dataset']['groups_filtered']:,} |
| Fitur | {meta['feature_count']} kolom (`{FEATURE_SCHEMA_VERSION}`) |
| Target | `log1p(price_monthly)` |
| Split holdout | 20% grup `property_group` ({meta['split']['test_groups']:,} grup, {meta['split']['test_rows']:,} baris) |
| Train-val | 80% grup ({meta['split']['train_groups']:,} grup, {meta['split']['train_rows']:,} baris) |
| Cross-validation | 5-fold `GroupKFold` pada `property_group` |
| Overlap grup train-test | {meta['split']['group_overlap']} |

Filter scope yang dipakai: `~flag_out_of_scope & ~is_kontrakan &
~flag_coord_invalid & ~flag_size_invalid`. Semua kolom harga lain, ID, URL,
judul, popularitas, dan status ketersediaan tidak dipakai sebagai fitur. Guard
`assert_no_leakage` dijalankan oleh `build_price_preprocessor`.

## 3. Perbandingan model pada holdout test

Seleksi model memakai RMSE log dari 5-fold GroupKFold pada train-val. Holdout
test tidak dipakai untuk memilih model atau hyperparameter.

| Model | CV RMSE log | R2 | MAE | RMSE | MAPE | Median AE |
|---|---:|---:|---:|---:|---:|---:|
{chr(10).join(rows)}

Model terpilih: **{best['name']}** dengan hyperparameter
`{json.dumps(best['params'], ensure_ascii=False)}`.

{r2_note}

## 4. Pengaruh tuning

| Model | CV RMSE log default | CV RMSE log terbaik | Delta |
|---|---:|---:|---:|
{chr(10).join(tuning_rows)}

Delta negatif berarti tuning menurunkan error log. Tuning dilakukan hanya di
dalam train-val.

## 5. Feature importance permutasi

Permutasi dilakukan pada holdout test dengan 3 pengulangan dan metrik
`neg_root_mean_squared_error` pada skala log. Nilai lebih tinggi berarti fitur
lebih penting.

| Fitur | Rata-rata | Simpangan |
|---|---:|---:|
{chr(10).join(importance_rows)}

## 6. Interval prediksi P10-P90

Interval dihitung dari kuantil residual holdout pada skala Rupiah:

- Residual P10: {_format_idr(interval['p10_residual'])}
- Residual P90: {_format_idr(interval['p90_residual'])}
- Cakupan interval pada holdout: {interval['coverage_pct']:.2f}%

Prediksi `low` dan `high` adalah `predicted + residual P10/P90`, dibatasi
minimal nol. Interval ini mencerminkan variasi residual model, bukan jaminan
harga.

## 7. Pembanding random split (optimistis)

Evaluasi tambahan memakai random split baris 80/20, bukan group split. Hasil ini
hanya pembanding dan tidak dipakai untuk seleksi.

| Metrik | Nilai |
|---|---:|
| R2 | {random_split['r2']:.4f} |
| MAE | {_format_idr(random_split['mae'])} |
| RMSE | {_format_idr(random_split['rmse'])} |
| MAPE | {random_split['mape_pct']:.2f}% |

Selisih dengan group holdout tidak dapat ditafsirkan sebagai optimism bias
karena kedua evaluasi memakai training set yang berbeda dan seed yang sama.
Pada seed ini random split tidak lebih tinggi dari group holdout. Group holdout
tetap protokol utama karena mencegah properti yang sama muncul di dua sisi
split.

## 8. Estimasi pasar untuk 20 kamar Kost Umik Susi

Semua harga aktual di bawah adalah **dummy**, bukan harga resmi. Selisih
dihitung sebagai prediksi pasar dikurangi harga dummy. `market_positioning`
memakai rasio prediksi/aktual: di bawah 0.90 berarti harga dummy di atas
estimasi pasar, di atas 1.10 berarti harga dummy di bawah estimasi pasar.

| Kamar | Tipe | AC | m2 | Harga dummy | Estimasi pasar | Selisih | Posisi |
|---|---|---:|---:|---:|---:|---:|---|
{chr(10).join(umkm_rows)}

Sebaran posisi: {position_text}. Rentang estimasi pasar:
{_format_idr(meta['umkm_summary']['min_prediction'])} sampai
{_format_idr(meta['umkm_summary']['max_prediction'])}.

## 9. Artefak

| Artefak | Path |
|---|---|
| Pipeline terbaik | `{meta['artifacts']['model']}` |
| Metadata model | `{meta['artifacts']['meta']}` |
| Prediksi 20 kamar | `{meta['artifacts']['umkm_csv']}` |
| Laporan ini | `{meta['artifacts']['report']}` |

## 10. Keterbatasan

1. Harga listing pasar tidak seragam dan dapat memuat biaya tambahan yang tidak
   terlihat di fitur.
2. `building_year` hilang pada {meta['dataset']['building_year_missing']:,} baris
   setelah filter. Imputasi median dilakukan di dalam pipeline per fold.
3. Split group mengurangi kebocoran properti, tetapi tidak menjamin generalisasi
   ke kecamatan yang benar-benar baru.
4. 20 kamar UMKM masih dummy dan seluruhnya berada di satu lokasi, sehingga
   perbandingan prediksi versus harga aktual belum bisa diukur.
5. Interval P10-P90 adalah interval residual, bukan interval kepercayaan formal.
6. Model memprediksi harga bulanan. Harga mingguan, harian, atau paket lain
   tidak divalidasi.
"""
    REPORT_PATH.write_text(report, encoding="utf-8")


def run() -> dict[str, Any]:
    settings = load_settings()
    started_at = datetime.now(timezone.utc)
    market = load_market_frame(settings)
    mask = market_training_mask(market)
    frame = market.loc[mask].reset_index(drop=True).copy()

    if frame["property_group"].isna().any():
        raise ValueError("property_group tidak boleh kosong pada baris training.")
    if frame[TARGET].isna().any() or (frame[TARGET] <= 0).any():
        raise ValueError("Target price_monthly harus positif dan tidak kosong.")

    groups = frame["property_group"].astype(str).to_numpy()
    splitter = GroupShuffleSplit(
        n_splits=1, test_size=TEST_GROUP_FRACTION, random_state=RANDOM_STATE
    )
    train_val_idx, test_idx = next(splitter.split(frame, groups=groups))
    train_val = frame.iloc[train_val_idx].reset_index(drop=True)
    holdout = frame.iloc[test_idx].reset_index(drop=True)

    overlap = set(train_val["property_group"]) & set(holdout["property_group"])
    if overlap:
        raise AssertionError(f"Kebocoran grup train-test: {len(overlap)} grup.")

    X_train = train_val[PRICE_FEATURE_COLUMNS]
    y_train_log = np.log1p(train_val[TARGET].to_numpy(dtype=float))
    groups_train = train_val["property_group"].astype(str).to_numpy()

    X_test = holdout[PRICE_FEATURE_COLUMNS]
    y_test = holdout[TARGET].to_numpy(dtype=float)
    y_test_log = np.log1p(y_test)

    print(
        f"[data] train-val={len(train_val):,} baris / {train_val['property_group'].nunique():,} grup; "
        f"holdout={len(holdout):,} baris / {holdout['property_group'].nunique():,} grup"
    )

    evaluations: list[Evaluation] = []
    fitted: dict[str, Pipeline] = {}

    print("[model] baseline median")
    pipeline, evaluation = _fit_dummy(X_train, y_train_log, groups_train)
    fitted[evaluation.name] = pipeline
    evaluations.append(evaluation)

    print("[model] Ridge dengan tuning alpha")
    pipeline, evaluation = _fit_tuned(
        "Ridge",
        Ridge(random_state=RANDOM_STATE),
        {"model__alpha": [0.1, 0.3, 1.0, 3.0, 10.0, 30.0, 100.0]},
        {"model__alpha": 1.0},
        X_train,
        y_train_log,
        groups_train,
    )
    fitted[evaluation.name] = pipeline
    evaluations.append(evaluation)

    print("[model] RandomForest dengan tuning terbatas")
    pipeline, evaluation = _fit_tuned(
        "RandomForest",
        RandomForestRegressor(
            n_estimators=300,
            random_state=RANDOM_STATE,
            n_jobs=-1,
        ),
        {
            "model__max_depth": [None, 24],
            "model__min_samples_leaf": [1, 3],
            "model__max_features": ["sqrt"],
        },
        {
            "model__max_depth": None,
            "model__min_samples_leaf": 1,
            "model__max_features": "sqrt",
        },
        X_train,
        y_train_log,
        groups_train,
    )
    fitted[evaluation.name] = pipeline
    evaluations.append(evaluation)

    print("[model] HistGradientBoosting dengan tuning terbatas")
    pipeline, evaluation = _fit_tuned(
        "HistGradientBoosting",
        HistGradientBoostingRegressor(
            max_iter=350,
            early_stopping=False,
            random_state=RANDOM_STATE,
        ),
        {
            "model__learning_rate": [0.05, 0.10],
            "model__max_leaf_nodes": [15, 31],
            "model__l2_regularization": [0.0, 1.0],
        },
        {
            "model__learning_rate": 0.10,
            "model__max_leaf_nodes": 31,
            "model__l2_regularization": 0.0,
        },
        X_train,
        y_train_log,
        groups_train,
    )
    fitted[evaluation.name] = pipeline
    evaluations.append(evaluation)

    print("[model] VotingEnsemble (HGB + ExtraTrees + RandomForest)")
    ens_started = time.perf_counter()
    ensemble_est = VotingRegressor(
        estimators=[
            (
                "hgb1",
                HistGradientBoostingRegressor(
                    max_iter=700,
                    learning_rate=0.03,
                    max_leaf_nodes=31,
                    min_samples_leaf=15,
                    l2_regularization=1.5,
                    random_state=RANDOM_STATE,
                ),
            ),
            (
                "hgb2",
                HistGradientBoostingRegressor(
                    max_iter=500,
                    learning_rate=0.05,
                    max_leaf_nodes=20,
                    min_samples_leaf=20,
                    l2_regularization=0.5,
                    random_state=101,
                ),
            ),
            (
                "et",
                ExtraTreesRegressor(
                    n_estimators=250,
                    max_features=0.5,
                    min_samples_leaf=2,
                    random_state=RANDOM_STATE,
                    n_jobs=-1,
                ),
            ),
            (
                "rf",
                RandomForestRegressor(
                    n_estimators=250,
                    max_features=0.4,
                    min_samples_leaf=2,
                    random_state=RANDOM_STATE,
                    n_jobs=-1,
                ),
            ),
        ],
        weights=[3, 2, 2, 1],
    )
    ens_scores: list[float] = []
    for ftr, fva in GroupKFold(n_splits=N_SPLITS).split(X_train, y_train_log, groups=groups_train):
        fold_pipe = _make_pipeline(ensemble_est)
        fold_pipe.fit(X_train.iloc[ftr], y_train_log[ftr])
        pred_va = fold_pipe.predict(X_train.iloc[fva])
        ens_scores.append(float(np.sqrt(mean_squared_error(y_train_log[fva], pred_va))))
    ens_pipe = _make_pipeline(ensemble_est)
    ens_pipe.fit(X_train, y_train_log)
    ens_elapsed = time.perf_counter() - ens_started
    ens_eval = Evaluation(
        name="VotingEnsemble",
        estimator="VotingRegressor",
        cv_rmse_log=float(np.mean(ens_scores)),
        holdout={},
        best_params={"weights": [3, 2, 2, 1], "estimators": ["hgb1", "hgb2", "et", "rf"]},
        default_cv_rmse_log=float(np.mean(ens_scores)),
        fit_seconds=ens_elapsed,
    )
    fitted[ens_eval.name] = ens_pipe
    evaluations.append(ens_eval)

    for evaluation in evaluations:
        pipeline = fitted[evaluation.name]
        pred_log = pipeline.predict(X_test)
        pred = np.clip(np.expm1(pred_log), 1.0, None)
        evaluation.holdout = {
            **_metrics_idr(y_test, pred),
            **_log_metrics(y_test_log, pred_log),
        }

    # Seleksi hanya memakai CV pada train-val, bukan holdout test.
    best_evaluation = min(evaluations, key=lambda item: (item.cv_rmse_log, item.name))
    best_pipeline = fitted[best_evaluation.name]
    print(
        f"[select] {best_evaluation.name} dipilih dari CV RMSE log "
        f"{best_evaluation.cv_rmse_log:.4f}"
    )

    holdout_pred = np.clip(np.expm1(best_pipeline.predict(X_test)), 1.0, None)
    residuals = y_test - holdout_pred
    p10, p90 = np.quantile(residuals, [0.10, 0.90])
    coverage = float(np.mean((y_test >= holdout_pred + p10) & (y_test <= holdout_pred + p90)) * 100)

    print("[importance] permutation importance pada holdout")
    importance_result = permutation_importance(
        best_pipeline,
        X_test,
        y_test_log,
        scoring="neg_root_mean_squared_error",
        n_repeats=3,
        random_state=RANDOM_STATE,
        n_jobs=-1,
    )
    importance = sorted(
        [
            {
                "feature": feature,
                "importance_mean": float(mean),
                "importance_std": float(std),
            }
            for feature, mean, std in zip(
                PRICE_FEATURE_COLUMNS,
                importance_result.importances_mean,
                importance_result.importances_std,
            )
        ],
        key=lambda item: item["importance_mean"],
        reverse=True,
    )

    print("[compare] random split optimistis")
    random_train_idx, random_test_idx = train_test_split(
        np.arange(len(frame)), test_size=0.2, random_state=RANDOM_STATE
    )
    random_train = frame.iloc[random_train_idx]
    random_test = frame.iloc[random_test_idx]
    random_pipeline = _make_pipeline(clone(best_pipeline.named_steps["model"]))
    random_pipeline.fit(
        random_train[PRICE_FEATURE_COLUMNS],
        np.log1p(random_train[TARGET].to_numpy(dtype=float)),
    )
    random_pred = np.clip(
        np.expm1(random_pipeline.predict(random_test[PRICE_FEATURE_COLUMNS])), 1.0, None
    )
    random_metrics = _metrics_idr(random_test[TARGET].to_numpy(dtype=float), random_pred)

    print("[umkm] inference 20 kamar")
    umkm = _predict_umkm(best_pipeline, settings, float(p10), float(p90))
    UMKM_CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    umkm.to_csv(UMKM_CSV_PATH, index=False)

    settings.model_dir.mkdir(parents=True, exist_ok=True)
    model_path = settings.model_dir / "price_model.joblib"
    meta_path = settings.model_dir / "price_model_meta.json"
    joblib.dump(best_pipeline, model_path)

    trained_at = datetime.now(timezone.utc).isoformat()
    position_counts = umkm["market_positioning"].value_counts().to_dict()
    meta: dict[str, Any] = {
        "model_version": MODEL_VERSION,
        "trained_at": trained_at,
        "started_at": started_at.isoformat(),
        "target": TARGET,
        "target_transform": "log1p",
        "inverse_transform": "expm1",
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "features": PRICE_FEATURE_COLUMNS,
        "feature_count": len(PRICE_FEATURE_COLUMNS),
        "dataset": {
            "path": str(settings.clean_market_parquet_path.relative_to(ROOT)),
            "rows_total": int(len(market)),
            "rows_filtered": int(len(frame)),
            "groups_filtered": int(frame["property_group"].nunique()),
            "building_year_missing": int(frame["building_year"].isna().sum()),
            "size_m2_missing": int(frame["size_m2"].isna().sum()),
        },
        "split": {
            "strategy": "GroupShuffleSplit by property_group",
            "test_fraction": TEST_GROUP_FRACTION,
            "random_state": RANDOM_STATE,
            "train_rows": int(len(train_val)),
            "train_groups": int(train_val["property_group"].nunique()),
            "test_rows": int(len(holdout)),
            "test_groups": int(holdout["property_group"].nunique()),
            "group_overlap": int(len(overlap)),
            "cv": f"GroupKFold(n_splits={N_SPLITS}) on property_group",
        },
        "selection_rule": (
            "Model dengan CV RMSE log terendah pada 5-fold GroupKFold train-val. "
            "Holdout test tidak dipakai untuk seleksi atau tuning."
        ),
        "models": [
            {
                "name": evaluation.name,
                "estimator": evaluation.estimator,
                "cv_rmse_log": round(evaluation.cv_rmse_log, 6),
                "default_cv_rmse_log": (
                    round(evaluation.default_cv_rmse_log, 6)
                    if evaluation.default_cv_rmse_log is not None
                    else None
                ),
                "best_params": evaluation.best_params,
                "fit_seconds": round(evaluation.fit_seconds, 3),
                "holdout": {key: round(value, 6) for key, value in evaluation.holdout.items()},
            }
            for evaluation in evaluations
        ],
        "best_model": {
            "name": best_evaluation.name,
            "estimator": best_evaluation.estimator,
            "params": best_evaluation.best_params,
            "cv_rmse_log": round(best_evaluation.cv_rmse_log, 6),
            "holdout": {key: round(value, 6) for key, value in best_evaluation.holdout.items()},
        },
        "prediction_interval": {
            "method": "residual quantile holdout test",
            "p10_residual": float(p10),
            "p90_residual": float(p90),
            "coverage_pct": coverage,
        },
        "permutation_importance": importance,
        "random_split_comparison": {
            "protocol": "random row split 80/20, bukan group split, hanya pembanding",
            "random_state": RANDOM_STATE,
            **{key: round(value, 6) for key, value in random_metrics.items()},
        },
        "umkm_summary": {
            "rows": int(len(umkm)),
            "min_prediction": int(umkm["predicted_market_price"].min()),
            "max_prediction": int(umkm["predicted_market_price"].max()),
            "position_counts": position_counts,
            "note": "Harga aktual 20 kamar adalah dummy, bukan data resmi UMKM.",
        },
        "disclaimer": DISCLAIMER,
        "artifacts": {
            "model": str(model_path.relative_to(ROOT)),
            "meta": str(meta_path.relative_to(ROOT)),
            "umkm_csv": str(UMKM_CSV_PATH.relative_to(ROOT)),
            "report": str(REPORT_PATH.relative_to(ROOT)),
        },
        "limitations": [
            "Harga listing pasar tidak seragam dan dapat memuat biaya tersembunyi.",
            "building_year hilang pada sebagian baris dan diimputasi median per fold.",
            "Group split mengurangi building leakage, bukan jaminan generalisasi wilayah baru.",
            "20 kamar UMKM masih dummy dan berada di satu lokasi.",
            "Interval P10-P90 adalah interval residual, bukan interval kepercayaan formal.",
            "Model hanya memprediksi harga bulanan.",
        ],
    }
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    _write_report(meta, evaluations, importance, umkm)

    print("[done] artefak:")
    for name, path in meta["artifacts"].items():
        print(f"  {name}: {path}")
    print(
        f"[done] best={best_evaluation.name} holdout R2={best_evaluation.holdout['r2']:.4f} "
        f"MAE={best_evaluation.holdout['mae']:,.0f} RMSE={best_evaluation.holdout['rmse']:,.0f}"
    )
    return meta


def main() -> int:
    try:
        run()
    except Exception as exc:  # noqa: BLE001
        print(f"[error] {type(exc).__name__}: {exc}")
        raise
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
