# Metodologi Data Processing — Dataset Harga Mamikos v2

Dokumen ini menjelaskan **cara** dataset `kos_surabaya_clean_v2` dibangun,
divalidasi, dan dieksplorasi. Fokusnya bukan hanya EDA, tetapi seluruh proses
data processing: dari raw scrape sampai dataset siap modeling, termasuk
keputusan scope, aturan derivasi, grouping anti-leakage, dan QA otomatis.

| Item | Nilai |
|---|---|
| Schema | `v2` |
| Raw | `data/surabaya_kos.csv` (9.501 × 48) + `data/raw_details.jsonl` |
| Clean | `data/kos_surabaya_clean_v2.csv` / `.parquet` (9.501 × 177) |
| Pipeline | `ai/src/data/preprocess.py` |
| Validator | `ai/src/data/validate_dataset.py` (56 checks) |
| EDA | `ai/src/data/eda_report.py` |
| Data dictionary | `docs/DATA-DICTIONARY.md`, `reports/data_dictionary.csv` |
| Audit | `reports/data_quality_audit.md` |

---

## 1. Tujuan dan ruang lingkup

Dataset ini adalah **data pasar** listing Mamikos Surabaya untuk **training
model prediksi harga**. Dataset ini bukan inventaris Kost Umik Susi dan tidak
dipakai untuk clustering 20 kamar UMKM, chatbot, atau RAG.

Tujuan processing:

1. Menyediakan dataset harga yang **reproducible** dan **auditable**.
2. Tidak menghapus baris; semua masalah scope/kualitas menjadi **flag**.
3. Mencegah leakage saat modeling, terutama untuk split harga.
4. Menyediakan data dictionary dan laporan EDA yang bisa dipakai tim.

## 2. Prinsip kerja

Lima prinsip yang dipakai konsisten:

1. **No silent deletion.** Baris dan kolom tidak dibuang tanpa jejak. Jika
   perlu dikeluarkan dari modeling, gunakan flag/filter eksplisit.
2. **Raw tetap immutable.** File di `data/` yang berasal dari scraper tidak
   diubah. Pipeline hanya membaca raw dan menulis file baru.
3. **Flag over guess.** Nilai yang tidak valid menjadi `NaN` + flag, bukan
   diisi dengan asumsi diam-diam.
4. **Leakage-first.** Kolom harga, judul, URL, popularitas, dan platform
   ditandai sebagai leakage/filter sebelum fitur dipilih.
5. **Reproducible by construction.** Tidak ada sampling acak; output harus
   identik jika pipeline dijalankan ulang.

## 3. Sumber data dan keputusan scope

### 3.1 Sumber

| Sumber | Isi | Peran |
|---|---|---|
| `data/surabaya_kos.csv` | 48 kolom hasil `scraper/build_dataset.py` | Basis utama |
| `data/raw_details.jsonl` | Detail listing termasuk `description` | Fallback teks listrik |
| `data/kos_surabaya_clean.csv` | Clean lama (9.500 baris) | Pembanding audit, bukan sumber |

### 3.2 Keputusan scope

| Isu | Keputusan | Alasan |
|---|---|---|
| Waru/Sidoarjo (1 baris) | Dipertahankan + `flag_out_of_scope=True` | Tidak ada baris hilang; modeling bisa filter |
| MJS (1 baris) | Dinormalisasi ke `Tenggilis Mejoyo` + jejak `subdistrict_raw` / `subdistrict_imputed` | Koordinat paling dekat; relabeling tidak boleh diam-diam |
| Kontrakan (102 baris) | Dipertahankan + `is_kontrakan=True` | Bisa dipisah sebagai segmen; bukan kamar kos |
| `room_title` / `url` | Filter/grouping saja | Berpotensi leakage |
| Clean lama | Tidak dipakai sebagai input | Tidak reproducible, ada baris hilang |

## 4. Arsitektur pipeline

