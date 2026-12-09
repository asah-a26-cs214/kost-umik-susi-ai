#!/usr/bin/env python3
"""Ambil daftar URL listing kos Surabaya dari sitemap Mamikos."""

from __future__ import annotations

import argparse
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = "https://mamikos.com"
INDEX_URL = f"{BASE}/sitemaps/sitemap/sitemap-index-detail-kost.xml"
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)
HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "application/xml,text/xml,text/html;q=0.9,*/*;q=0.8",
    "Accept-Language": "id-ID,id;q=0.9,en;q=0.8",
}
ROOM_LOC_RE = re.compile(
    r"<loc>(?:<!\[CDATA\[)?(https://mamikos\.com/room/[^<\]]+?)(?:\]\]>)?\s*</loc>"
)
LOC_RE = re.compile(r"<loc>(?:<!\[CDATA\[)?([^<\]]+)")
SURABAYA_SITEMAP_RE = re.compile(r"sitemap-room-kost-surabaya-(\d+)\.xml$")


def fetch(url: str, retries: int = 3, timeout: int = 30) -> str:
    last_error: Exception | None = None
    for attempt in range(retries + 1):
        try:
            request = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.read().decode("utf-8", "ignore")
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = exc
            if attempt < retries:
                time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Gagal mengambil {url}: {last_error}")


def sitemap_sort_key(url: str) -> int:
    match = SURABAYA_SITEMAP_RE.search(url)
    return int(match.group(1)) if match else 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fetch URL listing kos Surabaya dari sitemap Mamikos."
    )
    parser.add_argument("--output", default="data/urls_surabaya.txt")
    parser.add_argument("--sleep", type=float, default=0.4)
    args = parser.parse_args()

    index = fetch(INDEX_URL)
    sitemaps = [
        url.strip()
        for url in LOC_RE.findall(index)
        if SURABAYA_SITEMAP_RE.search(url.strip())
    ]
    if not sitemaps:
        sitemaps = [
            f"{BASE}/sitemaps/sitemap/sitemap-room-kost-surabaya-{i}.xml"
            for i in range(1, 21)
        ]
    sitemaps = sorted(set(sitemaps), key=sitemap_sort_key)

    urls: list[str] = []
    seen: set[str] = set()
    for number, sitemap_url in enumerate(sitemaps, start=1):
        text = fetch(sitemap_url)
        found = ROOM_LOC_RE.findall(text)
        added = 0
        for url in found:
            url = url.strip()
            if url not in seen:
                seen.add(url)
                urls.append(url)
                added += 1
        print(
            f"[{number}/{len(sitemaps)}] {sitemap_url.rsplit('/', 1)[-1]}: "
            f"{len(found)} URL ({added} baru)"
        )
        time.sleep(args.sleep)

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(urls) + ("\n" if urls else ""), encoding="utf-8")
    print(f"Selesai: {len(urls)} URL unik -> {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
