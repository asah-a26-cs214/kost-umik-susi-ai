#!/usr/bin/env python3
"""Bangun dataset final (CSV + JSONL) dari raw_details.jsonl."""

from __future__ import annotations

import argparse
import csv
import json
import re
import statistics
from collections import Counter
from pathlib import Path

CITY_ALIASES = {
    "surabaya": "Kota Surabaya",
    "surabaya city": "Kota Surabaya",
    "kota surabaya": "Kota Surabaya",
    "kabupaten sidoarjo": "Kabupaten Sidoarjo",
}

SUBDISTRICT_ALIASES = {
    "asem rowo": "Asemrowo",
    "asemrowo": "Asemrowo",
    "dukuh pakis": "Dukuh Pakis",
    "dukuhpakis": "Dukuh Pakis",
    "karang pilang": "Karang Pilang",
    "karangpilang": "Karang Pilang",
    "pabean cantian": "Pabean Cantian",
    "pabean cantikan": "Pabean Cantian",
    "suko manunggal": "Sukomanunggal",
    "sukomanunggal": "Sukomanunggal",
}

CSV_FIELDS = [
    "listing_id",
    "url",
    "room_title",
    "city",
    "subdistrict",
    "address",
    "latitude",
    "longitude",
    "gender",
    "gender_label",
    "kost_type",
    "size_raw",
    "size_length",
    "size_width",
    "size_m2",
    "available_room",
    "building_year",
    "price_monthly",
    "price_monthly_source",
    "price_yearly",
    "price_quarterly",
    "price_weekly",
    "price_daily",
    "price_semiannual",
    "price_title_time",
    "price_remark",
    "price_tag",
    "booking_type",
    "facilities_room",
    "facilities_bath",
    "facilities_share",
    "facilities_park",
    "facilities_near",
    "facilities_price",
    "facilities_all",
    "facility_total",
    "kos_rule",
    "booking_rules",
    "is_booking",
    "is_mamirooms",
    "goldplus_status",
    "level_name",
    "rating",
    "review_count",
    "view_count",
    "love_count",
    "scraped_at",
    "parse_status",
]


def format_value(value):
    if value is None:
        return ""
    if isinstance(value, list):
        if all(isinstance(item, str) for item in value):
            return " | ".join(value)
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, bool):
        return "true" if value else "false"
    return value


def percentile(values, p):
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * p / 100.0
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return ordered[lower] + (ordered[upper] - ordered[lower]) * fraction


def normalize_city(value):
    if not value:
        return value
    key = re.sub(r"\s+", " ", str(value).strip()).lower()
    return CITY_ALIASES.get(key, str(value).strip())


