# Data Quality Audit — Dataset Harga Mamikos (v2)

Tanggal: 2026-11-14 · Schema: **v2** · Status: **selesai, 56/56 validasi lulus**

| Item | Nilai |
|---|---|
| Raw | `data/surabaya_kos.csv` (9.501 baris, 48 kolom) |
| Clean v2 | `data/kos_surabaya_clean_v2.csv` (9.501 baris, 177 kolom) |
| Clean v2 parquet | `data/kos_surabaya_clean_v2.parquet` |
| Pipeline | `ai/src/data/preprocess.py` |
| Validator | `ai/src/data/validate_dataset.py` |
| Data dictionary | `docs/DATA-DICTIONARY.md`, `reports/data_dictionary.csv` |
| Metodologi | `docs/METHODOLOGY-DATA-PROCESSING.md` |
| Laporan validasi | `reports/validation_report_v2.txt` |
| Ringkasan mesin | `reports/clean_v2_summary.json` |

## 1. Ringkasan eksekutif

Dataset v2 dibangun ulang dari raw dengan pipeline reproducible. **Tidak ada baris
yang dihapus.** Semua keputusan scope dan kualitas data menjadi flag eksplisit.
Temuan kritis dari audit sebelumnya sudah ditangani:

- Baris Waru/Sidoarjo yang hilang **dikembalikan** dan diberi
  `flag_out_of_scope=True`.
- `MJS` **tidak lagi di-rename diam-diam**; nilai asli disimpan di
  `subdistrict_raw`, hasil normalisasi di `subdistrict`, dan
  `subdistrict_imputed=True`.
- `property_group` sekarang **union** dari grup koordinat exact, koordinat
  rounded ~11 m, dan judul ternormalisasi. Slug URL diuji tetapi tidak dipakai
  karena slug generik menggabungkan listing yang tidak berhubungan. **8/8 pasang judul
  duplikat** dan **411/411 grup koordinat exact** berada dalam satu grup.
- `electricity_included` memakai `facilities_price` terstruktur sebagai sumber
  utama dan teks sebagai fallback dengan aturan negasi; `electricity_source`
  mencatat asal label.
- `room_type_clean` diganti `kost_type_bucket` + `kost_type_missing`;
  `room_tier` dihapus karena tidak konsisten dengan fasilitas.
- `facility_count`, `facility_feature_count`, `near_facility_count`,
  `facility_total`, dan `facility_unique_count` kini punya definisi eksplisit.
- Parser ukuran menerima `4*5`, `4*4`, `3 m x 4 m`, `2,5x2,5`, angka tunggal,
  dan rentang; missing turun dari 47 (clean lama) menjadi **5**.
- 12 koordinat far dipertahankan dengan flag; 23 koordinat invalid dikosongkan
  dengan raw tetap tersimpan.
- Ambang flag harga didokumentasikan; `flag_price_out_of_range` tidak lagi
  menandai batas data 125 rb/19 jt.
- Konvensi boolean diseragamkan menjadi `True`/`False`.

## 2. Keputusan yang diambil

| Pertanyaan | Keputusan | Alasan |
|---|---|---|
| Scope kota | **Pertahankan Waru** dengan `flag_out_of_scope=True` | Tidak ada baris hilang; modeling bisa filter eksplisit. |
| Kontrakan | **Pertahankan 102 baris** dengan `is_kontrakan=True` | Bisa dipisah sebagai segmen; tidak menghapus data. |
| Fitur turunan judul | **Filter-only** (`property_category`, `is_kontrakan`) | Menghindari leakage dari judul/URL. |
| Sumber clean lama | **Tidak ada script asli** ditemukan; dataset dibangun ulang dari raw | Reproducible dan dapat diaudit. |

## 3. Resolusi temuan kritis

| # | Temuan audit lama | Status v2 | Bukti |
|---|---|---|---|
| 1 | 1 baris hilang (Waru), MJS di-rename tanpa jejak | **Selesai** | 9.501 baris; `flag_out_of_scope`; `subdistrict_raw` + `subdistrict_imputed` |
| 2 | `property_group` tidak menggabungkan 8 pasang judul duplikat | **Selesai** | 8/8 pasang satu grup; 411/411 grup koordinat satu grup |
| 3 | `electricity_included` kontradiktif | **Selesai** | Sumber terstruktur + fallback teks; 5 contoh audit benar; 217 baris tanpa bukti → `tidak_diketahui` |
| 4 | `room_type_clean` terlalu banyak kategori; `kost_type_bucket` tidak ada | **Selesai** | 8 bucket; `kost_type_missing`; `room_type_clean` dihapus |
| 5 | `facility_count` bercampur dengan near | **Selesai** | `facility_feature_count` (non-near), `near_facility_count`, `facility_count` = jumlah keduanya |
| 6 | Parser ukuran agresif; `4*5`/`4*4` terhapus | **Selesai** | 20 m² dan 16 m² terbaca; missing 5 |
| 7 | 12 koordinat far dipakai tanpa keputusan | **Selesai (flag)** | `flag_coord_far_from_subdistrict`; koordinat dipertahankan |
| 8 | Ambang flag harga tidak terdokumentasi | **Selesai** | 100 rb–50 jt; per m² 15 rb–400 rb; mismatch 1% (bulan) |
| 9 | Tidak ada script, data dictionary, log | **Selesai** | `preprocess.py`, `validate_dataset.py`, `DATA-DICTIONARY.md`, audit ini |

