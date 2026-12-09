#!/usr/bin/env python3
"""Generate a compact EDA report for kos_surabaya_clean_v2.

Run from the project root:
    python3 ai/src/data/eda_report.py
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DATA = ROOT / "data" / "kos_surabaya_clean_v2.parquet"
DEFAULT_REPORT = ROOT / "reports" / "eda_report_v2.md"
DEFAULT_FIGURES = ROOT / "reports" / "figures"

KEY_MISSING = [
    "size_m2",
    "building_year",
    "kost_type",
    "electricity_included",
    "facilities_near",
    "latitude",
    "longitude",
]

NUMERIC_CANDIDATES = [
    "size_m2",
    "building_year",
    "building_age",
    "facility_total",
    "facility_feature_count",
    "near_facility_count",
    "dist_city_center_km",
    "dist_nearest_campus_km",
    "latitude",
    "longitude",
]


def fmt_idr(value: float) -> str:
    return f"{value:,.0f}".replace(",", ".")


def markdown_table(headers: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(str(item) for item in row) + " |")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--figures", type=Path, default=DEFAULT_FIGURES)
    args = parser.parse_args()

    df = pd.read_parquet(args.data)
    args.figures.mkdir(parents=True, exist_ok=True)
    args.report.parent.mkdir(parents=True, exist_ok=True)

    price = df["price_monthly"]
    desc = price.describe(percentiles=[0.05, 0.25, 0.5, 0.75, 0.95, 0.99])
    log_price = np.log1p(price)

    plt.rcParams.update({"figure.dpi": 130, "font.size": 9})
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    axes[0].hist(np.log10(price), bins=40, color="#2a6f97", edgecolor="white")
    axes[0].set_title("Distribusi harga bulanan (log10 IDR)")
    axes[0].set_xlabel("log10(harga)")
    axes[0].set_ylabel("Jumlah listing")
    df.boxplot(column="price_monthly", by="gender_label", ax=axes[1], grid=False)
    axes[1].set_title("Harga menurut gender")
    axes[1].set_xlabel("")
    axes[1].set_ylabel("Harga bulanan (IDR)")
    axes[1].ticklabel_format(axis="y", style="plain")
    fig.suptitle("")
    fig.tight_layout()
    fig.savefig(args.figures / "price_distribution.png")
    plt.close(fig)

    top_sub = df["subdistrict"].value_counts().head(10).index
    sub_stats = (
        df[df["subdistrict"].isin(top_sub)]
        .groupby("subdistrict")
        .agg(n=("listing_id", "size"), median=("price_monthly", "median"))
        .sort_values("n", ascending=False)
    )
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.bar(sub_stats.index, sub_stats["median"], color="#52796f")
    ax.set_title("Median harga bulanan — 10 kecamatan dengan listing terbanyak")
    ax.set_ylabel("Median harga (IDR)")
    ax.tick_params(axis="x", rotation=35)
    ax.ticklabel_format(axis="y", style="plain")
    fig.tight_layout()
    fig.savefig(args.figures / "price_by_subdistrict.png")
    plt.close(fig)

    missing_pct = {}
    missing_count = {}
    for col in KEY_MISSING:
        if col == "electricity_included":
            mask = df[col].eq("tidak_diketahui")
        else:
            mask = df[col].isna()
        missing_count[col] = int(mask.sum())
        missing_pct[col] = float(mask.mean() * 100)
    missing = pd.Series(missing_pct).sort_values(ascending=True)
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.barh(missing.index, missing.values, color="#bc4749")
    ax.set_title("Persentase missing/tidak diketahui — kolom kunci")
    ax.set_xlabel("Missing (%)")
    for idx, value in enumerate(missing.values):
        ax.text(value + 0.5, idx, f"{value:.1f}%", va="center", fontsize=8)
    fig.tight_layout()
    fig.savefig(args.figures / "missingness.png")
    plt.close(fig)

    fac_cols = [c for c in df.columns if c.startswith("fac_") and not c.startswith("fac_near_")]
    prevalence = df[fac_cols].mean().sort_values(ascending=False).head(15)
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.barh(prevalence.index[::-1], prevalence.values[::-1], color="#6a994e")
    ax.set_title("Prevalensi 15 fasilitas non-near teratas")
    ax.set_xlabel("Proporsi listing")
    fig.tight_layout()
    fig.savefig(args.figures / "facility_prevalence.png")
    plt.close(fig)

    sample = df.dropna(subset=["size_m2"])
    fig, ax = plt.subplots(figsize=(8, 5))
    for label, color in [(True, "#2a6f97"), (False, "#e09f3e")]:
        subset = sample[sample["has_ac"].astype(bool) == label]
        ax.scatter(subset["size_m2"], subset["price_monthly"], s=8, alpha=0.45, c=color, label=f"AC={label}")
    ax.set_yscale("log")
    ax.set_xlabel("Luas (m²)")
    ax.set_ylabel("Harga bulanan (IDR, log)")
    ax.set_title("Harga vs luas, diwarnai ketersediaan AC")
    ax.legend()
    fig.tight_layout()
    fig.savefig(args.figures / "price_vs_size.png")
    plt.close(fig)

    corr_rows = []
    for col in NUMERIC_CANDIDATES:
        if col not in df.columns:
            continue
        subset = df[[col, "price_monthly"]].dropna()
        if len(subset) < 30:
            continue
        corr = subset[col].corr(subset["price_monthly"], method="spearman")
        corr_rows.append([col, f"{corr:.3f}", f"{len(subset):,}".replace(",", ".")])
    corr_rows.sort(key=lambda row: abs(float(row[1])), reverse=True)

    gender_rows = []
    for label, group in df.groupby("gender_label"):
        gender_rows.append(
            [label, f"{len(group):,}".replace(",", "."), fmt_idr(group["price_monthly"].median())]
        )

    bucket_rows = []
    for label, group in df.groupby("kost_type_bucket"):
        bucket_rows.append(
            [label, f"{len(group):,}".replace(",", "."), fmt_idr(group["price_monthly"].median())]
        )
    bucket_rows.sort(key=lambda row: int(row[1].replace(".", "")), reverse=True)

    flag_cols = [
        "flag_out_of_scope",
        "is_kontrakan",
        "flag_coord_invalid",
        "flag_coord_far_from_subdistrict",
        "flag_size_invalid",
        "flag_size_outlier",
        "flag_price_per_m2_extreme",
        "flag_price_title_mismatch",
        "flag_price_any",
    ]
    flag_rows = [[col, f"{int(df[col].sum()):,}".replace(",", ".")] for col in flag_cols]

    group_sizes = df.groupby("property_group").size()
    group_rows = [
        ["Jumlah grup", f"{len(group_sizes):,}".replace(",", ".")],
        ["Grup multi-baris", f"{int((group_sizes > 1).sum()):,}".replace(",", ".")],
        ["Baris di grup multi-baris", f"{int(group_sizes[group_sizes > 1].sum()):,}".replace(",", ".")],
        ["Grup terbesar", f"{int(group_sizes.max()):,}".replace(",", ".")],
    ]

    report = f"""# EDA Report — `kos_surabaya_clean_v2`

