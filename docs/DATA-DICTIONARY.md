# Data Dictionary — `kos_surabaya_clean_v2`

Versi schema: **v2** · Dibuat oleh `ai/src/data/preprocess.py` · Divalidasi oleh
`ai/src/data/validate_dataset.py`.

| Item | Nilai |
|---|---|
| Sumber | `data/surabaya_kos.csv` + `data/raw_details.jsonl` |
| Output utama | `data/kos_surabaya_clean_v2.csv` (9.501 baris, 177 kolom) |
| Output model | `data/kos_surabaya_clean_v2.parquet` |
| Data dictionary mesin | `reports/data_dictionary.csv` |
| Metodologi | `docs/METHODOLOGY-DATA-PROCESSING.md` |
| Audit | `reports/data_quality_audit.md` |
| Validasi | `reports/validation_report_v2.txt` (56 checks) |

Dataset ini **tidak menghapus baris**. Semua masalah scope/kualitas menjadi flag
eksplisit. Harga hanya menjadi target prediksi harga; harga **tidak boleh**
menjadi fitur clustering.

## 1. Aturan umum

- **Boolean** memakai `True`/`False` untuk semua kolom biner (`flag_*`, `fac_*`,
  `has_*`, `offers_*`).
- **String kosong** di CSV berarti `NaN`/tidak diketahui.
- **`size_m2` tidak diimputasi** di dataset bersih. Imputasi dilakukan di
  pipeline model agar missing tetap terlihat dan dapat divalidasi.
- **`building_year` tidak diimputasi**; tersedia `building_year_missing`.
- **`kost_type` tidak diimputasi**; tersedia `kost_type_bucket = unknown` dan
  `kost_type_missing`.
- **Harga tidak dipakai sebagai fitur clustering.** Untuk prediksi harga,
  `price_monthly` adalah target; kolom harga lain adalah leakage.

## 2. Identitas dan scope

| Kolom | Tipe | Role | Deskripsi |
|---|---|---|---|
| `schema_version` | string | metadata | Versi schema (`v2`). |
| `listing_id` | int | id | ID unik listing Mamikos. |
| `url` | string | id | URL listing; identifier, bukan fitur. |
| `room_title` | string | audit | Judul listing; dipakai untuk grouping, bukan fitur. |
| `city` | string | filter | `Kota Surabaya` (9.500) atau `Kabupaten Sidoarjo` (1). |
| `subdistrict_raw` | string | audit | Kecamatan asli. |
| `subdistrict` | string | feature | Kecamatan ternormalisasi; `MJS` → `Tenggilis Mejoyo`. |
| `subdistrict_imputed` | bool | audit | True jika `subdistrict` diubah dari nilai asli. |
| `property_category` | string | filter | `kos` (9.399) atau `kontrakan` (102). |
| `is_kontrakan` | bool | filter | True untuk kontrakan. |
| `flag_out_of_scope` | bool | filter | True untuk listing di luar Kota Surabaya (Waru/Sidoarjo). |

**Keputusan scope:** Waru/Sidoarjo **tidak dihapus**; baris tetap ada dengan
`flag_out_of_scope=True`. Kontrakan juga **tidak dihapus**; tetap ada dengan
`is_kontrakan=True`. Keduanya harus difilter secara eksplisit saat modeling.

## 3. Lokasi

| Kolom | Tipe | Role | Deskripsi |
|---|---|---|---|
| `latitude`, `longitude` | float | feature | Koordinat valid; `NaN` jika invalid. |
| `latitude_raw`, `longitude_raw` | float | audit | Koordinat asli sebelum validasi. |
| `flag_coord_invalid` | bool | filter | True jika koordinat hilang, di luar bbox Surabaya, atau >15,7 km dari median kecamatan. |
| `coord_invalid_reason` | string | audit | `missing`, `outside_bbox`, `far_from_subdistrict`, atau kosong. |
| `flag_coord_far_from_subdistrict` | bool | filter | True jika 8–15,7 km dari median kecamatan; koordinat dipertahankan. |
| `coord_dist_to_subdistrict_km` | float | audit | Jarak haversine ke median kecamatan. |
| `dist_city_center_km` | float | feature | Jarak ke Tugu Pahlawan (-7.2458, 112.7378). |
| `dist_nearest_campus_km` | float | feature | Jarak ke kampus terdekat. |
| `nearest_campus` | string | feature | `ITS`, `UBAYA`, `UINSA`, `UK_Petra`, `UNAIR_B`, `UNAIR_C`, `UNESA_Ketintang`, `UPN_Veteran`. |

**Keputusan 12 baris far:** dipertahankan dengan flag; jangan dipakai untuk
fitur lokasi tanpa koreksi. **23 baris invalid:** koordinat dikosongkan, raw
tetap tersimpan.

## 4. Atribut kamar

