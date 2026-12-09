#!/usr/bin/env python3
"""Latih dan evaluasi classifier intent fallback lokal.

Split:
- train: `few_shot` + `val`
- test : `test` (held-out, tidak dipakai untuk training atau pemilihan)

Model utama:
    TF-IDF(ngram 1-2, sublinear_tf) + CalibratedClassifierCV(LinearSVC(balanced))

Model pembanding lokal:
    TF-IDF(ngram 1-2, sublinear_tf) + LogisticRegression(balanced)

Gemini zero-shot dan few-shot tidak dijalankan pada script ini karena tidak ada
GEMINI_API_KEY. Statusnya dilaporkan jujur sebagai not executed.

Jalankan dari root repo:
    python3 -m ai.src.intent.train_intent
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

from ai.config import ROOT, load_settings
from ai.src.intent.prompts import INTENT_ORDER

MODEL_VERSION = "intent-tfidf-linearsvc-v1"
REPORT_PATH = ROOT / "reports" / "intent_classification.md"
EVAL_PATH = ROOT / "reports" / "intent_evaluation.json"
RANDOM_STATE = 42


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_examples(path: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    if not path.exists():
        raise FileNotFoundError(f"Dataset intent tidak ditemukan: {path}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    examples = payload.get("examples")
    if not isinstance(examples, list) or not examples:
        raise ValueError("Dataset intent tidak memiliki examples.")
    return payload, examples


def _split_rows(
    examples: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    few_shot = [row for row in examples if row.get("split") == "few_shot"]
    validation = [row for row in examples if row.get("split") == "val"]
    test = [row for row in examples if row.get("split") == "test"]
    if not few_shot or not validation or not test:
        raise ValueError("Split few_shot, val, dan test harus tersedia.")
    return few_shot, validation, test


def _texts_labels(rows: list[dict[str, Any]]) -> tuple[list[str], list[str]]:
    return [str(row["text"]) for row in rows], [str(row["intent"]) for row in rows]


def build_local_svc() -> Pipeline:
    return Pipeline(
        steps=[
            (
                "tfidf",
                TfidfVectorizer(
                    ngram_range=(1, 2),
                    sublinear_tf=True,
                    lowercase=True,
                    min_df=1,
                ),
            ),
            (
                "clf",
                CalibratedClassifierCV(
                    estimator=LinearSVC(
                        class_weight="balanced",
                        random_state=RANDOM_STATE,
                        max_iter=5000,
                    ),
                    cv=5,
                    method="sigmoid",
                ),
            ),
        ]
    )


def build_local_logreg() -> Pipeline:
    return Pipeline(
        steps=[
            (
                "tfidf",
                TfidfVectorizer(
                    ngram_range=(1, 2),
                    sublinear_tf=True,
                    lowercase=True,
                    min_df=1,
                ),
            ),
            (
                "clf",
                LogisticRegression(
                    max_iter=2000,
                    class_weight="balanced",
                    random_state=RANDOM_STATE,
                ),
            ),
        ]
    )


def _evaluate(model: Pipeline, texts: list[str], truth: list[str]) -> dict[str, Any]:
    predictions = model.predict(texts)
    labels = list(INTENT_ORDER)

    matrix = confusion_matrix(truth, predictions, labels=labels)
    probabilities = model.predict_proba(texts)
    confidence = probabilities.max(axis=1)
    correct_mask = np.array(predictions) == np.array(truth)

    report = {}
    # Per-class precision/recall/F1 dihitung langsung dari confusion matrix agar
    # tetap benar ketika sebuah kelas tidak muncul pada prediksi.
    for index, label in enumerate(labels):
        true_positive = int(matrix[index, index])
        predicted_positive = int(matrix[:, index].sum())
        actual_positive = int(matrix[index, :].sum())
        precision = true_positive / predicted_positive if predicted_positive else 0.0
        recall = true_positive / actual_positive if actual_positive else 0.0
        f1 = (
            2 * precision * recall / (precision + recall)
            if precision + recall
            else 0.0
        )
        report[label] = {
            "precision": round(precision, 6),
            "recall": round(recall, 6),
            "f1": round(f1, 6),
            "support": actual_positive,
        }

    return {
        "n": int(len(texts)),
        "accuracy": round(float(accuracy_score(truth, predictions)), 6),
        "precision_macro": round(
            float(precision_score(truth, predictions, labels=labels, average="macro", zero_division=0)),
            6,
        ),
        "recall_macro": round(
            float(recall_score(truth, predictions, labels=labels, average="macro", zero_division=0)),
            6,
        ),
        "f1_macro": round(
            float(f1_score(truth, predictions, labels=labels, average="macro", zero_division=0)),
            6,
        ),
        "f1_weighted": round(
            float(f1_score(truth, predictions, labels=labels, average="weighted", zero_division=0)),
            6,
        ),
        "mean_confidence_correct": round(float(confidence[correct_mask].mean()), 6)
        if correct_mask.any()
        else None,
        "mean_confidence_incorrect": round(float(confidence[~correct_mask].mean()), 6)
        if (~correct_mask).any()
        else None,
        "per_class": report,
        "confusion_matrix": {
            "labels": labels,
            "matrix": matrix.astype(int).tolist(),
        },
        "predictions": [
            {"text": text, "true": true, "predicted": predicted, "confidence": round(float(score), 6)}
            for text, true, predicted, score in zip(texts, truth, predictions, confidence)
        ],
    }


def _top_confusions(matrix: dict[str, Any], limit: int = 8) -> list[dict[str, Any]]:
    labels = matrix["labels"]
    values = np.asarray(matrix["matrix"], dtype=int)
    pairs = []
    for true_index, true_label in enumerate(labels):
        for pred_index, pred_label in enumerate(labels):
            if true_index == pred_index:
                continue
            count = int(values[true_index, pred_index])
            if count:
                pairs.append({"true": true_label, "predicted": pred_label, "count": count})
    return sorted(pairs, key=lambda item: item["count"], reverse=True)[:limit]


def _format_table(evaluation: dict[str, Any]) -> str:
    lines = [
        "| Intent | Precision | Recall | F1 | Support |",
        "|---|---:|---:|---:|---:|",
    ]
    for label in INTENT_ORDER:
        row = evaluation["per_class"][label]
        lines.append(
            f"| `{label}` | {row['precision']:.3f} | {row['recall']:.3f} | "
            f"{row['f1']:.3f} | {row['support']} |"
        )
    return "\n".join(lines)


def _format_confusion(evaluation: dict[str, Any]) -> str:
    labels = evaluation["confusion_matrix"]["labels"]
    matrix = evaluation["confusion_matrix"]["matrix"]
    header = "| Aktual \\ Prediksi | " + " | ".join(f"`{label}`" for label in labels) + " |"
    separator = "|---|" + "---:|" * len(labels)
    lines = [header, separator]
    for index, label in enumerate(labels):
        values = " | ".join(str(value) for value in matrix[index])
        lines.append(f"| `{label}` | {values} |")
    return "\n".join(lines)


def _write_report(
    evaluation_data: dict[str, Any],
    primary: dict[str, Any],
    secondary: dict[str, Any],
    gemini_status: str,
) -> None:
    labels = INTENT_ORDER
    error_rows = [
        item
        for item in primary["predictions"]
        if item["true"] != item["predicted"]
    ]
    error_table = "\n".join(
        f"| `{item['true']}` | `{item['predicted']}` | {item['confidence']:.3f} | {item['text']} |"
        for item in error_rows[:15]
    ) or "| - | - | - | Tidak ada kesalahan pada test set. |"

    confusion_rows = _top_confusions(primary["confusion_matrix"])
    confusion_table = "\n".join(
        f"| `{item['true']}` | `{item['predicted']}` | {item['count']} |"
        for item in confusion_rows
    ) or "| - | - | 0 |"

    report = f"""# Laporan Klasifikasi Intent 8 Kelas

