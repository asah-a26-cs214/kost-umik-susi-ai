"""Loader sumber data yang mudah diganti.

Default: baca file JSON dummy di `data/dummy/`.
Nanti: set `ROOMS_SOURCE=api` dan `ROOMS_API_URL` ke endpoint internal Node.js
atau layanan lain, tanpa mengubah kode chatbot.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

try:
    from .config import Settings
except ImportError:
    from config import Settings


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"File data tidak ditemukan: {path}")
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def _fetch_json(url: str, api_key: str | None = None) -> dict[str, Any]:
    headers = {"Accept": "application/json"}
    if api_key:
        headers["X-Internal-Key"] = api_key

    request = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Gagal mengambil data dari {url}: {exc}") from exc

    if not isinstance(payload, dict):
        raise ValueError("Response API harus berupa object JSON.")
    return payload


def load_rooms(settings: Settings) -> dict[str, Any]:
    if settings.rooms_source == "file":
        return _read_json(settings.rooms_path)

    if settings.rooms_source == "api":
        if not settings.rooms_api_url:
            raise ValueError("ROOMS_API_URL wajib diisi jika ROOMS_SOURCE=api.")
        payload = _fetch_json(settings.rooms_api_url, settings.internal_api_key)
        if "rooms" not in payload and isinstance(payload.get("data"), dict):
            payload = payload["data"]
        if "rooms" not in payload:
            raise ValueError("Response API tidak memiliki field 'rooms'.")
        return payload

    raise ValueError(
        f"ROOMS_SOURCE tidak dikenal: {settings.rooms_source!r}. "
        "Gunakan 'file' atau 'api'."
    )


def load_faq(settings: Settings) -> dict[str, Any]:
    return _read_json(settings.faq_path)


def load_policy(settings: Settings) -> dict[str, Any]:
    return _read_json(settings.policy_path)


def load_intent_examples(settings: Settings) -> dict[str, Any]:
    return _read_json(settings.intent_examples_path)
