#!/usr/bin/env python3
"""Reproducible cleaning pipeline for the Mamikos Surabaya dataset.

Input : data/surabaya_kos.csv + data/raw_details.jsonl
Output: data/kos_surabaya_clean_v2.csv, data/kos_surabaya_clean_v2.parquet,
        reports/data_dictionary.csv, reports/clean_v2_summary.json

The pipeline never drops rows. Scope and quality problems are represented as
explicit flags so downstream modeling can filter deliberately.

Run from the project root:
    python3 ai/src/data/preprocess.py
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_RAW = ROOT / "data" / "surabaya_kos.csv"
DEFAULT_DETAILS = ROOT / "data" / "raw_details.jsonl"
DEFAULT_OUT_CSV = ROOT / "data" / "kos_surabaya_clean_v2.csv"
DEFAULT_OUT_PARQUET = ROOT / "data" / "kos_surabaya_clean_v2.parquet"
DEFAULT_DICTIONARY = ROOT / "reports" / "data_dictionary.csv"
DEFAULT_SUMMARY = ROOT / "reports" / "clean_v2_summary.json"

SCHEMA_VERSION = "v2"
CURRENT_YEAR = 2026

CITY_CENTER = (-7.2458, 112.7378)
CAMPUSES = {
    "ITS": (-7.2823, 112.7949),
    "UBAYA": (-7.3197, 112.7676),
    "UINSA": (-7.3226, 112.7317),
    "UK_Petra": (-7.3394, 112.7378),
    "UNAIR_B": (-7.2735, 112.7578),
    "UNAIR_C": (-7.2683, 112.7838),
    "UNESA_Ketintang": (-7.3125, 112.7272),
    "UPN_Veteran": (-7.3332, 112.7883),
}

SURABAYA_BBOX = {"lat_min": -7.6, "lat_max": -7.0, "lon_min": 112.4, "lon_max": 112.95}
COORD_FAR_KM = 8.0
COORD_INVALID_KM = 15.7

PRICE_MIN = 100_000
PRICE_MAX = 50_000_000
PRICE_PER_M2_MIN = 15_000
PRICE_PER_M2_MAX = 400_000
TITLE_PRICE_TOL_ABS = 50_000
TITLE_PRICE_TOL_PCT = 0.01

SIZE_MIN_M2 = 4.0
SIZE_MAX_M2 = 100.0
SIZE_DIM_MAX = 20.0

SUBDISTRICT_ALIASES = {
    "mjs": "Tenggilis Mejoyo",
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

FACILITY_COLUMNS = [
    "fac_bath_air_panas",
    "fac_bath_bak_mandi",
    "fac_bath_bathtub",
    "fac_bath_ember_mandi",
    "fac_bath_k_mandi_dalam",
    "fac_bath_k_mandi_luar",
    "fac_bath_kloset_duduk",
    "fac_bath_kloset_jongkok",
    "fac_bath_shower",
    "fac_bath_wastafel",
    "fac_near_apotek_klinik",
    "fac_near_atm_bank",
    "fac_near_halte_bus_pos_ojek",
    "fac_near_kampus_sekolah",
    "fac_near_masjid",
    "fac_near_mini_market_warung_kelontong",
    "fac_near_pusat_belanja_mall",
    "fac_near_warung_makan_rumah_makan",
    "fac_park_parkir_mobil",
    "fac_park_parkir_motor",
    "fac_park_parkir_sepeda",
    "fac_room_ac",
    "fac_room_bantal",
    "fac_room_cermin",
    "fac_room_cleaning_service",
    "fac_room_dapur_pribadi",
    "fac_room_dispenser",
    "fac_room_guling",
    "fac_room_jendela",
    "fac_room_kasur",
    "fac_room_kipas_angin",
    "fac_room_kulkas",
    "fac_room_kursi",
    "fac_room_lemari_storage",
    "fac_room_meja",
    "fac_room_meja_makan",
    "fac_room_meja_rias",
    "fac_room_microwave",
    "fac_room_sofa",
    "fac_room_tv",
    "fac_room_ventilasi",
    "fac_room_wastafel",
    "fac_room_water_heater",
    "fac_room_wifi",
    "fac_share_air_jernih",
    "fac_share_balcon",
    "fac_share_bebas_banjir",
    "fac_share_cctv",
    "fac_share_dapur",
    "fac_share_dispenser",
    "fac_share_duplikat_gerbang_kos",
    "fac_share_gazebo",
    "fac_share_joglo",
    "fac_share_jual_makanan",
    "fac_share_k_mandi_luar",
    "fac_share_kartu_akses_masuk",
    "fac_share_kompor",
    "fac_share_kulkas",
    "fac_share_kunci_gerbang",
    "fac_share_laundry",
    "fac_share_locker",
    "fac_share_meja_umum",
    "fac_share_mesin_cuci",
    "fac_share_mushola",
    "fac_share_pengurus_kos",
    "fac_share_penjaga_kos",
    "fac_share_r_cuci",
    "fac_share_r_jemur",
    "fac_share_r_keluarga",
    "fac_share_r_makan",
    "fac_share_r_santai",
    "fac_share_r_tamu",
    "fac_share_rice_cooker",
    "fac_share_rooftop",
    "fac_share_taman",
    "fac_share_tv",
    "fac_share_wifi",
]

FACILITY_MAP = {
    "facilities_room": {
        "kasur": ["fac_room_kasur"],
        "lemari / storage": ["fac_room_lemari_storage"],
        "lemari pakaian": ["fac_room_lemari_storage"],
        "bantal": ["fac_room_bantal"],
        "jendela": ["fac_room_jendela"],
        "meja": ["fac_room_meja"],
        "kursi": ["fac_room_kursi"],
        "ac": ["fac_room_ac"],
        "ventilasi": ["fac_room_ventilasi"],
        "guling": ["fac_room_guling"],
        "cermin": ["fac_room_cermin"],
        "kipas angin": ["fac_room_kipas_angin"],
        "wastafel": ["fac_room_wastafel"],
        "tv": ["fac_room_tv"],
        "tv kabel": ["fac_room_tv"],
        "cleaning service": ["fac_room_cleaning_service"],
        "kulkas": ["fac_room_kulkas"],
        "meja rias": ["fac_room_meja_rias"],
        "dapur pribadi": ["fac_room_dapur_pribadi"],
        "meja makan": ["fac_room_meja_makan"],
        "water heater": ["fac_room_water_heater"],
        "sofa": ["fac_room_sofa"],
        "dispenser": ["fac_room_dispenser"],
        "microwave": ["fac_room_microwave"],
        "wifi": ["fac_room_wifi"],
    },
    "facilities_bath": {
        "kloset duduk": ["fac_bath_kloset_duduk"],
        "k. mandi dalam": ["fac_bath_k_mandi_dalam"],
        "k. mandi luar": ["fac_bath_k_mandi_luar"],
        "shower": ["fac_bath_shower"],
        "kloset jongkok": ["fac_bath_kloset_jongkok"],
        "ember mandi": ["fac_bath_ember_mandi"],
        "bak mandi": ["fac_bath_bak_mandi"],
        "wastafel": ["fac_bath_wastafel"],
        "air panas": ["fac_bath_air_panas"],
        "bathtub": ["fac_bath_bathtub"],
    },
    "facilities_share": {
        "wifi": ["fac_share_wifi"],
        "dapur": ["fac_share_dapur"],
        "dapur bersama": ["fac_share_dapur"],
        "jemuran": ["fac_share_r_jemur"],
        "r. jemur": ["fac_share_r_jemur"],
        "r.jemur": ["fac_share_r_jemur"],
        "kulkas": ["fac_share_kulkas"],
        "kulkas bersama": ["fac_share_kulkas"],
        "k. mandi luar": ["fac_share_k_mandi_luar"],
        "kamar mandi luar - wc duduk": ["fac_share_k_mandi_luar"],
        "kamar mandi luar - wc jongkok": ["fac_share_k_mandi_luar"],
        "cctv": ["fac_share_cctv"],
        "r. cuci": ["fac_share_r_cuci"],
        "r.cuci": ["fac_share_r_cuci"],
        "kompor": ["fac_share_kompor"],
        "balcon": ["fac_share_balcon"],
        "pengurus kos": ["fac_share_pengurus_kos"],
        "r. tamu": ["fac_share_r_tamu"],
        "r.tamu": ["fac_share_r_tamu"],
        "r. santai": ["fac_share_r_santai"],
        "r.santai": ["fac_share_r_santai"],
        "penjaga kos": ["fac_share_penjaga_kos"],
        "duplikat gerbang kos": ["fac_share_duplikat_gerbang_kos"],
        "air jernih": ["fac_share_air_jernih"],
        "r. makan": ["fac_share_r_makan"],
        "tv": ["fac_share_tv"],
        "tv bersama": ["fac_share_tv"],
        "bebas banjir": ["fac_share_bebas_banjir"],
        "dispenser": ["fac_share_dispenser"],
        "dispenser bersama": ["fac_share_dispenser"],
        "r. keluarga": ["fac_share_r_keluarga"],
        "r.keluarga": ["fac_share_r_keluarga"],
        "taman": ["fac_share_taman"],
        "laundry": ["fac_share_laundry"],
        "jual makanan": ["fac_share_jual_makanan"],
        "mesin cuci": ["fac_share_mesin_cuci"],
        "kunci gerbang": ["fac_share_kunci_gerbang"],
        "meja umum": ["fac_share_meja_umum"],
        "mushola": ["fac_share_mushola"],
        "rice cooker": ["fac_share_rice_cooker"],
        "rooftop": ["fac_share_rooftop"],
        "gazebo": ["fac_share_gazebo"],
        "kartu akses masuk": ["fac_share_kartu_akses_masuk"],
        "locker": ["fac_share_locker"],
        "loker": ["fac_share_locker"],
        "joglo": ["fac_share_joglo"],
    },
    "facilities_park": {
        "parkir motor": ["fac_park_parkir_motor"],
        "parkir sepeda": ["fac_park_parkir_sepeda"],
        "parkir mobil": ["fac_park_parkir_mobil"],
        "parkir motor & sepeda": ["fac_park_parkir_motor", "fac_park_parkir_sepeda"],
    },
    "facilities_near": {
        "mini market / warung kelontong": ["fac_near_mini_market_warung_kelontong"],
        "warung makan / rumah makan": ["fac_near_warung_makan_rumah_makan"],
        "atm / bank": ["fac_near_atm_bank"],
        "kampus / sekolah": ["fac_near_kampus_sekolah"],
        "apotek / klinik": ["fac_near_apotek_klinik"],
        "masjid": ["fac_near_masjid"],
        "pusat belanja / mall": ["fac_near_pusat_belanja_mall"],
        "halte bus / pos ojek": ["fac_near_halte_bus_pos_ojek"],
    },
}

NEGATION_PATTERNS = [
    r"tidak\s+(?:termasuk|ikut|free|gratis)\s+listrik",
    r"listrik\s+(?:tidak|tdk|gak|ga|nggak|bukan)\s+(?:termasuk|free|gratis)",
    r"(?:di\s*luar|diluar|di luar)\s+(?:harga|biaya)",
    r"listrik\s+(?:token|prabayar|sendiri|terpisah|bayar\s+sendiri)",
    r"token\s+listrik",
    r"belum\s+termasuk\s+listrik",
    r"listrik\s+belum\s+termasuk",
    r"exclude\s+listrik",
    r"tidak\s+free\s+listrik",
    r"bayar\s+listrik",
    r"listrik\s+di\s*tanggung\s+penyewa",
    r"listrik[^.|]{0,30}(?:tidak|tdk|gak|ga|nggak|bukan)\s+(?:termasuk|free|gratis)",
    r"listrik[^.|]{0,30}(?:di\s*luar|diluar)",
    r"listrik[^.|]{0,30}(?:token|bayar|sendiri)",
]

INCLUSION_PATTERNS = [
    r"termasuk\s+listrik",
    r"listrik\s+termasuk",
    r"sudah\s+termasuk\s+listrik",
    r"listrik\s+sudah\s+termasuk",
    r"free\s+listrik",
    r"listrik\s+free",
    r"gratis\s+listrik",
    r"listrik\s+gratis",
    r"include\s+listrik",
    r"listrik\s+include",
    r"harga\s+termasuk\s+listrik",
    r"listrik[^.|]{0,30}sudah\s+termasuk",
    r"listrik[^.|]{0,30}semua\s+sudah\s+termasuk",
    r"listrik[^.|]{0,30}termasuk\s+(?:dalam|di)",
    r"listrik[^.|]{0,30}(?:free|gratis|include)",
]

COLUMN_META = {
    "listing_id": ("ID unik listing Mamikos.", "id", "raw"),
    "url": ("URL listing; identifier, bukan fitur.", "id", "raw"),
    "room_title": ("Judul listing; dipakai untuk grouping, bukan fitur.", "audit", "raw"),
    "city": ("Kota hasil normalisasi.", "filter", "raw"),
    "subdistrict_raw": ("Kecamatan asli sebelum normalisasi.", "audit", "raw"),
    "subdistrict": ("Kecamatan ternormalisasi (MJS -> Tenggilis Mejoyo).", "feature", "raw"),
    "subdistrict_imputed": ("True jika subdistrict diubah dari nilai asli.", "audit", "derived"),
    "property_category": ("kos atau kontrakan; filter-only, bukan fitur default.", "filter", "derived"),
    "is_kontrakan": ("True jika listing adalah kontrakan.", "filter", "derived"),
    "flag_out_of_scope": ("True jika city bukan Kota Surabaya (mis. Waru/Sidoarjo).", "filter", "derived"),
    "latitude": ("Latitude valid; NaN jika koordinat invalid.", "feature", "raw"),
    "longitude": ("Longitude valid; NaN jika koordinat invalid.", "feature", "raw"),
    "latitude_raw": ("Latitude asli sebelum validasi.", "audit", "raw"),
    "longitude_raw": ("Longitude asli sebelum validasi.", "audit", "raw"),
    "flag_coord_invalid": ("True jika koordinat di luar bbox Surabaya atau >15.7 km dari median kecamatan.", "filter", "derived"),
    "coord_invalid_reason": ("missing, outside_bbox, far_from_subdistrict, atau kosong.", "audit", "derived"),
    "flag_coord_far_from_subdistrict": ("True jika 8-15.7 km dari median kecamatan; koordinat dipertahankan.", "filter", "derived"),
    "coord_dist_to_subdistrict_km": ("Jarak haversine ke median koordinat kecamatan (km).", "audit", "derived"),
    "dist_city_center_km": ("Jarak haversine ke Tugu Pahlawan (-7.2458, 112.7378) km.", "feature", "derived"),
    "dist_nearest_campus_km": ("Jarak haversine ke kampus terdekat (km).", "feature", "derived"),
    "nearest_campus": ("Label kampus terdekat.", "feature", "derived"),
    "gender": ("Kode gender mentah.", "audit", "raw"),
    "gender_label": ("putra, putri, atau campur.", "feature", "raw"),
    "kost_type": ("Tipe kamar mentah (409 nilai unik).", "audit", "raw"),
    "kost_type_bucket": ("Bucket: non_ac, ekonomi, standar, executive, vip, premium, other, unknown.", "feature", "derived"),
    "kost_type_missing": ("True jika kost_type kosong.", "feature", "derived"),
    "size_raw": ("Ukuran mentah dari listing.", "audit", "raw"),
    "size_length": ("Panjang (m) dari size_raw atau raw.", "feature", "derived"),
    "size_width": ("Lebar (m) dari size_raw atau raw.", "feature", "derived"),
    "size_m2": ("Luas m2; NaN jika tidak bisa diparse. Tidak diimputasi di sini.", "feature", "derived"),
    "size_m2_source": ("raw, parsed_size_raw, atau missing.", "audit", "derived"),
    "size_parse_status": ("Status parser: raw, parsed_size_raw, parsed_size_raw_range, parsed_size_raw_area, missing, unparsed.", "audit", "derived"),
    "size_m2_missing": ("True jika size_m2 kosong.", "feature", "derived"),
    "flag_size_invalid": ("True jika size_m2 tidak bisa diparse.", "filter", "derived"),
    "flag_size_outlier": ("True jika luas <4 atau >100 m2, atau dimensi >20 m.", "filter", "derived"),
    "available_room": ("Jumlah kamar tersedia; status, bukan driver harga.", "leakage", "raw"),
    "building_year": ("Tahun bangun valid; NaN jika 0/tidak masuk akal.", "feature", "raw"),
    "building_year_missing": ("True jika building_year kosong/invalid.", "feature", "derived"),
    "building_age": ("CURRENT_YEAR - building_year.", "feature", "derived"),
    "price_monthly": ("Target: harga bulanan IDR.", "target", "raw"),
    "price_monthly_source": ("monthly atau hasil konversi periode lain.", "leakage", "raw"),
    "price_yearly": ("Harga tahunan; leakage.", "leakage", "raw"),
    "price_quarterly": ("Harga triwulanan; leakage.", "leakage", "raw"),
    "price_weekly": ("Harga mingguan; leakage.", "leakage", "raw"),
    "price_daily": ("Harga harian; leakage.", "leakage", "raw"),
    "price_semiannual": ("Harga 6 bulan; leakage.", "leakage", "raw"),
    "price_title_time": ("Teks harga di judul; leakage.", "leakage", "raw"),
    "title_price": ("Harga hasil parse price_title_time; leakage.", "leakage", "derived"),
    "title_price_unit": ("Satuan harga judul: bulan, hari, 6 bulan.", "leakage", "derived"),
    "price_remark": ("Catatan harga; leakage/teks.", "leakage", "raw"),
    "price_tag": ("Tag harga (murah/eksklusif); leakage.", "leakage", "raw"),
    "price_per_m2": ("price_monthly / size_m2; leakage.", "leakage", "derived"),
    "offers_yearly": ("True jika price_yearly tersedia; leakage.", "leakage", "derived"),
    "offers_quarterly": ("True jika price_quarterly tersedia; leakage.", "leakage", "derived"),
    "offers_weekly": ("True jika price_weekly tersedia; leakage.", "leakage", "derived"),
    "offers_daily": ("True jika price_daily tersedia; leakage.", "leakage", "derived"),
    "offers_semiannual": ("True jika price_semiannual tersedia; leakage.", "leakage", "derived"),
    "flag_price_out_of_range": ("True jika price_monthly <100rb atau >50jt (SCRAPPING.md).", "filter", "derived"),
    "flag_price_per_m2_extreme": ("True jika price_per_m2 <15rb atau >400rb.", "filter", "derived"),
    "flag_price_title_mismatch": ("True jika title_price beda >1% dan >50rb dari harga periode yang sesuai.", "filter", "derived"),
    "flag_price_any": ("Gabungan flag harga.", "filter", "derived"),
    "electricity_included": ("termasuk, tidak, atau tidak_diketahui; gabungan facilities_price + teks.", "feature_optional", "derived"),
    "electricity_source": ("facilities_price, price_remark, description, kombinasi, atau none.", "audit", "derived"),
    "electricity_evidence": ("Cuplikan teks yang mendasari label listrik.", "audit", "derived"),
    "facilities_room": ("Fasilitas kamar mentah.", "audit", "raw"),
    "facilities_bath": ("Fasilitas kamar mandi mentah.", "audit", "raw"),
    "facilities_share": ("Fasilitas bersama mentah.", "audit", "raw"),
    "facilities_park": ("Fasilitas parkir mentah.", "audit", "raw"),
    "facilities_near": ("Fasilitas sekitar mentah.", "audit", "raw"),
    "facilities_price": ("Info listrik terstruktur dari Mamikos.", "audit", "raw"),
    "facilities_all": ("Fasilitas unik non-near.", "audit", "raw"),
    "facility_total": ("Jumlah kemunculan fasilitas non-near (duplikat lintas kategori dihitung).", "feature", "raw"),
    "facility_unique_count": ("Jumlah fasilitas unik non-near (facilities_all).", "feature", "derived"),
    "facility_feature_count": ("Jumlah flag fac_* non-near yang bernilai 1.", "feature", "derived"),
    "near_facility_count": ("Jumlah flag fac_near_* yang bernilai 1.", "feature", "derived"),
    "facility_count": ("facility_feature_count + near_facility_count (termasuk near).", "feature", "derived"),
    "has_paid_facility": ("Proxy teks: price_remark menyebut biaya/bayar/tambahan/deposit; audit-only.", "feature_optional", "derived"),
    "near_info_available": ("True jika facilities_near tidak kosong.", "audit", "derived"),
    "has_ac": ("True jika ada AC.", "feature", "derived"),
    "has_private_bathroom": ("True jika ada kamar mandi dalam.", "feature", "derived"),
    "has_wifi": ("True jika ada WiFi kamar atau bersama.", "feature", "derived"),
    "has_hot_water": ("True jika ada water heater atau air panas.", "feature", "derived"),
    "has_car_parking": ("True jika ada parkir mobil.", "feature", "derived"),
    "is_furnished": ("True jika ada kasur DAN lemari/storage.", "feature", "derived"),
    "booking_type": ("Tipe booking; metadata.", "leakage", "raw"),
    "is_booking": ("Platform flag; leakage.", "leakage", "raw"),
    "is_mamirooms": ("Platform flag; leakage.", "leakage", "raw"),
    "goldplus_status": ("Platform flag; leakage.", "leakage", "raw"),
    "level_name": ("Platform flag; leakage.", "leakage", "raw"),
    "rating": ("Popularitas; leakage.", "leakage", "raw"),
    "review_count": ("Popularitas; leakage.", "leakage", "raw"),
    "view_count": ("Popularitas; leakage.", "leakage", "raw"),
    "love_count": ("Popularitas; leakage.", "leakage", "raw"),
    "scraped_at": ("Waktu scraping; metadata.", "metadata", "raw"),
    "parse_status": ("Status parsing raw; audit.", "audit", "raw"),
    "coord_group_exact": ("Grup koordinat exact; untuk split.", "audit", "derived"),
    "coord_group_100m": ("Grup koordinat rounded 4 desimal (~11 m); untuk split.", "audit", "derived"),
    "title_group": ("Grup judul ternormalisasi; untuk split.", "audit", "derived"),
    "property_group": ("Union coord exact + coord ~11m + judul ternormalisasi; pakai untuk GroupKFold.", "split", "derived"),
    "schema_version": ("Versi schema dataset.", "metadata", "derived"),
}


def read_raw(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise SystemExit(f"Raw dataset not found: {path}")
    return pd.read_csv(path)


def read_descriptions(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame(columns=["listing_id", "description"])
    rows = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            record = json.loads(line)
            rows.append(
                {
                    "listing_id": record.get("listing_id"),
                    "description": record.get("description"),
                }
            )
    return pd.DataFrame(rows)


def haversine_km(lat1, lon1, lat2, lon2):
    radius = 6371.0
    lat1_rad = np.radians(lat1)
    lat2_rad = np.radians(lat2)
    dlat = lat2_rad - lat1_rad
    dlon = np.radians(np.asarray(lon2) - np.asarray(lon1))
    a = np.sin(dlat / 2) ** 2 + np.cos(lat1_rad) * np.cos(lat2_rad) * np.sin(dlon / 2) ** 2
    return 2 * radius * np.arcsin(np.sqrt(a))


def split_items(value) -> list[str]:
    if not isinstance(value, str):
        return []
    return [item.strip() for item in value.split("|") if item.strip()]


def normalize_item(value: str) -> str:
    text = value.strip().lower()
    text = re.sub(r"\s+", " ", text)
    return text


def normalize_title(value) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.lower().replace("&", " dan ")
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"^(kost|kos)\s+", "", text)
    text = re.sub(r"\s+(surabaya|kota surabaya)$", "", text)
    return text or None


def normalize_url_slug(value) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    slug = value.rstrip("/").split("/")[-1]
    slug = re.sub(r"-\d+$", "", slug)
    slug = slug.replace("-", " ").replace("_", " ")
    return normalize_title(slug)


def parse_size(value):
    length = width = area = np.nan
    if not isinstance(value, str) or not value.strip():
        return length, width, area, "missing", True
    text = value.strip().lower().replace(",", ".")
    text = re.sub(r"\.+", ".", text)
    text = text.replace("*", "x").replace("m2", "").replace("m²", "")
    text = text.replace("m", "")
    text = re.sub(r"\s+", "", text)
    match = re.match(r"^(\d+(?:\.\d+)?)x(\d+(?:\.\d+)?)$", text)
    if match:
        length = float(match.group(1))
        width = float(match.group(2))
        area = round(length * width, 4)
        return length, width, area, "parsed_size_raw", False
    match = re.search(r"(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)", text)
    if match:
        low, high = float(match.group(1)), float(match.group(2))
        area = round((low + high) / 2, 4)
        return length, width, area, "parsed_size_raw_range", False
    match = re.match(r"^(\d+(?:\.\d+)?)$", text)
    if match:
        area = round(float(match.group(1)), 4)
        return length, width, area, "parsed_size_raw_area", False
    return length, width, area, "unparsed", True


def parse_title_price(value):
    if not isinstance(value, str) or not value.strip():
        return np.nan, "unknown"
    text = value.lower().replace(".", "").replace(",", "")
    match = re.search(r"(\d+)\s*/\s*([a-z0-9 ]+)", text)
    if not match:
        return np.nan, "unknown"
    price = int(match.group(1))
    unit = re.sub(r"\s+", " ", match.group(2)).strip()
    return price, unit


def find_first(patterns, text):
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return match
    return None


def electricity_label(facilities_price, remark, description):
    price_text = str(facilities_price).lower() if isinstance(facilities_price, str) else ""
    remark_text = str(remark).lower() if isinstance(remark, str) else ""
    description_text = str(description).lower() if isinstance(description, str) else ""
    text = " ".join([remark_text, description_text]).strip()
    text = re.sub(r"\s+", " ", text)

    structured = None
    if "tidak termasuk listrik" in price_text:
        structured = "tidak"
    elif "termasuk listrik" in price_text:
        structured = "termasuk"

    neg = find_first(NEGATION_PATTERNS, text)
    inc = find_first(INCLUSION_PATTERNS, text)

    label = "tidak_diketahui"
    source = "none"
    evidence = ""

    if neg:
        label = "tidak"
        source = "price_remark" if remark_text else "description"
        evidence = neg.group(0)
    elif inc:
        label = "termasuk"
        source = "price_remark" if remark_text else "description"
        evidence = inc.group(0)
    elif structured:
        label = structured
        source = "facilities_price"

    if structured and text and (neg or inc):
        source = "facilities_price+text"

    if evidence:
        start = max(0, text.find(evidence) - 40)
        evidence = text[start : start + 160].strip()

    return label, source, evidence


def kost_type_bucket(value) -> str:
    if not isinstance(value, str) or not value.strip():
        return "unknown"
    text = value.strip().lower()
    text = re.sub(r"\s+", " ", text)
    if re.search(r"\b(non[\s-]?ac|tanpa ac|kipas|fan)\b", text):
        return "non_ac"
    if "vvip" in text or "vip" in text:
        return "vip"
    if re.search(r"executive|eksekutif|exclusive|eksklusif|eksklusiv|excecutive|exevutive|executiv|excecutive|excutive|exe\b", text):
        return "executive"
    if re.search(r"premium|premier|deluxe|duluxe|superior|suite|luxury|platinum|gold|royal|signature", text):
        return "premium"
    if re.search(r"ekonomi|ekonomis|hemat|budget|murah|sederhana", text):
        return "ekonomi"
    if re.search(r"standar|standart|standard|std|stardart|reguler|regular|biasa|normal", text):
        return "standar"
    return "other"


def build_facility_flags(df: pd.DataFrame) -> pd.DataFrame:
    flags = pd.DataFrame(False, index=df.index, columns=FACILITY_COLUMNS)
    for category, mapping in FACILITY_MAP.items():
        for idx, value in df[category].items():
            for item in split_items(value):
                targets = mapping.get(normalize_item(item))
                if targets:
                    for target in targets:
                        flags.at[idx, target] = True
    return flags


def build_groups(df: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    valid = df["latitude"].notna() & df["longitude"].notna()
    coord_exact = pd.Series("", index=df.index, dtype=object)
    coord_exact.loc[valid] = (
        df.loc[valid, "latitude"].round(6).astype(str)
        + "_"
        + df.loc[valid, "longitude"].round(6).astype(str)
    )
    coord_100m = pd.Series("", index=df.index, dtype=object)
    coord_100m.loc[valid] = (
        df.loc[valid, "latitude"].round(4).astype(str)
        + "_"
        + df.loc[valid, "longitude"].round(4).astype(str)
    )
    out["coord_group_exact"] = coord_exact
    out["coord_group_100m"] = coord_100m
    out["title_group"] = df["room_title"].map(normalize_title).fillna("")

    parent = list(range(len(df)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    keys = [out["coord_group_exact"], out["coord_group_100m"], out["title_group"]]
    for key in keys:
        groups = pd.Series(range(len(df)), index=df.index).groupby(key)
        for name, idxs in groups:
            if name == "" or name is None or (isinstance(name, float) and math.isnan(name)):
                continue
            idxs = list(idxs)
            first = idxs[0]
            for idx in idxs[1:]:
                union(first, idx)

    roots = [find(i) for i in range(len(df))]
    root_to_id = {}
    group_ids = []
    for root in roots:
        if root not in root_to_id:
            root_to_id[root] = f"pg_{len(root_to_id) + 1:05d}"
        group_ids.append(root_to_id[root])
    out["property_group"] = group_ids
    return out


def build_dataset(raw: pd.DataFrame, descriptions: pd.DataFrame) -> pd.DataFrame:
    df = raw.copy()
    if not descriptions.empty:
        df = df.merge(descriptions, on="listing_id", how="left")
    else:
        df["description"] = None

    df["city"] = df["city"].fillna("").astype(str).str.strip()
    df["subdistrict_raw"] = df["subdistrict"]
    normalized = df["subdistrict"].fillna("").astype(str).str.strip()
    normalized_key = normalized.str.lower()
    normalized = normalized.where(~normalized_key.isin(SUBDISTRICT_ALIASES), normalized_key.map(SUBDISTRICT_ALIASES))
    df["subdistrict"] = normalized
    df["subdistrict_imputed"] = df["subdistrict_raw"].fillna("").astype(str).str.strip() != normalized

    df["property_category"] = np.where(
        df["room_title"].fillna("").str.lower().str.contains(r"\bkontrakan\b", regex=True),
        "kontrakan",
        "kos",
    )
    df["is_kontrakan"] = df["property_category"].eq("kontrakan")
    df["flag_out_of_scope"] = df["city"].ne("Kota Surabaya")

    lat = pd.to_numeric(df["latitude"], errors="coerce")
    lon = pd.to_numeric(df["longitude"], errors="coerce")
    df["latitude_raw"] = lat
    df["longitude_raw"] = lon
    in_bbox = lat.between(SURABAYA_BBOX["lat_min"], SURABAYA_BBOX["lat_max"]) & lon.between(
        SURABAYA_BBOX["lon_min"], SURABAYA_BBOX["lon_max"]
    )

    med = (
        df.loc[in_bbox, ["subdistrict", "latitude", "longitude"]]
        .groupby("subdistrict")[["latitude", "longitude"]]
        .median()
    )
    for _ in range(2):
        iter_dist = pd.Series(np.nan, index=df.index, dtype=float)
        for idx in df.index[in_bbox]:
            sub = df.at[idx, "subdistrict"]
            if sub in med.index:
                iter_dist.at[idx] = float(
                    haversine_km(
                        lat.at[idx],
                        lon.at[idx],
                        med.at[sub, "latitude"],
                        med.at[sub, "longitude"],
                    )
                )
        keep = in_bbox & (iter_dist < COORD_FAR_KM)
        med = (
            df.loc[keep, ["subdistrict", "latitude", "longitude"]]
            .groupby("subdistrict")[["latitude", "longitude"]]
            .median()
        )
    dist_to_med = pd.Series(np.nan, index=df.index, dtype=float)
    for idx in df.index[lat.notna() & lon.notna()]:
        sub = df.at[idx, "subdistrict"]
        if sub in med.index:
            dist_to_med.at[idx] = float(
                haversine_km(lat.at[idx], lon.at[idx], med.at[sub, "latitude"], med.at[sub, "longitude"])
            )
    df["coord_dist_to_subdistrict_km"] = dist_to_med

    reason = pd.Series("", index=df.index, dtype=object)
    reason[lat.isna() | lon.isna()] = "missing"
    reason[~in_bbox & lat.notna() & lon.notna()] = "outside_bbox"
    reason[in_bbox & (dist_to_med > COORD_INVALID_KM)] = "far_from_subdistrict"
    df["coord_invalid_reason"] = reason
    df["flag_coord_invalid"] = reason.ne("")
    df["latitude"] = np.where(df["flag_coord_invalid"], np.nan, lat)
    df["longitude"] = np.where(df["flag_coord_invalid"], np.nan, lon)
    df["flag_coord_far_from_subdistrict"] = (
        ~df["flag_coord_invalid"] & (dist_to_med > COORD_FAR_KM)
    )

    valid_coord = df["latitude"].notna() & df["longitude"].notna()
    df["dist_city_center_km"] = np.nan
    df.loc[valid_coord, "dist_city_center_km"] = haversine_km(
        df.loc[valid_coord, "latitude"],
        df.loc[valid_coord, "longitude"],
        CITY_CENTER[0],
        CITY_CENTER[1],
    )
    campus_distances = {}
    for name, (clat, clon) in CAMPUSES.items():
        campus_distances[name] = haversine_km(
            df.loc[valid_coord, "latitude"],
            df.loc[valid_coord, "longitude"],
            clat,
            clon,
        )
    campus_df = pd.DataFrame(campus_distances, index=df.index[valid_coord])
    df["nearest_campus"] = None
    df.loc[valid_coord, "nearest_campus"] = campus_df.idxmin(axis=1)
    df["dist_nearest_campus_km"] = np.nan
    df.loc[valid_coord, "dist_nearest_campus_km"] = campus_df.min(axis=1)

    parsed = df["size_raw"].map(parse_size)
    df["size_length_parsed"] = parsed.map(lambda x: x[0])
    df["size_width_parsed"] = parsed.map(lambda x: x[1])
    df["size_area_parsed"] = parsed.map(lambda x: x[2])
    df["size_parse_status"] = parsed.map(lambda x: x[3])

    raw_size = pd.to_numeric(df["size_m2"], errors="coerce")
    raw_size = raw_size.where(raw_size > 0)
    df["size_m2"] = raw_size.fillna(df["size_area_parsed"])
    df["size_m2_source"] = np.select(
        [raw_size.notna(), df["size_area_parsed"].notna()],
        ["raw", "parsed_size_raw"],
        default="missing",
    )
    df["size_length"] = pd.to_numeric(df["size_length"], errors="coerce").fillna(df["size_length_parsed"])
    df["size_width"] = pd.to_numeric(df["size_width"], errors="coerce").fillna(df["size_width_parsed"])
    df["size_m2_missing"] = df["size_m2"].isna()
    df["flag_size_invalid"] = df["size_m2"].isna()
    df["flag_size_outlier"] = (
        df["size_m2"].notna()
        & (
            (df["size_m2"] < SIZE_MIN_M2)
            | (df["size_m2"] > SIZE_MAX_M2)
            | (df["size_length"].fillna(0) > SIZE_DIM_MAX)
            | (df["size_width"].fillna(0) > SIZE_DIM_MAX)
        )
    )

    year = pd.to_numeric(df["building_year"], errors="coerce")
    year = year.where((year >= 1900) & (year <= CURRENT_YEAR))
    df["building_year"] = year
    df["building_year_missing"] = year.isna()
    df["building_age"] = CURRENT_YEAR - year

    df["offers_yearly"] = df["price_yearly"].notna()
    df["offers_quarterly"] = df["price_quarterly"].notna()
    df["offers_weekly"] = df["price_weekly"].notna()
    df["offers_daily"] = df["price_daily"].notna()
    df["offers_semiannual"] = df["price_semiannual"].notna()

    title = df["price_title_time"].map(parse_title_price)
    df["title_price"] = title.map(lambda x: x[0])
    df["title_price_unit"] = title.map(lambda x: x[1])
    df["price_per_m2"] = np.where(df["size_m2"] > 0, df["price_monthly"] / df["size_m2"], np.nan)

    price = pd.to_numeric(df["price_monthly"], errors="coerce")
    df["flag_price_out_of_range"] = (price < PRICE_MIN) | (price > PRICE_MAX)
    df["flag_price_per_m2_extreme"] = (
        df["price_per_m2"].notna()
        & ((df["price_per_m2"] < PRICE_PER_M2_MIN) | (df["price_per_m2"] > PRICE_PER_M2_MAX))
    )

    def mismatch(row):
        unit = row["title_price_unit"]
        title_price = row["title_price"]
        if pd.isna(title_price):
            return False
        if unit == "bulan":
            reference = row["price_monthly"]
            tolerance = TITLE_PRICE_TOL_PCT * abs(reference)
        elif unit == "hari" and pd.notna(row["price_daily"]):
            reference = row["price_daily"]
            tolerance = max(TITLE_PRICE_TOL_ABS, TITLE_PRICE_TOL_PCT * abs(reference))
        elif unit == "6 bulan" and pd.notna(row["price_semiannual"]):
            reference = row["price_semiannual"]
            tolerance = max(TITLE_PRICE_TOL_ABS, TITLE_PRICE_TOL_PCT * abs(reference))
        else:
            return False
        return abs(title_price - reference) > tolerance

    df["flag_price_title_mismatch"] = df.apply(mismatch, axis=1)
    df["flag_price_any"] = (
        df["flag_price_out_of_range"]
        | df["flag_price_per_m2_extreme"]
        | df["flag_price_title_mismatch"]
    )

    electricity = df.apply(
        lambda row: electricity_label(row["facilities_price"], row["price_remark"], row["description"]),
        axis=1,
    )
    df["electricity_included"] = electricity.map(lambda x: x[0])
    df["electricity_source"] = electricity.map(lambda x: x[1])
    df["electricity_evidence"] = electricity.map(lambda x: x[2])

    flags = build_facility_flags(df)
    df = pd.concat([df, flags], axis=1)
    non_near = [c for c in FACILITY_COLUMNS if not c.startswith("fac_near_")]
    near = [c for c in FACILITY_COLUMNS if c.startswith("fac_near_")]
    df["facility_total"] = pd.to_numeric(df["facility_total"], errors="coerce").fillna(0).astype(int)
    df["facility_unique_count"] = df["facilities_all"].map(
        lambda value: len({normalize_item(item) for item in split_items(value)})
    )
    df["facility_feature_count"] = flags[non_near].sum(axis=1).astype(int)
    df["near_facility_count"] = flags[near].sum(axis=1).astype(int)
    df["facility_count"] = df["facility_feature_count"] + df["near_facility_count"]
    df["has_paid_facility"] = (
        df["price_remark"].fillna("").str.lower().str.contains(
            r"biaya|bayar|tambahan|charge|deposit|\bdp\b", regex=True
        )
    )
    df["near_info_available"] = df["facilities_near"].map(lambda value: bool(split_items(value)))

    df["has_ac"] = flags["fac_room_ac"]
    df["has_private_bathroom"] = flags["fac_bath_k_mandi_dalam"]
    df["has_wifi"] = flags["fac_room_wifi"] | flags["fac_share_wifi"]
    df["has_hot_water"] = flags["fac_room_water_heater"] | flags["fac_bath_air_panas"]
    df["has_car_parking"] = flags["fac_park_parkir_mobil"]
    df["is_furnished"] = flags["fac_room_lemari_storage"] & flags["fac_room_kasur"]

    df["kost_type_bucket"] = df["kost_type"].map(kost_type_bucket)
    df["kost_type_missing"] = df["kost_type"].isna() | df["kost_type"].fillna("").str.strip().eq("")

    groups = build_groups(df)
    for col in ["coord_group_exact", "coord_group_100m", "title_group", "property_group"]:
        df[col] = groups[col]

    df["schema_version"] = SCHEMA_VERSION
    df = df.drop(
        columns=[
            "address",
            "kos_rule",
            "booking_rules",
            "description",
            "size_length_parsed",
            "size_width_parsed",
            "size_area_parsed",
        ],
        errors="ignore",
    )
    return df


def ordered_columns(df: pd.DataFrame) -> list[str]:
    front = [
        "schema_version",
        "listing_id",
        "url",
        "room_title",
        "city",
        "subdistrict_raw",
        "subdistrict",
        "subdistrict_imputed",
        "property_category",
        "is_kontrakan",
        "flag_out_of_scope",
        "latitude",
        "longitude",
        "latitude_raw",
        "longitude_raw",
        "flag_coord_invalid",
        "coord_invalid_reason",
        "flag_coord_far_from_subdistrict",
        "coord_dist_to_subdistrict_km",
        "dist_city_center_km",
        "dist_nearest_campus_km",
        "nearest_campus",
        "gender",
        "gender_label",
        "kost_type",
        "kost_type_bucket",
        "kost_type_missing",
        "size_raw",
        "size_length",
        "size_width",
        "size_m2",
        "size_m2_source",
        "size_parse_status",
        "size_m2_missing",
        "flag_size_invalid",
        "flag_size_outlier",
        "available_room",
        "building_year",
        "building_year_missing",
        "building_age",
        "price_monthly",
        "price_monthly_source",
        "price_yearly",
        "price_quarterly",
        "price_weekly",
        "price_daily",
        "price_semiannual",
        "price_title_time",
        "title_price",
        "title_price_unit",
        "price_remark",
        "price_tag",
        "price_per_m2",
        "offers_yearly",
        "offers_quarterly",
        "offers_weekly",
        "offers_daily",
        "offers_semiannual",
        "flag_price_out_of_range",
        "flag_price_per_m2_extreme",
        "flag_price_title_mismatch",
        "flag_price_any",
        "electricity_included",
        "electricity_source",
        "electricity_evidence",
        "facilities_room",
        "facilities_bath",
        "facilities_share",
        "facilities_park",
        "facilities_near",
        "facilities_price",
        "facilities_all",
        "facility_total",
        "facility_unique_count",
        "facility_feature_count",
        "near_facility_count",
        "facility_count",
        "has_paid_facility",
        "near_info_available",
    ]
    tail = [
        "has_ac",
        "has_private_bathroom",
        "has_wifi",
        "has_hot_water",
        "has_car_parking",
        "is_furnished",
        "booking_type",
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
        "coord_group_exact",
        "coord_group_100m",
        "title_group",
        "property_group",
    ]
    middle = [c for c in df.columns if c not in front + tail]
    return front + middle + tail


def bool_columns(df: pd.DataFrame) -> list[str]:
    candidates = [
        c
        for c in df.columns
        if c.startswith("flag_")
        or c.startswith("fac_")
        or c.startswith("has_")
        or c.startswith("offers_")
        or c
        in {
            "is_kontrakan",
            "subdistrict_imputed",
            "kost_type_missing",
            "size_m2_missing",
            "building_year_missing",
            "is_booking",
            "is_mamirooms",
            "is_furnished",
            "has_paid_facility",
            "near_info_available",
        }
    ]
    return candidates


def write_dictionary(df: pd.DataFrame, path: Path) -> None:
    rows = []
    for col in df.columns:
        description, role, source = COLUMN_META.get(
            col,
            (
                f"One-hot fasilitas {col.removeprefix('fac_').replace('_', ' ')}.",
                "feature",
                "derived",
            )
            if col.startswith("fac_")
            else ("", "audit", "raw"),
        )
        rows.append(
            {
                "column": col,
                "dtype": str(df[col].dtype),
                "role": role,
                "source": source,
                "description": description,
            }
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(path, index=False)


def summary_stats(df: pd.DataFrame, raw: pd.DataFrame) -> dict:
    duplicate_title_rows = df[df.duplicated("room_title", keep=False)]
    duplicate_title_groups = duplicate_title_rows.groupby("room_title")["property_group"].nunique()
    exact_coord_groups = df.dropna(subset=["latitude", "longitude"]).groupby(
        ["latitude", "longitude"]
    )
    exact_multi = [name for name, group in exact_coord_groups if len(group) > 1]
    exact_multi_ok = sum(
        1
        for name in exact_multi
        if df.loc[
            (df["latitude"] == name[0]) & (df["longitude"] == name[1]), "property_group"
        ].nunique()
        == 1
    )
    return {
        "schema_version": SCHEMA_VERSION,
        "raw_rows": int(len(raw)),
        "clean_rows": int(len(df)),
        "raw_columns": int(raw.shape[1]),
        "clean_columns": int(df.shape[1]),
        "unique_listing_ids": int(df["listing_id"].nunique()),
        "subdistricts": int(df["subdistrict"].nunique()),
        "cities": df["city"].value_counts().to_dict(),
        "flag_out_of_scope": int(df["flag_out_of_scope"].sum()),
        "is_kontrakan": int(df["is_kontrakan"].sum()),
        "duplicate_title_rows": int(len(duplicate_title_rows)),
        "duplicate_title_pairs": int(duplicate_title_groups.size),
        "duplicate_title_pairs_in_one_group": int((duplicate_title_groups == 1).sum()),
        "exact_coord_multi_groups": int(len(exact_multi)),
        "exact_coord_groups_in_one_property_group": int(exact_multi_ok),
        "property_groups": int(df["property_group"].nunique()),
        "rows_in_multi_property_group": int((df.groupby("property_group")["listing_id"].transform("size") > 1).sum()),
        "coord_invalid": int(df["flag_coord_invalid"].sum()),
        "coord_far": int(df["flag_coord_far_from_subdistrict"].sum()),
        "size_m2_missing": int(df["size_m2_missing"].sum()),
        "size_m2_parsed": int((df["size_m2_source"] == "parsed_size_raw").sum()),
        "building_year_missing": int(df["building_year_missing"].sum()),
        "kost_type_missing": int(df["kost_type_missing"].sum()),
        "kost_type_buckets": df["kost_type_bucket"].value_counts().to_dict(),
        "electricity": df["electricity_included"].value_counts().to_dict(),
        "electricity_sources": df["electricity_source"].value_counts().to_dict(),
        "price_min": int(df["price_monthly"].min()),
        "price_median": float(df["price_monthly"].median()),
        "price_max": int(df["price_monthly"].max()),
        "flag_price_out_of_range": int(df["flag_price_out_of_range"].sum()),
        "flag_price_per_m2_extreme": int(df["flag_price_per_m2_extreme"].sum()),
        "flag_price_title_mismatch": int(df["flag_price_title_mismatch"].sum()),
        "flag_price_any": int(df["flag_price_any"].sum()),
        "facility_total_vs_raw": int((df["facility_total"] == raw.set_index("listing_id").loc[df["listing_id"], "facility_total"].to_numpy()).sum()),
        "output_sha256": hashlib.sha256(
            pd.util.hash_pandas_object(df, index=True).values.tobytes()
        ).hexdigest(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=DEFAULT_RAW)
    parser.add_argument("--details", type=Path, default=DEFAULT_DETAILS)
    parser.add_argument("--out-csv", type=Path, default=DEFAULT_OUT_CSV)
    parser.add_argument("--out-parquet", type=Path, default=DEFAULT_OUT_PARQUET)
    parser.add_argument("--dictionary", type=Path, default=DEFAULT_DICTIONARY)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    args = parser.parse_args()

    raw = read_raw(args.raw)
    descriptions = read_descriptions(args.details)
    df = build_dataset(raw, descriptions)
    df = df[ordered_columns(df)]
    for col in bool_columns(df):
        df[col] = df[col].fillna(False).astype(bool)

    args.out_csv.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.out_csv, index=False, na_rep="", quoting=csv.QUOTE_MINIMAL)
    df.to_parquet(args.out_parquet, index=False)
    write_dictionary(df, args.dictionary)

    summary = summary_stats(df, raw)
    summary["outputs"] = {
        "csv": str(args.out_csv),
        "parquet": str(args.out_parquet),
        "dictionary": str(args.dictionary),
    }
    args.summary.parent.mkdir(parents=True, exist_ok=True)
    args.summary.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(json.dumps({k: summary[k] for k in ["clean_rows", "clean_columns", "property_groups", "coord_invalid", "coord_far", "size_m2_missing", "electricity"]}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