| Kolom | Tipe | Role | Deskripsi |
|---|---|---|---|
| `gender` | int | audit | Kode gender mentah. |
| `gender_label` | string | feature | `putra`, `putri`, `campur`. |
| `kost_type` | string | audit | Tipe kamar mentah (409 nilai unik). |
| `kost_type_bucket` | string | feature | `unknown`, `other`, `ekonomi`, `standar`, `executive`, `vip`, `premium`, `non_ac`. |
| `kost_type_missing` | bool | feature | True jika `kost_type` kosong (4.782 baris). |
| `size_raw` | string | audit | Ukuran mentah. |
| `size_length`, `size_width` | float | feature | Dimensi (m) dari raw atau hasil parse. |
| `size_m2` | float | feature | Luas m²; `NaN` jika tidak bisa diparse (5 baris). |
| `size_m2_source` | string | audit | `raw`, `parsed_size_raw`, atau `missing`. |
| `size_parse_status` | string | audit | Status parser (`parsed_size_raw_range`, `parsed_size_raw_area`, dll.). |
| `size_m2_missing` | bool | feature | True jika `size_m2` kosong. |
| `flag_size_invalid` | bool | filter | True jika `size_m2` tidak bisa diparse. |
| `flag_size_outlier` | bool | filter | True jika luas <4 atau >100 m², atau dimensi >20 m. |
| `available_room` | int | leakage | Status ketersediaan; bukan driver harga. |
| `building_year` | float | feature | Tahun bangun valid (1900–2026); `NaN` jika 0/invalid. |
| `building_year_missing` | bool | feature | True jika tahun kosong/invalid (1.309). |
| `building_age` | float | feature | `2026 - building_year`. |

**Bucket `kost_type`** memakai prioritas: `non_ac` → `vip` → `executive` →
`premium` → `ekonomi` → `standar` → `other`. Nilai seperti `Tipe A/B/C` masuk
`other` karena hanya kode, bukan tier fisik. `room_tier` lama **dihapus** karena
tidak konsisten dengan fasilitas.

## 5. Harga dan target

| Kolom | Tipe | Role | Deskripsi |
|---|---|---|---|
| `price_monthly` | int | target | Target prediksi harga bulanan (IDR). |
| `price_monthly_source` | string | leakage | `monthly` atau konversi periode lain. |
| `price_yearly`, `price_quarterly`, `price_weekly`, `price_daily`, `price_semiannual` | float | leakage | Harga periode lain. |
| `price_title_time` | string | leakage | Teks harga di judul. |
| `title_price` | int | leakage | Harga hasil parse judul. |
| `title_price_unit` | string | leakage | `bulan`, `hari`, `6 bulan`, dll. |
| `price_remark` | string | leakage | Catatan harga. |
| `price_tag` | string | leakage | `murah` / `eksklusif`. |
| `price_per_m2` | float | leakage | `price_monthly / size_m2`. |
| `offers_yearly` … `offers_semiannual` | bool | leakage | Periode harga yang tersedia. |
| `flag_price_out_of_range` | bool | filter | True jika <100 rb atau >50 jt (SCRAPPING.md). Saat ini 0 baris. |
| `flag_price_per_m2_extreme` | bool | filter | True jika <15 rb atau >400 rb per m² (28 baris). |
| `flag_price_title_mismatch` | bool | filter | True jika `title_price` beda >1% dari harga periode yang sesuai (bulan) atau >max(50 rb, 1%) untuk hari/6 bulan (424 baris). |
| `flag_price_any` | bool | filter | Gabungan ketiga flag harga (451 baris). |

**Catatan ambang:** rentang observasi harga adalah 125 rb–19 jt. Nilai 125 rb
dan 19 jt adalah batas data, bukan outlier; karena itu
`flag_price_out_of_range=0`. Outlier ekstrem ditangani di pipeline model
(mis. log-transform, clip p99, Huber loss), bukan dengan menghapus baris.

## 6. Listrik

| Kolom | Tipe | Role | Deskripsi |
|---|---|---|---|
| `electricity_included` | string | feature_optional | `termasuk`, `tidak`, `tidak_diketahui`. |
| `electricity_source` | string | audit | `facilities_price`, `price_remark`, `description`, `facilities_price+text`, atau `none`. |
| `electricity_evidence` | string | audit | Cuplikan teks yang mendasari label. |

**Sumber utama:** `facilities_price` terstruktur (`Termasuk listrik` /
`Tidak termasuk listrik`). **Fallback:** `price_remark` dan `description`
dengan aturan negasi (`tidak termasuk`, `token`, `di luar harga`, `bayar
sendiri`) dan inklusi (`termasuk listrik`, `free listrik`, `semua sudah
termasuk`). Jika tidak ada bukti sama sekali → `tidak_diketahui` (217 baris
dengan price/remark/description kosong). Label ini **opsional** untuk model;
jangan dipakai sebagai fitur default tanpa validasi leakage.

## 7. Fasilitas

Kolom mentah: `facilities_room`, `facilities_bath`, `facilities_share`,
`facilities_park`, `facilities_near`, `facilities_price`, `facilities_all`.

