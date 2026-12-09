Session Scraping dataset kos Mamikos Jawa Barat Continue opencode -s
ses_e3167c00cffe201uPCqy45bcjV

# Scraper Dataset Kos Surabaya (Mamikos)

Sistem scraping untuk mengumpulkan dataset harga kos Surabaya beserta fasilitas
dan atribut lainnya, sebagai bahan model prediksi harga / clustering.

- **Sumber**: halaman listing publik Mamikos (`https://mamikos.com/room/...`).
- **Cakupan**: seluruh listing Surabaya dari sitemap, total **9.501 listing**.
- **Status**: scrape selesai — **9.501/9.501** listing, 0 duplikat, 0 missing
  harga/koordinat.
- **Output**: CSV (siap analisis) + JSONL (data lengkap termasuk deskripsi).
- **Tanpa gambar/video**, tanpa browser/JS rendering, tanpa dependency
  eksternal.
- **Dijalankan manual**: tidak ada auto-start/daemon; kamu yang menyalakan dan
  menghentikan.
- **Resume-friendly**: aman dihentikan kapan saja dan dilanjutkan tanpa
  mengulang data.

## 1. Struktur folder

```
asah-capstone/
├── SCRAPER.md                  # dokumen ini
├── scraper/
│   ├── fetch_urls.py           # ambil URL dari 20 sitemap Surabaya
│   ├── scrape_details.py       # scraper batch, rate-limited & resume-friendly
│   ├── run_all.sh              # opsional: lanjutkan semua batch berurutan
│   └── build_dataset.py        # gabung JSONL + validasi → CSV/JSONL final
└── data/
    ├── urls_surabaya.txt       # 9.501 URL listing
    ├── raw_details.jsonl       # checkpoint utama (append-only)
    ├── failures.jsonl          # dibuat baru jika ada URL gagal
    ├── failures_history.jsonl  # riwayat kegagalan lama (semua sudah resolved)
    ├── scrape.log              # log kegagalan & ringkasan
    ├── surabaya_kos.jsonl      # dataset final (dedup)
    ├── surabaya_kos.csv        # dataset final untuk analisis
    └── validation_report.txt   # ringkasan kualitas data
```

## 2. Prasyarat

- macOS (atau Linux).
- Python 3.9+ (sudah tersedia di sistem ini: Python 3.13).
- **Tidak perlu** `pip install` apa pun. Semua memakai standard library.
- Koneksi internet stabil.

## 3. Cara menjalankan (manual)

Semua perintah dijalankan manual oleh kamu di terminal. Tidak ada proses
otomatis/daemon.

> Dataset saat ini **sudah lengkap**. Untuk langsung memakai hasilnya, buka
> `data/surabaya_kos.csv` — scraping ulang tidak diperlukan.

### Langkah 1 — Ambil daftar URL

```bash
python3 scraper/fetch_urls.py
```

Output: `data/urls_surabaya.txt` berisi ±9.501 URL unik. Proses ini hanya ±10–20
detik.

### Langkah 2 — Scrape manual per sesi 2.000

```bash
python3 scraper/scrape_details.py --limit 2000
```

- `--limit 2000` = maksimal **2.000 URL baru** pada sesi itu, bukan total
  kumulatif.
- Progres muncul setiap 50 listing.
- Data ditulis langsung ke `data/raw_details.jsonl` per baris.
- **Hentikan kapan saja dengan `Ctrl+C` satu kali.**
- Jalankan perintah yang sama untuk melanjutkan; URL yang sudah selesai otomatis
  dilewati.
- Ulangi sesi sampai seluruh ±9.501 listing selesai.
- Estimasi **20–30 menit per 2.000 listing** (rate default 1,5 request/detik).

Kalau ingin lebih hati-hati terhadap situs:

```bash
python3 scraper/scrape_details.py --limit 2000 --workers 1 --rate 1.0
```

### Langkah 3 — Bangun dataset final

```bash
python3 scraper/build_dataset.py
```

