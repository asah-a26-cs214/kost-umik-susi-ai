"""Konfigurasi AI service.

Semua path dan kredensial dibaca dari environment variable agar sumber data
mudah diganti tanpa mengubah kode. Tidak ada secret yang ditulis di file ini.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

try:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
    load_dotenv(ROOT / "ai" / ".env")
except ImportError:
    pass


def _path(name: str, default: str) -> Path:
    value = os.getenv(name, default)
    path = Path(value)
    return path if path.is_absolute() else ROOT / path


def _float(name: str, default: float) -> float:
    value = os.getenv(name)
    if value is None or not value.strip():
        return default
    try:
        return float(value)
    except ValueError:
        return default


def _int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None or not value.strip():
        return default
    try:
        return int(value)
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    rooms_source: str
    rooms_path: Path
    rooms_api_url: str | None
    faq_path: Path
    policy_path: Path
    intent_examples_path: Path
    gemini_api_key: str | None
    gemini_model: str
    internal_api_key: str | None
    clean_market_parquet_path: Path
    model_dir: Path
    index_dir: Path
    embedding_provider: str
    embedding_model: str
    vector_db: str
    gemini_timeout_seconds: float
    rate_limit_per_minute: int
    cors_origins: str


def load_settings() -> Settings:
    return Settings(
        rooms_source=os.getenv("ROOMS_SOURCE", "file").strip().lower(),
        rooms_path=_path("ROOMS_PATH", "data/dummy/umkm_rooms.json"),
        rooms_api_url=os.getenv("ROOMS_API_URL"),
        faq_path=_path("FAQ_PATH", "data/dummy/faq.json"),
        policy_path=_path("POLICY_PATH", "data/dummy/policy.json"),
        intent_examples_path=_path(
            "INTENT_EXAMPLES_PATH", "data/dummy/intent_examples.json"
        ),
        gemini_api_key=os.getenv("GEMINI_API_KEY"),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-4-hydrogen"),
        internal_api_key=os.getenv("INTERNAL_API_KEY"),
        clean_market_parquet_path=_path(
            "CLEAN_MARKET_PARQUET_PATH", "data/kos_surabaya_clean_v2.parquet"
        ),
        model_dir=_path("MODEL_DIR", "ai/models"),
        index_dir=_path("INDEX_DIR", "ai/indexes"),
        embedding_provider=os.getenv("EMBEDDING_PROVIDER", "local").strip().lower(),
        embedding_model=os.getenv(
            "EMBEDDING_MODEL", "paraphrase-multilingual-MiniLM-L12-v2"
        ),
        vector_db=os.getenv("VECTOR_DB", "faiss").strip().lower(),
        gemini_timeout_seconds=_float("GEMINI_TIMEOUT_SECONDS", 10.0),
        rate_limit_per_minute=_int("RATE_LIMIT_PER_MINUTE", 30),
        cors_origins=os.getenv("CORS_ORIGINS", "http://localhost:8000,http://127.0.0.1:8000"),
    )
