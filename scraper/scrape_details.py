#!/usr/bin/env python3
"""Scraper detail listing kos Surabaya (Mamikos).

Resume-friendly, rate-limited, dan hanya memakai Python standard library.
Tidak mengunduh gambar/video dan tidak menjalankan browser.
"""

from __future__ import annotations

import argparse
import fcntl
import json
import logging
import os
import random
import re
import signal
import socket
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime, timezone
from pathlib import Path

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)
HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "id-ID,id;q=0.9,en;q=0.8",
}
GENDER_LABELS = {0: "campur", 1: "putra", 2: "putri"}
FACILITY_FIELDS = ("fac_room", "fac_bath", "fac_share", "fac_park")
DETAIL_RE = re.compile(r"var\s+detail\s*=\s*")
JSONLD_RE = re.compile(
    r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.DOTALL | re.IGNORECASE,
)


class PermanentError(RuntimeError):
    """Error yang tidak akan berhasil jika diulang (mis. 404)."""


class RateLimitError(RuntimeError):
    """Terkena 403/429."""


class RateLimiter:
    def __init__(self, rate: float) -> None:
        self.interval = 1.0 / max(rate, 0.1)
        self.next_at = 0.0
        self.lock = threading.Lock()

    def wait(self) -> None:
        with self.lock:
            now = time.monotonic()
            target = max(now, self.next_at)
            self.next_at = target + self.interval + random.uniform(0.0, 0.25)
            delay = target - now
        if delay > 0:
            time.sleep(delay)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def clean(value):
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def clean_list(value) -> list[str]:
    if not isinstance(value, list):
        return []
    result: list[str] = []
    for item in value:
        if isinstance(item, str):
            text = item.strip()
            if text:
                result.append(text)
    return result


def to_int(value):
    if value is None or isinstance(value, bool):
        return int(value) if isinstance(value, bool) else None
    if isinstance(value, (int, float)):
        return int(value)
    digits = re.sub(r"[^\d-]", "", str(value))
    if digits in ("", "-"):
        return None
    try:
        return int(digits)
    except ValueError:
        return None


def to_float(value):
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    match = re.search(r"-?\d+(?:[.,]\d+)?", str(value))
    if not match:
        return None
    return float(match.group(0).replace(",", "."))


def parse_size(value) -> dict:
    raw = clean(value)
    empty = {"size_length": None, "size_width": None, "size_m2": None}
    if not raw:
        return empty
    match = re.match(
        r"^\s*(\d+(?:[.,]\d+)?)\s*[x×*]\s*(\d+(?:[.,]\d+)?)",
        raw,
        re.IGNORECASE,
    )
    if not match:
        return empty
    length = float(match.group(1).replace(",", "."))
    width = float(match.group(2).replace(",", "."))
    return {
        "size_length": length,
        "size_width": width,
        "size_m2": round(length * width, 2),
    }


def join_list(value) -> str | None:
    items = clean_list(value)
    return " | ".join(items) if items else None


def truncate(value, limit: int):
    text = clean(value)
    if text is None:
        return None
    return text[:limit]


def fetch(url: str, limiter: RateLimiter, timeout: float, retries: int) -> str:
    last_error: Exception | None = None
    for attempt in range(retries + 1):
        limiter.wait()
        try:
            request = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(request, timeout=timeout) as response:
                if response.status != 200:
                    raise urllib.error.HTTPError(
                        url,
                        response.status,
                        "status tidak terduga",
                        response.headers,
                        None,
                    )
                return response.read().decode("utf-8", "ignore")
        except urllib.error.HTTPError as exc:
            last_error = exc
            if exc.code in (404, 410):
                raise PermanentError(f"HTTP {exc.code}") from exc
            if exc.code in (403, 429):
                if attempt >= retries:
                    raise RateLimitError(f"HTTP {exc.code}") from exc
                time.sleep(5 * (attempt + 1))
                continue
            if attempt >= retries:
                break
            time.sleep(2 * (attempt + 1))
        except (urllib.error.URLError, TimeoutError, socket.timeout, OSError) as exc:
            last_error = exc
            if attempt >= retries:
                break
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"fetch gagal: {last_error}")


def parse_detail(html: str) -> tuple[dict, str]:
    match = DETAIL_RE.search(html)
    if match:
        index = match.end()
        while index < len(html) and html[index].isspace():
            index += 1
        try:
            detail, _ = json.JSONDecoder().raw_decode(html, index)
            if isinstance(detail, dict):
                return detail, "ok"
        except json.JSONDecodeError:
            pass

    for block in JSONLD_RE.findall(html):
        try:
            data = json.loads(block)
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict) and data.get("@type") == "Hotel":
            return {"__jsonld__": data}, "partial_jsonld"
    raise ValueError("objek detail dan JSON-LD Hotel tidak ditemukan")