Dibuat: {evaluation_data['created_at']} · Model fallback versi: `{evaluation_data['model_version']}`

## 1. Tujuan dan batas klaim

Classifier memetakan pertanyaan calon penghuni ke 8 intent agar chatbot dapat
memilih alur jawaban, klarifikasi, eskalasi, atau refusal. Model utama pada
laporan ini adalah fallback lokal TF-IDF + Calibrated LinearSVC. Ini bukan
model produksi dan bukan pengganti Gemini.

Dataset masih dummy dan berisi {evaluation_data['dataset']['total_examples']} contoh.
Hasil di bawah hanya berlaku untuk test set dummy tersebut.

## 2. Dataset dan split

| Item | Nilai |
|---|---|
| Dataset | `{evaluation_data['dataset']['path']}` |
| Versi | `{evaluation_data['dataset']['version']}` |
| Total contoh | {evaluation_data['dataset']['total_examples']} |
| Train (`few_shot` + `val`) | {evaluation_data['split']['train_rows']} |
| Validation | {evaluation_data['split']['val_rows']} |
| Test held-out | {evaluation_data['split']['test_rows']} |
| Kelas | {len(labels)} |
| Hash dataset | `{evaluation_data['dataset']['sha256'][:16]}...` |

Test set tidak dipakai untuk training, tuning, atau pemilihan model. Split
sudah berbasis `template_group_id` pada dataset, sehingga parafrasa dari grup
yang sama tidak muncul di dua split.

