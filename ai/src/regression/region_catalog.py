"""Katalog wilayah Surabaya, kampus, dan seluruh fitur fasilitas untuk prediksi harga.

Seluruh 31 kecamatan, koordinat median, dan jarak kampus berasal langsung dari
dataset training `data/kos_surabaya_clean_v2.parquet` (tanpa wilayah fiktif).
Lokasi default kost diambil dari profil terverifikasi (`data/knowledge/property_profile.json`)
dengan fallback ke `data/dummy/umkm_rooms.json` (Kecamatan Rungkut, Kota Surabaya, Jawa Timur).
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from ai.config import Settings, load_settings
from ai.src.data.preprocess import CAMPUSES, CITY_CENTER, haversine_km
from ai.src.features.build_features import FACILITY_BOOLEAN_FEATURES, load_market_frame, market_training_mask
from ai.src.knowledge.loader import load_static_profile

PROVINCES: list[dict[str, str]] = [
    {"code": "35", "name": "Jawa Timur"},
]

CITIES_BY_PROVINCE: dict[str, list[dict[str, str]]] = {
    "35": [
        {"code": "3578", "name": "Kota Surabaya"},
    ],
}

CAMPUS_LABELS: dict[str, str] = {
    "UPN_Veteran": "UPN Veteran Jawa Timur",
    "ITS": "ITS (Institut Teknologi Sepuluh Nopember)",
    "UBAYA": "UBAYA (Universitas Surabaya)",
    "UINSA": "UIN Sunan Ampel Surabaya",
    "UK_Petra": "UK Petra Surabaya",
    "UNAIR_B": "UNAIR Kampus B (Dharmawangsa)",
    "UNAIR_C": "UNAIR Kampus C (Mulyorejo)",
    "UNESA_Ketintang": "UNESA Ketintang",
}

# Fallback statis median 31 kecamatan Kota Surabaya yang diturunkan langsung dari
# `data/kos_surabaya_clean_v2.parquet` (dipakai jika parquet tidak tersedia saat runtime).
FALLBACK_SUBDISTRICTS: dict[str, dict[str, Any]] = {
    "Asemrowo": {"latitude": -7.251353, "longitude": 112.714269, "nearest_campus": "UNAIR_B", "dist_nearest_campus_km": 5.45, "sample_count": 29},
    "Benowo": {"latitude": -7.250521, "longitude": 112.644215, "nearest_campus": "UNESA_Ketintang", "dist_nearest_campus_km": 11.66, "sample_count": 64},
    "Bubutan": {"latitude": -7.249991, "longitude": 112.724368, "nearest_campus": "UNAIR_B", "dist_nearest_campus_km": 4.55, "sample_count": 91},
    "Bulak": {"latitude": -7.233219, "longitude": 112.783622, "nearest_campus": "UNAIR_C", "dist_nearest_campus_km": 3.95, "sample_count": 25},
    "Dukuh Pakis": {"latitude": -7.284190, "longitude": 112.711213, "nearest_campus": "UNESA_Ketintang", "dist_nearest_campus_km": 3.65, "sample_count": 380},
    "Gayungan": {"latitude": -7.333542, "longitude": 112.726994, "nearest_campus": "UK_Petra", "dist_nearest_campus_km": 0.64, "sample_count": 306},
    "Genteng": {"latitude": -7.256656, "longitude": 112.742866, "nearest_campus": "UNAIR_B", "dist_nearest_campus_km": 2.57, "sample_count": 105},
    "Gubeng": {"latitude": -7.275016, "longitude": 112.759307, "nearest_campus": "UNAIR_B", "dist_nearest_campus_km": 0.87, "sample_count": 1224},
    "Gunung Anyar": {"latitude": -7.336915, "longitude": 112.793453, "nearest_campus": "UPN_Veteran", "dist_nearest_campus_km": 1.21, "sample_count": 328},
    "Jambangan": {"latitude": -7.319307, "longitude": 112.715274, "nearest_campus": "UNESA_Ketintang", "dist_nearest_campus_km": 1.59, "sample_count": 193},
    "Karang Pilang": {"latitude": -7.325046, "longitude": 112.706150, "nearest_campus": "UNESA_Ketintang", "dist_nearest_campus_km": 2.74, "sample_count": 122},
    "Kenjeran": {"latitude": -7.225091, "longitude": 112.770112, "nearest_campus": "UNAIR_C", "dist_nearest_campus_km": 5.05, "sample_count": 64},
    "Krembangan": {"latitude": -7.237764, "longitude": 112.727967, "nearest_campus": "UNAIR_B", "dist_nearest_campus_km": 5.30, "sample_count": 143},
    "Lakarsantri": {"latitude": -7.305050, "longitude": 112.664921, "nearest_campus": "UNESA_Ketintang", "dist_nearest_campus_km": 6.92, "sample_count": 229},
    "Mulyorejo": {"latitude": -7.267900, "longitude": 112.790813, "nearest_campus": "UNAIR_C", "dist_nearest_campus_km": 1.25, "sample_count": 553},
    "Pabean Cantian": {"latitude": -7.216517, "longitude": 112.733117, "nearest_campus": "UNAIR_B", "dist_nearest_campus_km": 6.98, "sample_count": 53},
    "Pakal": {"latitude": -7.239373, "longitude": 112.618630, "nearest_campus": "UNESA_Ketintang", "dist_nearest_campus_km": 14.47, "sample_count": 46},
    "Rungkut": {"latitude": -7.323443, "longitude": 112.786858, "nearest_campus": "UPN_Veteran", "dist_nearest_campus_km": 1.08, "sample_count": 890},
    "Sambikerep": {"latitude": -7.277871, "longitude": 112.652668, "nearest_campus": "UNESA_Ketintang", "dist_nearest_campus_km": 9.20, "sample_count": 260},
    "Sawahan": {"latitude": -7.274817, "longitude": 112.720976, "nearest_campus": "UNAIR_B", "dist_nearest_campus_km": 3.69, "sample_count": 429},
    "Semampir": {"latitude": -7.219005, "longitude": 112.752455, "nearest_campus": "UNAIR_B", "dist_nearest_campus_km": 6.09, "sample_count": 16},
    "Simokerto": {"latitude": -7.244072, "longitude": 112.756045, "nearest_campus": "UNAIR_B", "dist_nearest_campus_km": 3.29, "sample_count": 55},
    "Sukolilo": {"latitude": -7.292167, "longitude": 112.787810, "nearest_campus": "ITS", "dist_nearest_campus_km": 1.74, "sample_count": 1269},
    "Sukomanunggal": {"latitude": -7.268681, "longitude": 112.702705, "nearest_campus": "UNESA_Ketintang", "dist_nearest_campus_km": 5.34, "sample_count": 157},
    "Tambaksari": {"latitude": -7.256197, "longitude": 112.767599, "nearest_campus": "UNAIR_C", "dist_nearest_campus_km": 1.95, "sample_count": 439},
    "Tandes": {"latitude": -7.262592, "longitude": 112.673783, "nearest_campus": "UNESA_Ketintang", "dist_nearest_campus_km": 8.14, "sample_count": 99},
    "Tegalsari": {"latitude": -7.271385, "longitude": 112.734833, "nearest_campus": "UNAIR_B", "dist_nearest_campus_km": 2.67, "sample_count": 284},
    "Tenggilis Mejoyo": {"latitude": -7.323015, "longitude": 112.751833, "nearest_campus": "UBAYA", "dist_nearest_campus_km": 1.16, "sample_count": 295},
    "Wiyung": {"latitude": -7.311249, "longitude": 112.685000, "nearest_campus": "UNESA_Ketintang", "dist_nearest_campus_km": 4.73, "sample_count": 245},
    "Wonocolo": {"latitude": -7.325599, "longitude": 112.739085, "nearest_campus": "UK_Petra", "dist_nearest_campus_km": 0.72, "sample_count": 477},
    "Wonokromo": {"latitude": -7.301742, "longitude": 112.740726, "nearest_campus": "UNESA_Ketintang", "dist_nearest_campus_km": 2.17, "sample_count": 506},
}

FACILITY_LABELS: dict[str, str] = {
    # Kamar (23)
    "fac_room_ac": "AC",
    "fac_room_kasur": "Kasur",
    "fac_room_lemari_storage": "Lemari / Storage",
    "fac_room_meja": "Meja belajar / kerja",
    "fac_room_kursi": "Kursi",
    "fac_room_kipas_angin": "Kipas angin",
    "fac_room_wifi": "Wi-Fi dalam kamar",
    "fac_room_tv": "TV kamar",
    "fac_room_kulkas": "Kulkas pribadi",
    "fac_room_dispenser": "Dispenser kamar",
    "fac_room_water_heater": "Water heater kamar",
    "fac_room_bantal": "Bantal",
    "fac_room_guling": "Guling",
    "fac_room_cermin": "Cermin",
    "fac_room_jendela": "Jendela",
    "fac_room_ventilasi": "Ventilasi",
    "fac_room_meja_rias": "Meja rias",
    "fac_room_meja_makan": "Meja makan",
    "fac_room_sofa": "Sofa",
    "fac_room_wastafel": "Wastafel kamar",
    "fac_room_dapur_pribadi": "Dapur pribadi",
    "fac_room_microwave": "Microwave",
    "fac_room_cleaning_service": "Cleaning service",
    # Kamar mandi (10)
    "fac_bath_k_mandi_dalam": "Kamar mandi dalam",
    "fac_bath_k_mandi_luar": "Kamar mandi luar",
    "fac_bath_air_panas": "Air panas (kamar mandi)",
    "fac_bath_shower": "Shower",
    "fac_bath_kloset_duduk": "Kloset duduk",
    "fac_bath_kloset_jongkok": "Kloset jongkok",
    "fac_bath_wastafel": "Wastafel kamar mandi",
    "fac_bath_bak_mandi": "Bak mandi",
    "fac_bath_ember_mandi": "Ember mandi",
    "fac_bath_bathtub": "Bathtub",
    # Parkir (3)
    "fac_park_parkir_motor": "Parkir motor",
    "fac_park_parkir_mobil": "Parkir mobil",
    "fac_park_parkir_sepeda": "Parkir sepeda",
    # Bersama (33)
    "fac_share_wifi": "Wi-Fi bersama",
    "fac_share_cctv": "CCTV",
    "fac_share_kunci_gerbang": "Kunci gerbang penghuni",
    "fac_share_dapur": "Dapur bersama",
    "fac_share_kompor": "Kompor bersama",
    "fac_share_kulkas": "Kulkas bersama",
    "fac_share_dispenser": "Dispenser bersama",
    "fac_share_rice_cooker": "Rice cooker bersama",
    "fac_share_r_cuci": "Ruang cuci",
    "fac_share_r_jemur": "Ruang jemur",
    "fac_share_mesin_cuci": "Mesin cuci",
    "fac_share_laundry": "Layanan laundry",
    "fac_share_r_tamu": "Ruang tamu bersama",
    "fac_share_r_santai": "Ruang santai",
    "fac_share_r_keluarga": "Ruang keluarga",
    "fac_share_r_makan": "Ruang makan",
    "fac_share_tv": "TV bersama",
    "fac_share_meja_umum": "Meja umum",
    "fac_share_mushola": "Mushola",
    "fac_share_taman": "Taman",
    "fac_share_balcon": "Balkon",
    "fac_share_rooftop": "Rooftop",
    "fac_share_gazebo": "Gazebo",
    "fac_share_joglo": "Joglo",
    "fac_share_penjaga_kos": "Penjaga kos",
    "fac_share_pengurus_kos": "Pengurus kos",
    "fac_share_kartu_akses_masuk": "Kartu akses masuk",
    "fac_share_duplikat_gerbang_kos": "Duplikat gerbang kos",
    "fac_share_locker": "Loker",
    "fac_share_air_jernih": "Air jernih",
    "fac_share_bebas_banjir": "Bebas banjir",
    "fac_share_jual_makanan": "Penjual makanan di area kos",
    "fac_share_k_mandi_luar": "Kamar mandi luar bersama",
}

NEAR_FACILITY_OPTIONS: list[dict[str, str]] = [
    {"key": "fac_near_mini_market_warung_kelontong", "label": "Dekat minimarket / warung kelontong"},
    {"key": "fac_near_warung_makan_rumah_makan", "label": "Dekat warung / rumah makan"},
    {"key": "fac_near_kampus_sekolah", "label": "Dekat kampus / sekolah"},
    {"key": "fac_near_masjid", "label": "Dekat masjid / tempat ibadah"},
    {"key": "fac_near_atm_bank", "label": "Dekat ATM / bank"},
    {"key": "fac_near_apotek_klinik", "label": "Dekat apotek / klinik"},
    {"key": "fac_near_halte_bus_pos_ojek", "label": "Dekat halte bus / pos ojek"},
    {"key": "fac_near_pusat_belanja_mall", "label": "Dekat pusat belanja / mall"},
]

UNSUPPORTED_FIELDS_REQUIRING_RETRAINING: list[dict[str, str]] = [
    {
        "field": "kelurahan_desa",
        "reason": "Data tingkat Kelurahan/Desa belum tersedia di database maupun dataset training pasar Surabaya (granulasi tertinggi saat ini adalah 31 Kecamatan di Kota Surabaya).",
    },
    {
        "field": "listing_density_1km",
        "reason": "Fitur kepadatan iklan radius 1 km dari model v4 `asah-capstone-kost` belum termasuk dalam pipeline di repo ini.",
    },
]


@lru_cache(maxsize=2)
def _load_subdistrict_lookup_cached(parquet_exists_key: str) -> dict[str, dict[str, Any]]:
    del parquet_exists_key
    lookup: dict[str, dict[str, Any]] = {}
    try:
        frame = load_market_frame()
        filtered = frame.loc[market_training_mask(frame)].copy()
        grouped = filtered.groupby("subdistrict", dropna=True)
        for name, group in grouped:
            sub_name = str(name).strip()
            if not sub_name:
                continue
            lat = float(group["latitude"].median())
            lon = float(group["longitude"].median())
            campus_mode = group["nearest_campus"].dropna().mode()
            nearest_campus = str(campus_mode.iloc[0]) if not campus_mode.empty else "UPN_Veteran"
            dist_campus = float(group["dist_nearest_campus_km"].median())
            dist_city = float(haversine_km(lat, lon, CITY_CENTER[0], CITY_CENTER[1]))
            lookup[sub_name] = {
                "code": f"3578-{sub_name.lower().replace(' ', '_')}",
                "name": sub_name,
                "latitude": round(lat, 6),
                "longitude": round(lon, 6),
                "dist_city_center_km": round(dist_city, 3),
                "nearest_campus": nearest_campus,
                "dist_nearest_campus_km": round(dist_campus, 2),
                "sample_count": int(len(group)),
            }
    except Exception:
        pass

    if not lookup:
        for name, item in FALLBACK_SUBDISTRICTS.items():
            lat = float(item["latitude"])
            lon = float(item["longitude"])
            lookup[name] = {
                "code": f"3578-{name.lower().replace(' ', '_')}",
                "name": name,
                "latitude": lat,
                "longitude": lon,
                "dist_city_center_km": round(float(haversine_km(lat, lon, CITY_CENTER[0], CITY_CENTER[1])), 3),
                "nearest_campus": str(item["nearest_campus"]),
                "dist_nearest_campus_km": float(item["dist_nearest_campus_km"]),
                "sample_count": int(item["sample_count"]),
            }
    return dict(sorted(lookup.items(), key=lambda kv: kv[0]))


def get_subdistrict_lookup(settings: Settings | None = None) -> dict[str, dict[str, Any]]:
    settings = settings or load_settings()
    key = str(settings.clean_market_parquet_path) if settings.clean_market_parquet_path.exists() else "fallback"
    return _load_subdistrict_lookup_cached(key)


def resolve_subdistrict_info(subdistrict: str, settings: Settings | None = None) -> dict[str, Any] | None:
    lookup = get_subdistrict_lookup(settings)
    if subdistrict in lookup:
        return lookup[subdistrict]
    target = subdistrict.strip().lower()
    for name, info in lookup.items():
        if name.lower() == target:
            return info
    return None


def get_default_region(settings: Settings | None = None) -> dict[str, Any]:
    """Lokasi default Kost Umik Susi dari profil terverifikasi / data snapshot."""
    subdistrict = "Rungkut"
    province = "Jawa Timur"
    city = "Kota Surabaya"
    gender = "putra"
    nearest_campus = "UPN_Veteran"
    source = "data/knowledge/property_profile.json"
    try:
        profile = load_static_profile().get("property") or {}
        region = profile.get("region") or {}
        subdistrict = str(region.get("subdistrict") or subdistrict)
        province = str(region.get("province") or province)
        city = str(region.get("city") or city)
        nearest_campus = str(region.get("nearest_campus") or nearest_campus)
        gender = str(profile.get("gender") or gender)
    except Exception:
        source = "fallback:rungkut"

    sub_info = resolve_subdistrict_info(subdistrict, settings) or {}
    return {
        "province_code": "35",
        "province": province,
        "city_code": "3578",
        "city": city,
        "subdistrict": sub_info.get("name", subdistrict),
        "subdistrict_code": sub_info.get("code", "3578-rungkut"),
        "nearest_campus": sub_info.get("nearest_campus", nearest_campus),
        "dist_nearest_campus_km": sub_info.get("dist_nearest_campus_km", 1.08),
        "gender_label": gender,
        "source": source,
    }


def build_price_options(settings: Settings | None = None) -> dict[str, Any]:
    """Metadata lengkap untuk UI/klien dropdown wilayah, kampus, dan fitur model."""
    lookup = get_subdistrict_lookup(settings)
    default_region = get_default_region(settings)

    def _items(prefix: str, default_checked: set[str] | None = None) -> list[dict[str, Any]]:
        checked_set = default_checked or set()
        result: list[dict[str, Any]] = []
        for col in FACILITY_BOOLEAN_FEATURES:
            if col.startswith(prefix):
                result.append(
                    {
                        "key": col,
                        "label": FACILITY_LABELS.get(col, col.replace(prefix, "").replace("_", " ").title()),
                        "default_checked": col in checked_set,
                    }
                )
        return result

    return {
        "default_region": default_region,
        "regions": {
            "provinces": PROVINCES,
            "cities_by_province": CITIES_BY_PROVINCE,
            "subdistricts_by_city": {
                "3578": list(lookup.values()),
            },
            "villages_available": False,
            "villages_note": "Tingkat Kelurahan/Desa belum tersedia di database maupun dataset training Surabaya (31 kecamatan valid).",
        },
        "campuses": [
            {
                "key": key,
                "label": CAMPUS_LABELS.get(key, key),
                "latitude": coords[0],
                "longitude": coords[1],
            }
            for key, coords in sorted(CAMPUSES.items())
        ],
        "genders": [
            {"value": "putra", "label": "Putra"},
            {"value": "putri", "label": "Putri"},
            {"value": "campur", "label": "Campur"},
        ],
        "electricity_options": [
            {"value": "termasuk", "label": "Termasuk harga sewa"},
            {"value": "tidak", "label": "Tidak termasuk (bayar terpisah)"},
            {"value": "tidak_diketahui", "label": "Tidak diketahui"},
        ],
        "kost_types": [
            {"value": "standar", "label": "Standar"},
            {"value": "ekonomi", "label": "Ekonomi"},
            {"value": "executive", "label": "Executive"},
            {"value": "premium", "label": "Premium"},
            {"value": "vip", "label": "VIP"},
            {"value": "non_ac", "label": "Non-AC"},
            {"value": "other", "label": "Lainnya"},
            {"value": "unknown", "label": "Tidak diketahui"},
        ],
        "facility_groups": {
            "room": {
                "title": "Fasilitas Kamar",
                "items": _items("fac_room_", {"fac_room_ac", "fac_room_kasur", "fac_room_lemari_storage", "fac_room_meja"}),
            },
            "bath": {
                "title": "Fasilitas Kamar Mandi",
                "items": _items("fac_bath_", {"fac_bath_k_mandi_dalam"}),
            },
            "park": {
                "title": "Area Parkir",
                "items": _items("fac_park_", {"fac_park_parkir_motor"}),
            },
            "share": {
                "title": "Fasilitas Bersama & Keamanan",
                "items": _items("fac_share_", {"fac_share_wifi", "fac_share_cctv", "fac_share_kunci_gerbang"}),
            },
            "near": {
                "title": "Lingkungan & Akses Sekitar",
                "description": "Seluruh 8 indikator sekitar masuk langsung sebagai fitur biner `fac_near_*` dan `near_facility_count`.",
                "items": NEAR_FACILITY_OPTIONS,
            },
        },
        "model_feature_count": 102,
        "unsupported_fields_requiring_retraining": UNSUPPORTED_FIELDS_REQUIRING_RETRAINING,
    }