Dibuat oleh `ai/src/data/eda_report.py` dari `data/kos_surabaya_clean_v2.parquet`.

## 1. Ringkasan dataset

| Item | Nilai |
|---|---|
| Baris | {len(df):,} |
| Kolom | {df.shape[1]} |
| Listing unik | {df['listing_id'].nunique():,} |
| Kecamatan | {df['subdistrict'].nunique()} |
| Kontrakan | {int(df['is_kontrakan'].sum()):,} |
| Di luar Kota Surabaya | {int(df['flag_out_of_scope'].sum()):,} |

## 2. Distribusi target harga

| Statistik | Nilai (IDR) |
|---|---|
| Min | {fmt_idr(desc['min'])} |
| P5 | {fmt_idr(desc['5%'])} |
| Q1 | {fmt_idr(desc['25%'])} |
| Median | {fmt_idr(desc['50%'])} |
| Q3 | {fmt_idr(desc['75%'])} |
| P95 | {fmt_idr(desc['95%'])} |
| P99 | {fmt_idr(desc['99%'])} |
| Max | {fmt_idr(desc['max'])} |
| Mean | {fmt_idr(desc['mean'])} |
| Skew (harga) | {price.skew():.3f} |
| Skew (log1p) | {log_price.skew():.3f} |

![Distribusi harga](figures/price_distribution.png)