Output:

- `data/surabaya_kos.csv`
- `data/surabaya_kos.jsonl`
- `data/validation_report.txt`

Boleh dijalankan kapan saja, termasuk setelah sebagian data masuk.

### Menghentikan scraper

**Mode foreground (disarankan):**

1. Tekan `Ctrl+C` **satu kali**.
2. Tunggu sampai muncul `Dihentikan oleh pengguna...` lalu `Selesai: ok=...`.
3. Jangan tekan `Ctrl+C` berulang atau `kill -9`; tunggu proses menutup file dan
   melepas lock.
4. Pastikan sudah berhenti: `pgrep -fl scrape_details.py`.
5. Lanjutkan dengan perintah yang sama.

**Kalau terpaksa dijalankan di background:**

```bash
nohup python3 scraper/scrape_details.py --limit 2000 > data/batch.out 2>&1 &
echo $! > data/batch.pid
```

Hentikan dengan:

```bash
kill -TERM "$(cat data/batch.pid)"
```

Script menangani `SIGTERM` dengan aman (menyelesaikan request berjalan lalu
menutup file). Hindari `kill -9` kecuali proses benar-benar macet.

### Resume & retry

- **Resume otomatis**: jalankan perintah yang sama; URL yang sudah ada di
  `raw_details.jsonl` akan dilewati.
- **Retry yang gagal**:

```bash
python3 scraper/scrape_details.py --retry-failed --limit 2000
```

- **Cek progres**:

```bash
wc -l data/raw_details.jsonl
tail -n 5 data/scrape.log
```

### Mode lanjut otomatis (opsional)

Kalau tidak ingin mengetik perintah batch berulang, jalankan sisa batch secara
berurutan:

```bash
nohup bash scraper/run_all.sh > data/run_all.out 2>&1 &
echo $! > data/runner.pid
```

- Berhenti otomatis saat semua listing selesai atau tidak ada kemajuan.
- Stop aman: `kill -TERM "$(cat data/runner.pid)"`.
- Cek: `tail -f data/run_all.out` atau `wc -l data/raw_details.jsonl`.
- Runner memakai default `--workers 3 --rate 1.5`; bisa diubah lewat env, mis.
  `WORKERS=2 RATE=1.0 bash scraper/run_all.sh`.

Catatan:

- Jangan menutup terminal saat scraper foreground berjalan.
- Kalau Mac sleep, proses pause; setelah bangun, jalankan ulang untuk resume.
- Cek proses: `pgrep -fl scrape_details.py`.

## 4. Skema data

### Kolom CSV