```mermaid
flowchart TD
    A[raw CSV + raw_details.jsonl] --> B[Ingestion & merge description]
    B --> C[Normalisasi identitas & scope]
    C --> D[Validasi lokasi & distance]
    D --> E[Parsing ukuran]
    E --> F[Tahun bangun & building_age]
    F --> G[Harga, title price, flag harga]
    G --> H[Listrik: structured + text]
    H --> I[Fasilitas: 91 item -> 77 flag]
    I --> J[kost_type_bucket]
    J --> K[Grouping anti-leakage]
    K --> L[Boolean consistency + missing indicators]
    L --> M[CSV + Parquet + Data Dictionary]
    M --> N[Validasi 56 checks]
    M --> O[EDA report + figures]
    N --> P[Laporan audit]
    O --> P
```

Pipeline ditulis sebagai fungsi-fungsi kecil di `preprocess.py`:

- `read_raw`, `read_descriptions`
- `parse_size`, `parse_title_price`
- `electricity_label`, `kost_type_bucket`
- `build_facility_flags`, `build_groups`
- `build_dataset`, `write_dictionary`, `summary_stats`

## 5. Tahapan data processing

### 5.1 Audit awal dan rekonsiliasi clean lama

Sebelum menulis pipeline, clean lama dibandingkan dengan raw:

- 9.500 vs 9.501 baris; satu baris Waru hilang.
- MJS di-rename tanpa kolom jejak.
- `property_group` lama hanya memakai koordinat rounded 4 desimal; 8 pasang
  judul duplikat tetap berbeda grup.
- `size_m2` missing 47, padahal raw hanya 12.
- `electricity_included` berasal dari `facilities_price` terstruktur, tetapi
  tidak menyimpan sumber dan tidak memakai fallback teks.
- `room_type_clean` masih 333 kategori; `kost_type_bucket` tidak ada.
- `facility_count` bercampur dengan near dan tidak konsisten.
- Tidak ada script, data dictionary, atau log.

Temuan ini menjadi dasar aturan di tahap berikutnya.

### 5.2 Ingestion dan penggabungan deskripsi

`preprocess.py` membaca raw CSV, lalu menggabungkan `description` dari
`raw_details.jsonl` berdasarkan `listing_id`. Deskripsi hanya dipakai untuk
derivasi listrik; kolom ini tidak ditulis ke output agar CSV tidak membengkak
dan tidak terbawa sebagai fitur.

### 5.3 Normalisasi identitas dan scope

1. `city` dinormalisasi ke `Kota Surabaya` / `Kabupaten Sidoarjo`.
2. `subdistrict_raw` menyimpan nilai asli.
3. `subdistrict` dinormalisasi; alias `MJS` → `Tenggilis Mejoyo`.
4. `subdistrict_imputed=True` jika nilai berubah.
5. `property_category` = `kontrakan` jika judul mengandung kata
   `kontrakan`; selain itu `kos`.
6. `is_kontrakan` dan `flag_out_of_scope` dibuat sebagai filter eksplisit.

### 5.4 Validasi lokasi dan fitur jarak

**Bounding box Surabaya:** latitude `-7.6` sampai `-7.0`, longitude `112.4`
sampai `112.95`.

**Median kecamatan iteratif:**

1. Hitung median koordinat per `subdistrict` dari baris di dalam bbox.
2. Hitung jarak haversine setiap baris ke median kecamatan.
3. Buang sementara baris dengan jarak ≥ 8 km, lalu hitung ulang median.
4. Ulangi dua kali agar median stabil.

**Klasifikasi:**

| Kondisi | Flag | Aksi |
|---|---|---|
| Di luar bbox | `flag_coord_invalid=True`, reason `outside_bbox` | `latitude`/`longitude` dikosongkan; raw disimpan |
| Jarak > 15,7 km dari median | `flag_coord_invalid=True`, reason `far_from_subdistrict` | Koordinat dikosongkan |
| Jarak 8–15,7 km | `flag_coord_far_from_subdistrict=True` | Koordinat dipertahankan |
| Valid | — | Dipakai untuk distance |

**Fitur jarak:**

- `dist_city_center_km` ke Tugu Pahlawan `(-7.2458, 112.7378)`.
- `dist_nearest_campus_km` dan `nearest_campus` ke 8 titik kampus:

| Kampus | Latitude | Longitude |
|---|---:|---:|
| ITS | -7.2823 | 112.7949 |
| UBAYA | -7.3197 | 112.7676 |
| UINSA | -7.3226 | 112.7317 |
| UK_Petra | -7.3394 | 112.7378 |
| UNAIR_B | -7.2735 | 112.7578 |
| UNAIR_C | -7.2683 | 112.7838 |
| UNESA_Ketintang | -7.3125 | 112.7272 |
| UPN_Veteran | -7.3332 | 112.7883 |

