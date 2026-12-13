# EDA v3 · Tahap 1: EDA Mendalam Dataset Harga Kos

Sumber analisis: [notebooks/01_eda_harga_kos.ipynb](../notebooks/01_eda_harga_kos.ipynb)
· Angka mentah: [eda_v3_summary.json](eda_v3_summary.json)
· Gambar: [figures/eda_v3/](figures/eda_v3/)

Dataset: `data/kos_surabaya_clean_v2.parquet` (9.501 listing × 177 kolom).
Subset yang dianalisis = subset yang dipakai training saat ini (`market_training_mask`):
**9.371 listing, 8.462 properti**. Model berjalan saat ini: `price-ensemble-v2`, 102 fitur,
holdout R² 0,7448.

> Tahap ini hanya analisis. Dataset, fitur, dan model **belum diubah**.

## Daftar isi

1. [Ringkasan temuan](#1-ringkasan-temuan)
2. [Kualitas data](#2-kualitas-data)
3. [Target harga](#3-target-harga)
4. [Fitur numerik](#4-fitur-numerik)
5. [Fitur kategorik](#5-fitur-kategorik)
6. [Fitur boolean fasilitas](#6-fitur-boolean-fasilitas)
7. [Redundansi awal antar fitur](#7-redundansi-awal-antar-fitur)
8. [Rencana tahap 2: data cleaning](#8-rencana-tahap-2-data-cleaning)
9. [Bahan untuk tahap 3: heatmap dan feature selection](#9-bahan-untuk-tahap-3-heatmap-dan-feature-selection)

## 1. Ringkasan temuan

| # | Temuan | Dampak ke model |
|---|---|---|
| 1 | `has_ac` sendiri berkorelasi **r = 0,77** dengan log harga (≈ 60% varians). Fasilitas kamar mandi (shower, kloset duduk, kamar mandi dalam) dan air panas menyusul (r 0,44 – 0,55). | Fasilitas adalah pendorong utama harga. |
| 2 | Lokasi tingkat kecamatan lemah: median kecamatan saja hanya menjelaskan **R² log 0,013**. Jarak ke pusat kota / kampus |r| < 0,09. | Fitur lokasi yang ada terlalu kasar. Perlu fitur lokasi yang lebih halus (tahap 3). |
| 3 | **Simpson's paradox pada listrik.** Secara total, kamar "listrik termasuk" justru lebih murah (median Rp 750 rb vs Rp 1,15 jt). Penyebabnya: 79% kamar "termasuk" adalah non-AC. Di dalam kelompok AC, "termasuk" lebih mahal (Rp 1,585 jt vs Rp 1,4 jt). | Listrik harus dibaca bersama AC. Korelasi mentah menyesatkan. |
| 4 | Missing besar dan **tidak acak**: `kost_type` 50%, status listrik 49%, `building_year` 14%. Harga baris missing berbeda signifikan (p < 0,001). | Missing harus dijadikan kategori / indikator, bukan dibuang. |
| 5 | Ada error data yang jelas: harga Rp 19 jt untuk kamar 12 m², ukuran 1 m² sampai 1.164 m² (`3x388`), tahun bangun 1950. | Kandidat perbaikan / pembuangan di tahap 2. |
| 6 | 421 listing `flag_price_title_mismatch` (harga di judul beda dengan harga bulanan). | Perlu diperiksa, berpotensi label noise. |
| 7 | 16% varians log harga ada **di dalam satu properti** (tipe kamar beda, fitur hampir sama). Contoh: Tipe A Rp 900 rb vs Tipe B Rp 1,3 jt di kos yang sama, ukuran dan fasilitas sama. | Ini batas bawah error yang tidak bisa dijelaskan fitur saat ini. |
| 8 | Redundansi kuat: 4 pasangan identik 100% (`has_ac`=`fac_room_ac`, dst.), `building_year`↔`building_age` r = 1, `facility_total`↔`facility_feature_count` r = 0,99, dan 9 flag `fac_near_*` saling berkorelasi 0,83 – 0,97. | Sumber multikolinearitas utama, ditangani di tahap 3. |
| 9 | 4 flag hampir konstan (< 1%) dan 9 flag tidak signifikan setelah koreksi Bonferroni. | Kandidat pruning. |

## 2. Kualitas data

### 2.1 Scope

| Filter | Baris terkena |
|---|---:|
| Di luar Kota Surabaya | 1 |
| Kontrakan | 102 |
| Koordinat invalid | 23 |
| Ukuran invalid | 5 |
| **Sisa in-scope** | **9.371 (98,6%)** |

### 2.2 Duplikasi

| Cek | Hasil |
|---|---:|
| `listing_id` / URL ganda | 0 |
| Baris identik (fitur + harga) | 4 |
| Fitur identik, harga berbeda | 18 baris (9 kelompok, selisih median 10%) |
| Properti dengan > 1 listing | 740 properti, 1.649 listing |

Duplikat murni sangat sedikit. Masalah utamanya bukan duplikat, tetapi **listing dalam satu properti
yang beda harga tanpa beda fitur yang tercatat** (temuan 7).

### 2.3 Missing value

![Missing](figures/eda_v3/01_missing.png)

| Kolom | Missing | Median harga missing | Median harga terisi |
|---|---:|---:|---:|
| `kost_type` (bucket `unknown`) | 49,8% | Rp 850.000 | Rp 1.000.000 |
| `electricity_included` (`tidak_diketahui`) | 48,9% | Rp 1.200.000 | Rp 800.000 |
| `building_year` | 13,8% | Rp 900.000 | Rp 1.000.000 |
| `facilities_near` (raw) | 70,9% | Rp 1.000.000 | Rp 900.000 |

Semua selisih signifikan (Mann-Whitney p < 0,001), jadi missing bersifat informatif.
Antar indikator missing hampir tidak berkorelasi (|phi| ≤ 0,26), sehingga bukan satu pola yang sama.

### 2.4 Flag kualitas yang masih tersisa di subset training

| Flag | Jumlah |
|---|---:|
| `flag_price_title_mismatch` | 421 |
| `flag_price_per_m2_extreme` | 25 |
| `flag_size_outlier` | 13 |
| `flag_coord_far_from_subdistrict` | 12 |

## 3. Target harga

![Distribusi target](figures/eda_v3/02_target_distribution.png)

| Statistik | Nilai |
|---|---:|
| Min / Median / Max | Rp 125.000 / Rp 950.000 / Rp 19.000.000 |
| P1 / P99 | Rp 400.000 / Rp 3.000.000 |
| Skewness harga → log1p | 4,38 → **0,22** |
| Kurtosis harga → log1p | 88,6 → **−0,24** |

- Transformasi `log1p` membuat distribusi mendekati normal, jadi tetap dipakai.
- Outlier dengan IQR 1,5 pada **log harga**: 2 listing bawah (< Rp 235 rb) dan 16 listing atas (> Rp 4,32 jt).
  IQR pada harga asli menandai 189 listing, terlalu agresif karena distribusi skewed.
- Harga sangat bulat: 95% kelipatan Rp 50.000, hanya 272 nilai unik. Ini membatasi presisi MAE.
- Listing ekstrem yang jelas salah input:
  - Rp 19.000.000, 12 m², "Tipe Standart" (harga/m² Rp 1,58 jt, 5× P99.5).
  - Rp 5.000.000, 9 m², 6 fasilitas, judul memakai harga harian.
- 94 listing di luar persentil 0,5% – 99,5% harga per m². Sebagian besar karena **ukuran salah parsing**
  (`3x388`, `3x55`, `2.5x45`), bukan karena harganya salah.

## 4. Fitur numerik

![Median harga per desil](figures/eda_v3/04_numeric_vs_price_deciles.png)

| Fitur | Missing | Skew | Outlier IQR | Spearman ke harga |
|---|---:|---:|---:|---:|
| `facility_feature_count` | 0 | 0,43 | 55 | **0,49** |
| `facility_total` | 0 | 0,52 | 100 | 0,46 |
| `building_year` | 1.296 | −2,47 | 521 | 0,28 |
| `building_age` | 1.296 | 2,47 | 521 | −0,28 |
| `size_m2` | 0 | **73,3** | 822 | 0,28 |
| `latitude` | 0 | 0,08 | 2 | −0,08 |
| `dist_nearest_campus_km` | 0 | 2,11 | 779 | −0,07 |
| `longitude` | 0 | −0,80 | 232 | 0,07 |
| `dist_city_center_km` | 0 | 0,01 | 1 | 0,07 |
| `near_facility_count` | 0 | 1,08 | 0 | −0,05 |
| `coord_dist_to_subdistrict_km` | 0 | 3,66 | 123 | 0,04 |

Catatan:

- `size_m2` Pearson hanya 0,10 tetapi Spearman 0,28: hubungan ada, tertutup outlier ukuran. Ukuran juga
  menumpuk di nilai 9 / 12 / 16 m², sehingga desil hanya terbentuk 4 kelompok.
- Fitur jarak dan koordinat hubungannya **tidak monoton** (naik-turun per desil). Model linear tidak akan
  menangkapnya; model pohon bisa, tetapi sinyalnya kecil.
- `near_facility_count` hampir selalu 0 karena 71% `facilities_near` kosong.
- Anomali: 44 listing tahun bangun < 1990 (4 di antaranya tepat 1950, 12 tepat 1980, pola isian default),
  7 listing ukuran < 4 m², 13 listing ukuran > 60 m², 20 listing koordinat > 5 km dari pusat kecamatannya.

## 5. Fitur kategorik

![Boxplot kategorik](figures/eda_v3/05_categorical_boxplots.png)

| Fitur | Kategori | Kategori < 1% | Kruskal η²_H | Kekuatan |
|---|---:|---:|---:|---|
| `electricity_included` | 3 | 0 | **0,091** | sedang |
| `kost_type_bucket` | 8 | 2 | **0,074** | sedang |
| `subdistrict` | 31 | 9 | 0,034 | kecil |
| `gender_label` | 3 | 0 | 0,016 | kecil |
| `nearest_campus` | 8 | 0 | 0,012 | kecil |

- `kost_type_bucket` hanya informatif di bucket kecil (`executive`, `vip`, `premium` ≈ Rp 1,5 – 1,75 jt).
  Sisanya `unknown` 50% dan `other` 37%. Isi `other` didominasi **"Tipe A/B/C/D/1/2"**: label internal
  pemilik kos yang tidak punya arti lintas properti. Ada label yang informatif tetapi masuk `other`,
  misalnya "Tipe AC" (median Rp 1,225 jt), "AC", "Tipe Deluxe", "Tipe Ekslusif".
- `subdistrict`: 3 kecamatan < 30 listing (Bulak, Asemrowo, Semampir).

![Median per kecamatan](figures/eda_v3/06_subdistrict_median.png)

## 6. Fitur boolean fasilitas

![Top boolean](figures/eda_v3/07_boolean_top30.png)

10 flag terkuat (point-biserial ke log harga):

| Fitur | Prevalensi | Median ada | Median tidak | r |
|---|---:|---:|---:|---:|
| `fac_room_ac` / `has_ac` | 45,5% | Rp 1.500.000 | Rp 700.000 | **0,77** |
| `fac_bath_shower` | 46,4% | Rp 1.370.000 | Rp 750.000 | 0,55 |
| `fac_bath_kloset_duduk` | 57,0% | Rp 1.300.000 | Rp 700.000 | 0,49 |
| `fac_bath_kloset_jongkok` | 43,3% | Rp 750.000 | Rp 1.300.000 | −0,48 |
| `has_hot_water` | 10,5% | Rp 1.850.000 | Rp 875.000 | 0,46 |
| `has_private_bathroom` | 50,7% | Rp 1.300.000 | Rp 750.000 | 0,45 |
| `has_car_parking` | 28,8% | Rp 1.500.000 | Rp 800.000 | 0,45 |
| `fac_room_tv` | 14,9% | Rp 1.600.000 | Rp 850.000 | 0,41 |
| `fac_room_kursi` | 47,3% | Rp 1.300.000 | Rp 750.000 | 0,38 |
| `fac_bath_k_mandi_luar` | 49,1% | Rp 750.000 | Rp 1.250.000 | −0,38 |

Kandidat pruning dari sisi relevansi:

- **Hampir konstan (< 1%)**: `size_m2_missing` (0 baris di subset training), `fac_room_wifi` (4 baris),
  `fac_room_microwave` (39), `fac_bath_bathtub` (77).
- **Tidak signifikan setelah Bonferroni**: `fac_near_pusat_belanja_mall`, `fac_park_parkir_motor`,
  `fac_room_dapur_pribadi`, `fac_park_parkir_sepeda`, `fac_share_jual_makanan`, `fac_share_mushola`,
  `fac_share_r_cuci`, `fac_room_wifi`, `size_m2_missing`.

Keputusan final pruning tetap di tahap 3, setelah cleaning dan dicek ulang dengan heatmap + importance.

### Interaksi

![Interaksi](figures/eda_v3/09_interactions.png)

Efek ukuran kamar konsisten positif di semua kelompok AC dan kamar mandi. Efek AC jauh lebih besar dari
efek ukuran: kamar AC ≤ 9 m² (Rp 1,3 jt) lebih mahal dari kamar non-AC > 30 m² (Rp 1,0 jt).

| Median harga | Listrik termasuk | Tidak termasuk | Tidak diketahui |
|---|---:|---:|---:|
| Non-AC | Rp 700.000 (n 2.560) | Rp 750.000 (n 632) | Rp 700.000 (n 1.911) |
| AC | **Rp 1.585.000** (n 660) | Rp 1.400.000 (n 937) | Rp 1.500.000 (n 2.671) |

Pada kamar AC, listrik termasuk lebih mahal ±13%. Ini sejalan dengan logika bisnis (pemilik menanggung
listrik AC), dan menjelaskan kenapa korelasi mentah listrik terlihat terbalik.

## 7. Redundansi awal antar fitur

Ini hanya pendataan. Heatmap lengkap dan VIF ada di tahap 3.

| Pasangan | Korelasi | Sebab |
|---|---:|---|
| `has_ac` ↔ `fac_room_ac` | 1,00 | turunan langsung |
| `has_private_bathroom` ↔ `fac_bath_k_mandi_dalam` | 1,00 | turunan langsung |
| `has_wifi` ↔ `fac_share_wifi` | 1,00 | turunan langsung |
| `has_car_parking` ↔ `fac_park_parkir_mobil` | 1,00 | turunan langsung |
| `building_year` ↔ `building_age` | 1,00 | `age = 2026 − year` |
| `facility_total` ↔ `facility_feature_count` | 0,99 | hitungan yang hampir sama |
| `has_hot_water` ↔ `fac_bath_air_panas` | 0,95 | turunan |
| `is_furnished` ↔ `fac_room_lemari_storage` | 0,93 | turunan |
| 9 flag `fac_near_*` satu sama lain | 0,83 – 0,97 | diisi bersamaan saat data near tersedia |

Artinya ada minimal **8 fitur yang informasinya 100% atau hampir 100% sudah ada di fitur lain**.

## 8. Rencana tahap 2: data cleaning

Usulan, menunggu persetujuan sebelum dijalankan.

| # | Masalah | Usulan tindakan | Baris terdampak |
|---|---|---|---:|
| C1 | Harga ekstrem salah input (Rp 19 jt / 12 m², dll.) | Buang outlier target dengan IQR 1,5 pada log harga, dicek manual | ±18 |
| C2 | Ukuran salah parsing (`3x388`, `3x55`, 1 m²) | Ukuran < 4 m² atau > 60 m² dijadikan missing lalu diimputasi di pipeline (bukan dibuang), atau dibuang jika harga/m² juga ekstrem | ±20 |
| C3 | Harga per m² ekstrem | Buang listing di luar P0,5 – P99,5 harga/m² yang tidak terjelaskan oleh C2 | ≤ 94 |
| C4 | `flag_price_title_mismatch` | Cek rasio harga judul vs harga bulanan, buang yang selisihnya ekstrem | ≤ 421 |
| C5 | Tahun bangun < 1990 dan nilai default 1950 / 1980 | Jadikan missing | 44 |
| C6 | Duplikat fitur + harga identik | Buang duplikat | 4 |
| C7 | `kost_type` mentah 394 nilai, `other` didominasi "Tipe A/B" | Ekstrak ulang bucket: kata kunci AC / non-AC / VIP / VVIP / executive / deluxe / eksklusif / standar; "Tipe A/B/1/2" jadi `label_internal` | 4.705 non-null |
| C8 | Kecamatan < 30 listing | Gabung ke kategori `lainnya` atau ditangani target encoding dengan smoothing | 3 kecamatan |
| C9 | Koordinat > 5 km dari kecamatannya | Cek ulang, jadikan missing jika tidak konsisten | 20 |

Setiap tindakan akan dicatat jumlah baris sebelum/sesudah, dan dataset hasil cleaning disimpan sebagai file
baru (`kos_surabaya_clean_v3.parquet`) tanpa menimpa v2.

## 9. Bahan untuk tahap 3: heatmap dan feature selection

Hal yang sudah terlihat dan akan diuji formal di tahap 3:

1. **Multikolinearitas**: pilih satu wakil dari tiap pasangan di bagian 7 (misalnya buang `fac_room_ac`, simpan
   `has_ac`; buang `building_year`, simpan `building_age`), cek VIF setelah cleaning.
2. **Kelompok `fac_near_*`**: 9 flag yang saling berkorelasi tinggi kemungkinan cukup diwakili
   `near_facility_count` + indikator `near_info_available`.
3. **Fitur lemah**: flag hampir konstan dan tidak signifikan di bagian 6.
4. **Interaksi bermakna**: `has_ac × electricity_included` (temuan 3).
5. **Lokasi lebih halus**: kecamatan dan jarak lemah. Kandidat: median harga tetangga terdekat (spatial KNN
   target encoding, dihitung di dalam fold untuk mencegah leakage).
6. Heatmap korelasi akan memakai **Spearman** untuk numerik, **phi** untuk boolean, dan **η² / Cramér's V**
   untuk kategorik, karena target tidak normal dan banyak fitur biner.
