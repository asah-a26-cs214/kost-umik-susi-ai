# Cleaning & Imputasi v3 · Tahap 2

Sumber notebook: [02_data_cleaning_dan_imputasi.ipynb](../notebooks/02_data_cleaning_dan_imputasi.ipynb)
· Ringkasan JSON: [cleaning_v3_summary.json](cleaning_v3_summary.json)
· Visualisasi: [01_before_after_cleaning.png](figures/cleaning_v3/01_before_after_cleaning.png)
· Dataset output: `data/kos_surabaya_clean_v3.parquet` (`data/kos_surabaya_clean_v2.parquet` tidak ditimpa).

---

## 1. Ringkasan Pembersihan Baris

| Tahap | Sebelum | Sesudah | Dihapus | Keterangan |
|---|---:|---:|---:|---|
| 1.1 Scope Surabaya & kos | 9.501 | 9.371 | 130 | Hapus luar Surabaya (1), kontrakan (102), koordinat invalid (23), ukuran invalid (5) |
| 1.2 Harga bulanan murni | 9.371 | 9.370 | 1 | Hapus listing dengan `price_monthly_source != 'monthly'` (konversi 6 bulanan) |
| 1.3 Duplikat fitur + harga | 9.370 | 9.366 | 4 | Hapus baris identik penuh pada fitur model + harga |
| 1.4 Outlier target ekstrem (`IQR 1.5` pada `log1p`) | 9.366 | **9.348** | 18 | Hapus salah input ekstrem di luar Rp 234.797 – Rp 4.322.875 (mis. Rp 19 jt/12 m², Rp 125 rb/AC) |

Total baris dipertahankan: **9.348 baris (98,4%)**, 100% beracuan harga **bulanan murni** (Rp 250.000 – Rp 4.200.000/bulan).

---

## 2. Perbaikan Anomali & Imputasi Berbasis Grup

Seluruh imputasi **tidak menggunakan mean/mode global** dan **tidak pernah menyentuh target `price_monthly`** (zero target leakage).

| Fitur | Masalah / Missing | Strategi Perbaikan & Imputasi | Hasil |
|---|---|---|---|
| `electricity_included` | 4.570 `tidak_diketahui` | 1) Recovery teks eksplisit dari `price_remark` (+64 `tidak`, +1 `termasuk`).<br>2) Imputasi **mode per grup `(subdistrict, has_ac)`** (`min_n=5`, fallback mode `has_ac`).<br>3) Simpan indikator `electricity_was_missing`. | 0 missing (`4.486` dari grup kecamatan+AC, `19` fallback AC). Distribusi seimbang (`termasuk` & `tidak`), tidak timpang seperti mode global. |
| `building_year` & `building_age` | 1.294 `NaN` + 44 anomali `< 1990` (default 1950/1980) | Nilai `< 1990` dijadikan `NaN` → imputasi **median per grup `(subdistrict, has_ac)`** (fallback `subdistrict` → global), hitung ulang `building_age = 2026 - building_year`. Simpan `building_year_missing`. | 1.338 baris terimputasi, 0 missing. Korelasi Spearman naik `0,2837 → 0,2929`. |
| `size_m2` | 19 anomali (`< 4 m²` atau `> 60 m²`, mis. `3x388 = 1.164 m²`, `1x1`) | Nilai anomali dijadikan `NaN` → imputasi **median per grup `(subdistrict, has_ac)`**. Simpan `size_m2_was_imputed`. | Skewness turun drastis **`73,92 → 3,10`**. Korelasi Pearson terhadap `log(harga)` melonjak **`0,0963 → 0,2642`** (+0,168). |
| `latitude`, `longitude`, & fitur jarak | 12 koordinat melenceng 8–15 km dari kecamatannya | Ganti ke median koordinat `subdistrict`, lalu hitung ulang `dist_city_center_km`, `dist_nearest_campus_km`, `nearest_campus`, dan `coord_dist_to_subdistrict_km`. | 12 baris terkoreksi. |
| `kost_type_bucket` | 3.494 baris menumpuk di `other` | Ekstraksi ulang regex: pisahkan `label_internal` (Tipe A/B/C/1/2), `ac`, `vip`, `premium`, `executive`, `standar`, `non_ac`, `unknown`. | Bucket `other` menyusut dari `3.494` menjadi hanya `218` baris. |

---

## 3. Seleksi Kolom di Tahap Cleaning (Hapus Hanya yang Tidak Sesuai)

Dari **177 kolom** di `v2` → **107 kolom** di `v3` (**72 kolom dihapus**, **2 kolom indikator imputasi baru** ditambahkan):

- **Dihapus di Tahap 2 (72 kolom):**
  - **Harga non-bulanan & turunan target (22 kolom):** `price_yearly`, `price_quarterly`, `price_weekly`, `price_daily`, `price_semiannual`, `offers_*`, `title_price*`, `price_title_time`, `price_remark`, `price_tag`, `price_per_m2`, `price_monthly_source`, `facilities_price`, `has_paid_facility`, `flag_price_*`.
  - **Leakage popularitas / pasca-listing (10 kolom):** `available_room`, `rating`, `review_count`, `view_count`, `love_count`, `booking_type`, `is_booking`, `is_mamirooms`, `goldplus_status`, `level_name`.
  - **Teks mentah, metadata scraping, & flag internal (39 kolom):** `schema_version`, `url`, `room_title`, `city`, `subdistrict_raw`, `property_category`, `is_kontrakan`, `flag_*`, `size_raw`, `facilities_*`, dll.
  - **Fitur nol-varians / konstan (1 kolom):** `size_m2_missing` (selalu `False` di subset training; diganti `size_m2_was_imputed`).
- **Dipertahankan untuk Tahap 3 (107 kolom, 0 NaN):**
  - `listing_id`, `property_group`, `price_monthly` (target tunggal bulanan).
  - **104 kandidat fitur** (11 numerik, 5 kategorik, 88 boolean & indikator) — sengaja belum dipangkas multikolinearitasnya agar pada **Tahap 3** bisa dianalisis secara formal dengan **heatmap korelasi, VIF, dan feature selection**.

![Perbandingan Sebelum vs Sesudah Cleaning](figures/cleaning_v3/01_before_after_cleaning.png)