Jarak dihitung dengan formula haversine, radius 6.371 km.

### 5.5 Parsing ukuran

`parse_size` menerima format:

- `3x3`, `4x5`, `4*5`, `3 m x 4 m`
- `2,5x2,5` (koma desimal)
- `25`, `18 m2`, `8.68` (angka tunggal = luas)
- `11-12m` (rentang → midpoint)
- `x`, `-`, `5x` → tidak valid

Aturan:

1. Normalisasi: lowercase, koma → titik, `*` → `x`, hapus `m2`/`m²`/`m`.
2. Jika ada dua dimensi: `area = panjang × lebar`.
3. Jika angka tunggal: anggap luas.
4. Jika rentang: ambil midpoint.
5. `size_m2` memakai nilai raw jika ada; jika tidak, hasil parse.
6. `size_m2_missing` dan `flag_size_invalid` untuk nilai kosong.
7. `flag_size_outlier=True` jika luas < 4 m², > 100 m², atau dimensi > 20 m.
   Outlier **tidak dihapus**, hanya ditandai.
8. Tidak ada imputasi di dataset bersih; imputasi dilakukan di pipeline model
   di dalam fold training.

### 5.6 Tahun bangun

1. `building_year` dianggap valid jika 1900–2026.
2. Nilai 0 atau di luar rentang → `NaN`.
3. `building_year_missing=True` untuk nilai kosong/invalid.
4. `building_age = 2026 - building_year`.

### 5.7 Harga dan flag harga

**Target:** `price_monthly`. Konversi periode lain sudah dilakukan scraper
(`price_monthly_source`).

**Title price:**

- Parse `price_title_time` dengan regex angka / satuan.
- Simpan `title_price` dan `title_price_unit` (`bulan`, `hari`, `6 bulan`).

**Flag:**

| Flag | Aturan |
|---|---|
| `flag_price_out_of_range` | `< 100.000` atau `> 50.000.000` (SCRAPPING.md). Batas observasi 125 rb–19 jt bukan outlier. |
| `flag_price_per_m2_extreme` | `price_per_m2 < 15.000` atau `> 400.000` |
| `flag_price_title_mismatch` | Unit bulan: selisih > 1% dari `price_monthly`. Unit hari/6 bulan: selisih > max(50.000, 1%) dari harga periode yang sesuai. |
| `flag_price_any` | Gabungan ketiga flag |

Harga **tidak** dipakai sebagai fitur clustering. Untuk prediksi harga,
`price_monthly` adalah target dan kolom harga lain adalah leakage.

### 5.8 Derivasi listrik

Sumber utama adalah `facilities_price` terstruktur:

- `Termasuk listrik` → `termasuk`
- `Tidak termasuk listrik` → `tidak`

Fallback teks dari `price_remark` dan `description` memakai aturan:

**Negasi (prioritas pertama):**

- `tidak termasuk listrik`, `listrik tidak termasuk`
- `listrik token`, `token listrik`
- `di luar harga`, `diluar harga`
- `listrik bayar sendiri`, `listrik terpisah`
- `belum termasuk listrik`

**Inklusi:**

- `termasuk listrik`, `listrik termasuk`
- `free listrik`, `listrik gratis`
- `listrik sudah termasuk`
- `listrik ... semua sudah termasuk`
- `harga termasuk listrik`

Aturan tambahan:

- Negasi menang jika teks memuat keduanya.
- `facilities_price` tetap dipakai jika tidak ada sinyal teks.
- `electricity_source` mencatat asal: `facilities_price`, `price_remark`,
  `description`, `facilities_price+text`, atau `none`.
- `electricity_evidence` menyimpan cuplikan teks pendukung.
- Jika tidak ada bukti sama sekali → `tidak_diketahui`.
- Kolom ini **opsional** untuk model dan harus divalidasi leakage sebelum
  dipakai.

### 5.9 Normalisasi fasilitas

Raw memiliki 91 item fasilitas unik. Pipeline memetakan item ke **77 flag
`fac_*`** dengan mapping eksplisit per kategori:

