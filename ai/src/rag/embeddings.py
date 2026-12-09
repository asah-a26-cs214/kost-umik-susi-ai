"""Abstraksi embedding untuk corpus RAG.

Urutan prioritas:
1. sentence-transformers multilingual jika model benar-benar ada di cache lokal.
2. TF-IDF kata + TruncatedSVD deterministik.
3. TF-IDF char_wb 3 sampai 5 gram deterministik.

Dua konfigurasi fallback selalu tersedia dan dapat dievaluasi tanpa jaringan.
Nama model yang dicatat adalah konfigurasi yang benar-benar dipakai, bukan
nama model yang tidak pernah dimuat.
"""

from __future__ import annotations

import json
import os
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Iterable

import joblib
import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

DEFAULT_WORD_SVD_COMPONENTS = 128
DEFAULT_CHAR_MAX_FEATURES = 30000
DEFAULT_SEED = 42


def _as_texts(texts: Iterable[str]) -> list[str]:
    values = [str(text) for text in texts]
    if not values:
        raise ValueError("Daftar teks embedding kosong.")
    return values


def l2_normalize(matrix: np.ndarray) -> np.ndarray:
    values = np.asarray(matrix, dtype=np.float32)
    norms = np.linalg.norm(values, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return (values / norms).astype(np.float32)


class EmbeddingProvider(ABC):
    """Kontrak seragam untuk semua penyedia embedding."""

    provider_type: str = "base"

    def __init__(self) -> None:
        self.dimension = 0
        self._fitted = False

    @property
    def is_fitted(self) -> bool:
        return self._fitted

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Nama konfigurasi aktual yang dipakai."""

    @abstractmethod
    def fit(self, texts: list[str]) -> "EmbeddingProvider":
        """Fit model pada corpus. Wajib dipanggil sebelum encode."""

    @abstractmethod
    def encode(self, texts: list[str], normalize_vectors: bool = True) -> np.ndarray:
        """Ubah teks menjadi matriks float32."""

    def fingerprint(self) -> dict[str, Any]:
        return {
            "provider_type": self.provider_type,
            "model_name": self.model_name,
            "dimension": self.dimension,
        }

    @abstractmethod
    def state(self) -> dict[str, Any]:
        """State yang bisa disimpan untuk dipakai ulang."""

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self.state(), path)


class TfidfSvdEmbeddingProvider(EmbeddingProvider):
    """TF-IDF kata 1 sampai 2 gram lalu dipadatkan dengan TruncatedSVD."""

    provider_type = "tfidf_svd"

    def __init__(
        self,
        n_components: int = DEFAULT_WORD_SVD_COMPONENTS,
        ngram_range: tuple[int, int] = (1, 2),
        min_df: int = 1,
        max_features: int = 30000,
        random_state: int = DEFAULT_SEED,
    ) -> None:
        super().__init__()
        self.requested_components = int(n_components)
        self.ngram_range = ngram_range
        self.min_df = int(min_df)
        self.max_features = int(max_features)
        self.random_state = int(random_state)
        self._vectorizer: TfidfVectorizer | None = None
        self._svd: TruncatedSVD | None = None

    @property
    def model_name(self) -> str:
        suffix = f"-{self.dimension}" if self.dimension else ""
        return f"tfidf-word{self.ngram_range[0]}-{self.ngram_range[1]}-svd{suffix}"

    def fit(self, texts: list[str]) -> "TfidfSvdEmbeddingProvider":
        values = _as_texts(texts)
        self._vectorizer = TfidfVectorizer(
            lowercase=True,
            strip_accents="unicode",
            ngram_range=self.ngram_range,
            min_df=self.min_df,
            max_features=self.max_features,
            sublinear_tf=True,
            token_pattern=r"(?u)\b\w+\b",
        )
        matrix = self._vectorizer.fit_transform(values)
        max_components = min(
            self.requested_components,
            max(1, matrix.shape[0] - 1),
            max(1, matrix.shape[1] - 1),
        )
        if max_components < 1:
            raise ValueError("Corpus terlalu kecil untuk TruncatedSVD.")
        self._svd = TruncatedSVD(n_components=max_components, random_state=self.random_state)
        self._svd.fit(matrix)
        self.dimension = int(max_components)
        self._fitted = True
        return self

    def _require_fitted(self) -> None:
        if not self._fitted or self._vectorizer is None or self._svd is None:
            raise RuntimeError("Embedding provider belum di-fit.")

    def encode(self, texts: list[str], normalize_vectors: bool = True) -> np.ndarray:
        self._require_fitted()
        assert self._vectorizer is not None and self._svd is not None
        matrix = self._vectorizer.transform(_as_texts(texts))
        dense = self._svd.transform(matrix).astype(np.float32)
        return l2_normalize(dense) if normalize_vectors else dense

    def state(self) -> dict[str, Any]:
        if not self._fitted:
            raise RuntimeError("Tidak bisa menyimpan provider yang belum di-fit.")
        return {
            "provider_type": self.provider_type,
            "model_name": self.model_name,
            "dimension": self.dimension,
            "requested_components": self.requested_components,
            "ngram_range": self.ngram_range,
            "min_df": self.min_df,
            "max_features": self.max_features,
            "random_state": self.random_state,
            "vectorizer": self._vectorizer,
            "svd": self._svd,
        }

    @classmethod
    def from_state(cls, state: dict[str, Any]) -> "TfidfSvdEmbeddingProvider":
        provider = cls(
            n_components=int(state["requested_components"]),
            ngram_range=tuple(state["ngram_range"]),
            min_df=int(state["min_df"]),
            max_features=int(state["max_features"]),
            random_state=int(state["random_state"]),
        )
        provider._vectorizer = state["vectorizer"]
        provider._svd = state["svd"]
        provider.dimension = int(state["dimension"])
        provider._fitted = True
        return provider


class CharNgramTfidfEmbeddingProvider(EmbeddingProvider):
    """TF-IDF char_wb 3 sampai 5 gram, kuat untuk variasi kata dan typo."""

    provider_type = "char_tfidf"

    def __init__(
        self,
        ngram_range: tuple[int, int] = (3, 5),
        min_df: int = 1,
        max_features: int = DEFAULT_CHAR_MAX_FEATURES,
    ) -> None:
        super().__init__()
        self.ngram_range = ngram_range
        self.min_df = int(min_df)
        self.max_features = int(max_features)
        self._vectorizer: TfidfVectorizer | None = None

    @property
    def model_name(self) -> str:
        suffix = f"-{self.dimension}" if self.dimension else ""
        return f"charwb-{self.ngram_range[0]}-{self.ngram_range[1]}-tfidf{suffix}"

    def fit(self, texts: list[str]) -> "CharNgramTfidfEmbeddingProvider":
        values = _as_texts(texts)
        self._vectorizer = TfidfVectorizer(
            lowercase=True,
            strip_accents="unicode",
            analyzer="char_wb",
            ngram_range=self.ngram_range,
            min_df=self.min_df,
            max_features=self.max_features,
            sublinear_tf=True,
        )
        matrix = self._vectorizer.fit_transform(values)
        self.dimension = int(matrix.shape[1])
        if self.dimension < 1:
            raise ValueError("Vocabulary char n-gram kosong.")
        self._fitted = True
        return self

    def encode(self, texts: list[str], normalize_vectors: bool = True) -> np.ndarray:
        if not self._fitted or self._vectorizer is None:
            raise RuntimeError("Embedding provider belum di-fit.")
        matrix = self._vectorizer.transform(_as_texts(texts))
        if normalize_vectors:
            matrix = normalize(matrix)
        return np.asarray(matrix.toarray(), dtype=np.float32)

    def state(self) -> dict[str, Any]:
        if not self._fitted:
            raise RuntimeError("Tidak bisa menyimpan provider yang belum di-fit.")
        return {
            "provider_type": self.provider_type,
            "model_name": self.model_name,
            "dimension": self.dimension,
            "ngram_range": self.ngram_range,
            "min_df": self.min_df,
            "max_features": self.max_features,
            "vectorizer": self._vectorizer,
        }

    @classmethod
    def from_state(cls, state: dict[str, Any]) -> "CharNgramTfidfEmbeddingProvider":
        provider = cls(
            ngram_range=tuple(state["ngram_range"]),
            min_df=int(state["min_df"]),
            max_features=int(state["max_features"]),
        )
        provider._vectorizer = state["vectorizer"]
        provider.dimension = int(state["dimension"])
        provider._fitted = True
        return provider


class SentenceTransformerEmbeddingProvider(EmbeddingProvider):
    """Wrapper sentence-transformers, hanya dipakai jika model ada di cache."""

    provider_type = "sentence_transformers"

    def __init__(self, model_name: str, model: Any) -> None:
        super().__init__()
        self._model_name = model_name
        self._model = model
        self.dimension = int(model.get_sentence_embedding_dimension())
        self._fitted = True

    @property
    def model_name(self) -> str:
        return f"sentence-transformers:{self._model_name}"

    def fit(self, texts: list[str]) -> "SentenceTransformerEmbeddingProvider":
        # Model pretrained tidak di-fit ulang pada corpus.
        _as_texts(texts)
        return self

    def encode(self, texts: list[str], normalize_vectors: bool = True) -> np.ndarray:
        values = _as_texts(texts)
        vectors = self._model.encode(
            values,
            normalize_embeddings=normalize_vectors,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return np.asarray(vectors, dtype=np.float32)

    def state(self) -> dict[str, Any]:
        return {
            "provider_type": self.provider_type,
            "model_name": self.model_name,
            "dimension": self.dimension,
            "base_model": self._model_name,
            "note": "Muat ulang model dengan SentenceTransformer(base_model, local_files_only=True).",
        }


def _hf_cache_has_model(model_name: str) -> bool:
    hub_cache = os.getenv("HF_HUB_CACHE")
    if hub_cache:
        cache = Path(hub_cache)
    else:
        hf_home = os.getenv("HF_HOME")
        base = Path(hf_home) if hf_home else Path.home() / ".cache" / "huggingface"
        cache = base / "hub"
    slug = "models--" + model_name.replace("/", "--")
    return (cache / slug).exists()


def try_sentence_transformer(model_name: str) -> tuple[EmbeddingProvider | None, str | None]:
    """Coba muat model dari cache lokal tanpa menyentuh jaringan."""
    if not _hf_cache_has_model(model_name):
        return None, f"Model {model_name} tidak ada di cache Hugging Face lokal."
    try:
        from sentence_transformers import SentenceTransformer

        model = SentenceTransformer(model_name, local_files_only=True)
        return SentenceTransformerEmbeddingProvider(model_name, model), None
    except Exception as exc:  # noqa: BLE001 - alasan kegagalan dicatat apa adanya
        return None, f"Gagal memuat {model_name} dari cache: {type(exc).__name__}: {exc}"


def build_provider(
    kind: str = "auto",
    model_name: str | None = None,
) -> tuple[EmbeddingProvider, str | None]:
    """Bangun provider. Kembalikan (provider, alasan fallback)."""
    normalized = kind.strip().lower()
    if normalized in {"auto", "local"}:
        candidate, reason = try_sentence_transformer(
            model_name or "paraphrase-multilingual-MiniLM-L12-v2"
        )
        if candidate is not None:
            return candidate, None
        return TfidfSvdEmbeddingProvider(), reason

    if normalized in {"sentence_transformers", "sentence-transformer", "st"}:
        candidate, reason = try_sentence_transformer(
            model_name or "paraphrase-multilingual-MiniLM-L12-v2"
        )
        if candidate is None:
            raise RuntimeError(reason or "Model sentence-transformers tidak tersedia.")
        return candidate, None

    if normalized in {"word_svd", "tfidf_svd"}:
        return TfidfSvdEmbeddingProvider(), None
    if normalized in {"char_tfidf", "char"}:
        return CharNgramTfidfEmbeddingProvider(), None
    raise ValueError(f"Jenis embedding tidak dikenal: {kind!r}")


def provider_config(provider: EmbeddingProvider) -> dict[str, Any]:
    config = provider.fingerprint()
    if isinstance(provider, TfidfSvdEmbeddingProvider):
        config.update(
            {
                "ngram_range": list(provider.ngram_range),
                "min_df": provider.min_df,
                "max_features": provider.max_features,
                "requested_components": provider.requested_components,
                "random_state": provider.random_state,
            }
        )
    elif isinstance(provider, CharNgramTfidfEmbeddingProvider):
        config.update(
            {
                "ngram_range": list(provider.ngram_range),
                "min_df": provider.min_df,
                "max_features": provider.max_features,
            }
        )
    return config


def config_hash(config: dict[str, Any]) -> str:
    import hashlib

    payload = json.dumps(config, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def load_provider(path: Path) -> EmbeddingProvider:
    """Muat provider yang disimpan build_index."""
    if not path.exists():
        raise FileNotFoundError(f"Provider embedding tidak ditemukan: {path}")
    state = joblib.load(path)
    provider_type = state.get("provider_type")
    if provider_type == TfidfSvdEmbeddingProvider.provider_type:
        return TfidfSvdEmbeddingProvider.from_state(state)
    if provider_type == CharNgramTfidfEmbeddingProvider.provider_type:
        return CharNgramTfidfEmbeddingProvider.from_state(state)
    if provider_type == SentenceTransformerEmbeddingProvider.provider_type:
        candidate, reason = try_sentence_transformer(str(state.get("base_model") or ""))
        if candidate is None:
            raise RuntimeError(reason or "Model sentence-transformers tidak bisa dimuat ulang.")
        return candidate
    raise ValueError(f"Provider type tidak bisa dimuat ulang: {provider_type!r}")