## 4. Perbandingan clean lama vs v2

| Metrik | Clean lama | v2 | Catatan |
|---|---:|---:|---|
| Baris | 9.500 | **9.501** | Waru dikembalikan |
| Kolom | 158 | **177** | Flag audit, bucket, grup split |
| Kecamatan | 31 | **32** | Waru ada; MJS merge ke Tenggilis Mejoyo |
| `size_m2` missing | 47 | **5** | Parser diperbaiki; tidak ada penghapusan |
| `building_year` missing | 1.308 | **1.309** | 1.173 raw + 136 tahun 0 |
| `kost_type` missing | 4.781 | **4.782** | Semua baris dipertahankan |
| Grup `property_group` | 8.593 | **8.585** | Union judul/koordinat; slug URL tidak dipakai |
| Pasangan judul duplikat satu grup | 0/8 | **8/8** | Leakage judul tertutup |
| Koordinat invalid / far | 23 / 12 | **23 / 12** | ID sama dengan audit lama |
| Listrik: termasuk / tidak / unknown | 3.179 / 577 / 5.744 | **3.238 / 1.582 / 4.681** | Fallback teks + sumber tercatat |
| `flag_price_out_of_range` | 3 | **0** | Batas 125 rb/19 jt bukan outlier |
| `flag_price_per_m2_extreme` | 20 | **28** | Ukuran lebih lengkap |
| `flag_price_title_mismatch` | 13 | **424** | Aturan 1% untuk unit bulan |
| Kontrakan | 102 | **102** | Dipertahankan dengan flag |
| Boolean | campur 0/1 dan bool | **bool konsisten** | `has_*`, `fac_*`, `flag_*` |

## 5. Definisi kolom kunci

- **`property_group`**: union-find dari `coord_group_exact`,
  `coord_group_100m` (rounded 4 desimal), dan `title_group`. Gunakan untuk
  `GroupKFold`/`GroupShuffleSplit`. Slug URL tidak dipakai karena slug generik
  dapat menggabungkan listing yang tidak berhubungan.
- **`facility_total`**: jumlah kemunculan fasilitas non-near; sama dengan
  `facility_total` raw (duplikat lintas kategori dihitung).
- **`facility_unique_count`**: jumlah fasilitas unik non-near dari
  `facilities_all`.
- **`facility_feature_count`**: jumlah flag `fac_*` non-near.
- **`near_facility_count`**: jumlah flag `fac_near_*`.
- **`facility_count`**: `facility_feature_count + near_facility_count`
  (termasuk near). Jangan salah tafsir sebagai “fasilitas kamar tanpa near”.
- **`electricity_included`**: `facilities_price` (terstruktur) → fallback
  `price_remark`/`description` dengan negasi (`tidak termasuk`, `token`,
  `di luar harga`, `bayar sendiri`) dan inklusi (`termasuk listrik`,
  `free listrik`, `semua sudah termasuk`).
- **`kost_type_bucket`**: prioritas `non_ac` → `vip` → `executive` → `premium`
  → `ekonomi` → `standar` → `other`; missing → `unknown`.

## 6. Validasi

`python3 ai/src/data/validate_dataset.py` → **56 checks, 0 failed**.
Cakupan: jumlah baris/ID, harga, scope, duplikat judul, grup koordinat,
invalid/far, parser ukuran, tahun bangun, bucket tipe, konsistensi fasilitas,
contoh listrik, konvensi boolean, leakage fitur, parquet, dan perbandingan
dengan clean lama.

## 7. Limitasi yang tersisa

- 5 baris `size_m2` tidak bisa diparse (nilai mentah `-`, `x`, `5x`).
- 1.309 baris `building_year` kosong/invalid; imputasi harus dilakukan di
  pipeline model dengan missing indicator.
- 4.782 baris `kost_type` kosong; bucket `other` masih 3.505 baris.
- 4.681 baris status listrik tidak diketahui.
- 12 koordinat far dan 102 kontrakan dipertahankan; filter/segmen harus
  eksplisit saat training.
- `has_paid_facility` adalah proxy teks, bukan field terstruktur; jangan
  dijadikan fitur default tanpa validasi.
- Label kampus memakai titik referensi yang disepakati, bukan batas resmi.
- Dataset ini **bukan** inventaris Kost Umik Susi; hanya untuk training harga.

## 8. Reproduksi

```bash
python3 ai/src/data/preprocess.py
python3 ai/src/data/validate_dataset.py
```

Pipeline deterministik; hash ringkasan ada di `reports/clean_v2_summary.json`.
