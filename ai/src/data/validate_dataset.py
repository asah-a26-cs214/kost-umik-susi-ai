#!/usr/bin/env python3
"""Validate the v2 clean dataset against raw data and documented rules.

Run from the project root:
    python3 ai/src/data/validate_dataset.py
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_RAW = ROOT / "data" / "surabaya_kos.csv"
DEFAULT_DETAILS = ROOT / "data" / "raw_details.jsonl"
DEFAULT_CSV = ROOT / "data" / "kos_surabaya_clean_v2.csv"
DEFAULT_PARQUET = ROOT / "data" / "kos_surabaya_clean_v2.parquet"
DEFAULT_DICTIONARY = ROOT / "reports" / "data_dictionary.csv"
DEFAULT_OLD = ROOT / "data" / "kos_surabaya_clean.csv"
DEFAULT_REPORT = ROOT / "reports" / "validation_report_v2.txt"

PRICE_FEATURE_COLUMNS = [
    "subdistrict",
    "latitude",
    "longitude",
    "dist_city_center_km",
    "dist_nearest_campus_km",
    "nearest_campus",
    "size_m2",
    "size_m2_missing",
    "building_year",
    "building_year_missing",
    "building_age",
    "facility_total",
    "facility_feature_count",
    "near_facility_count",
    "has_ac",
    "has_private_bathroom",
    "has_wifi",
    "has_hot_water",
    "has_car_parking",
    "is_furnished",
    "gender_label",
    "kost_type_bucket",
    "kost_type_missing",
]

ALLOWED_BUCKETS = {"unknown", "other", "ekonomi", "standar", "executive", "vip", "premium", "non_ac"}


class Validator:
    def __init__(self) -> None:
        self.results: list[tuple[str, bool, str]] = []

    def check(self, name: str, condition: bool, detail: str = "") -> None:
        self.results.append((name, bool(condition), detail))

    def report(self) -> str:
        lines = []
        for name, ok, detail in self.results:
            status = "PASS" if ok else "FAIL"
            lines.append(f"[{status}] {name}" + (f" — {detail}" if detail else ""))
        failed = sum(1 for _, ok, _ in self.results if not ok)
        lines.append("")
        lines.append(f"TOTAL: {len(self.results)} checks, {failed} failed")
        return "\n".join(lines)


def load_descriptions(path: Path) -> dict[int, str]:
    descriptions: dict[int, str] = {}
    if not path.exists():
        return descriptions
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            record = json.loads(line)
            if record.get("listing_id") is not None:
                descriptions[int(record["listing_id"])] = record.get("description") or ""
    return descriptions


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=DEFAULT_RAW)
    parser.add_argument("--details", type=Path, default=DEFAULT_DETAILS)
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--parquet", type=Path, default=DEFAULT_PARQUET)
    parser.add_argument("--dictionary", type=Path, default=DEFAULT_DICTIONARY)
    parser.add_argument("--old", type=Path, default=DEFAULT_OLD)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    args = parser.parse_args()

    raw = pd.read_csv(args.raw)
    clean = pd.read_csv(args.csv)
    parquet = pd.read_parquet(args.parquet)
    dictionary = pd.read_csv(args.dictionary)
    descriptions = load_descriptions(args.details)
    old = pd.read_csv(args.old) if args.old.exists() else None

    v = Validator()

    v.check("raw row count is 9,501", len(raw) == 9501, f"raw={len(raw)}")
    v.check("clean row count equals raw (no rows dropped)", len(clean) == len(raw), f"clean={len(clean)}")
    v.check("listing_id is unique", clean["listing_id"].is_unique)
    v.check("ID set equals raw ID set", set(clean["listing_id"]) == set(raw["listing_id"]))
    v.check("parse_status is ok for all rows", bool(clean["parse_status"].eq("ok").all()))
    v.check("price_monthly has no missing values", clean["price_monthly"].notna().all())
    v.check(
        "price range is 125,000–19,000,000",
        int(clean["price_monthly"].min()) == 125_000 and int(clean["price_monthly"].max()) == 19_000_000,
        f"min={int(clean['price_monthly'].min())}, max={int(clean['price_monthly'].max())}",
    )
    v.check("flag_price_out_of_range follows 100k–50M rule", int(clean["flag_price_out_of_range"].sum()) == 0)
    v.check(
        "flag_price_per_m2_extreme is populated",
        int(clean["flag_price_per_m2_extreme"].sum()) > 0,
        f"count={int(clean['flag_price_per_m2_extreme'].sum())}",
    )
    v.check(
        "title/price mismatch flags all >1% monthly differences",
        int(clean["flag_price_title_mismatch"].sum()) >= 401,
        f"count={int(clean['flag_price_title_mismatch'].sum())}",
    )

    city_counts = clean["city"].value_counts().to_dict()
    v.check(
        "city counts match raw (Waru retained)",
        city_counts.get("Kota Surabaya") == 9500 and city_counts.get("Kabupaten Sidoarjo") == 1,
        str(city_counts),
    )
    waru = clean[clean["listing_id"] == 94096124]
    v.check(
        "Waru/Sidoarjo row retained and flagged out of scope",
        len(waru) == 1 and bool(waru["flag_out_of_scope"].iloc[0]),
    )
    mjs = clean[clean["listing_id"] == 26195662]
    v.check(
        "MJS normalized to Tenggilis Mejoyo with trace flag",
        len(mjs) == 1
        and mjs["subdistrict"].iloc[0] == "Tenggilis Mejoyo"
        and mjs["subdistrict_raw"].iloc[0] == "MJS"
        and bool(mjs["subdistrict_imputed"].iloc[0]),
    )
    v.check(
        "normalized subdistrict count is 32",
        clean["subdistrict"].nunique() == 32,
        f"count={clean['subdistrict'].nunique()}",
    )

    duplicate_titles = clean[clean.duplicated("room_title", keep=False)]
    pair_groups = duplicate_titles.groupby("room_title")["property_group"].nunique()
    v.check("8 duplicate title pairs are present", len(pair_groups) == 8, f"pairs={len(pair_groups)}")
    v.check(
        "all duplicate title pairs share one property_group",
        bool((pair_groups == 1).all()),
        f"groups={pair_groups.to_dict()}",
    )

    valid_coords = clean.dropna(subset=["latitude", "longitude"])
    exact_groups = valid_coords.groupby(["latitude", "longitude"]).size()
    exact_multi = exact_groups[exact_groups > 1]
    exact_ok = 0
    for (lat, lon), _ in exact_multi.items():
        subset = clean[(clean["latitude"] == lat) & (clean["longitude"] == lon)]
        if subset["property_group"].nunique() == 1:
            exact_ok += 1
    v.check("411 exact coordinate groups exist", len(exact_multi) == 411, f"groups={len(exact_multi)}")
    v.check(
        "all exact coordinate groups share one property_group",
        exact_ok == len(exact_multi),
        f"ok={exact_ok}/{len(exact_multi)}",
    )
    group_sizes = clean.groupby("property_group").size()
    v.check(
        "largest property_group is at most 20 rows",
        int(group_sizes.max()) <= 20,
        f"max={int(group_sizes.max())}",
    )
    group_subdistricts = clean.groupby("property_group")["subdistrict"].nunique()
    v.check(
        "no property_group spans more than 3 subdistricts",
        int(group_subdistricts.max()) <= 3,
        f"max={int(group_subdistricts.max())}",
    )

    v.check(
        "23 invalid coordinates are flagged and blanked",
        int(clean["flag_coord_invalid"].sum()) == 23
        and clean.loc[clean["flag_coord_invalid"], ["latitude", "longitude"]].isna().all().all(),
        f"count={int(clean['flag_coord_invalid'].sum())}",
    )
    v.check(
        "12 far-from-subdistrict coordinates are flagged",
        int(clean["flag_coord_far_from_subdistrict"].sum()) == 12,
        f"count={int(clean['flag_coord_far_from_subdistrict'].sum())}",
    )
    v.check(
        "invalid coordinates preserve raw latitude/longitude",
        clean.loc[clean["flag_coord_invalid"], "latitude_raw"].notna().all()
        and clean.loc[clean["flag_coord_invalid"], "longitude_raw"].notna().all(),
    )

    v.check(
        "size parser accepts 4*5",
        float(clean.loc[clean["listing_id"] == 90375598, "size_m2"].iloc[0]) == 20.0,
    )
    v.check(
        "size parser accepts 4*4",
        float(clean.loc[clean["listing_id"] == 83823851, "size_m2"].iloc[0]) == 16.0,
    )
    v.check(
        "size_m2 missing count is at most 5",
        int(clean["size_m2_missing"].sum()) <= 5,
        f"missing={int(clean['size_m2_missing'].sum())}",
    )
    v.check(
        "size_m2 source is documented",
        set(clean["size_m2_source"].unique()).issubset({"raw", "parsed_size_raw", "missing"}),
        str(clean["size_m2_source"].value_counts().to_dict()),
    )

    v.check(
        "building_year invalid values are blanked",
        clean["building_year"].dropna().between(1900, 2026).all(),
    )
    v.check(
        "building_year_missing count is 1,309",
        int(clean["building_year_missing"].sum()) == 1309,
        f"missing={int(clean['building_year_missing'].sum())}",
    )
    v.check(
        "building_age is consistent",
        (
            clean.loc[clean["building_year"].notna(), "building_age"]
            == 2026 - clean.loc[clean["building_year"].notna(), "building_year"]
        ).all(),
    )

    v.check(
        "kost_type_missing is consistent",
        bool((clean["kost_type_missing"] == clean["kost_type"].isna()).all()),
    )
    v.check(
        "kost_type buckets are within the documented set",
        set(clean["kost_type_bucket"].unique()).issubset(ALLOWED_BUCKETS),
        str(clean["kost_type_bucket"].value_counts().to_dict()),
    )
    v.check("room_type_clean is removed", "room_type_clean" not in clean.columns)
    v.check("room_tier is removed", "room_tier" not in clean.columns)

    raw_total = raw.set_index("listing_id")["facility_total"]
    v.check(
        "facility_total equals raw facility_total",
        bool((clean.set_index("listing_id")["facility_total"] == raw_total).all()),
    )
    v.check(
        "facility_count equals feature + near counts",
        bool((clean["facility_count"] == clean["facility_feature_count"] + clean["near_facility_count"]).all()),
    )
    v.check(
        "facility_total >= facility_unique_count",
        bool((clean["facility_total"] >= clean["facility_unique_count"]).all()),
    )
    v.check(
        "has_ac matches facility flag",
        bool((clean["has_ac"] == clean["fac_room_ac"].astype(bool)).all()),
    )
    v.check(
        "has_wifi matches room/shared WiFi flags",
        bool(
            (
                clean["has_wifi"]
                == (clean["fac_room_wifi"].astype(bool) | clean["fac_share_wifi"].astype(bool))
            ).all()
        ),
    )
    v.check(
        "is_furnished matches kasur + lemari flags",
        bool(
            (
                clean["is_furnished"]
                == (clean["fac_room_kasur"].astype(bool) & clean["fac_room_lemari_storage"].astype(bool))
            ).all()
        ),
    )

    electricity_examples = {
        97020030: "termasuk",
        54710487: "tidak",
        60893373: "tidak",
        81673449: "tidak",
        92197208: "termasuk",
    }
    for listing_id, expected in electricity_examples.items():
        actual = clean.loc[clean["listing_id"] == listing_id, "electricity_included"]
        v.check(
            f"electricity example {listing_id} is {expected}",
            len(actual) == 1 and actual.iloc[0] == expected,
            f"actual={actual.iloc[0] if len(actual) else 'missing'}",
        )

    all_empty = clean["facilities_price"].isna() & clean["price_remark"].isna()
    all_empty_ids = clean.loc[all_empty, "listing_id"]
    truly_empty = [
        listing_id
        for listing_id in all_empty_ids
        if not descriptions.get(int(listing_id), "").strip()
    ]
    if truly_empty:
        labels = clean.loc[clean["listing_id"].isin(truly_empty), "electricity_included"]
        v.check(
            "rows with no electricity evidence are unknown",
            bool(labels.eq("tidak_diketahui").all()),
            str(labels.value_counts().to_dict()),
        )
    else:
        v.check("rows with no electricity evidence are unknown", True, "no rows")

    bool_columns = [
        c
        for c in clean.columns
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
    non_bool = [c for c in bool_columns if clean[c].dtype != bool]
    v.check("all binary columns are boolean", not non_bool, f"non-bool={non_bool}")

    leakage = set(dictionary.loc[dictionary["role"].isin(["leakage", "target", "id"]), "column"])
    overlap = sorted(set(PRICE_FEATURE_COLUMNS) & leakage)
    v.check("price feature list has no leakage/target/id columns", not overlap, f"overlap={overlap}")
    v.check(
        "price feature columns exist",
        all(col in clean.columns for col in PRICE_FEATURE_COLUMNS),
        f"missing={[c for c in PRICE_FEATURE_COLUMNS if c not in clean.columns]}",
    )

    v.check(
        "parquet shape equals CSV shape",
        parquet.shape == clean.shape,
        f"parquet={parquet.shape}, csv={clean.shape}",
    )
    v.check(
        "parquet key columns match CSV",
        parquet[["listing_id", "property_group", "price_monthly"]]
        .sort_values("listing_id")
        .reset_index(drop=True)
        .equals(
            clean[["listing_id", "property_group", "price_monthly"]]
            .sort_values("listing_id")
            .reset_index(drop=True)
        ),
    )

    if old is not None:
        v.check("old clean dropped one row", len(old) == 9500, f"old={len(old)}")
        v.check(
            "v2 restores the missing Waru row",
            94096124 in set(clean["listing_id"]) and 94096124 not in set(old["listing_id"]),
        )
        old_invalid = set(old.loc[old["flag_coord_invalid"].astype(bool), "listing_id"])
        new_invalid = set(clean.loc[clean["flag_coord_invalid"].astype(bool), "listing_id"])
        v.check("coordinate invalid IDs match old audit", old_invalid == new_invalid, f"old={len(old_invalid)}, new={len(new_invalid)}")
        old_far = set(old.loc[old["flag_coord_far_from_subdistrict"].astype(bool), "listing_id"])
        new_far = set(clean.loc[clean["flag_coord_far_from_subdistrict"].astype(bool), "listing_id"])
        v.check("coordinate far IDs match old audit", old_far == new_far, f"old={len(old_far)}, new={len(new_far)}")
        old_mismatch = set(old.loc[old["flag_price_title_mismatch"].astype(bool), "listing_id"])
        new_mismatch = set(clean.loc[clean["flag_price_title_mismatch"].astype(bool), "listing_id"])
        v.check(
            "all previously flagged price mismatches remain flagged",
            old_mismatch.issubset(new_mismatch),
            f"missing={sorted(old_mismatch - new_mismatch)}",
        )

    report = v.report()
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(report + "\n", encoding="utf-8")
    print(report)
    return 0 if all(ok for _, ok, _ in v.results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