- `facilities_room` → `fac_room_*`
- `facilities_bath` → `fac_bath_*`
- `facilities_share` → `fac_share_*`
- `facilities_park` → `fac_park_*`
- `facilities_near` → `fac_near_*`

Contoh mapping:

| Item | Flag |
|---|---|
| `Kasur` | `fac_room_kasur` |
| `Lemari / Storage`, `Lemari Pakaian` | `fac_room_lemari_storage` |
| `K. Mandi Dalam` | `fac_bath_k_mandi_dalam` |
| `K. Mandi Luar` | `fac_bath_k_mandi_luar` |
| `WiFi` (kamar) | `fac_room_wifi` |
| `WiFi` (bersama) | `fac_share_wifi` |
| `Parkir Motor & Sepeda` | `fac_park_parkir_motor` + `fac_park_parkir_sepeda` |
| `Kampus / Sekolah` | `fac_near_kampus_sekolah` |

Item negatif seperti `Tidak ada Kasur`, `Tanpa Guling`, `Kamar kosongan`
tidak menghasilkan flag positif.

**Definisi count:**

| Kolom | Definisi |
|---|---|
| `facility_total` | Jumlah kemunculan fasilitas non-near (duplikat lintas kategori dihitung); sama dengan raw |
| `facility_unique_count` | Jumlah fasilitas unik non-near (`facilities_all`) |
| `facility_feature_count` | Jumlah flag `fac_*` non-near |
| `near_facility_count` | Jumlah flag `fac_near_*` |
| `facility_count` | `facility_feature_count + near_facility_count` |
| `has_paid_facility` | Proxy teks `price_remark` (biaya/bayar/tambahan/deposit); audit-only |
| `near_info_available` | `facilities_near` tidak kosong |

**Flag ringkasan:**

- `has_ac` = `fac_room_ac`
- `has_private_bathroom` = `fac_bath_k_mandi_dalam`
- `has_wifi` = `fac_room_wifi` OR `fac_share_wifi`
- `has_hot_water` = `fac_room_water_heater` OR `fac_bath_air_panas`
- `has_car_parking` = `fac_park_parkir_mobil`
- `is_furnished` = `fac_room_lemari_storage` AND `fac_room_kasur`

### 5.10 Bucket tipe kamar

`kost_type` raw memiliki 409 nilai. `kost_type_bucket` memakai prioritas:

1. `non_ac` — mengandung `non ac`, `tanpa ac`, `kipas`, `fan`
2. `vip` — `vip`, `vvip`
3. `executive` — `executive`, `eksekutif`, `exclusive`, `eksklusif`, dll.
4. `premium` — `premium`, `deluxe`, `superior`, `suite`, `luxury`, `gold`, dll.
5. `ekonomi` — `ekonomi`, `hemat`, `budget`, `murah`, `sederhana`
6. `standar` — `standar`, `standart`, `standard`, `reguler`, `biasa`, dll.
7. `other` — kode seperti `Tipe A/B/C` atau label yang tidak cocok
8. `unknown` — `kost_type` kosong

`kost_type_missing=True` untuk nilai kosong. `room_tier` lama dihapus karena
tidak konsisten dengan fasilitas (mis. "premium" tanpa AC).

### 5.11 Grouping anti-leakage

Tujuan: memastikan listing yang mirip secara lokasi/judul tidak terpisah
antar-fold.

Tiga kunci dibuat:

1. `coord_group_exact` — pasangan latitude/longitude exact.
2. `coord_group_100m` — koordinat rounded 4 desimal (~11 m).
3. `title_group` — judul lowercase, tanda baca dihapus, prefix `kost/kos` dan
   suffix `surabaya` dinormalisasi.

`property_group` dibentuk dengan **union-find**:

1. Setiap baris adalah node.
2. Semua baris dengan kunci yang sama di-union.
3. Group ID final = `pg_00001`, `pg_00002`, dst.

Slug URL **tidak** dipakai karena slug generik dapat menggabungkan listing
yang tidak berhubungan. Hasil:

- 8/8 pasang judul duplikat satu grup.
- 411/411 grup koordinat exact satu grup.
- 8.585 grup; 1.663 baris di grup multi-baris; grup terbesar 9 baris.

Gunakan `property_group` untuk `GroupKFold`/`GroupShuffleSplit`.

