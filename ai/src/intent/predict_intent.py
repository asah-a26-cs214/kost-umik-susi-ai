#!/usr/bin/env python3
"""Inference intent dengan tiga mode.

Mode:
- `local_tfidf`: model fallback lokal TF-IDF + Calibrated LinearSVC.
- `gemini_zero_shot`: antarmuka Gemini tanpa contoh few-shot.
- `gemini_few_shot`: antarmuka Gemini dengan contoh few-shot dari split few_shot.

Tanpa `GEMINI_API_KEY`, mode Gemini mengembalikan status `not_configured`
dengan reason `not executed (no API key)`. Tidak ada panggilan jaringan dan
tidak ada metrik yang dikarang.

Contoh:
    python3 -m ai.src.intent.predict_intent --text "Berapa harga kamar AC?"
    python3 -m ai.src.intent.predict_intent --text "Halo" --mode gemini_zero_shot
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import joblib
import numpy as np

from ai.config import load_settings
from ai.src.intent.prompts import (
    INTENT_ORDER,
    build_few_shot_prompt,
    build_zero_shot_prompt,
    parse_intent_response,
    select_few_shot_examples,
)

DEFAULT_SAMPLE = "Berapa harga kamar yang ada AC-nya per bulan?"


class IntentClassifier:
    """Wrapper tiga mode dengan fallback deterministik."""

    def __init__(
        self,
        settings: Any | None = None,
        model_path: Path | None = None,
        dataset_path: Path | None = None,
    ) -> None:
        self.settings = settings or load_settings()
        self.model_path = model_path or (self.settings.model_dir / "intent_fallback.joblib")
        self.dataset_path = dataset_path or self.settings.intent_examples_path
        if not self.model_path.exists():
            raise FileNotFoundError(
                f"Model intent belum ada: {self.model_path}. Jalankan "
                "`python3 -m ai.src.intent.train_intent` lebih dulu."
            )
        self.model = joblib.load(self.model_path)
        self.classes = list(getattr(self.model, "classes_", INTENT_ORDER))
        self._few_shot_cache: dict[str, list[str]] | None = None

    def _few_shot_examples(self) -> dict[str, list[str]]:
        if self._few_shot_cache is None:
            payload = json.loads(self.dataset_path.read_text(encoding="utf-8"))
            self._few_shot_cache = select_few_shot_examples(payload, per_class=2)
        return self._few_shot_cache

    def classify(
        self, text: str, mode: str = "local_tfidf", top_k: int = 3
    ) -> dict[str, Any]:
        clean = str(text or "").strip()
        if not clean:
            raise ValueError("Teks tidak boleh kosong.")
        if len(clean) > 1000:
            raise ValueError("Teks melebihi 1000 karakter.")

        if mode == "local_tfidf":
            return self._classify_local(clean, top_k)
        if mode in {"gemini_zero_shot", "gemini_few_shot"}:
            return self._classify_gemini(clean, mode)
        raise ValueError(
            "mode harus salah satu dari local_tfidf, gemini_zero_shot, gemini_few_shot."
        )

    def _classify_local(self, text: str, top_k: int) -> dict[str, Any]:
        probabilities = np.asarray(self.model.predict_proba([text])[0], dtype=float)
        classes = list(self.model.classes_)
        order = np.argsort(probabilities)[::-1][: max(1, top_k)]
        ranked = [
            {"intent": str(classes[index]), "confidence": round(float(probabilities[index]), 6)}
            for index in order
        ]
        best = ranked[0]
        runner_up = ranked[1] if len(ranked) > 1 else None
        reason = "Prediksi model fallback lokal TF-IDF + Calibrated LinearSVC."
        if runner_up:
            reason += (
                f" Alternatif terdekat {runner_up['intent']} "
                f"({runner_up['confidence']:.3f})."
            )
        return {
            "intent": best["intent"],
            "confidence": best["confidence"],
            "reason": reason,
            "top_k": ranked,
            "mode": "local_tfidf",
            "fallback": True,
            "executed": True,
            "status": "executed",
        }

    def _classify_gemini(self, text: str, mode: str) -> dict[str, Any]:
        if not self.settings.gemini_api_key:
            return {
                "intent": None,
                "confidence": 0.0,
                "reason": "not executed (no API key)",
                "top_k": [],
                "mode": mode,
                "fallback": True,
                "executed": False,
                "status": "not_configured",
            }

        if mode == "gemini_few_shot":
            prompt = build_few_shot_prompt(text, self._few_shot_examples(), per_class=2)
        else:
            prompt = build_zero_shot_prompt(text)

        try:
            from google import genai
        except ImportError:
            return {
                "intent": None,
                "confidence": 0.0,
                "reason": "not executed (google-genai tidak terpasang)",
                "top_k": [],
                "mode": mode,
                "fallback": True,
                "executed": False,
                "status": "not_configured",
            }

        try:
            client = genai.Client(api_key=self.settings.gemini_api_key)
            response = client.models.generate_content(
                model=self.settings.gemini_model,
                contents=prompt,
                config={
                    "temperature": 0.0,
                    "response_mime_type": "application/json",
                },
            )
            parsed = parse_intent_response(getattr(response, "text", "") or "")
            return {
                **parsed,
                "top_k": [{"intent": parsed["intent"], "confidence": parsed["confidence"]}],
                "mode": mode,
                "fallback": False,
                "executed": True,
                "status": "executed",
            }
        except Exception as exc:  # noqa: BLE001
            return {
                "intent": None,
                "confidence": 0.0,
                "reason": f"Gemini gagal: {type(exc).__name__}",
                "top_k": [],
                "mode": mode,
                "fallback": True,
                "executed": False,
                "status": "error",
            }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--text", default=DEFAULT_SAMPLE)
    parser.add_argument(
        "--mode",
        default="local_tfidf",
        choices=["local_tfidf", "gemini_zero_shot", "gemini_few_shot"],
    )
    parser.add_argument("--top-k", type=int, default=3)
    args = parser.parse_args()

    classifier = IntentClassifier()
    result = classifier.classify(args.text, mode=args.mode, top_k=args.top_k)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