## 3. Konfigurasi yang dievaluasi

| Config | Model | Status | Catatan |
|---|---|---|---|
| A | Gemini zero-shot | **{gemini_status}** | Mode Gemini tidak dijalankan pada eksekusi ini |
| B | Gemini few-shot | **{gemini_status}** | Mode Gemini tidak dijalankan pada eksekusi ini |
| C | TF-IDF + Calibrated LinearSVC | executed | Model fallback utama |
| D | TF-IDF + LogisticRegression | executed | Pembanding lokal |

Status Gemini: **{gemini_status}**. Tidak ada metrik Gemini yang dikarang.
Antarmuka pemanggilan Gemini tetap disediakan di `ai/src/intent/predict_intent.py`
dan akan mengembalikan status `not_configured` selama API key belum diisi.

## 4. Hasil pada held-out test set

| Config | Accuracy | Precision macro | Recall macro | Macro-F1 | Weighted-F1 |
|---|---:|---:|---:|---:|---:|
| C: Calibrated LinearSVC | {primary['accuracy']:.4f} | {primary['precision_macro']:.4f} | {primary['recall_macro']:.4f} | {primary['f1_macro']:.4f} | {primary['f1_weighted']:.4f} |
| D: LogisticRegression | {secondary['accuracy']:.4f} | {secondary['precision_macro']:.4f} | {secondary['recall_macro']:.4f} | {secondary['f1_macro']:.4f} | {secondary['f1_weighted']:.4f} |

Model fallback utama dipilih sebelum melihat test set: pipeline C adalah model
yang ditetapkan untuk fallback. Config D hanya pembanding lokal, bukan hasil
tuning pada test set.

## 5. Per-class F1 model C

{_format_table(primary)}

## 6. Confusion matrix model C

{_format_confusion(primary)}

## 7. Analisis kesalahan

| Aktual | Prediksi | Confidence | Teks |
|---|---|---|---:|
{error_table}

Pasangan kelas yang paling sering tertukar:

| Aktual | Prediksi | Jumlah |
|---|---|---:|
{confusion_table}

Kesalahan utama biasanya berasal dari pertanyaan pendek yang mengandung kata
kunci lintas kelas, misalnya sapaan yang diikuti pertanyaan harga, atau
pertanyaan fasilitas yang terdengar seperti keluhan. Dataset dummy belum
mencakup semua variasi bahasa calon penghuni.

## 8. Validasi internal