| Kolom | Tipe | Role | Deskripsi |
|---|---|---|---|
| `facility_total` | int | feature | Jumlah kemunculan fasilitas non-near (duplikat lintas kategori dihitung); sama dengan `facility_total` raw. |
| `facility_unique_count` | int | feature | Jumlah fasilitas unik non-near (`facilities_all`). |
| `facility_feature_count` | int | feature | Jumlah flag `fac_*` non-near yang bernilai 1. |
| `near_facility_count` | int | feature | Jumlah flag `fac_near_*`. |
| `facility_count` | int | feature | `facility_feature_count + near_facility_count` (termasuk near). |
| `has_paid_facility` | bool | feature_optional | Proxy teks: `price_remark` menyebut biaya/bayar/tambahan/deposit. Audit-only. |
| `near_info_available` | bool | audit | True jika `facilities_near` tidak kosong. |
| `has_ac` | bool | feature | Ada AC. |
| `has_private_bathroom` | bool | feature | Ada kamar mandi dalam. |
| `has_wifi` | bool | feature | WiFi kamar atau bersama. |
| `has_hot_water` | bool | feature | Water heater atau air panas. |
| `has_car_parking` | bool | feature | Parkir mobil. |
| `is_furnished` | bool | feature | Ada kasur **dan** lemari/storage. |

**77 kolom one-hot `fac_<kategori>_<fasilitas>`** dibuat dari mapping eksplisit
91 item fasilitas. Contoh: `fac_room_ac`, `fac_bath_k_mandi_dalam`,
`fac_share_wifi`, `fac_park_parkir_mobil`, `fac_near_kampus_sekolah`. Daftar
lengkap ada di `reports/data_dictionary.csv`. Item negatif seperti
`Tidak ada Kasur`/`Tanpa Guling` tidak menghasilkan flag positif.

## 8. Platform, metadata, dan split

| Kolom | Tipe | Role | Deskripsi |
|---|---|---|---|
| `booking_type`, `is_booking`, `is_mamirooms`, `goldplus_status`, `level_name` | — | leakage | Platform flags. |
| `rating`, `review_count`, `view_count`, `love_count` | — | leakage | Popularitas; bias platform. |
| `scraped_at` | string | metadata | Waktu scraping. |
| `parse_status` | string | audit | Status parsing raw (`ok`). |
| `coord_group_exact` | string | audit | Grup koordinat exact. |
| `coord_group_100m` | string | audit | Grup koordinat rounded 4 desimal (~11 m). |
| `title_group` | string | audit | Grup judul ternormalisasi. |
| `property_group` | string | split | **Gunakan untuk GroupKFold/GroupShuffleSplit.** Union dari coord exact + coord ~11 m + judul ternormalisasi. |

**Kenapa `property_group`?** Grup ini memastikan 8 pasang judul duplikat dan
411 grup koordinat exact berada dalam fold yang sama, sehingga tidak ada
building leakage antar-fold. Jumlah grup: 8.585; 1.663 baris berada di grup multi-baris
(grup terbesar 9 baris).

## 9. Fitur yang disarankan untuk prediksi harga

Daftar awal (tanpa leakage):

`subdistrict`, `latitude`, `longitude`, `dist_city_center_km`,
`dist_nearest_campus_km`, `nearest_campus`, `size_m2`, `size_m2_missing`,
`building_year`, `building_year_missing`, `building_age`, `facility_total`,
`facility_feature_count`, `near_facility_count`, `has_ac`,
`has_private_bathroom`, `has_wifi`, `has_hot_water`, `has_car_parking`,
`is_furnished`, `gender_label`, `kost_type_bucket`, `kost_type_missing`.

Kolom `fac_*` boleh dipakai sebagai fitur biner tambahan. **Jangan pakai**
kolom harga, `price_remark`, `price_tag`, `price_title_time`, `url`,
`listing_id`, `room_title`, `available_room`, platform/popularitas, atau
`scraped_at`.

## 10. Reproduksi

```bash
python3 ai/src/data/preprocess.py
python3 ai/src/data/validate_dataset.py
```

Output bersifat deterministik (tanpa sampling/acak). Hash ringkasan tersimpan
di `reports/clean_v2_summary.json`.

## 11. Migrasi dari clean lama

| Kolom lama | v2 |
|---|---|
| `room_type_clean` | `kost_type_bucket` + `kost_type_missing` |
| `room_tier` | dihapus (tidak konsisten dengan fasilitas) |
| `facility_count_near` | `near_facility_count` |
| `facility_count` | `facility_feature_count` + `near_facility_count` |
| `property_group` | union coord exact + ~11 m + judul (bukan hanya rounded coord) |
| `electricity_included` | ditambah `electricity_source` + `electricity_evidence` |

## 12. Limitasi

- 5 baris `size_m2` tetap kosong (nilai mentah tidak bisa diparse).
- 1.309 baris `building_year` kosong/invalid.
- 4.782 baris `kost_type` kosong; bucket `other` masih besar (3.505).
- 4.681 baris status listrik tidak diketahui.
- 12 koordinat far dipertahankan dengan flag; perlu koreksi/filter saat training.
- 102 kontrakan dipertahankan; pisahkan segmen jika model khusus kamar kos.
- `has_paid_facility` adalah proxy teks, bukan field terstruktur.
- Label `nearest_campus` memakai titik referensi kampus yang disepakati, bukan
  batas administratif resmi.