| Kolom                                                                                | Keterangan                                                            |
| ------------------------------------------------------------------------------------ | --------------------------------------------------------------------- |
| `listing_id`                                                                         | ID listing Mamikos                                                    |
| `url`                                                                                | URL halaman listing                                                   |
| `room_title`                                                                         | Nama/judul kos                                                        |
| `city`                                                                               | Kota (Kota Surabaya)                                                  |
| `subdistrict`                                                                        | Kecamatan                                                             |
| `address`                                                                            | Alamat (jika tersedia)                                                |
| `latitude`, `longitude`                                                              | Koordinat                                                             |
| `gender`                                                                             | 0=campur, 1=putra, 2=putri                                            |
| `gender_label`                                                                       | Label hasil mapping gender                                            |
| `kost_type`                                                                          | Tipe kos (jika diisi)                                                 |
| `size_raw`                                                                           | Ukuran mentah, mis. `3x3`                                             |
| `size_length`, `size_width`, `size_m2`                                               | Ukuran hasil parsing                                                  |
| `available_room`                                                                     | Jumlah kamar tersedia                                                 |
| `building_year`                                                                      | Tahun bangunan                                                        |
| `price_monthly`                                                                      | Harga per bulan (numerik)                                             |
| `price_monthly_source`                                                               | `monthly` (asli) atau konversi dari `semiannual`/`quarterly`/`yearly` |
| `price_yearly`, `price_quarterly`, `price_weekly`, `price_daily`, `price_semiannual` | Harga periode lain (jika ada)                                         |
| `price_title_time`                                                                   | Teks harga asli, mis. `1.550.000 / bulan`                             |
| `price_remark`, `price_tag`                                                          | Catatan/tag harga dari sumber                                         |
| `booking_type`                                                                       | Tipe booking (bulanan/tahunan/...)                                    |
| `facilities_room`                                                                    | Fasilitas kamar                                                       |
| `facilities_bath`                                                                    | Fasilitas kamar mandi                                                 |
| `facilities_share`                                                                   | Fasilitas bersama                                                     |
| `facilities_park`                                                                    | Fasilitas parkir                                                      |
| `facilities_near`                                                                    | Fasilitas sekitar (kampus, minimarket, dll.)                          |
| `facilities_price`                                                                   | Fasilitas berbayar                                                    |
| `facilities_all`                                                                     | Gabungan fasilitas kamar/mandi/bersama/parkir                         |
| `facility_total`                                                                     | Jumlah fasilitas properti (tanpa `facilities_near`)                   |
| `kos_rule`                                                                           | Aturan kos (JSON array)                                               |
| `booking_rules`                                                                      | Aturan booking (JSON array)                                           |
| `is_booking`, `is_mamirooms`                                                         | Flag platform                                                         |
| `goldplus_status`, `level_name`                                                      | Status/level listing                                                  |
| `rating`, `review_count`, `view_count`, `love_count`                                 | Popularitas                                                           |
| `scraped_at`                                                                         | Waktu scrape (UTC)                                                    |
| `parse_status`                                                                       | `ok` atau `partial_jsonld`                                            |

Lisensi/atribusi: data milik Mamikos dan pemilik listing. Gunakan hanya untuk
riset akademik, jangan republikasi massal, dan jangan menyimpan data kontak
pribadi.

### JSONL

Berisi semua kolom CSV **plus** `description` (maks. 5.000 karakter). Fasilitas
tetap berupa array per kategori agar bisa di-parse ulang.

## 4b. Status dataset & normalisasi

- **9.501 listing unik**, 0 duplikat, semua `parse_status=ok`.
- **0 missing** `price_monthly`, koordinat, dan `subdistrict`.
- 1 listing harga bulanannya dikonversi dari harga 6 bulan
  (`price_monthly_source=semiannual`).
- Gender: `putri` 4.294, `campur` 2.969, `putra` 2.238.
- `city` dinormalisasi ke `Kota Surabaya` (1 listing `Kabupaten Sidoarjo`).
- `subdistrict` dinormalisasi: prefix "Kecamatan" dihapus dan varian disamakan
  (mis. `Dukuhpakis` → `Dukuh Pakis`). Hasil: 31 kecamatan Surabaya + `Waru` +
  `MJS`.
- Harga bulanan: min 125rb, median 1jt, p95 2,2jt, max 19jt.
- Detail lengkap ada di `data/validation_report.txt`.

## 5. Keamanan resource

Script dirancang agar tidak membebani laptop:

- **1 proses Python**, maksimal 2 worker thread (bisa `--workers 1`).
- **Rate limit global** 1,5 request/detik + jitter; tidak ada request paralel
  tak terkendali.
- **Retry maksimal 3×** dengan backoff; tidak ada loop retry tanpa akhir.
- **Circuit breaker**: berhenti otomatis setelah 5 error beruntun atau 3×
  `403/429`.
- **Hard stop**: `--limit` (default 2.000) dan `--max-runtime` (default 2.700
  detik).
- **Streaming**: data ditulis append per baris, tidak menahan seluruh dataset di
  RAM.
- **Ctrl+C / SIGTERM aman**: progres yang sudah ditulis tetap tersimpan dan file
  ditutup rapi.
- **Lock file** `data/.scrape.lock`: mencegah dua proses scraper berjalan
  bersamaan.