def normalize_subdistrict(value):
    if not value:
        return value
    text = str(value).strip()
    text = re.sub(r"^(kecamatan|kec\.?)\s+", "", text, flags=re.IGNORECASE).strip()
    key = re.sub(r"\s+", " ", text).lower()
    return SUBDISTRICT_ALIASES.get(key, text)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Bangun dataset kos Surabaya dari raw_details.jsonl."
    )
    parser.add_argument("--raw", default="data/raw_details.jsonl")
    parser.add_argument("--jsonl", default="data/surabaya_kos.jsonl")
    parser.add_argument("--csv", default="data/surabaya_kos.csv")
    parser.add_argument("--report", default="data/validation_report.txt")
    args = parser.parse_args()

    raw = Path(args.raw)
    if not raw.exists():
        raise SystemExit(f"File raw tidak ditemukan: {raw}. Jalankan scraper dulu.")

    total_lines = 0
    records: dict[str, dict] = {}
    order: list[str] = []
    with raw.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            total_lines += 1
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            key = str(record.get("listing_id") or record.get("url"))
            if key not in records:
                order.append(key)
            records[key] = record

    for record in records.values():
        record["city"] = normalize_city(record.get("city"))
        record["subdistrict"] = normalize_subdistrict(record.get("subdistrict"))

        if record.get("price_monthly"):
            record["price_monthly_source"] = "monthly"
        else:
            for field, divisor, label in (
                ("price_semiannual", 6, "semiannual"),
                ("price_quarterly", 3, "quarterly"),
                ("price_yearly", 12, "yearly"),
            ):
                value = record.get(field)
                if isinstance(value, (int, float)) and value > 0:
                    record["price_monthly"] = round(value / divisor)
                    record["price_monthly_source"] = label
                    break
            else:
                record["price_monthly_source"] = None

    jsonl_path = Path(args.jsonl)
    csv_path = Path(args.csv)
    report_path = Path(args.report)
    for path in (jsonl_path, csv_path, report_path):
        path.parent.mkdir(parents=True, exist_ok=True)

    with jsonl_path.open("w", encoding="utf-8") as handle:
        for key in order:
            handle.write(json.dumps(records[key], ensure_ascii=False) + "\n")

    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for key in order:
            record = records[key]
            writer.writerow(
                {field: format_value(record.get(field)) for field in CSV_FIELDS}
            )

    unique = len(records)
    duplicates = max(total_lines - unique, 0)
    monthly = [
        record["price_monthly"]
        for record in records.values()
        if isinstance(record.get("price_monthly"), (int, float))
        and record["price_monthly"] > 0
    ]
    missing_price = sum(1 for record in records.values() if not record.get("price_monthly"))
    missing_coord = sum(
        1
        for record in records.values()
        if record.get("latitude") is None or record.get("longitude") is None
    )
    missing_subdistrict = sum(
        1 for record in records.values() if not record.get("subdistrict")
    )
    no_facilities = sum(
        1 for record in records.values() if not record.get("facility_total")
    )
    gender_counts = Counter(
        record.get("gender_label", "unknown") for record in records.values()
    )
    parse_counts = Counter(
        record.get("parse_status", "unknown") for record in records.values()
    )
    subdistrict_counts = Counter(
        record.get("subdistrict")
        for record in records.values()
        if record.get("subdistrict")
    )

    mismatches = 0
    for record in records.values():
        title = (record.get("room_title") or "").lower()
        label = record.get("gender_label")
        if label == "putra" and "putri" in title:
            mismatches += 1
        elif label == "putri" and "putra" in title:
            mismatches += 1

    low_price = sum(1 for value in monthly if value < 100_000)
    high_price = sum(1 for value in monthly if value > 50_000_000)

    lines = [
        "VALIDATION REPORT",
        f"Total baris raw         : {total_lines}",
        f"Listing unik            : {unique}",
        f"Duplikat dihapus        : {duplicates}",
        f"Missing price_monthly   : {missing_price}",
        f"Missing koordinat       : {missing_coord}",
        f"Missing subdistrict     : {missing_subdistrict}",
        f"Tanpa fasilitas         : {no_facilities}",
        f"Gender                  : {dict(gender_counts)}",
        f"Parse status            : {dict(parse_counts)}",
        f"Judul vs gender mismatch: {mismatches}",
        "",
        f"price_monthly count     : {len(monthly)}",
    ]
    if monthly:
        lines.extend(
            [
                f"price_monthly min       : {min(monthly):,}",
                f"price_monthly median    : {statistics.median(monthly):,.0f}",
                f"price_monthly p95       : {percentile(monthly, 95):,.0f}",
                f"price_monthly max       : {max(monthly):,}",
                f"Harga < 100rb           : {low_price}",
                f"Harga > 50jt            : {high_price}",
            ]
        )
    lines.append("")
    lines.append("Top 10 kecamatan:")
    for name, count in subdistrict_counts.most_common(10):
        lines.append(f"  {name}: {count}")
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"Dataset final: {unique} listing")
    print(f"CSV  : {csv_path}")
    print(f"JSONL: {jsonl_path}")
    print(f"Laporan validasi: {report_path}")
    print(f"Duplikat dihapus: {duplicates}")
    print(f"Missing price_monthly: {missing_price}")
    print(f"Missing koordinat: {missing_coord}")
    print(f"Lokasi unik (kecamatan): {len(subdistrict_counts)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