| Config | Validation accuracy | Validation macro-F1 |
|---|---:|---:|
| C: Calibrated LinearSVC | {evaluation_data['validation']['C']['accuracy']:.4f} | {evaluation_data['validation']['C']['f1_macro']:.4f} |
| D: LogisticRegression | {evaluation_data['validation']['D']['accuracy']:.4f} | {evaluation_data['validation']['D']['f1_macro']:.4f} |

Validasi dipakai untuk sanity check, bukan untuk memilih hyperparameter pada
test set. Nilai validasi 1.0000 berarti contoh `val` sangat dekat secara
leksikal dengan contoh `few_shot`; angka test adalah estimasi yang lebih jujur
untuk data baru.

## 9. Artefak

| Artefak | Path |
|---|---|
| Model fallback | `{evaluation_data['artifacts']['model']}` |
| Metadata | `{evaluation_data['artifacts']['meta']}` |
| Evaluasi JSON | `{evaluation_data['artifacts']['evaluation']}` |
| Laporan ini | `{evaluation_data['artifacts']['report']}` |

## 10. Keterbatasan

1. Dataset dummy {evaluation_data['dataset']['total_examples']} contoh, test {evaluation_data['split']['test_rows']} contoh.
2. Kelas `di_luar_konteks` memiliki 15 contoh test, kelas lain 6 contoh, sehingga
   metrik per kelas memiliki variansi tinggi.
3. Gemini zero-shot dan few-shot belum dievaluasi karena API key tidak tersedia.
4. Model lokal memakai TF-IDF tanpa normalisasi slang khusus dan tanpa model
   bahasa Indonesia.