- **Tanpa gambar/video/browser**, sehingga CPU dan disk tetap rendah.
- Perkiraan pemakaian: RAM < 200 MB, CPU rendah (I/O-bound), disk < 150 MB untuk
  seluruh dataset.

## 6. Troubleshooting

| Masalah                            | Solusi                                                                                                                             |
| ---------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| `File URL tidak ditemukan`         | Jalankan `python3 scraper/fetch_urls.py` dulu.                                                                                     |
| `Scraper lain sedang berjalan`     | Hentikan proses lama dengan `kill -TERM "$(cat data/batch.pid)"` atau `pkill -TERM -f scrape_details.py`, lalu jalankan ulang.     |
| `Ctrl+C` tidak menghentikan proses | Biasanya karena proses dijalankan via `nohup`/background (SIGINT diabaikan). Hentikan dengan `kill -TERM "$(cat data/batch.pid)"`. |
| Banyak `429/403`                   | Jalankan dengan `--workers 1 --rate 1.0`, lalu lanjutkan.                                                                          |
| Koneksi putus                      | Proses berhenti dengan aman; jalankan ulang perintah yang sama untuk resume.                                                       |
| Mac sleep saat batch               | Proses pause; jalankan ulang (resume) atau pakai `caffeinate -i`.                                                                  |
| `parse_status=partial_jsonld`      | Halaman tidak punya objek detail lengkap; data dasar tetap diambil dari JSON-LD.                                                   |
| Banyak `failures.jsonl`            | Cek `data/scrape.log`, lalu retry dengan `--retry-failed`.                                                                         |
| Ingin mulai dari nol               | Hapus `data/raw_details.jsonl` dan `data/failures.jsonl`.                                                                          |

## 7. Catatan modeling

Untuk konteks capstone (prediksi harga berbasis fasilitas + clustering):

- **Target**: `price_monthly` (0 missing; cek `price_monthly_source` untuk 1
  hasil konversi). Hindari memakai harga sebagai fitur clustering.
- **Fitur clustering**: fasilitas (one-hot dari `facilities_all`),
  `gender_label`, `kost_type`, `size_m2`, `facility_total`, `subdistrict` (sudah
  dinormalisasi).
- **Scope**: jika ingin strictly Surabaya, filter `city == "Kota Surabaya"`;
  `Waru` (Sidoarjo) dan `MJS` bisa dianggap outlier.
- **Algoritma**: K-Prototypes / K-Modes untuk data campuran kategorik + numerik;
  alternatif: cluster dulu, lalu regresi per cluster (XGBoost/Random Forest).
- **Preprocessing**: normalisasi harga, handle missing (`price_monthly` kosong),
  encoding fasilitas, dan validasi outlier (mis. harga < 100rb atau > 50jt).
- **Leakage**: jangan masukkan `price_title_time`/harga periode lain sebagai
  fitur prediksi.
- **Validasi**: split berdasarkan wilayah/kecamatan agar tidak bocor
  antar-listing yang mirip. Dataset bersih v2 menyediakan `property_group`
  (union koordinat + judul ternormalisasi) untuk GroupKFold/GroupShuffleSplit.
- **Dataset bersih v2**: `data/kos_surabaya_clean_v2.parquet`; lihat
  `docs/DATA-DICTIONARY.md`, `reports/data_quality_audit.md`, dan
  `reports/eda_report_v2.md`.

## 8. Etika & batasan

- Scraping hanya halaman publik yang memang diindeks untuk mesin pencari.
- Rate limit dibuat sopan; jangan menaikkan `--rate` secara agresif.
- `robots.txt` Mamikos mengizinkan crawl halaman publik, tetapi **ToS** tetap
  perlu diperhatikan. Gunakan untuk riset akademik, bukan komersial/republikasi.
- Nomor telepon/kontak pribadi **tidak** diambil.
- Struktur HTML dapat berubah sewaktu-waktu; script memakai JSON internal +
  fallback JSON-LD.
