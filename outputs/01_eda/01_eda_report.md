# 01 - EDA 20 Kamar Kost Umik Susi

## Dataset Overview

- Bentuk data mentah: **20 baris x 15 kolom**.
- Bentuk data bersih: **20 baris x 16 kolom**.
- ID: `room_code`. Tidak ada target supervised.
- Fitur clustering: 10 kolom, yaitu `size_m2`, `facility_total`, `floor`, `has_ac`, `has_private_bathroom`, `has_tv`, `has_kulkas`, `has_dispenser`, `house`, `room_type`.
- Hash feature matrix: `f334330153be0bf060212c5a6f6b79c7431b452eb151e394005ca4765b07a751`.
- Lokasi: satu titik (`Rungkut`), sehingga koordinat dan jarak tidak menjadi fitur.
- Gender: seluruh kamar `campur`, sehingga gender tidak menjadi fitur.

## Data Quality

| Pemeriksaan | Hasil |
|---|---|
| Duplikat `room_code` | 0 |
| Kolom konstan | `gender`, `updated_at`, `is_dummy` |
| `size_m2` tidak valid (<=0) | 0 |
| `price_monthly` tidak valid (<=0) | 0 |
| `floor` di luar 1-2 | 0 |
| `room_type` kosong | 0 |
| Kamar ber-AC | 4 |
| Kamar mandi dalam | 5 |
| Flag koordinat | tidak relevan, semua kamar berbagi satu lokasi |
| Flag ukuran | min 6.0 m2, max 12.0 m2, tidak ada ukuran <4 atau >100 |
| Flag harga | min Rp 450,000, max Rp 1,500,000, tidak ada harga <100 rb atau >50 jt |

## Missingness

| Kolom | Missing | Persen |
|---|---:|---:|
| `room_code` | 0 | 0.0% |
| `room_type` | 0 | 0.0% |
| `house` | 0 | 0.0% |
| `floor` | 0 | 0.0% |
| `gender` | 0 | 0.0% |
| `size_m2` | 0 | 0.0% |
| `price_monthly` | 0 | 0.0% |
| `has_ac` | 0 | 0.0% |
| `status` | 0 | 0.0% |
| `available_from` | 8 | 40.0% |
| `facility_count` | 0 | 0.0% |
| `facilities_raw` | 0 | 0.0% |
| `description` | 0 | 0.0% |
| `updated_at` | 0 | 0.0% |
| `is_dummy` | 0 | 0.0% |

Pola missing: `available_from` kosong untuk kamar berstatus `terisi` atau
`belum_terkonfirmasi`. Kolom tersebut tidak dipakai sebagai fitur. Tidak ada
missing pada ukuran, harga, lantai, tipe kamar, atau fasilitas.

## Outliers

| Variabel | Q1 | Q3 | Batas IQR bawah | Batas IQR atas | Outlier |
|---|---:|---:|---:|---:|---:|
| `size_m2` | 7.0 | 10.0 | 2.5 | 14.5 | 0 |
| `price_monthly` | 500,000 | 812,500 | 31,250 | 1,281,250 | 3 |

Terdapat 3 outlier harga menurut IQR, yaitu kamar ber-AC
premium. Tidak ada outlier ukuran. Outlier harga tidak dihapus karena
merupakan segmen premium yang nyata dan dengan n=20 setiap kamar penting.
Harga juga tidak dipakai sebagai fitur clustering.

## Leakage Audit

| Kolom | Status | Alasan |
|---|---|---|
| `price_monthly` | excluded | Target harga, hanya post-hoc |
| `status` | excluded | Status operasional, bukan atribut fisik |
| `available_from` | excluded | Ketersediaan, bukan atribut fisik |
| `description` | excluded | Teks bebas, berpotensi memuat harga |
| `room_code` | excluded | Identifier |
| `gender` | excluded | Konstan `campur` |
| `facilities_normalized` | audit | Teks turunan, bukan fitur langsung |
| `size_m2`, `facility_total`, `floor` | used | Atribut fisik |
| `has_ac`, `has_private_bathroom`, `has_tv`, `has_kulkas`, `has_dispenser` | used | Fasilitas biner |
| `house`, `room_type` | used | Kategori fisik |

Tidak ada kolom harga atau turunan harga pada `FEATURES`. Assertion di
`build_cleaned` memeriksa substring `price` dan jumlah fitur 10.

## Assumptions

1. Dataset 20 kamar adalah dummy dan tidak mewakili populasi kos Surabaya.
2. Satu lokasi berarti fitur lokasi tidak informatif dan dikeluarkan.
3. Gender konstan sehingga tidak dapat membedakan cluster.
4. Fasilitas dinormalisasi sebelum dihitung, misalnya `K. Mandi Dalam` menjadi `k_mandi_dalam`.
5. `facility_total` menghitung fasilitas unik per kamar.
6. `floor` diperlakukan ordinal 1 dan 2.
7. Harga hanya dipakai post-hoc untuk membaca profil, bukan untuk membentuk cluster.
8. Cluster adalah segmen atribut, bukan ukuran permintaan atau popularitas.

## Gate G1

Status: **passed**. Laporan memuat Dataset Overview, Data Quality, Missingness,
Outliers, Leakage Audit, dan Assumptions.