def empty_record(url: str, status: str) -> dict:
    return {
        "listing_id": None,
        "url": url,
        "room_title": None,
        "city": None,
        "subdistrict": None,
        "address": None,
        "latitude": None,
        "longitude": None,
        "gender": None,
        "gender_label": "unknown",
        "kost_type": None,
        "size_raw": None,
        "size_length": None,
        "size_width": None,
        "size_m2": None,
        "available_room": None,
        "building_year": None,
        "price_monthly": None,
        "price_yearly": None,
        "price_quarterly": None,
        "price_weekly": None,
        "price_daily": None,
        "price_semiannual": None,
        "price_title_time": None,
        "price_remark": None,
        "price_tag": None,
        "booking_type": None,
        "facilities_room": [],
        "facilities_bath": [],
        "facilities_share": [],
        "facilities_park": [],
        "facilities_near": [],
        "facilities_price": [],
        "facilities_all": [],
        "facility_total": 0,
        "kos_rule": [],
        "booking_rules": [],
        "is_booking": None,
        "is_mamirooms": None,
        "goldplus_status": None,
        "level_name": None,
        "rating": None,
        "review_count": None,
        "view_count": None,
        "love_count": None,
        "description": None,
        "scraped_at": now_iso(),
        "parse_status": status,
    }


def record_from_jsonld(url: str, data: dict) -> dict:
    record = empty_record(url, "partial_jsonld")
    address = data.get("address") or {}
    record.update(
        {
            "room_title": clean(data.get("name")),
            "city": clean(address.get("addressRegion")),
            "subdistrict": clean(address.get("addressLocality")),
            "address": clean(address.get("streetAddress")),
        }
    )
    map_match = re.search(
        r"[?&]q=(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)",
        data.get("hasMap") or "",
    )
    if map_match:
        record["latitude"] = float(map_match.group(1))
        record["longitude"] = float(map_match.group(2))
    price_match = re.search(r"Rp\s*([\d.]+)", data.get("priceRange") or "")
    if price_match:
        record["price_monthly"] = to_int(price_match.group(1))
    return record


def record_from_detail(url: str, detail: dict) -> dict:
    record = empty_record(url, "ok")
    record.update(
        {
            "listing_id": to_int(detail.get("_id")),
            "room_title": clean(detail.get("room_title")),
            "city": clean(detail.get("area_city")),
            "subdistrict": clean(detail.get("area_subdistrict")),
            "address": clean(detail.get("address")),
            "latitude": to_float(detail.get("latitude")),
            "longitude": to_float(detail.get("longitude")),
            "gender": to_int(detail.get("gender")),
            "kost_type": clean(detail.get("kost_type")),
            "size_raw": clean(detail.get("size")),
            "available_room": to_int(detail.get("available_room")),
            "building_year": to_int(detail.get("building_year")),
            "price_monthly": to_int(detail.get("price_monthly")),
            "price_yearly": to_int(detail.get("price_yearly")),
            "price_quarterly": to_int(detail.get("price_quarterly")),
            "price_weekly": to_int(detail.get("price_weekly")),
            "price_daily": to_int(detail.get("price_daily")),
            "price_semiannual": to_int(detail.get("price_semiannualy")),
            "price_title_time": clean(detail.get("price_title_time")),
            "price_remark": clean(detail.get("price_remark")),
            "price_tag": clean(detail.get("price_tag")),
            "booking_type": join_list(detail.get("booking_type")),
            "facilities_room": clean_list(detail.get("fac_room")),
            "facilities_bath": clean_list(detail.get("fac_bath")),
            "facilities_share": clean_list(detail.get("fac_share")),
            "facilities_park": clean_list(detail.get("fac_park")),
            "facilities_near": clean_list(detail.get("fac_near")),
            "facilities_price": clean_list(detail.get("fac_price")),
            "kos_rule": (
                detail.get("kos_rule")
                if isinstance(detail.get("kos_rule"), list)
                else []
            ),
            "booking_rules": (
                detail.get("booking_rules")
                if isinstance(detail.get("booking_rules"), list)
                else []
            ),
            "is_booking": (
                detail.get("is_booking")
                if isinstance(detail.get("is_booking"), bool)
                else None
            ),
            "is_mamirooms": (
                detail.get("is_mamirooms")
                if isinstance(detail.get("is_mamirooms"), bool)
                else None
            ),
            "goldplus_status": clean(detail.get("goldplus_status")),
            "level_name": clean(detail.get("level_name")),
            "rating": to_float(detail.get("rating")),
            "review_count": to_int(detail.get("review_count")),
            "view_count": to_int(detail.get("view_count")),
            "love_count": to_int(detail.get("love_count")),
            "description": truncate(detail.get("description"), 5000),
        }
    )
    record.update(parse_size(detail.get("size")))
    record["gender_label"] = GENDER_LABELS.get(record["gender"], "unknown")

    facilities_all: list[str] = []
    seen: set[str] = set()
    for field in FACILITY_FIELDS:
        key = f"facilities_{field.removeprefix('fac_')}"
        for item in record[key]:
            if item not in seen:
                seen.add(item)
                facilities_all.append(item)
    record["facilities_all"] = facilities_all
    record["facility_total"] = sum(
        len(record[f"facilities_{field.removeprefix('fac_')}"])
        for field in FACILITY_FIELDS
    )
    return record


