# Verifikasi UI Demo Internal

Status: **PASS** untuk anti-slop Delivery Gate dan uji klik.

- Tanggal: 2026-11-14
- Halaman: `/` dari `ai/src/serving/main.py`
- Arah visual: `DESIGN.md` (kertas, terakota, Fraunces, Source Sans 3)
- Mode antislop: during
- Skrip uji: `scripts/e2e_ui.mjs`
- Hasil mesin: `reports/ui_e2e_results.json`

## 1. Bukti eksekusi

| Uji | Hasil |
|---|---|
| Uji klik Playwright | **38/38 PASS** |
| Desktop 1440 x 900 | tidak ada horizontal overflow |
| Mobile 390 x 844 | tidak ada horizontal overflow, bottom nav terlihat |
| Mobile 320 x 720 | tidak ada horizontal overflow |
| Console error | 0 |
| Em dash di teks UI | 0 |
| Kontrol tanpa nama aksesibel | 0 |
| Kontrol tanpa cursor pointer | 0 |
| Field tanpa label | 0 |
| ID duplikat | 0 |
| Focus keyboard | terlihat, outline 2px solid |
| Tombol "Coba chatbot" | memindahkan fokus ke input chat |
| Reset percakapan | sesi baru, riwayat dibersihkan |
| Detail respons OOC | dialog menampilkan jawaban aktual, intent, confidence, fallback, sumber |
| Scan kredensial di HTML/JS | 0 kecocokan `GEMINI_API_KEY`, `INTERNAL_API_KEY`, atau token |
| Validasi input kosong | `400 INVALID_INPUT`, bukan crash |

Screenshot:

- `reports/ui_desktop_chat.png`
- `reports/ui_desktop_price.png`
- `reports/ui_desktop_intent.png`
- `reports/ui_desktop.png` (diagnostik)
- `reports/ui_mobile.png`
- `reports/ui_mobile_320.png`
- `reports/ui_ooc_detail.png`

Alur yang diklik:

0. Klik "Coba chatbot", fokus berpindah ke input chat.
1. Muat 20 kartu kamar dan filter Tersedia.
2. Klik "Tanya kamar ini", kirim pesan, terima jawaban ber-sitasi.
3. Buka detail sumber dan tutup dengan Escape.
4. Hitung estimasi harga dan muat kamar ke simulator.
5. Klasifikasi intent dan bandingkan tiga mode.
6. Buka status layanan dan inspeksi retrieval.
7. Jalankan 10 pertanyaan out-of-context, hasil 10/10 ditolak.
8. Buka detail respons OOC dan baca jawaban aktual, intent, confidence, mode, fallback, dan sumber.
9. Reset percakapan dan mulai sesi baru.
10. Simulasi timeout, fallback aktif dan tombol WhatsApp muncul.
11. Uji input kosong, validasi muncul.
12. Uji navigasi mobile dan viewport 320px.

## 2. Hard Gate

| Aturan | Status | Bukti |
|---|---|---|
| R-02 em dash | PASS | 0 em dash di teks UI yang dirender |
| R-03 mobile | PASS | 320px dan 390px tanpa overflow, tap target utama 44px |
| R-17 angka | PASS | semua angka berasal dari API atau data 20 kamar |
| R-18 testimoni | PASS | tidak ada testimoni atau avatar |
| R-23 aset | PASS | hanya teks merek, tidak ada logo/avatar buatan |
| R-24 navigasi | PASS | semua tab punya panel, tautan WhatsApp nyata |
| R-25 kontras | PASS | token dan rasio tercatat di `DESIGN.md` |
| R-26 kontrol mati | PASS | semua tombol diuji dan punya efek |
| R-27 state | PASS | loading, empty, error, fallback tersedia |
| R-28 FAQ | PASS | tidak ada FAQ generik |
| R-32 keyboard | PASS | kontrol native, Tab, Enter, Escape, focus ring |
| R-33 patch script | PASS | CSS dibangun dari `input.css`, bukan patch string |
| R-34 tema | PASS | hanya light theme, tidak ada toggle setengah jadi |
| R-35 verifikasi | PASS | 38/38 klik dan 0 console error |
| R-36 klaim | PASS | tidak ada klaim keamanan atau performa |
| R-37 arah desain | PASS | `DESIGN.md` dibaca dan dipakai |
| R-38 konten | PASS | data demo diberi banner dan chip "Data demo" |
| R-39 semantik | PASS | label, nama aksesibel, `lang`, title, landmark |
| R-40 performa | PASS | font self-host, preload Fraunces, tanpa script pihak ketiga |

## 3. Purpose-Gate

| Teknik | Status | Alasan |
|---|---|---|
| Gradient | PASS | hanya shimmer skeleton, bukan dekorasi hero |
| Ikon | PASS | tidak ada ikon dekoratif, label memakai teks |
| Tipografi | PASS | Fraunces dan Source Sans 3 dipilih untuk karakter dan keterbacaan harga |
| Background pattern | PASS | kertas polos, pola hanya pada badge status terisi |
| Panah tombol | PASS | tidak ada panah dekoratif |
| Badge | PASS | badge status fungsional, bukan badge "AI" |
| Glassmorphism | PASS | tidak dipakai |
| Shadow | PASS | hanya focus ring, bukan bayangan kartu |
| Glow | PASS | tidak dipakai |
| Kartu seragam | PASS | seragam untuk membandingkan harga, variasi dari status dan fasilitas |
| Animasi | PASS | dialog dan skeleton, berhenti pada reduced-motion |
| Ilustrasi | PASS | tidak ada ilustrasi stok |

## 4. Liveliness

- Dial: ENERGY 2 / RHYTHM 2 / MOTION 2 dari `DESIGN.md`.
- Focal point: judul modul dan kartu kamar pada modul 1, angka harga pada modul 2.
- Motif identitas: label kode kamar dengan garis terakota di kartu dan header.
- Aksen: terakota hanya untuk aksi utama, tautan, dan status aktif.

## 5. Craftsmanship

- C-1 Intentionality: token dan alasan desain ada di `DESIGN.md`.
- C-2 Functional completeness: 38/38 kontrol yang diuji bekerja.
- C-3 Content-driven: modul mengikuti kebutuhan pengujian, bukan template landing page.
- C-4 Resilience: loading, empty, error, fallback, dan input invalid diuji.
- C-5 Evidence: metrik berasal dari API dan report aktual.

## 6. Keterbatasan

- UI ini adalah alat uji internal, bukan katalog publik.
- Data 20 kamar masih dummy dan diberi label.
- Gemini tidak terkonfigurasi, sehingga mode generatif memakai fallback lokal.
- R² model harga 0.7390, di bawah target 0.80. Angka ini tidak disembunyikan.
- Lighthouse dan Core Web Vitals belum diukur, jadi tidak dilaporkan.