### 5.12 Konsistensi boolean dan missing indicator

- Semua kolom biner memakai `True`/`False`: `flag_*`, `fac_*`, `has_*`,
  `offers_*`.
- Missing indicator eksplisit: `size_m2_missing`, `building_year_missing`,
  `kost_type_missing`, `subdistrict_imputed`.
- Tidak ada campuran 0/1 dan boolean seperti clean lama.

### 5.13 Output dan data dictionary

Pipeline menulis:

- `data/kos_surabaya_clean_v2.csv` (mudah dibaca)
- `data/kos_surabaya_clean_v2.parquet` (untuk modeling)
- `reports/data_dictionary.csv` (177 baris, satu baris per kolom)
- `reports/clean_v2_summary.json` (ringkasan + hash)

Setiap kolom punya `role`:

- `id`, `target`, `feature`, `feature_optional`, `filter`, `audit`,
  `leakage`, `metadata`, `split`.

Role dipakai validator untuk memastikan daftar fitur harga tidak memuat
kolom leakage/target/id.

## 6. Metodologi EDA

EDA dijalankan oleh `ai/src/data/eda_report.py` dan menghasilkan
`reports/eda_report_v2.md` + 5 grafik di `reports/figures/`.

### 6.1 Profil univariat

- **Harga:** min, P5, Q1, median, Q3, P95, P99, max, mean, skew.
- **Skew:** harga mentah sangat right-skewed; `log1p` jauh lebih stabil.
  Karena itu model harga disarankan dilatih pada `log1p(price)`.
- **Gender:** jumlah dan median harga per `gender_label`.
- **Tipe kamar:** jumlah dan median harga per `kost_type_bucket`.
- **Kecamatan:** 10 kecamatan dengan listing terbanyak dan median harga.

### 6.2 Missingness

Missing dihitung per kolom kunci. Untuk `electricity_included`, nilai
`tidak_diketahui` diperlakukan sebagai missing-like. Missing **tidak
diimputasi** di dataset bersih; imputasi harus dilakukan di dalam fold
training agar tidak bocor ke validasi.

### 6.3 Outlier

Outlier tidak dibuang. EDA melaporkan jumlah flag:

- `flag_coord_invalid`, `flag_coord_far_from_subdistrict`
- `flag_size_invalid`, `flag_size_outlier`
- `flag_price_per_m2_extreme`, `flag_price_title_mismatch`,
  `flag_price_any`
- `flag_out_of_scope`, `is_kontrakan`

### 6.4 Fasilitas

Prevalensi 15 flag `fac_*` non-near teratas dihitung sebagai proporsi listing.
Ini membantu memilih fitur biner yang cukup umum untuk model.

### 6.5 Bivariate

Scatter `size_m2` vs `price_monthly` (skala log) diwarnai `has_ac` untuk
melihat hubungan ukuran, AC, dan harga.

### 6.6 Audit leakage

Korelasi Spearman kandidat fitur numerik dengan `price_monthly` dihitung.
Korelasi tinggi pada `facility_feature_count`, `facility_total`, dan
`size_m2` wajar. Kolom harga lain, `price_per_m2`, `price_remark`,
`price_tag`, `price_title_time`, `available_room`, popularitas, platform
flags, `room_title`, `url`, dan `listing_id` tidak dipakai sebagai fitur.

## 7. Validasi dan QA

`validate_dataset.py` menjalankan **56 checks** dan menulis
`reports/validation_report_v2.txt`. Kategori check:

1. **Struktur:** jumlah baris, ID set, ID unik, `parse_status`.
2. **Harga:** tidak ada missing, rentang 125 rb–19 jt, flag threshold.
3. **Scope:** city counts, Waru retained, MJS normalized, 32 subdistrict.
4. **Duplikat/grouping:** 8 pasang judul, 411 grup koordinat, ukuran grup.
5. **Lokasi:** 23 invalid, 12 far, raw coordinate preserved.
6. **Ukuran:** `4*5=20`, `4*4=16`, missing ≤ 5.
7. **Tahun:** nilai valid, missing 1.309, `building_age` konsisten.
8. **Tipe kamar:** missing 4.782, bucket valid, `room_type_clean`/`room_tier`
   tidak ada.
