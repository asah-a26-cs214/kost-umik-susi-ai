# 00 - Sumber Data Clustering

## Identitas dataset

| Item | Nilai |
|---|---|
| Dataset | Kost Umik Susi, 20 kamar |
| Path absolut | `/Users/revzly/Desktop/dev/project/asah-capstone/data/dummy/umkm_rooms.json` |
| Path relatif | `data/dummy/umkm_rooms.json` |
| Jumlah baris | 20 |
| Jumlah kolom view mentah | 15 |
| Provenance | Data UMKM primer, saat ini berstatus dummy |
| Approval dataset non-default | not applicable, dataset default UMKM dipakai |
| Dataset Mamikos dipakai | no |
| Approval Mamikos | not approved |
| Harga dipakai sebagai fitur | no |
| Target clustering | tidak ada, unsupervised |

## Asal dan status data

Dataset berasal dari `data/dummy/umkm_rooms.json` dengan flag `is_dummy=true`.
Data ini adalah placeholder terkurasi untuk pengembangan, bukan data produksi
dan belum diverifikasi oleh penghuni atau pengelola. Penggantian ke data asli
cukup dilakukan lewat `ROOMS_PATH` atau `ROOMS_SOURCE` tanpa mengubah kode
pipeline.

## Batasan yang diketahui

1. Hanya 20 kamar, seluruhnya di satu lokasi.
2. Seluruh kamar berlabel gender `campur`.
3. Hanya 4 kamar ber-AC.
4. Harga dan status kamar adalah dummy.
5. Tidak ada data permintaan, okupansi historis, atau preferensi penghuni.
6. Clustering tidak boleh ditafsirkan sebagai kamar paling diminati.

## Kebijakan harga

`price_monthly` disimpan di parquet untuk profiling post-hoc, tetapi tidak
masuk ke daftar fitur clustering. Assertion pada `build_cleaned` gagal jika ada
nama fitur yang mengandung `price`.

## Gate G0

Status: **passed**. File ada, path dataset tercatat, approval dataset default
tercatat, dan harga dinyatakan excluded.
