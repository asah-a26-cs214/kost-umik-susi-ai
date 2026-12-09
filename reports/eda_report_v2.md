# EDA Report — `kos_surabaya_clean_v2`

Dibuat oleh `ai/src/data/eda_report.py` dari `data/kos_surabaya_clean_v2.parquet`.

## 1. Ringkasan dataset

| Item | Nilai |
|---|---|
| Baris | 9,501 |
| Kolom | 177 |
| Listing unik | 9,501 |
| Kecamatan | 32 |
| Kontrakan | 102 |
| Di luar Kota Surabaya | 1 |

## 2. Distribusi target harga

| Statistik | Nilai (IDR) |
|---|---|
| Min | 125.000 |
| P5 | 500.000 |
| Q1 | 700.000 |
| Median | 1.000.000 |
| Q3 | 1.500.000 |
| P95 | 2.200.000 |
| P99 | 3.000.000 |
| Max | 19.000.000 |
| Mean | 1.119.492 |
| Skew (harga) | 5.268 |
| Skew (log1p) | 0.237 |

![Distribusi harga](figures/price_distribution.png)

Harga sangat right-skewed; latih model pada `log1p(price)` dan evaluasi pada
skala asli. Batas 125 rb dan 19 jt adalah batas data, bukan outlier yang harus
dibuang.

## 3. Harga menurut gender

| Gender | n | Median harga |
|---|---|---|
| campur | 2.969 | 1.000.000 |
| putra | 2.238 | 800.000 |
| putri | 4.294 | 1.000.000 |

## 4. Harga menurut bucket tipe kamar

| Bucket | n | Median harga |
|---|---|---|
| unknown | 4.782 | 850.000 |
| other | 3.505 | 1.000.000 |
| standar | 459 | 900.000 |
| executive | 326 | 1.525.000 |
| vip | 249 | 1.500.000 |
| premium | 94 | 1.750.000 |
| non_ac | 75 | 800.000 |
| ekonomi | 11 | 700.000 |

Bucket `other` dan `unknown` masih besar; interpretasi tipe kamar terbatas.

## 5. Kecamatan

10 kecamatan dengan listing terbanyak:

| Kecamatan | n | Median harga |
|---|---|---|
| Sukolilo | 1.289 | 950.000 |
| Gubeng | 1.231 | 900.000 |
| Rungkut | 898 | 1.100.000 |
| Mulyorejo | 555 | 1.300.000 |
| Wonokromo | 513 | 850.000 |
| Wonocolo | 482 | 1.000.000 |
| Tambaksari | 444 | 950.000 |
| Sawahan | 441 | 970.000 |
| Dukuh Pakis | 383 | 1.100.000 |
| Gunung Anyar | 334 | 1.000.000 |

![Median harga per kecamatan](figures/price_by_subdistrict.png)

## 6. Missingness kolom kunci

| Kolom | Missing | Persentase |
|---|---|---|
| size_m2 | 5 | 0.1% |
| building_year | 1.309 | 13.8% |
| kost_type | 4.782 | 50.3% |
| electricity_included | 4.681 | 49.3% |
| facilities_near | 6.762 | 71.2% |
| latitude | 23 | 0.2% |
| longitude | 23 | 0.2% |

![Missingness](figures/missingness.png)

Missing **tidak diimputasi** di dataset bersih. Pipeline model harus melakukan
imputasi di dalam fold training dan menyertakan missing indicator.

## 7. Outlier dan flag kualitas

| Flag | Jumlah |
|---|---|
| flag_out_of_scope | 1 |
| is_kontrakan | 102 |
| flag_coord_invalid | 23 |
| flag_coord_far_from_subdistrict | 12 |
| flag_size_invalid | 5 |
| flag_size_outlier | 14 |
| flag_price_per_m2_extreme | 28 |
| flag_price_title_mismatch | 424 |
| flag_price_any | 451 |

## 8. Fasilitas

15 fasilitas non-near teratas:

| Fasilitas | Proporsi listing |
|---|---|
| fac_park_parkir_motor | 93.9% |
| fac_room_kasur | 87.8% |
| fac_room_lemari_storage | 81.7% |
| fac_share_r_jemur | 80.2% |
| fac_share_dapur | 69.4% |
| fac_share_wifi | 68.2% |
| fac_park_parkir_sepeda | 66.6% |
| fac_room_bantal | 64.1% |
| fac_room_jendela | 61.1% |
| fac_room_meja | 59.9% |
| fac_bath_kloset_duduk | 56.8% |
| fac_bath_k_mandi_dalam | 50.6% |
| fac_share_k_mandi_luar | 49.4% |
| fac_bath_k_mandi_luar | 49.0% |
| fac_room_kursi | 46.9% |

![Prevalensi fasilitas](figures/facility_prevalence.png)

## 9. Harga vs ukuran

![Harga vs ukuran](figures/price_vs_size.png)

## 10. Audit leakage

Korelasi Spearman kandidat fitur numerik dengan `price_monthly`:

| Fitur | Spearman | n |
|---|---|---|
| facility_feature_count | 0.476 | 9.501 |
| facility_total | 0.444 | 9.501 |
| building_year | 0.284 | 8.192 |
| building_age | -0.284 | 8.192 |
| size_m2 | 0.276 | 9.496 |
| latitude | -0.079 | 9.478 |
| dist_city_center_km | 0.073 | 9.478 |
| longitude | 0.073 | 9.478 |
| dist_nearest_campus_km | -0.069 | 9.478 |
| near_facility_count | -0.057 | 9.501 |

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

| Metrik | Nilai |
|---|---|
| Jumlah grup | 8.585 |
| Grup multi-baris | 747 |
| Baris di grup multi-baris | 1.663 |
| Grup terbesar | 9 |

Gunakan `property_group` untuk GroupKFold/GroupShuffleSplit. Grup ini sudah
menggabungkan 8 pasang judul duplikat dan 411 grup koordinat exact.

## 12. Limitasi

- Hanya 20 kamar UMKM yang menjadi target clustering; dataset ini untuk harga.
- `kost_type` missing 4.782 dan bucket `other` besar.
- `building_year` missing 1.309; `size_m2` missing 5.
- 12 koordinat far dan 102 kontrakan dipertahankan dengan flag.
- 4.681 status listrik tidak diketahui.
- Metrik clustering tidak boleh dipakai untuk menilai model harga.