9. **Fasilitas:** `facility_total` sama dengan raw, count konsisten, `has_*`
   konsisten.
10. **Listrik:** 5 contoh audit benar, baris tanpa bukti → unknown.
11. **Boolean:** semua kolom biner bertipe bool.
12. **Leakage:** daftar fitur harga tidak memuat leakage/target/id.
13. **Output:** parquet sama dengan CSV.
14. **Rekonsiliasi:** ID invalid/far sama dengan audit lama; mismatch lama
    tetap ter-flag.

Determinisme diuji dengan menjalankan pipeline dua kali dan membandingkan
SHA-256 CSV/parquet. Hasil harus identik.

## 8. Reproduksi

Dari root project:

```bash
python3 ai/src/data/preprocess.py
python3 ai/src/data/validate_dataset.py
python3 ai/src/data/eda_report.py
```

Dependency utama: `pandas`, `numpy`, `pyarrow`, `matplotlib`. Versi yang
dipakai saat eksekusi: pandas 3.1.1, numpy 2.5.1, pyarrow 26.0.1,
matplotlib 3.11.2, Python 3.13.

## 9. Keputusan penting dan alasannya

| Keputusan | Alasan |
|---|---|
| Tidak menghapus baris | Menjaga data dan memungkinkan audit; filter dilakukan di modeling |
| Waru dipertahankan | Scope bisa diubah tanpa rebuild; flag eksplisit |
| Kontrakan dipertahankan | Bisa jadi segmen terpisah; bukan kamar kos |
| MJS dinormalisasi + jejak | Relabeling transparan |
| `property_group` union | Menutup leakage judul dan koordinat |
| Slug URL tidak dipakai | Slug generik menggabungkan listing tidak berhubungan |
| Listrik dari structured + teks | Memanfaatkan field resmi dan fallback yang bisa diaudit |
| `room_tier` dihapus | Label lama tidak konsisten dengan fasilitas |
| Outlier tidak dibuang | Model bisa memakai log-transform/Huber; flag tetap ada |
| Imputasi di pipeline model | Mencegah leakage statistik antar-fold |

## 10. Limitasi dan next step

**Limitasi saat ini:**

- 5 `size_m2` tidak bisa diparse.
- 1.309 `building_year` kosong/invalid.
- 4.782 `kost_type` kosong; bucket `other` 3.505 baris.
- 4.681 status listrik tidak diketahui.
- 12 koordinat far dan 102 kontrakan dipertahankan dengan flag.
- `has_paid_facility` adalah proxy teks, bukan field terstruktur.
- Titik kampus adalah referensi yang disepakati, bukan batas resmi.

**Next step modeling harga:**

1. Filter eksplisit: `flag_out_of_scope=False`, `is_kontrakan=False` untuk
   model kamar kos; uji sensitivitas dengan kontrakan.
2. Split `GroupKFold`/`GroupShuffleSplit` memakai `property_group`; jangan
   split acak untuk klaim utama.
3. Imputasi `size_m2`/`building_year` di dalam fold training + missing
   indicator.
4. Target `log1p(price_monthly)`; evaluasi pada skala asli (R², MAE, RMSE,
   MAPE).
5. Bandingkan baseline, Ridge, Random Forest, XGBoost/LightGBM.
6. Audit leakage final sebelum training: pastikan tidak ada kolom harga,
   judul, URL, popularitas, atau platform.

## 11. Peta file

| File | Fungsi |
|---|---|
| `ai/src/data/preprocess.py` | Pipeline utama |
| `ai/src/data/validate_dataset.py` | 56 checks + laporan validasi |
| `ai/src/data/eda_report.py` | EDA + grafik |
| `data/kos_surabaya_clean_v2.csv` | Dataset bersih (CSV) |
| `data/kos_surabaya_clean_v2.parquet` | Dataset bersih (modeling) |
| `docs/DATA-DICTIONARY.md` | Kamus data manusia |
| `reports/data_dictionary.csv` | Kamus data mesin |
| `reports/data_quality_audit.md` | Audit dan keputusan |
| `reports/eda_report_v2.md` | Laporan EDA |
| `reports/validation_report_v2.txt` | Hasil validasi |
| `reports/clean_v2_summary.json` | Ringkasan + hash |
| `reports/figures/` | Grafik EDA |