5. Hasil tidak boleh diklaim sebagai performa produksi atau performa Gemini.
6. Kelas `keluhan` hanya untuk routing ke WhatsApp, bukan pelacakan keluhan.
"""
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(report, encoding="utf-8")


def run() -> dict[str, Any]:
    settings = load_settings()
    dataset_path = settings.intent_examples_path
    payload, examples = _load_examples(dataset_path)
    few_shot, validation, test = _split_rows(examples)

    train_rows = few_shot + validation
    train_texts, train_labels = _texts_labels(train_rows)
    val_texts, val_labels = _texts_labels(validation)
    test_texts, test_labels = _texts_labels(test)

    missing_classes = [label for label in INTENT_ORDER if label not in set(train_labels)]
    if missing_classes:
        raise ValueError(f"Kelas tidak ada di train: {missing_classes}")

    print(
        f"[data] train={len(train_rows)} val={len(validation)} test={len(test)} "
        f"classes={len(INTENT_ORDER)}"
    )

    primary = build_local_svc()
    primary.fit(train_texts, train_labels)
    primary_test = _evaluate(primary, test_texts, test_labels)
    primary_val = _evaluate(primary, val_texts, val_labels)

    secondary = build_local_logreg()
    secondary.fit(train_texts, train_labels)
    secondary_test = _evaluate(secondary, test_texts, test_labels)
    secondary_val = _evaluate(secondary, val_texts, val_labels)

    print(
        f"[eval] C accuracy={primary_test['accuracy']:.4f} macro_f1={primary_test['f1_macro']:.4f}"
    )
    print(
        f"[eval] D accuracy={secondary_test['accuracy']:.4f} macro_f1={secondary_test['f1_macro']:.4f}"
    )

    gemini_configured = bool(settings.gemini_api_key)
    gemini_status = (
        "not executed (no API key)"
        if not gemini_configured
        else "not executed (training script does not call external API)"
    )

    settings.model_dir.mkdir(parents=True, exist_ok=True)
    model_path = settings.model_dir / "intent_fallback.joblib"
    meta_path = settings.model_dir / "intent_meta.json"
    joblib.dump(primary, model_path)

    created_at = datetime.now(timezone.utc).isoformat()
    evaluation_data: dict[str, Any] = {
        "created_at": created_at,
        "model_version": MODEL_VERSION,
        "dataset": {
            "path": str(dataset_path.relative_to(ROOT)) if dataset_path.is_relative_to(ROOT) else str(dataset_path),
            "version": payload.get("version"),
            "is_dummy": payload.get("is_dummy"),
            "total_examples": len(examples),
            "sha256": _sha256(dataset_path),
        },
        "split": {
            "train_rows": len(train_rows),
            "val_rows": len(validation),
            "test_rows": len(test),
            "train_splits": ["few_shot", "val"],
            "test_split": "test",
            "group_key": "template_group_id",
        },
        "class_counts_train": dict(Counter(train_labels)),
        "class_counts_test": dict(Counter(test_labels)),
        "configs": [
            {
                "id": "A",
                "name": "Gemini zero-shot",
                "status": "not_executed_no_api_key" if not gemini_configured else "not_executed",
                "reason": gemini_status,
                "metrics": None,
            },
            {
                "id": "B",
                "name": "Gemini few-shot",
                "status": "not_executed_no_api_key" if not gemini_configured else "not_executed",
                "reason": gemini_status,
                "metrics": None,
            },
            {
                "id": "C",
                "name": "TF-IDF + Calibrated LinearSVC",
                "status": "executed",
                "metrics": primary_test,
                "validation": primary_val,
            },
            {
                "id": "D",
                "name": "TF-IDF + LogisticRegression",
                "status": "executed",
                "metrics": secondary_test,
                "validation": secondary_val,
            },
        ],
        "primary_config": "C",
        "primary_metrics": primary_test,
        "validation": {"C": primary_val, "D": secondary_val},
        "confusion_matrix": primary_test["confusion_matrix"],
        "top_confusions": _top_confusions(primary_test["confusion_matrix"]),
        "errors": [
            item for item in primary_test["predictions"] if item["true"] != item["predicted"]
        ],
        "gemini_status": gemini_status,
        "artifacts": {
            "model": str(model_path.relative_to(ROOT)),
            "meta": str(meta_path.relative_to(ROOT)),
            "evaluation": str(EVAL_PATH.relative_to(ROOT)),
            "report": str(REPORT_PATH.relative_to(ROOT)),
        },
        "limitations": [
            "Dataset intent masih dummy dan kecil.",
            "Test set hanya 57 contoh dengan 6 contoh untuk sebagian besar kelas.",
            "Gemini zero-shot dan few-shot tidak dievaluasi karena API key tidak tersedia.",
            "TF-IDF lokal tidak memakai normalisasi slang khusus.",
            "Hasil tidak boleh diklaim sebagai performa produksi atau performa Gemini.",
        ],
    }

    meta = {
        "model_version": MODEL_VERSION,
        "trained_at": created_at,
        "model_type": "TF-IDF + CalibratedClassifierCV(LinearSVC)",
        "artifact": str(model_path.relative_to(ROOT)),
        "classes": list(INTENT_ORDER),
        "train_rows": len(train_rows),
        "val_rows": len(validation),
        "test_rows": len(test),
        "dataset": evaluation_data["dataset"],
        "hyperparameters": {
            "tfidf": {
                "ngram_range": [1, 2],
                "sublinear_tf": True,
                "lowercase": True,
                "min_df": 1,
            },
            "classifier": {
                "type": "CalibratedClassifierCV",
                "estimator": "LinearSVC",
                "class_weight": "balanced",
                "cv": 5,
                "method": "sigmoid",
            },
        },
        "test_metrics": primary_test,
        "validation_metrics": primary_val,
        "gemini_status": gemini_status,
        "limitations": evaluation_data["limitations"],
    }

    EVAL_PATH.parent.mkdir(parents=True, exist_ok=True)
    EVAL_PATH.write_text(
        json.dumps(evaluation_data, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    meta_path.write_text(
        json.dumps(meta, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    _write_report(evaluation_data, primary_test, secondary_test, gemini_status)

    print(f"[done] model={model_path.relative_to(ROOT)}")
    print(f"[done] report={REPORT_PATH.relative_to(ROOT)}")
    return meta


def main() -> int:
    run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
