# Uji spec 9, pola pembayaran simulasi

14 Desember 2026, Q2A dan Q3A, tugas 1. Kebutuhan dan [laporan simulasi](../clustering-comparison.md).

Log di `F:\kost-scratch\goal-all\logs\`, awalan `cluster-1b-`, ekstensi `.txt`. Pengujian menggunakan Windows, Node.js 24.16.0, Chromium, Python 3.12 dan emulator lokal `demo-kost-umik-susi`.

| Pemeriksaan | Hasil | Akhiran log |
| --- | --- | --- |
| Tipe dan lint | Lulus | `types`, `lint` |
| `npm test` | 2131 lulus | `unit` |
| Playwright `business-indicators.spec.ts` | 8 lulus | `build`, `prepare`, `focus` |
| `pytest` penuh | 897 lulus | `pytest` |
| `npm run test:all` | 2131 unit dan 852 emulator lulus | `all` |
| `npm run test:e2e` | 588 lulus | `e2e` |

## Pemeriksaan analisis

- **R1.** Perintah `python -m pipelines.clustering_comparison` di `ml/` menulis 200 kontrak dan 1200 tagihan berlabel. Hanya data sintetis. Lima uji terarah lulus (`cluster-1b-target.txt`). Uji menolak kolom pekerjaan, label hilang, bulan ganda, tanggal serta rupiah keliru. Pelunasan bulan Juni dan tagihan Mei yang baru dibayar pada Juni tidak mengubah matriks Mei.
- **R2.** Setelah run awal `cluster-1-pipeline.txt`, pemeriksaan variasi dalam kelompok diperketat dan pipeline diulang (`cluster-1b-pipeline.txt`). Kedua metode memakai SHA-256 matriks yang sama. Uji membandingkan ketiga metrik langsung dengan scikit-learn dan memeriksa profil, 20 subsampel, syarat skor dan alasan penolakan. [Hasil JSON](../../../data/data-science/simulated/clustering-comparison/results.json).
- **R3.** Dua eksekusi sementara identik untuk enam berkas termasuk grafik. Grafik diperiksa secara visual. Jalur gagal tulis mengembalikan galat. Indikator lama, termasuk pemisahan simulasi dan ekspor, tetap lulus. Tidak diuji pada data penghuni atau operasi pembayaran nyata.
