"""Gemini client wrapper with explicit, typed failure modes."""

from __future__ import annotations

import concurrent.futures
from dataclasses import dataclass
from typing import Any

from ai.config import Settings


class GeminiError(RuntimeError):
    code = "AI_UNAVAILABLE"

    def __init__(self, message: str, code: str | None = None) -> None:
        super().__init__(message)
        if code:
            self.code = code


class GeminiNotConfigured(GeminiError):
    code = "AI_UNAVAILABLE"


class GeminiTimeout(GeminiError):
    code = "AI_TIMEOUT"


class GeminiQuota(GeminiError):
    code = "QUOTA_EXCEEDED"


@dataclass
class GeminiResult:
    text: str
    model: str


class GeminiClient:
    """Small wrapper around google-genai.

    The client is created lazily so importing the service never requires an
    API key. Without a key, callers should use the deterministic fallback.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.model = settings.gemini_model
        self.timeout = max(1.0, float(settings.gemini_timeout_seconds))
        self._client: Any = None

    @property
    def is_configured(self) -> bool:
        return bool(self.settings.gemini_api_key)

    def _get_client(self) -> Any:
        if not self.is_configured:
            raise GeminiNotConfigured("GEMINI_API_KEY belum diisi.")
        if self._client is None:
            try:
                from google import genai  # type: ignore
            except ImportError as exc:
                raise GeminiNotConfigured(
                    "Package google-genai belum terpasang."
                ) from exc
            self._client = genai.Client(api_key=self.settings.gemini_api_key)
        return self._client

    @staticmethod
    def _classify_exception(exc: Exception) -> GeminiError:
        text = f"{type(exc).__name__}: {exc}".lower()
        if "429" in text or "quota" in text or "resource_exhausted" in text or "rate limit" in text:
            return GeminiQuota("Kuota Gemini habis atau terkena rate limit.", "QUOTA_EXCEEDED")
        if "timeout" in text or "deadline" in text or "timed out" in text:
            return GeminiTimeout("Panggilan Gemini melewati batas waktu.", "AI_TIMEOUT")
        return GeminiError("Layanan Gemini tidak tersedia.", "AI_UNAVAILABLE")

    def generate(self, prompt: str, system_instruction: str | None = None) -> GeminiResult:
        client = self._get_client()

        def _call() -> Any:
            kwargs: dict[str, Any] = {"model": self.model, "contents": prompt}
            if system_instruction:
                try:
                    from google.genai import types  # type: ignore

                    kwargs["config"] = types.GenerateContentConfig(
                        system_instruction=system_instruction,
                        temperature=0.2,
                        max_output_tokens=700,
                    )
                except Exception:  # noqa: BLE001 - config opsional
                    pass
            return client.models.generate_content(**kwargs)

        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(_call)
                response = future.result(timeout=self.timeout)
        except concurrent.futures.TimeoutError as exc:
            raise GeminiTimeout("Panggilan Gemini melewati batas waktu.", "AI_TIMEOUT") from exc
        except Exception as exc:  # noqa: BLE001 - semua error dipetakan ke kontrak
            raise self._classify_exception(exc) from exc

        text = getattr(response, "text", None)
        if not text:
            raise GeminiError("Gemini mengembalikan jawaban kosong.", "AI_UNAVAILABLE")
        return GeminiResult(text=str(text).strip(), model=self.model)

    def stream_chunks(self, text: str, size: int = 18) -> list[str]:
        """Split a complete answer into SSE-friendly chunks.

        Gemini streaming is optional for the demo. Chunking the final answer
        keeps the UI streaming behavior deterministic and testable.
        """
        words = text.split(" ")
        chunks: list[str] = []
        current: list[str] = []
        for word in words:
            current.append(word)
            if len(" ".join(current)) >= size:
                chunks.append(" ".join(current) + " ")
                current = []
        if current:
            chunks.append(" ".join(current))
        return chunks or [text]


def gemini_status(settings: Settings) -> dict[str, Any]:
    return {
        "configured": bool(settings.gemini_api_key),
        "model": settings.gemini_model,
        "timeout_seconds": settings.gemini_timeout_seconds,
    }