def make_record(url: str, detail: dict, status: str) -> dict:
    if "__jsonld__" in detail:
        return record_from_jsonld(url, detail["__jsonld__"])
    return record_from_detail(url, detail)


def process(url: str, limiter: RateLimiter, timeout: float, retries: int):
    try:
        html = fetch(url, limiter, timeout, retries)
        detail, status = parse_detail(html)
        return url, make_record(url, detail, status), None
    except Exception as exc:
        return url, None, exc


def load_done(path: Path) -> tuple[set[str], set[str]]:
    done_urls: set[str] = set()
    done_ids: set[str] = set()
    if not path.exists():
        return done_urls, done_ids
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            url = record.get("url")
            if url:
                done_urls.add(url)
            listing_id = record.get("listing_id")
            if listing_id is not None:
                done_ids.add(str(listing_id))
    return done_urls, done_ids


def load_urls(
    urls_file: Path,
    failures_file: Path,
    done_urls: set[str],
    limit: int,
    retry_failed: bool,
) -> list[str]:
    if retry_failed:
        if not failures_file.exists():
            return []
        candidates: list[str] = []
        seen: set[str] = set()
        with failures_file.open(encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    continue
                url = record.get("url")
                if url and url not in done_urls and url not in seen:
                    seen.add(url)
                    candidates.append(url)
    else:
        if not urls_file.exists():
            raise FileNotFoundError(f"File URL tidak ditemukan: {urls_file}")
        candidates = []
        for line in urls_file.read_text(encoding="utf-8").splitlines():
            url = line.strip()
            if url and url not in done_urls:
                candidates.append(url)

    if limit and limit > 0:
        candidates = candidates[:limit]
    return candidates


def setup_logging(logfile: Path) -> None:
    logfile.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=str(logfile),
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        force=True,
    )