Harga sangat right-skewed; latih model pada `log1p(price)` dan evaluasi pada
skala asli. Batas 125 rb dan 19 jt adalah batas data, bukan outlier yang harus
dibuang.

## 3. Harga menurut gender

{markdown_table(["Gender", "n", "Median harga"], gender_rows)}

## 4. Harga menurut bucket tipe kamar

{markdown_table(["Bucket", "n", "Median harga"], bucket_rows)}

Bucket `other` dan `unknown` masih besar; interpretasi tipe kamar terbatas.

## 5. Kecamatan

10 kecamatan dengan listing terbanyak:

{markdown_table(["Kecamatan", "n", "Median harga"], [[idx, f"{int(row['n']):,}".replace(",", "."), fmt_idr(row['median'])] for idx, row in sub_stats.iterrows()])}

![Median harga per kecamatan](figures/price_by_subdistrict.png)

## 6. Missingness kolom kunci

{markdown_table(["Kolom", "Missing", "Persentase"], [[col, f"{missing_count[col]:,}".replace(",", "."), f"{missing_pct[col]:.1f}%"] for col in KEY_MISSING])}

![Missingness](figures/missingness.png)

Missing **tidak diimputasi** di dataset bersih. Pipeline model harus melakukan
imputasi di dalam fold training dan menyertakan missing indicator.

## 7. Outlier dan flag kualitas

{markdown_table(["Flag", "Jumlah"], flag_rows)}

## 8. Fasilitas

15 fasilitas non-near teratas:

{markdown_table(["Fasilitas", "Proporsi listing"], [[idx, f"{value*100:.1f}%"] for idx, value in prevalence.items()])}

![Prevalensi fasilitas](figures/facility_prevalence.png)

## 9. Harga vs ukuran

![Harga vs ukuran](figures/price_vs_size.png)

## 10. Audit leakage

Korelasi Spearman kandidat fitur numerik dengan `price_monthly`:

{markdown_table(["Fitur", "Spearman", "n"], corr_rows)}

Catatan:

- `price_per_m2`, semua kolom harga lain, `price_remark`, `price_tag`, dan
  `price_title_time` adalah **leakage** dan tidak masuk fitur.
- `available_room`, rating/review/view/love, platform flags, `room_title`,
  `url`, `listing_id`, dan `scraped_at` juga **tidak** dipakai sebagai fitur.
- `electricity_included` dan `has_paid_facility` bersifat opsional; validasi
  leakage sebelum dipakai.
- Korelasi tinggi pada `size_m2`/fasilitas wajar; korelasi pada `latitude`/
  `longitude` menunjukkan efek lokasi, bukan leakage.

## 11. Grup split

{markdown_table(["Metrik", "Nilai"], group_rows)}

Gunakan `property_group` untuk GroupKFold/GroupShuffleSplit. Grup ini sudah
menggabungkan 8 pasang judul duplikat dan 411 grup koordinat exact.

## 12. Limitasi

- Hanya 20 kamar UMKM yang menjadi target clustering; dataset ini untuk harga.
- `kost_type` missing 4.782 dan bucket `other` besar.
- `building_year` missing 1.309; `size_m2` missing 5.
- 12 koordinat far dan 102 kontrakan dipertahankan dengan flag.
- 4.681 status listrik tidak diketahui.
- Metrik clustering tidak boleh dipakai untuk menilai model harga.
"""
    args.report.write_text(report, encoding="utf-8")
    print(f"Wrote {args.report} and {len(list(args.figures.glob('*.png')))} figures")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