def acquire_lock(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = path.open("w")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        return None
    handle.write(str(os.getpid()))
    handle.flush()
    return handle


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Scrape detail listing kos Surabaya dari Mamikos (resume-friendly)."
    )
    parser.add_argument("--data-dir", default="data")
    parser.add_argument("--urls-file", default=None)
    parser.add_argument("--output", default=None)
    parser.add_argument("--failures", default=None)
    parser.add_argument("--log", default=None)
    parser.add_argument("--limit", type=int, default=2000, help="0 = semua sisa URL")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--rate", type=float, default=1.5, help="request/detik (global)")
    parser.add_argument("--timeout", type=float, default=25)
    parser.add_argument("--retries", type=int, default=2)
    parser.add_argument("--max-runtime", type=int, default=2700)
    parser.add_argument("--max-consecutive-errors", type=int, default=5)
    parser.add_argument("--max-rate-limits", type=int, default=3)
    parser.add_argument("--progress-every", type=int, default=50)
    parser.add_argument("--retry-failed", action="store_true")
    args = parser.parse_args()

    def handle_termination(signum, frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, handle_termination)

    data_dir = Path(args.data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    urls_file = Path(args.urls_file) if args.urls_file else data_dir / "urls_surabaya.txt"
    output = Path(args.output) if args.output else data_dir / "raw_details.jsonl"
    failures = Path(args.failures) if args.failures else data_dir / "failures.jsonl"
    logfile = Path(args.log) if args.log else data_dir / "scrape.log"
    setup_logging(logfile)

    lock = acquire_lock(data_dir / ".scrape.lock")
    if lock is None:
        print("Scraper lain sedang berjalan (lock aktif). Hentikan dulu proses itu.")
        return 1

    done_urls, done_ids = load_done(output)
    try:
        urls = load_urls(urls_file, failures, done_urls, args.limit, args.retry_failed)
    except FileNotFoundError as exc:
        print(exc)
        print("Jalankan dulu: python3 scraper/fetch_urls.py")
        lock.close()
        return 1

    if not urls:
        print("Tidak ada URL baru. Semua sudah discrape atau daftar URL kosong.")
        lock.close()
        return 0

    print(f"Target batch: {len(urls)} URL | sudah selesai sebelumnya: {len(done_urls)}")
    print(f"Output: {output}")
    print(f"Failures: {failures}")

    limiter = RateLimiter(args.rate)
    start = time.monotonic()
    stop = threading.Event()
    stats = {"ok": 0, "fail": 0, "duplicate": 0}
    rate_limit_hits = 0
    consecutive_errors = 0
    completed = 0
    interrupted = False
    circuit_breaker = False

    output.parent.mkdir(parents=True, exist_ok=True)
    failures.parent.mkdir(parents=True, exist_ok=True)
    out_handle = output.open("a", encoding="utf-8")
    fail_handle = failures.open("a", encoding="utf-8")

    def write_jsonl(handle, payload):
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")
        handle.flush()

    def progress():
        elapsed = max(time.monotonic() - start, 0.001)
        rate = completed / elapsed
        remaining = max(len(urls) - completed, 0)
        eta = remaining / rate if rate > 0 else 0
        print(
            f"[{completed}/{len(urls)}] ok={stats['ok']} fail={stats['fail']} "
            f"dup={stats['duplicate']} rate={rate:.2f}/s ETA={eta/60:.1f} menit",
            flush=True,
        )

    executor = ThreadPoolExecutor(max_workers=args.workers)
    pending = set()
    iterator = iter(urls)

    try:
        while True:
            while not stop.is_set() and len(pending) < args.workers * 2:
                if args.max_runtime and time.monotonic() - start >= args.max_runtime:
                    print(
                        f"\nBatas runtime {args.max_runtime} detik tercapai. "
                        "Menyelesaikan request yang sedang berjalan..."
                    )
                    stop.set()
                    break
                try:
                    url = next(iterator)
                except StopIteration:
                    break
                pending.add(
                    executor.submit(process, url, limiter, args.timeout, args.retries)
                )

            if not pending:
                break

            finished, pending = wait(
                pending, timeout=5, return_when=FIRST_COMPLETED
            )
            for future in finished:
                url, record, error = future.result()
                completed += 1
                if error is not None:
                    stats["fail"] += 1
                    write_jsonl(
                        fail_handle,
                        {
                            "url": url,
                            "type": type(error).__name__,
                            "reason": str(error),
                            "ts": now_iso(),
                        },
                    )
                    logging.warning(
                        "FAIL %s | %s | %s", type(error).__name__, url, error
                    )
                    if isinstance(error, RateLimitError):
                        rate_limit_hits += 1
                    if isinstance(error, PermanentError):
                        consecutive_errors = 0
                    else:
                        consecutive_errors += 1
                else:
                    stats["ok"] += 1
                    consecutive_errors = 0
                    listing_id = record.get("listing_id")
                    if listing_id is not None and str(listing_id) in done_ids:
                        stats["duplicate"] += 1
                    else:
                        write_jsonl(out_handle, record)
                        done_urls.add(url)
                        if listing_id is not None:
                            done_ids.add(str(listing_id))
                    logging.info("OK %s", url)

                if completed % args.progress_every == 0:
                    progress()

                if not stop.is_set() and (
                    consecutive_errors >= args.max_consecutive_errors
                    or rate_limit_hits >= args.max_rate_limits
                ):
                    circuit_breaker = True
                    print(
                        "\nCircuit breaker aktif: terlalu banyak kegagalan/limit. "
                        "Batch dihentikan agar tidak membebani situs & mesin."
                    )
                    stop.set()

    except KeyboardInterrupt:
        interrupted = True
        stop.set()
        print(
            "\nDihentikan oleh pengguna. Menyimpan progres dan menutup dengan aman..."
        )
    finally:
        executor.shutdown(wait=True, cancel_futures=True)
        out_handle.close()
        fail_handle.close()
        lock.close()

    elapsed = time.monotonic() - start
    print(
        f"\nSelesai: ok={stats['ok']} fail={stats['fail']} "
        f"duplicate={stats['duplicate']} dalam {elapsed/60:.1f} menit."
    )
    print(f"Data: {output}")
    print(f"Gagal: {failures}")
    if stats["fail"]:
        print(
            "Retry yang gagal: "
            "python3 scraper/scrape_details.py --retry-failed --limit 2000"
        )
    if interrupted:
        return 130
    if circuit_breaker:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
