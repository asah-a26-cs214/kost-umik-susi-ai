# Konteks Project — ASAH 2026 Capstone A26-CS214

> Dokumen kerja untuk **Kurniawan Andi Santoso (Andi)** — Next-Gen AI Engineer.
> Disusun dari `ProjectPlan.pdf`, `UseCase.pdf`, `TECH-CHECKLIST.md`, `SCRAPPING.md`, dan dataset `data/surabaya_kos.*`.
> Dokumen ini bukan pengganti Project Plan resmi. Ini ringkasan operasional + konteks kerja bagian GenAI.

---

## 0. Ringkasan Cepat

| Pertanyaan | Jawaban |
|---|---|
| Project apa ini? | Capstone ASAH 2026 (Dicoding x GoTo) untuk UMKM **Kost Umik Susi**, Surabaya. |
| Use case-nya apa? | Katalog online kamar kost agar calon penghuni mudah melihat harga, fasilitas, foto, status, dan menghubungi pengelola. |
| Peran Andi? | **Next-Gen AI Engineer**: prediksi harga, chatbot generatif, klasifikasi intent, clustering/segmentasi pendukung, dan serving FastAPI. |
| Data utama? | 9.501 listing Mamikos — **training prediksi harga**; 20 kamar UMKM **dummy** — untuk chatbot/RAG dan inference harga; dataset pertanyaan dari tim Data Science. |
| Model yang dibangun? | (1) **prediksi harga** (training Mamikos, inference ke 20 kamar), (2) klasifikasi intent via **Gemini API**, (3) chatbot Gemini + RAG, (4) clustering/segmentasi sebagai analisis pendukung. |
| Di mana Andi bekerja? | AI service FastAPI, pipeline model/notebook, index RAG, dan titik integrasi dengan backend Node.js. |
| Status RAG? | **Disetujui** sebagai revisi scope. RAG memakai corpus 20 kamar UMKM + FAQ/policy + data pertanyaan; dataset Mamikos **tidak** dipakai di RAG. |

### Keputusan terbaru (dari Andi)

| Topik | Keputusan |
|---|---|
| RAG | **Disetujui**; corpus 20 kamar UMKM + FAQ/policy + data pertanyaan; Mamikos tidak dipakai |
| Intent classification | **Gemini API (Google AI Studio)**; prompt/few-shot; dataset untuk evaluasi |
| Dataset Mamikos | **Hanya untuk training prediksi harga**; bukan untuk clustering/chatbot/RAG tanpa approval |
| Model utama | **Prediksi harga** (training 9.501 Mamikos → inference ke 20 kamar UMKM) |
| Clustering | **Analisis pendukung/opsional**; output laporan/notebook, bukan fitur user-facing |
| Sumber fakta kamar | **Dummy 20 kamar (4 AC)**; ganti via `ROOMS_PATH`/`ROOMS_SOURCE` tanpa ubah kode |
| FAQ/policy | **Dummy general**; ganti via `FAQ_PATH`/`POLICY_PATH` |
| Gemini model | **`gemini-4-hydrogen`** (bisa diganti via `GEMINI_MODEL`), API key di `.env` |
| “Kamar paling diminati” | **Skip untuk Andi**; fitur tim (Darren/PIC), bukan prioritas GenAI |
| Kontrak API | **Ikuti rekomendasi**: envelope `success/data/error/meta`, AI lewat Node, history di Node |
| Jumlah kamar UMKM | **20 kamar** (12 belakang, 8 depan; 4 AC) |

---

## 1. Identitas Project

| Item | Isi |
|---|---|
| Program | ASAH 2026 — Capstone Project, led by Dicoding, supported by GoTo |
| ID Tim | **A26-CS214** |
| UMKM | **Kost Umik Susi** — jasa persewaan kos, Surabaya |
| Judul Use Case | Katalog Online Kamar Kost untuk Memudahkan Calon Penghuni Menemukan Informasi Kamar |
| PIC UMKM | **Ahmad Mudandhany** — pengelola operasional harian (anak pemilik) |
| Kontak PIC | WhatsApp 0813-1089-2977; email achmad.mudandhany@gmail.com |
| Tanggal interview | 21 Oktober 2026 |
| Durasi | 4 minggu. Alur wajib harus stabil akhir minggu 3; minggu 4 untuk uji, demo, perbaikan, dokumentasi. |
| Peran Andi | Next-Gen AI Engineer (AE277B6Y0904) |
| Rekan AI/Data | Abhista Arief Bonianto (DS), Bondan Setya Adi Nugraha (DS) |
| Rekan Full-stack | Azim Saqyal Huda (leader), Muhammad Darren Alfarezel, Muhammad Fawwaz Sulthon |

### Anggota tim lengkap

| Nama | Peran | Fokus utama |
|---|---|---|
| Azim Saqyal Huda | AI Full-Stack / Leader | Koordinasi, peta/lokasi, dashboard, integrasi, deployment web |
| Muhammad Darren Alfarezel | AI Full-Stack | Katalog, share link/QR, tombol WhatsApp, tampilan kamar paling diminati |
| Muhammad Fawwaz Sulthon | AI Full-Stack | Login/logout, pengelolaan data & foto, ketersediaan, API backend |
| Bondan Setya Adi Nugraha | Data Science | Data kamar bersih, validasi, dashboard, analisis data |
| Abhista Arief Bonianto | Data Science | Dataset pertanyaan chatbot, analisis data, dukungan clustering |
| Kurniawan Andi Santoso | Next-Gen AI Engineer | Chatbot generatif, intent classification, clustering comparison, prediksi harga, FastAPI serving, RAG |

---

## 2. Masalah, Tujuan, dan Batasan

### 2.1 Masalah yang diselesaikan

Kost Umik Susi memiliki sekitar **20 kamar di dua rumah** (12 kamar di belakang, 8 di depan; 4 kamar ber-AC). Selama sekitar empat tahun pengelolaan, kost hanya **sekali penuh**. Pemasaran masih mengandalkan rekomendasi dan grup kampus/WhatsApp. Foto, harga, fasilitas, dan ketersediaan kamar belum terkumpul di satu tempat. Calon penghuni harus bertanya langsung untuk mengetahui informasi dasar.

### 2.2 Tujuan

- Calon penghuni dapat melihat daftar dan detail kamar (foto, harga, fasilitas, status, lokasi) dalam satu tautan.
- Pengelola dapat memperbarui data kamar sendiri lewat HP.
- Pengelola/pemilik dapat melihat ringkasan kamar terisi dan tersedia.
- Chatbot membantu menjawab pertanyaan umum berdasarkan fakta kamar yang terverifikasi.
- Tim Data Science/AI menyajikan analisis data, prediksi harga (utama), klasifikasi pertanyaan, dan clustering opsional.

### 2.3 Batasan penting

- **Empat minggu**. AI dikerjakan ramping karena hanya satu anggota AI.
- **Data UMKM terbatas**: harga/fasilitas per kamar dan foto masih perlu konfirmasi PIC. Data hunian historis belum tersedia.
- **Katalog tidak menjanjikan kamar langsung penuh**. Keberhasilan awal dinilai dari penggunaan dan hasil pengujian, bukan kenaikan hunian.
- **Bukan sistem produksi**: prototype/MVP untuk demonstrasi dan validasi.
- **Tanpa data pribadi penghuni**, tanpa booking/pembayaran online, tanpa pencatatan keuangan.

### 2.4 Di luar scope (menurut Project Plan)

- Rekomendasi personal, booking online, pembayaran/payment gateway.
- Pembukuan, rekap keuangan, data penghuni dan keluarga, pelacakan keluhan.
- Notifikasi otomatis, pengambilan data dari platform properti untuk katalog.
- Pengelolaan akun media sosial dan Google Maps.
- **RAG vector database, model sentimen tambahan, hosting LLM lokal, dan WhatsApp Cloud API** — Project Plan awal tidak memilihnya. **Keputusan:** RAG disetujui sebagai revisi scope, dengan corpus terbatas pada 20 kamar UMKM + FAQ/policy + data pertanyaan. Model sentimen, hosting LLM lokal, dan WhatsApp Cloud API tetap di luar scope.

---

## 3. Scope MVP dan Pembagian Kerja

### 3.1 Fitur wajib & tambahan

| Fitur / hasil kerja | Status | PIC | Kaitan dengan Andi |
|---|---|---|---|
| Katalog dan detail kamar | Wajib | Darren | Tidak langsung; sumber data untuk chatbot |
| Login dan logout pengelola | Wajib | Fawwaz | Tidak langsung |
| Pengelolaan data dan foto kamar | Wajib | Fawwaz; data oleh Bondan | Data kamar menjadi sumber fakta chatbot |
| Share katalog, tautan, QR Code | Wajib | Darren | Tidak langsung |
| Pembaruan ketersediaan kamar | Wajib | Fawwaz; validasi Bondan | Status kamar harus ikut ter-refresh di RAG/chatbot |
| Tombol WhatsApp | Wajib | Darren | Fallback chatbot mengarah ke WhatsApp |
| Alamat dan peta lokasi | Wajib | Azim | Konteks lokasi untuk chatbot |
| Dashboard ringkasan kamar | Wajib | Bondan; tampilan Azim; API Fawwaz | Tidak langsung |
| Data kamar bersih dan laporan analisis | Wajib | Bondan; dibantu Abhista | Andi memakai data bersih + data dictionary |
| Dataset pertanyaan chatbot | Wajib | Abhista; ditinjau Andi | Andi review label, variasi, split, out-of-context |
| Laporan perbandingan model | Wajib | **Andi**, Abhista, Bondan | Minimal 2 model prediksi harga + metrik; clustering opsional |
| Chatbot FAQ generatif | Wajib | **Andi**; integrasi Azim/Fawwaz | Gemini API + RAG 20 kamar UMKM + guardrails + fallback |
| REST API model melalui FastAPI | Wajib | Azim; Fawwaz, Darren, **Andi** | Endpoint chatbot, intent, prediksi harga |
| Aplikasi web online | Wajib | Azim, Fawwaz, Darren | Integrasi AI service ke web |
| Panduan pengelola dan dokumentasi teknis | Wajib | Azim; semua anggota | Andi menyumbang bagian model & API |
| Laporan pengujian dan demo UMKM | Wajib | Azim, Darren; semua anggota | Andi menyiapkan bukti uji model/chatbot |
| Filter pencarian kamar | Tambahan | Azim | Tidak langsung |
| Kamar paling diminati | Wajib | Darren | **Andi skip**; fitur tim (Darren/PIC), bukan GenAI |
| Analitik interaksi katalog | Tambahan | Fawwaz | Tidak langsung |
| Prediksi harga kamar kost | Tambahan | **Andi** | Model regresi + endpoint, target R² > 0,80 |
| Model klasifikasi pertanyaan | Wajib | **Andi** | **Gemini API** + prompt/few-shot; evaluasi accuracy/precision/recall/macro-F1/confusion matrix |
| **RAG chatbot dengan dataset existing** | **Disetujui (revisi scope)** | **Andi** | Corpus 20 kamar UMKM + FAQ/policy + data pertanyaan; vector DB, embedding, retrieval, evaluasi |

### 3.2 Alur utama MVP (dari sisi pengguna)

1. Pengelola login, menambah/memperbarui data kamar (foto, harga, fasilitas, status).
2. Katalog publik menampilkan perubahan.
3. Calon penghuni membuka katalog di HP, melihat daftar/detail kamar.
4. Calon penghuni menekan tombol WhatsApp atau membuka chatbot.
5. Chatbot menjawab berdasarkan fakta kamar terverifikasi; jika tidak tahu, mengarahkan ke pengelola.

### 3.3 Alur AI yang diusulkan

```
Calon penghuni
   │  (web / HP)
   ▼
Frontend React ──► Backend Node.js ──► Supabase/Postgres (data kamar)
                        │
                        ▼
                 FastAPI AI Service
                   ├─ Intent classification (Gemini API)
                   ├─ RAG retriever
                   │    ├─ structured retrieval (fakta kamar)
                   │    └─ vector retrieval (Chroma/FAISS/pgvector)
                   ├─ Gemini API (generation)
                   ├─ Guardrails + fallback FAQ
                   └─ Price model (opsional)
                        │
                        ▼
                 Respons + sumber + fallback flag
```

Prinsip: **frontend tidak pernah memegang API key**. Semua panggilan Gemini dan akses data sensitif lewat server.

---

## 4. Arsitektur Sistem dan Titik Integrasi

### 4.1 Komponen

| Komponen | Teknologi | Pemilik | Catatan untuk Andi |
|---|---|---|---|
| Frontend | React | Darren/Azim | Menampilkan chat, loading, error, fallback |
| Backend web | Node.js | Fawwaz/Azim | Gateway ke FastAPI, auth, rate limit, logging |
| Database | PostgreSQL via Supabase | Fawwaz/Bondan | Sumber fakta kamar; bisa jadi pgvector |
| Foto | Supabase Storage | Fawwaz | Tidak dipakai model teks |
| AI service | **FastAPI (Python)** | **Andi** + Azim/Fawwaz | Endpoint `/chat`, `/classify-intent`, `/predict-price`, `/health` |
| LLM | **Gemini API via Google AI Studio** | **Andi** | API key di server; quota/timeout/fallback |
| Embedding | Gemini embedding atau model lokal | **Andi** | Dibandingkan minimal 2 konfigurasi |
| Vector DB | ChromaDB / FAISS / pgvector | **Andi** + Full-stack | Pilih setelah diskusi arsitektur |
| Model artifacts | joblib / ONNX / Torch | **Andi** | Versi, reproducible, disimpan di `models/` |

### 4.2 Titik integrasi Andi dengan tim

1. **Kontrak API** dengan Azim/Fawwaz/Darren — target dibekukan minggu 1. Info kontrak belum tersedia; jadwalkan meeting dan gunakan draft di bagian 7.7 sebagai baseline.
2. **Sumber data kamar** dari Bondan/Fawwaz — schema, status, waktu update.
3. **Dataset pertanyaan** dari Abhista — label, variasi, split.
4. **UI chat** dari Darren/Azim — format respons, loading, error, fallback.
5. **Deployment** dengan Azim/Fawwaz — URL publik, environment variables, cold start.
6. **Demo** dengan PIC — skenario chatbot, bukti uji, feedback.

---

## 5. Data yang Kita Punya

### 5.1 Dataset pasar kos Surabaya (Mamikos)

Sumber: `data/surabaya_kos.csv` dan `data/surabaya_kos.jsonl`, hasil scrape halaman listing publik Mamikos. Dataset bersih untuk modeling: `data/kos_surabaya_clean_v2.parquet` (lihat 5.1.1).

| Metrik | Nilai |
|---|---|
| Total listing | **9.501** |
| Duplikat | 0 (validasi), tetapi ada 8 judul duplikat (16 baris) dan 411 grup koordinat (892 baris) yang perlu ditangani saat split |
| Missing harga bulanan | 0 |
| Missing koordinat | 0 |
| Missing subdistrict | 0 |
| Harga bulanan | min 125 rb; median 1 jt; p95 2,2 jt; max 19 jt; mean ±1,12 jt |
| Gender | putri 4.294; campur 2.969; putra 2.238 |
| Kecamatan | 33 nilai: 31 kecamatan Surabaya + Waru + MJS |
| Top kecamatan | Sukolilo 1.289; Gubeng 1.231; Rungkut 898; Mulyorejo 555; Wonokromo 513 |
| Fasilitas unik | 91 item; top: Kasur, Parkir Motor, Lemari, WiFi, Dapur, Bantal, Jemuran, Jendela, Meja, R. Jemur, AC |
| `kost_type` kosong | 4.782 (50,3%) |
| `building_year` kosong | 1.173 |
| `size_m2` kosong | 12 |
| `address` kosong | 9.501 (semua) |
| `kos_rule` / `booking_rules` | kosong semua |
| `description` non-empty | 8.752 dari 9.501 |
| `review_count > 0` | 810 |
| `available_room > 0` | 3.686 |
| `price_monthly_source` | 9.500 `monthly`; 1 `semiannual` (hasil konversi) |

**Kelompok kolom CSV (48 kolom):**

| Kelompok | Kolom |
|---|---|
| Identitas | `listing_id`, `url`, `room_title` |
| Lokasi | `city`, `subdistrict`, `address`, `latitude`, `longitude` |
| Gender/tipe | `gender`, `gender_label`, `kost_type` |
| Ukuran | `size_raw`, `size_length`, `size_width`, `size_m2` |
| Ketersediaan/bangunan | `available_room`, `building_year` |
| Harga | `price_monthly`, `price_monthly_source`, `price_yearly`, `price_quarterly`, `price_weekly`, `price_daily`, `price_semiannual`, `price_title_time`, `price_remark`, `price_tag`, `booking_type` |
| Fasilitas | `facilities_room`, `facilities_bath`, `facilities_share`, `facilities_park`, `facilities_near`, `facilities_price`, `facilities_all`, `facility_total` |
| Aturan | `kos_rule`, `booking_rules` (kosong) |
| Platform/popularitas | `is_booking`, `is_mamirooms`, `goldplus_status`, `level_name`, `rating`, `review_count`, `view_count`, `love_count` |
| Metadata | `scraped_at`, `parse_status` |

**Catatan penting:**

- Dataset ini adalah **data pasar**, bukan inventaris Kost Umik Susi. Jangan campur listing Mamikos dengan 20 kamar UMKM; Mamikos hanya untuk prediksi harga.
- **Penggunaan yang disetujui:** dataset ini dipakai untuk **prediksi harga** (fitur fasilitas, ukuran, lokasi). Dataset ini **tidak** dipakai untuk chatbot/RAG. Clustering default memakai 20 kamar UMKM; clustering pasar dengan dataset ini butuh approval terpisah.
- `address` kosong semua; lokasi hanya subdistrict + koordinat.
- `kos_rule`/`booking_rules` kosong; aturan kos harus didapat dari PIC jika chatbot ingin menjawab aturan.
- `facilities_near` hanya terisi 2.739; kosong berarti "tidak diketahui", bukan "tidak ada".
- `available_room` sering 0 dan bukan data historis; jangan dipakai sebagai target prediksi harga.
- `review_count` hanya 810 yang >0; **tidak ada teks ulasan**, sehingga model sentimen tidak bisa dilatih dari dataset ini.
- 1 listing `city` = Kabupaten Sidoarjo; di v2 baris `Waru` **dipertahankan** dengan `flag_out_of_scope=True`, dan `MJS` dinormalisasi ke `Tenggilis Mejoyo` dengan jejak `subdistrict_raw` + `subdistrict_imputed`.

### 5.1.1 Dataset bersih v2 (untuk modeling harga)

Dataset bersih dibangun ulang dari raw oleh `ai/src/data/preprocess.py` dan
divalidasi oleh `ai/src/data/validate_dataset.py`.

| Item | Nilai |
|---|---|
| File | `data/kos_surabaya_clean_v2.csv` / `.parquet` |
| Baris / kolom | **9.501 / 177** (tidak ada baris dihapus) |
| Data dictionary | `docs/DATA-DICTIONARY.md` + `reports/data_dictionary.csv` |
| Metodologi processing | `docs/METHODOLOGY-DATA-PROCESSING.md` |
| Audit kualitas | `reports/data_quality_audit.md` |
| EDA | `reports/eda_report_v2.md` + `reports/figures/` |
| Validasi | `reports/validation_report_v2.txt` — **56/56 lulus** |
| Grup split | `property_group` = union koordinat exact + ~11 m + judul ternormalisasi |
| Duplikat judul | 8/8 pasang berada dalam satu `property_group` |
| Grup koordinat | 411/411 grup exact berada dalam satu `property_group` |
| Ukuran missing | 5 (parser menerima `4*5`, `4*4`, `3 m x 4 m`, angka tunggal, rentang) |
| Listrik | `electricity_included` + `electricity_source` + `electricity_evidence` |
| Tipe kamar | `kost_type_bucket` (8 bucket) + `kost_type_missing`; `room_tier` dihapus |
| Scope | `flag_out_of_scope` (Waru) dan `is_kontrakan` (102) sebagai filter eksplisit |

**Aturan penting:** `price_monthly` adalah target prediksi harga; harga dan
turunannya **tidak boleh** masuk fitur clustering. Untuk prediksi harga,
gunakan `property_group` pada GroupKFold/GroupShuffleSplit. Jangan memakai
`room_title`, `description`, `url`, `listing_id`, platform/popularitas, atau
`available_room` sebagai fitur.

### 5.2 Data UMKM (Kost Umik Susi)

| Data | Status | Sumber | Catatan |
|---|---|---|---|
| Daftar kamar (20) | **Dummy tersedia** | `data/dummy/umkm_rooms.json` | 12 belakang + 8 depan; **4 ber-AC** |
| Harga per kamar | **Dummy tersedia** | File dummy | Rp450 rb–Rp1,5 jt/bulan |
| Fasilitas per kamar | **Dummy tersedia** | File dummy | AC, WiFi, kamar mandi dalam/luar, dll. |
| Foto | Diizinkan tim | PIC | Tidak dipakai model teks |
| Status tersedia/terisi | **Dummy tersedia** | File dummy | 12 tersedia, 6 terisi, 2 belum terkonfirmasi |
| Aturan kos | **Dummy tersedia** | `data/dummy/policy.json` | Deposit, tamu, jam malam, dll. |
| Data hunian historis | Tidak tersedia | — | Jangan diklaim sebagai data nyata |

**Cara ganti data:** ubah `ROOMS_PATH`, `FAQ_PATH`, `POLICY_PATH`, dan `INTENT_EXAMPLES_PATH` di `.env`; atau set `ROOMS_SOURCE=api` + `ROOMS_API_URL` untuk mengambil dari backend Node/Supabase. Kode chatbot tidak perlu diubah.

### 5.3 Dataset pertanyaan chatbot (intent)

Disiapkan Abhista, ditinjau Andi. Status saat ini: **dummy** di `data/dummy/intent_examples.json`.

**Taksonomi final (8 kelas):**

| Intent | Cakupan |
|---|---|
| `tanya_harga` | Harga sewa, deposit, listrik, air, biaya admin, pembayaran |
| `tanya_fasilitas` | AC, WiFi, kamar mandi, dapur, parkir, TV, kulkas, laundry |
| `tanya_ketersediaan` | Kamar kosong, status, survei, booking |
| `tanya_lokasi` | Alamat, peta, jarak, akses kampus |
| `tanya_aturan` | Tamu, jam malam, memasak, hewan, gender, minimal sewa |
| `keluhan` | AC rusak, WiFi lambat, bocor, kebersihan |
| `sapaan_umum` | Halo, terima kasih, pembuka |
| `di_luar_konteks` | Resep, cuaca, politik, coding, topik di luar kos |

Isi dataset: 40 contoh dummy (5 per kelas), 3 few-shot + 2 test per kelas. Nanti ganti dengan dataset asli dari Abhista (target 40–80 contoh/kelas).

### 5.4 Data untuk RAG

| Corpus | Isi | Sumber | Pemilik | Status |
|---|---|---|---|---|
| `rooms` | 20 kamar: kode, tipe, rumah, harga, fasilitas, status, ukuran, deskripsi | `data/dummy/umkm_rooms.json` | Andi + Bondan | **Dummy tersedia** |
| `faq` | 22 Q&A umum: harga, fasilitas, ketersediaan, lokasi, aturan | `data/dummy/faq.json` | Andi + Abhista | **Dummy tersedia** |
| `policy` | 16 aturan: deposit, tamu, jam malam, kebersihan, dll. | `data/dummy/policy.json` | Andi + PIC | **Dummy tersedia** |
| `intent_examples` | 40 contoh pertanyaan + label + split | `data/dummy/intent_examples.json` | Andi + Abhista | **Dummy tersedia** |

**Mengganti sumber data:** lihat `ai/.env.example` dan `ai/data_sources.py`. Default membaca file dummy; nanti tinggal ubah `ROOMS_SOURCE=api`/`ROOMS_API_URL` atau path file tanpa mengubah kode chatbot.

**Aturan corpus RAG:**

- Chatbot hanya menjawab berdasarkan **20 kamar UMKM terverifikasi** + FAQ/policy + data pertanyaan.
- Dataset Mamikos **tidak dipakai di RAG/chatbot**; dataset itu khusus untuk prediksi harga.
- Jangan indeks data admin, data penghuni, atau kontak pribadi.
- Jangan menampilkan kamar pesaing atau listing platform lain sebagai kamar tersedia.

### 5.5 Data yang tidak ada / tidak bisa dipakai

- Teks ulasan pelanggan → model sentimen **tidak feasible** tanpa dataset baru.
- Data hunian historis → tidak bisa mengklaim "kamar paling diminati" dari data ini.
- Harga resmi UMKM per kamar → harus dari PIC.
- Alamat teks lengkap → hanya subdistrict + koordinat.
- Aturan kos/booking → kosong di dataset; harus dari PIC.
- Gambar/video → tidak di-scrape; model berbasis teks.

---

## 6. Posisi Andi di Project Ini

### 6.1 Deliverables Andi

| Deliverable | Status | Output | Kolaborator | Target minggu | Bukti |
|---|---|---|---|---|---|
| Dummy data + data source config | Wajib (fondasi) | 20 kamar (4 AC), FAQ, policy, intent examples; loader mudah diganti | Andi + Bondan/Abhista | 1 | File dummy + `.env.example` + loader |
| Review dataset intent | Wajib | Taksonomi 8 kelas, audit label, split, dataset card | Abhista | 1 | Dataset card + contoh label |
| Model klasifikasi intent | Wajib | Prompt/few-shot Gemini, metrik, config | Abhista (data), Azim/Fawwaz (integrasi) | 2–3 | Laporan + endpoint + confusion matrix |
| Clustering / segmentasi | Opsional / pendukung | ≥2 konfigurasi, metrik, profil cluster | Abhista, Bondan | 2 | Laporan + notebook |
| Chatbot generatif | Wajib | Prompt, guardrails, fallback, uji | Azim/Fawwaz | 2–3 | Laporan uji + bukti chat |
| RAG pipeline + integrasi | Disetujui (revisi scope) | Corpus 20 kamar UMKM + FAQ/policy + data pertanyaan, index, retriever, evaluasi | Azim/Fawwaz, Bondan | 2–3 | Laporan retrieval + arsitektur |
| FastAPI serving | Wajib | Endpoint, Swagger, deployment | Azim/Fawwaz/Darren | 2–3 | URL + OpenAPI + integration test |
| Prediksi harga | **Model utama (revisi scope)** | Model regresi training Mamikos, prediksi 20 kamar, metrik, endpoint | Bondan/Abhista | 2–3 | Laporan + model card + tabel harga 20 kamar |
| README bagian AI | Wajib | Problem, sumber data, preprocessing, perbandingan, cara run | Azim (owner README) | 4 | README |
| Kontrak API | Wajib | Endpoint, schema, error code | Full-stack | 1 | `API-CONTRACT.md` |

### 6.2 Di mana Andi bekerja

Andi bekerja di **lapisan AI/ML dan AI service**, bukan di frontend atau database web. Prototipe awal yang sudah ada: `ai/chatbot_dummy.py`, `ai/data_sources.py`, `ai/config.py`, dan `data/dummy/*.json`. Struktur di bawah adalah target pengembangan (final menyesuaikan kesepakatan tim):

```
asah-capstone/
├── ai/
│   ├── notebooks/
│   │   ├── 01_eda.ipynb
│   │   ├── 02_clustering.ipynb
│   │   ├── 03_price_prediction.ipynb
│   │   ├── 04_intent_classification.ipynb
│   │   └── 05_rag_evaluation.ipynb
│   ├── src/
│   │   ├── data/
│   │   │   ├── load.py
│   │   │   └── preprocess.py
│   │   ├── features/
│   │   │   └── build_features.py
│   │   ├── clustering/
│   │   │   └── train_cluster.py
│   │   ├── regression/
│   │   │   └── train_price.py
│   │   ├── intent/
│   │   │   ├── train_intent.py
│   │   │   └── predict_intent.py
│   │   ├── rag/
│   │   │   ├── build_corpus.py
│   │   │   ├── chunking.py
│   │   │   ├── embeddings.py
│   │   │   ├── build_index.py
│   │   │   ├── retriever.py
│   │   │   └── evaluate_retrieval.py
│   │   ├── chatbot/
│   │   │   ├── prompt.py
│   │   │   ├── gemini_client.py
│   │   │   ├── context_builder.py
│   │   │   ├── guardrails.py
│   │   │   └── fallback.py
│   │   └── serving/
│   │       ├── main.py
│   │       ├── schemas.py
│   │       ├── routers/
│   │       └── deps.py
│   ├── models/                 # artifact .joblib / index metadata
│   ├── indexes/                # Chroma persist / FAISS index
│   ├── reports/                # laporan md/html + gambar
│   ├── tests/
│   ├── requirements.txt
│   └── README.md
├── data/
├── docs/
└── scraper/
```

Jika tim memilih satu repo monorepo, folder `ai/` tetap dipisahkan dari `web/` dan `backend/`.

### 6.3 Yang bukan tugas Andi (tetapi perlu dikoordinasikan)

- Pembersihan data dan data dictionary final → Bondan/Abhista.
- Katalog, admin, QR, tombol WhatsApp, peta → Darren/Fawwaz/Azim.
- Skema database web, auth, deployment web → Fawwaz/Azim.
- Definisi "kamar paling diminati" → Darren + PIC; Andi memastikan clustering tidak dipakai sebagai proksi.
- Komunikasi dengan PIC → Azim.
- Foto kamar → tim web/PIC.

---

## 7. Pendekatan Teknis

### 7.1 Prinsip umum

1. **Reproducible**: random seed, `requirements.txt`, pipeline `fit/transform`, artifact version.
2. **No leakage**: split sebelum fit; untuk clustering keluarkan harga; untuk intent kelompokkan parafrasa; untuk harga group/spatial split.
3. **Honest reporting**: tulis metrik aktual, parameter, dan keterbatasan. Jangan mengklaim lulus jika target tidak tercapai.
4. **Main quest dulu**: prediksi harga (model utama), chatbot, klasifikasi intent, dan serving; RAG dan clustering tidak boleh mengorbankan keempatnya.
5. **Small, verifiable increments**: setiap model punya notebook/script, metrik, dan bukti.

---

### 7.2 Clustering / Segmentasi (Opsional — Analisis Pendukung)

**Status:** analisis pendukung, bukan model utama. Fokus model Andi adalah **prediksi harga** di bagian 7.3. Clustering hanya dikerjakan jika diminta Project Plan/mentor atau jika membantu interpretasi segmen kamar. Jika mentor tetap meminta laporan clustering, gunakan bagian ini; jika tidak, laporan perbandingan model harga di 7.3 yang menjadi deliverable.

**Tujuan:** menyegmentasi **20 kamar Kost Umik Susi** menjadi kelompok yang bisa dijelaskan (mis. ekonomis, standar, premium), lalu membandingkan minimal dua konfigurasi clustering dengan dataset dan preprocessing yang sama.

> **Kebijakan data:** sesuai keputusan, dataset Mamikos **hanya untuk prediksi harga**. Clustering default memakai **20 kamar UMKM** (data primer) dan menjelaskan keterbatasan statistiknya. Clustering pasar Surabaya dengan 9.501 listing **tidak** dilakukan tanpa persetujuan terpisah; jika tim/mentor ingin analisis pasar, ajukan approval dan catat sumbernya.

**Data & scope:**

- Default: 20 kamar UMKM (harga/fasilitas/status dari PIC/Bondan).
- Jika data 20 kamar belum lengkap: pakai data demo berlabel; catat.
- Opsional (butuh approval): 9.501 listing Mamikos untuk clustering pasar; jika disetujui, filter `city == "Kota Surabaya"`, dedupe, dan tangani 411 grup koordinat/892 baris.
- **Harga tidak dipakai sebagai fitur clustering** (sesuai SCRAPPING.md). Harga hanya untuk profiling setelah cluster terbentuk.

**Fitur usulan (20 kamar):**

| Tipe | Fitur |
|---|---|
| Kategorik | `gender_label`, `kost_type_bucket`, `subdistrict` (kemungkinan homogen) |
| Numerik | `size_m2`, `facility_total`, `building_year` (+ missing flag), `near_facility_count`, `has_paid_facility` |
| Biner fasilitas | Grup fasilitas: AC, kamar mandi dalam, WiFi, dapur, parkir, keamanan, laundry, TV, dispenser, lemari, meja, kasur, shower, ventilasi |
| Opsional | Jarak ke pusat kota / kampus terdekat (butuh koordinat kampus dari sumber publik) |

**Preprocessing:**

- Normalisasi nama fasilitas (mis. `Lemari / Storage` → `lemari`, `K. Mandi Dalam` → `kamar_mandi_dalam`).
- One-hot untuk kategorik; `StandardScaler`/`RobustScaler` untuk numerik; binary passthrough.
- Dengan 20 kamar, batasi fitur (mis. 8–12 fitur) agar cluster tidak trivial; laporkan keterbatasan.
- Imputasi `kost_type` kosong sebagai `Unknown` + missing indicator.

**Konfigurasi yang dibandingkan:**

| Config | Algoritma | Feature space | Catatan |
|---|---|---|---|
| A | **K-Prototypes** | Kategorik native + numerik + binary | Paling sesuai untuk data campuran; tune `gamma` |
| B | **K-Means** | One-hot + scaled numeric | Baseline populer; perlu encoding |
| C | **K-Modes** | Kategorik saja | Baseline untuk menunjukkan nilai fitur numerik |
| D (opsional) | **K-Means + SVD** atau **Agglomerative/Ward** | Reduksi dimensi / hierarkis | Eksperimen tambahan |

**Pemilihan k:**

- Uji `k = 2..6`; prioritaskan `k = 2..4` karena hanya 20 kamar.
- Lihat elbow/inertia, Silhouette, Davies-Bouldin, Calinski-Harabasz.
- Pertimbangkan interpretabilitas bisnis dan ukuran cluster.
- Uji stabilitas: beberapa seed/init, bootstrap ARI.

**Evaluasi:**

- **Silhouette Score** (tinggi lebih baik), **Davies-Bouldin Index** (rendah lebih baik), **Calinski-Harabasz** (tinggi lebih baik).
- Metrik dihitung pada representasi encoded yang sama agar apples-to-apples; untuk K-Prototypes/K-Modes, metrik Euclidean adalah aproksimasi — jelaskan di laporan. Laporkan juga within-cluster cost native.
- Dengan 20 kamar, metrik bisa tidak stabil; laporkan apa adanya dan jangan mengklaim generalisasi pasar.
- Jangan memakai metrik clustering untuk menilai klasifikasi/prediksi harga.

**Output:**

- Tabel perbandingan: config, parameter, k, Silhouette, DBI, CH, ukuran cluster, waktu training.
- Profil cluster: n, %, median harga (post-hoc), median ukuran, top fasilitas, gender mix, kost_type mix.
- Visualisasi PCA/UMAP 2D (hanya visualisasi, bukan dasar klaim).
- Nama cluster yang bisa dipahami bisnis.
- Laporan alasan pemilihan model terbaik + keterbatasan.

**Anti-pattern:**

- Jangan menyebut cluster sebagai "kamar paling diminati".
- Jangan memakai harga sebagai fitur lalu mengklaim cluster memprediksi harga.
- Jangan membandingkan config dengan preprocessing berbeda.
- Jangan memakai dataset Mamikos untuk clustering tanpa approval.

---

### 7.3 Prediksi Harga (Model Utama — Training Mamikos → Inference 20 Kamar)

**Status:** Project Plan menandai prediksi harga sebagai **tambahan**, tetapi arahan terbaru menjadikannya **model utama** bagian Andi. Catat sebagai revisi scope di README/Project Plan.

**Tujuan:** melatih model regresi harga pada **9.501 listing Mamikos**, lalu memakainya untuk **memprediksi harga 20 kamar Kost Umik Susi** berdasarkan fasilitas, ukuran, tipe, dan lokasi. Ini **bukan** harga resmi; hasilnya adalah estimasi pasar.

> **Sumber data:** 9.501 listing Mamikos untuk **training**. 20 kamar UMKM (dummy dulu) untuk **inference**. Dataset Mamikos tidak dipakai untuk chatbot/RAG.

**Target & transformasi:**

- Target: `price_monthly` (IDR).
- Latih pada `log1p(price)` untuk mengurangi skew; evaluasi di skala asli.
- Outlier: validasi min 125 rb/max 19 jt; cap ukuran/fasilitas di p99; pertimbangkan Huber loss.

**Fitur usulan:**

- Lokasi: `subdistrict` (one-hot/target encoding dengan CV), `latitude`, `longitude`, jarak ke pusat kota/kampus (opsional).
- Kamar: `size_m2`, `building_year` + missing flag, `facility_total`, grup fasilitas biner, `gender_label`, `kost_type_bucket`, `near_facility_count`, `has_paid_facility`.
- **Jangan pakai**: semua kolom harga lain, `price_title_time`, `price_remark`, `price_tag`, `url`, `listing_id`, `room_title`, `description`, `address`, `scraped_at`, `parse_status`, platform flags (`is_booking`, `is_mamirooms`, `goldplus_status`, `level_name`), popularitas (`rating`, `review_count`, `view_count`, `love_count`), `available_room` (status, bukan driver harga).
- Alasan: platform/popularitas berpotensi leakage dan bias platform; `room_title`/`description` sering memuat harga/lokasi.

**Split:**

- **Utama:** GroupKFold/GroupShuffleSplit berdasarkan `subdistrict` (atau spatial KMeans pada koordinat) agar model diuji pada wilayah yang tidak dilihat saat training. Ini lebih ketat dan lebih jujur.
- **Pembanding:** random split (optimistis) — laporkan terpisah, jangan dicampur.
- Group juga by coordinate duplicate groups untuk menghindari building leakage.

**Model yang dibandingkan (minimal 2):**

| Model | Peran |
|---|---|
| Median/mean baseline | Baseline naif |
| Ridge/Linear Regression | Interpretable, cepat |
| Random Forest | Non-linear, robust |
| XGBoost/LightGBM | Kandidat terbaik untuk tabular |
| CatBoost (opsional) | Kategorik native |

**Tuning:**

- RandomizedSearchCV/Optuna dengan GroupKFold.
- Scoring: `neg_root_mean_squared_error` atau `r2`.
- Catat hyperparameter dan waktu training.

**Evaluasi:**

- **R², MAE, RMSE, MAPE** (dan median absolute error).
- Evaluasi per subdistrict/price band; residual plot.
- Prediksi interval: quantile regression (LightGBM) atau residual-based interval.
- Explainability: SHAP/permutation importance.
- **Jika R² < 0,80**: laporkan apa adanya, jelaskan faktor (data terbatas, fitur tidak tersedia, harga listing tidak seragam), dan diskusikan apakah fitur ditunda. Jangan tuning di test set.

**Inference ke 20 kamar UMKM:**

- Ambil 20 kamar dari loader (`data/dummy/umkm_rooms.json` atau API).
- Petakan fitur: `size_m2`, `facility_total`/binary facilities, `kost_type_bucket`, `gender_label`, `subdistrict`, `building_year` (jika ada).
- Prediksi `log1p(price)` lalu inverse → harga bulanan.
- Tampilkan tabel: `room_code`, tipe, AC, ukuran, fasilitas utama, harga aktual (jika ada), harga prediksi, selisih.
- **Catatan:** harga dummy sintetis; jangan mengklaim akurasi pada 20 kamar. Akurasi model diukur pada holdout Mamikos. Setelah data asli masuk, baru bandingkan prediksi vs harga aktual.

**Output:**

- Pipeline `preprocessor + model` disimpan (`joblib`), model card, laporan.
- Tabel prediksi harga 20 kamar.
- Endpoint `/predict-price` dengan validasi input + disclaimer.
- Contoh request/response untuk tim web.

---

### 7.4 Klasifikasi Intent (Wajib — Gemini API)

**Tujuan:** mengenali kategori pertanyaan calon penghuni, lalu mengarahkan ke alur yang tepat (FAQ/RAG, klarifikasi, eskalasi, refusal).

**Keputusan:** klasifikasi intent menggunakan **Gemini API (Google AI Studio)**, bukan model lokal terlatih. Model default: **`gemini-4-hydrogen`** (bisa diganti via `GEMINI_MODEL`). API key disimpan di `.env`/environment variable, **jangan commit**. Dataset pertanyaan dari Abhista dipakai untuk merancang prompt, memilih few-shot, dan mengukur akurasi pada test set.

**Taksonomi final (8 kelas):**

| Intent | Contoh | Alur |
|---|---|---|
| `tanya_harga` | "Harga kamar AC berapa?", "Ada deposit?" | Jawab dari fakta harga |
| `tanya_fasilitas` | "Kamar mandi dalam?", "Ada WiFi?" | Jawab dari fasilitas |
| `tanya_ketersediaan` | "Masih ada kamar kosong?", "Bisa sewa sekarang?" | Cek status terbaru |
| `tanya_lokasi` | "Alamatnya di mana?", "Dekat UPN?" | Jawab lokasi/peta |
| `tanya_aturan` | "Boleh bawa tamu?", "Jam malam?" | Jawab policy/PIC |
| `keluhan` | "AC rusak, kok begini?" | Empati + arahkan ke WhatsApp |
| `sapaan_umum` | "Halo", "Terima kasih" | Sapaan singkat |
| `di_luar_konteks` | "Resep nasi goreng", "Cuaca besok" | Tolak sopan + tawarkan bantuan |

Taksonomi ini sudah disesuaikan dengan kebutuhan chatbot. `keluhan` hanya untuk **routing ke WhatsApp**, bukan pelacakan keluhan (di luar scope).

**Dataset:**

- **Dummy tersedia:** `data/dummy/intent_examples.json` — 40 contoh (5 per kelas; 3 few-shot + 2 test per kelas).
- Target data asli: 40–80 contoh per kelas; total 300–600.
- Variasi formal/santai/slang/typo/campur bahasa.
- Sertakan contoh ambigu dan contoh out-of-context (≥30, sisihkan ≥10 untuk uji).
- **Group parafrasa sebelum split**: gunakan template ID atau kemiripan embedding/TF-IDF agar parafrasa tidak bocor ke test.
- Stratified split 70/15/15 atau 80/10/10; test set tidak disentuh sampai evaluasi final.
- Data dipakai untuk: (a) contoh few-shot, (b) evaluasi held-out, (c) audit label. **Bukan untuk fine-tuning.**

**Preprocessing (untuk input & evaluasi):**

- Lowercase; normalisasi slang (ga/gak/nggak → tidak; brp → berapa; dll.).
- Hapus/masking URL, email, nomor telepon; rapikan spasi dan karakter berulang.
- Pertahankan negasi ("tidak ada AC").
- Prompt menyertakan definisi intent, aturan output JSON, dan contoh few-shot.
- TF-IDF/stemming hanya dipakai untuk baseline lokal opsional, bukan model utama.

**Konfigurasi yang dibandingkan:**

| Config | Deskripsi | Catatan |
|---|---|---|
| A | Gemini zero-shot + definisi intent | Baseline |
| B | Gemini few-shot + contoh dari dataset | Kandidat utama |
| C | Gemini 4 Hydrogen vs Gemini 4 Carbon / varian lain (sesuai kuota) | Perbandingan model |
| D (opsional) | TF-IDF + LinearSVC/LogReg lokal | Fallback kuota/timeout; bukti model terlatih jika mentor mensyaratkan |

**Prompt & tuning:**

- Structured prompt: role, daftar intent + definisi, aturan, output JSON (`intent`, `confidence`, `reason`), few-shot.
- Uji temperature 0–0,3, jumlah few-shot 0/3/5/10, dan varian model Gemini.
- Validasi output JSON; jika parsing gagal → fallback/klarifikasi.
- Tidak ada `class_weight`; tangani imbalance lewat pemilihan few-shot dan evaluasi macro-F1.
- SDK: `google-genai`; API key di `ai/.env` (contoh: `ai/.env.example`); model default `gemini-4-hydrogen`.

**Confidence & fallback:**

- Gemini tidak selalu memberi probabilitas terkalibrasi; gunakan `confidence` dari output JSON + threshold.
- Jika confidence rendah/ambigu → minta klarifikasi.
- Jika intent tidak valid/API gagal → fallback aturan keyword/FAQ + eskalasi.

**Evaluasi:**

- Accuracy, precision, recall, **macro-F1** (utama), per-class F1, confusion matrix, support.
- Evaluasi pada test set held-out; test set sama untuk semua config.
- Catat latency, token usage, dan biaya per 100 request.
- Error analysis: pasangan kelas yang sering tertukar; perbaiki prompt/few-shot.

**Output:**

- Prompt template + few-shot + versi config.
- Laporan evaluasi + tabel perbandingan.
- Endpoint `/classify-intent` (Gemini).
- Fungsi routing untuk chatbot.
- Opsional: baseline lokal sebagai fallback.

**Catatan kepatuhan TECH-CHECKLIST:** main quest meminta "model AI yang disesuaikan dengan data DS" dan perbandingan ≥2 model/config. Dengan intent berbasis Gemini, pastikan mentor menerima prompt-config sebagai "model". Jika tidak, gunakan **prediksi harga (Mamikos)** atau **baseline lokal** sebagai bukti model terlatih. Konfirmasi ini penting sebelum minggu 2.

---

### 7.5 RAG Chatbot (Disetujui — Revisi Scope)

**Latar belakang:** Project Plan awal tidak memilih RAG dengan vector database. Namun TECH-CHECKLIST mencantumkan RAG sebagai side quest, dan RAG **disetujui** sebagai revisi scope karena corpus-nya kecil: **20 kamar UMKM + FAQ/policy + data pertanyaan**. Dataset Mamikos **tidak** dipakai di RAG; dataset itu khusus untuk prediksi harga. RAG membuat chatbot lebih grounded, mudah di-update, dan bisa dievaluasi secara terukur.

**Status:** disetujui. Syarat eksekusi:
1. Main quest (prediksi harga, intent, chatbot dasar, FastAPI) tetap prioritas.
2. Corpus 20 kamar UMKM + FAQ/policy + data pertanyaan tersedia.
3. Update Project Plan/README agar scope RAG tercatat.

**Data dummy siap:** `data/dummy/umkm_rooms.json` (20 kamar, 4 AC), `faq.json` (22 Q&A), `policy.json` (16 aturan), `intent_examples.json` (40 contoh). Ganti sumber lewat `ROOMS_PATH`/`ROOMS_SOURCE`, `FAQ_PATH`, `POLICY_PATH` di `.env` tanpa mengubah kode.

Jika corpus belum lengkap, tetap implementasi **structured retrieval** (tanpa vector DB) agar chatbot tidak berhalusinasi; RAG vector DB dikerjakan setelah data siap.

#### 7.5.1 Kapan pakai structured retrieval vs vector RAG

| Kebutuhan | Mekanisme | Alasan |
|---|---|---|
| Harga, status, fasilitas, ukuran kamar | **Structured retrieval** (SQL/JSON filter) | Data terstruktur; exact match; selalu source of truth |
| Pertanyaan spesifik kamar ("kamar A1 ada AC?") | Structured filter by `room_code` | Deterministik, tidak perlu embedding |
| FAQ/aturan/deposit/jam malam | **Vector RAG** + keyword | Teks bebas; perlu semantic match |
| Pertanyaan umum ("kos putri dekat UPN?") | Hybrid: filter gender/lokasi + vector | Gabungan metadata dan semantik |
| Pertanyaan tentang kamar/ketersediaan | Structured filter 20 kamar UMKM | Sumber fakta tunggal; tidak ada data pasar |

**Rekomendasi:** hybrid retrieval. Structured retrieval untuk fakta yang bisa difilter; vector retrieval untuk FAQ/deskripsi/konteks. Jangan mengandalkan vector search untuk harga/status yang harus exact.

#### 7.5.2 Corpus & schema dokumen

Setiap dokumen RAG minimal punya:

```json
{
  "doc_id": "room:A1",
  "type": "room",
  "text": "Kamar A1, tipe standar, rumah belakang, harga Rp600.000/bulan, fasilitas: kasur, lemari, kipas, kamar mandi luar, WiFi. Status: tersedia. Diperbarui: 2026-11-13.",
  "metadata": {
    "room_code": "A1",
    "room_type": "standar",
    "house": "belakang",
    "price_monthly": 600000,
    "status": "tersedia",
    "gender": "putri",
    "has_ac": false,
    "facilities": ["kasur", "lemari", "wifi"],
    "subdistrict": "Sukolilo",
    "source": "umkm_rooms",
    "updated_at": "2026-11-13"
  }
}
```

**Koleksi:**

| Koleksi | Dokumen | Metadata penting |
|---|---|---|
| `rooms` | 1 per kamar UMKM (20 kamar); 1 per tipe kamar (ringkasan) | `room_code`, `status`, `price`, `gender`, `has_ac`, `updated_at` |
| `faq` | 1 per Q&A kanonis | `intent`, `source`, `updated_at` |
| `policy` | 1 per aturan/kebijakan | `topic`, `source`, `updated_at` |
| `intent_examples` (opsional) | 1 per contoh pertanyaan + label + jawaban contoh | `intent`, `split`, `source` |

**Mapping dataset existing ke koleksi RAG:**

| Dataset existing | Dipakai untuk | Koleksi | Catatan |
|---|---|---|---|
| Dataset pertanyaan intent (Abhista) | FAQ kanonis + contoh pertanyaan + few-shot retrieval | `faq`, `intent_examples` | Perlu jawaban kanonis dari PIC/Abhista |
| Data 20 kamar UMKM | Fakta kamar: harga, fasilitas, status, ukuran, lokasi | `rooms` | Sumber fakta utama chatbot |
| Aturan kos/deposit/jam malam | FAQ policy | `policy` | Harus dari PIC |
| Dokumen/FAQ manual | FAQ umum | `faq` | Format Q&A; sumber dicatat |

**Catatan penting:** dataset pertanyaan dari Abhista biasanya berisi **pertanyaan + label intent**, bukan jawaban kanonis. Dataset itu dipakai untuk (a) merancang prompt/few-shot intent, (b) retrieval contoh pertanyaan serupa, dan (c) membangun `faq` **setelah** jawabannya diisi dari fakta kamar/PIC. Ini bukan sumber fakta dan bukan data training model lokal.

**Keputusan corpus:** **Skenario A — UMKM-only.** 20 kamar UMKM + FAQ/policy + data pertanyaan. **Tidak ada koleksi `market`;** dataset Mamikos hanya untuk prediksi harga.

**Aturan:**

- Hanya data publik/terverifikasi. Tanpa data penghuni, admin, atau kontak pribadi.
- Dataset Mamikos **tidak dipakai di RAG sama sekali**; hanya untuk prediksi harga.
- Setiap dokumen punya `source` dan `updated_at` agar bisa diaudit.

#### 7.5.3 Chunking & embedding

- **Room**: 1 dokumen per kamar; jika deskripsi panjang, pecah 2–3 chunk dengan overlap 50 token, metadata tetap.
- **FAQ**: 1 dokumen per Q&A; jawaban panjang dipecah per paragraf.
- **Policy**: chunk 200–400 token, overlap 50.
- Simpan `doc_id`, `chunk_id`, `source`, `updated_at`.

**Embedding — bandingkan minimal 2 konfigurasi:**

| Opsi | Model | Kelebihan | Kekurangan |
|---|---|---|---|
| A | Gemini embedding API (`gemini-embedding-001` / `text-embedding-004`) | Konsisten dengan stack Gemini; tanpa model lokal | Biaya/kuota/latency API |
| B | `sentence-transformers` multilingual (`paraphrase-multilingual-MiniLM-L12-v2` atau `intfloat/multilingual-e5-small`) | Gratis, offline, cepat di CPU | Kualitas bahasa Indonesia mungkin di bawah Gemini |
| C | `BAAI/bge-m3` | Kualitas multilingual kuat | Model lebih berat; butuh RAM/CPU |
| D | OpenAI embeddings | Kualitas baik | Vendor tambahan; tidak perlu |

Evaluasi A vs B (dan C jika memungkinkan) pada retrieval test set: Recall@k, MRR, nDCG@k, latency, biaya. Pilih berdasarkan hasil, bukan asumsi.

#### 7.5.4 Vector database

| Opsi | Kelebihan | Kekurangan | Rekomendasi |
|---|---|---|---|
| **ChromaDB** | Persistent, metadata filter, mudah; bagus untuk MVP | Perlu volume persisten saat deploy | **Default untuk MVP** |
| **FAISS** | Cepat, ringan, kontrol penuh | Metadata filter manual; index file | Alternatif jika Chroma bermasalah |
| **Supabase pgvector** | Satu database dengan data web; SQL filter; transaksional | Perlu enable extension + schema change; koordinasi Full-stack | **Pilihan terbaik jangka panjang** jika tim setuju |
| Pinecone/Weaviate | Managed, scale | Biaya, vendor lock-in | Tidak perlu untuk corpus kecil |

**Catatan deploy:** corpus kecil (20 kamar + FAQ) bisa di-rebuild saat startup. Jika memakai Chroma persistent, pastikan volume tidak ephemeral di Render/Railway. Jika memakai pgvector, index ikut backup database.

#### 7.5.5 Retrieval pipeline

```
Query
  → Intent classifier + entity extraction (room_code, facility, price range, gender, location)
  → Query rewriting / multi-query (opsional)
  → Filter metadata (status, gender, harga, tipe)
  → Vector search top-k (k=8–10)
  → (Opsional) BM25/keyword search
  → Merge + dedupe + rerank (cross-encoder/LLM) → top 4–6
  → Context assembly dengan citation tags [S1], [S2]
  → Cek similarity threshold; jika rendah → klarifikasi/fallback
```

**Detail:**

- **Top-k**: 8–10 retrieval, 4–6 setelah rerank.
- **Threshold**: jika skor cosine < 0,35–0,45 (tergantung model), jangan paksa jawab; fallback/klarifikasi.
- **Filter**: hanya kamar `status=tersedia` untuk pertanyaan ketersediaan; filter gender jika disebut; filter harga jika user menyebut budget.
- **Dedupe**: by `room_code`/`doc_id`; merge chunk yang sama.
- **Citation**: setiap konteks diberi tag; prompt meminta jawaban menyebut sumber (mis. "Kamar A1: ..."). Respons API menyertakan `sources`.
- **Prompt injection**: perlakukan teks retrieved sebagai data, bukan instruksi; buang instruksi mencurigakan; batasi panjang konteks.

#### 7.5.6 Generation & guardrails

**Prompt terstruktur:**

- System: peran asisten Kost Umik Susi, bahasa Indonesia, ramah, singkat.
- Scope: hanya menjawab berdasarkan konteks; jangan mengarang harga/fasilitas/status.
- Aturan: jika konteks tidak cukup → minta klarifikasi atau arahkan ke WhatsApp; jika di luar topik → tolak sopan; jangan bahas data penghuni/booking/pembayaran.
- Few-shot: contoh jawaban faktual, klarifikasi, refusal, eskalasi.
- Context: blok `[S1] ... [S2] ...` + `updated_at`.
- Output: teks jawaban + daftar sumber (atau JSON terstruktur).

**Parameter:** temperature 0,2–0,3; top_p 0,9; max output 300–500 token; timeout 10 detik; retry 1x.

**Guardrails:**

- **Pre-check**: intent out-of-context, input terlalu panjang/kosong, rate limit.
- **Post-check**: angka harga dan nama fasilitas dalam jawaban harus ada di konteks; jika tidak, ganti dengan fallback/klarifikasi.
- **No hallucination**: jika konteks kosong/ambiguous, jangan menebak.
- **No admin data**: index dan prompt tidak memuat data admin/penghuni.
- **Refusal template**: sopan, singkat, tawarkan topik yang bisa dibantu.
- **Escalation**: tombol/link WhatsApp pengelola dengan pesan template.

**Fallback:**

- API timeout/quota/error → FAQ statis + pesan + WhatsApp.
- Retrieval kosong → klarifikasi atau "belum tersedia".
- Low confidence → klarifikasi.
- Status kamar berubah → ambil data terbaru; jika gagal, katakan data mungkin belum diperbarui.

#### 7.5.7 Evaluasi RAG

**A. Retrieval evaluation:**

- Buat 50–100 query uji dengan `expected_doc_ids` (room/FAQ/policy).
- Metrik: **Recall@k (k=1,3,5)**, **MRR**, **nDCG@k**, **precision@k**.
- Bandingkan: embedding A vs B; vector-only vs hybrid; with/without reranker; with/without metadata filter.
- Simpan hasil di `reports/rag_retrieval.md`.

**B. Generation evaluation:**

- Buat 40–60 pertanyaan: faktual, ambiguous, multi-hop, out-of-context, status berubah, data kosong.
- Metrik: factual accuracy (manual), faithfulness/groundedness, answer relevance, context precision/recall, refusal accuracy, latency, cost.
- Framework opsional: RAGAS (faithfulness, answer relevancy, context precision/recall) + review manual.
- **Bandingkan RAG vs non-RAG** (Gemini tanpa retrieval / full data dump) pada test set yang sama. Ini memenuhi syarat perbandingan minimal 2 konfigurasi dan menunjukkan nilai RAG.
- Simpan contoh jawaban + penilaian di `reports/rag_generation.md`.

**C. Regression:**

- Jalankan ulang evaluation setiap perubahan prompt/index/model.
- Simpan versi index + prompt + model.

#### 7.5.8 Indexing & refresh

- `build_index.py`: baca corpus → chunk → embed → upsert.
- Incremental: hash `doc_id + updated_at`; re-embed hanya dokumen berubah; hapus dokumen yang hilang.
- Trigger: manual saat development; nightly/on-demand saat demo; rebuild saat deploy.
- Versioning: `index_version`, `embedding_model`, `chunking_version`, `created_at`; tampilkan di `/health`.
- Validasi: jumlah dokumen, tidak ada PII, tidak ada data admin, harga/status terbaru.

#### 7.5.9 Deployment RAG

- **Chroma**: persistent volume; jika tidak tersedia, rebuild saat startup (corpus kecil).
- **FAISS**: simpan index file + metadata JSON; load saat startup.
- **pgvector**: tabel `rag_documents` + `embedding vector`; index HNSW/IVFFlat; query SQL.
- **Embedding lokal**: cache model di Docker image; query embedding <100 ms di CPU.
- **Gemini embedding**: cache query populer; monitor quota.
- **Memory**: MiniLM + Chroma ±300–600 MB; cek limit free tier.
- **Cold start**: preload index + model; keep-alive.
- **Security**: index hanya data publik; API key server-side; sanitasi retrieved text.

#### 7.5.10 Risiko RAG

| Risiko | Dampak | Mitigasi |
|---|---|---|
| Scope tidak disetujui | Pekerjaan tidak diakui | Ajukan revisi scope minggu 1; siapkan fallback structured retrieval |
| Corpus UMKM belum lengkap | Jawaban kosong/salah | Kunci data dari PIC minggu 1; fallback ke WhatsApp |
| Dataset Mamikos tercampur ke RAG | Chatbot menampilkan kamar pesaing | Pastikan Mamikos tidak diindeks; hanya untuk price model |
| Embedding model lemah untuk Bahasa Indonesia | Retrieval meleset | Bandingkan 2 model; hybrid BM25; reranker |
| Index basi | Jawaban status/harga salah | Refresh on change + `updated_at`; structured retrieval untuk fakta |
| Hallucination | Jawaban tidak faktual | Context-only prompt; post-check; refusal; evaluasi |
| Prompt injection dari deskripsi | Model keluar dari aturan | Sanitasi dokumen; perlakukan sebagai data; guardrail |
| Latency/cost | UX buruk | Cache; top-k kecil; model embedding lokal; monitoring |
| Deployment ephemeral | Index hilang | Persistent volume / rebuild startup / pgvector |
| Waktu habis | Main quest terbengkalai | Gate: RAG hanya setelah main quest stabil |

---

### 7.6 Chatbot End-to-End

**Alur:**

1. User mengirim pesan.
2. FastAPI memvalidasi input (panjang, rate limit, session).
3. Intent classifier memprediksi intent + confidence.
4. Jika out-of-context → refusal sopan.
5. Jika confidence rendah/ambigu → klarifikasi.
6. Jika keluhan → empati + arahkan ke WhatsApp (jika disepakati).
7. Jika pertanyaan faktual → retrieval (structured + vector).
8. Context builder menyusun fakta + FAQ + policy dengan citation.
9. Gemini menghasilkan jawaban berdasarkan konteks.
10. Post-check fakta; jika gagal → fallback.
11. Respons dikembalikan dengan `intent`, `confidence`, `sources`, `fallback`, `request_id`.

**Prototype data dummy:**

```bash
python3 ai/chatbot_dummy.py --ask "Ada kamar AC yang kosong?"
python3 ai/chatbot_dummy.py --use-gemini --ask "Harga kamar A1?"
```

Prototype membaca `data/dummy/*.json` lewat `ai/data_sources.py`, memakai rule-based intent untuk fallback lokal, punya fallback deterministik jika Gemini gagal, dan bisa diganti ke API/DB lewat `.env`. Layanan FastAPI nanti memakai Gemini untuk intent + generation.

**Sumber fakta:**

- Data kamar dari Supabase via Node backend (endpoint internal) atau cache JSON dengan `updated_at`.
- FAQ/policy dari PIC/Abhista.
- Hanya 20 kamar UMKM; dataset Mamikos tidak dipakai di chatbot.

**Yang tidak boleh dilakukan chatbot:**

- Mengarang harga/fasilitas/status.
- Menjanjikan booking/pembayaran.
- Membahas data penghuni/admin.
- Menampilkan kamar pesaing sebagai kamar UMKM.
- Memberi nasihat di luar topik kos.

---

### 7.7 Usulan Kontrak API (target freeze minggu 1; menunggu info Full-stack)

Base URL: `https://<ai-service>/api/v1`

Auth: `X-Internal-Key` (server-to-server) atau JWT dari backend. Frontend tidak memanggil FastAPI langsung (kecuali disepakati, dengan CORS allowlist).

#### Endpoint

| Method | Path | Fungsi |
|---|---|---|
| GET | `/health` | Status service, model version, index version, Gemini status |
| POST | `/chat` | Chatbot generatif + RAG |
| POST | `/classify-intent` | Klasifikasi intent |
| POST | `/predict-price` | Prediksi harga (jika dibuat) |
| GET | `/docs` | Swagger UI |
| GET | `/openapi.json` | OpenAPI schema |

#### `POST /chat`

Request:

```json
{
  "session_id": "uuid",
  "message": "Ada kamar AC yang kosong?",
  "history": [
    {"role": "user", "content": "Halo"},
    {"role": "assistant", "content": "Halo, ada yang bisa dibantu?"}
  ],
  "context": {
    "room_code": "A1"
  }
}
```

Response:

```json
{
  "reply": "Ada, Kamar A1 (AC) sedang tersedia dengan harga Rp600.000/bulan.",
  "intent": "tanya_ketersediaan",
  "confidence": 0.93,
  "fallback": false,
  "sources": [
    {"type": "room", "id": "A1", "updated_at": "2026-11-13"}
  ],
  "request_id": "uuid"
}
```

#### `POST /classify-intent`

Request:

```json
{"text": "Harga kamar AC berapa?"}
```

Response:

```json
{
  "intent": "tanya_harga",
  "confidence": 0.95,
  "top_k": [
    {"intent": "tanya_harga", "score": 0.95},
    {"intent": "tanya_fasilitas", "score": 0.03}
  ],
  "request_id": "uuid"
}
```

#### `POST /predict-price`

Request:

```json
{
  "subdistrict": "Sukolilo",
  "gender": "putri",
  "kost_type": "Tipe A",
  "size_m2": 9.0,
  "facilities": ["AC", "Kasur", "WiFi", "K. Mandi Dalam"],
  "building_year": 2018
}
```

Response:

```json
{
  "predicted_price": 1550000,
  "currency": "IDR",
  "range": {"low": 1300000, "high": 1800000},
  "model_version": "price-rf-v1",
  "disclaimer": "Estimasi harga pasar, bukan harga resmi Kost Umik Susi.",
  "request_id": "uuid"
}
```

#### Error envelope

```json
{
  "error": {
    "code": "INVALID_INPUT",
    "message": "Pesan tidak boleh kosong.",
    "details": []
  },
  "request_id": "uuid"
}
```

| HTTP | Code | Kapan |
|---|---|---|
| 400 | `INVALID_INPUT` | Input tidak valid (kosong, terlalu panjang) |
| 401 | `UNAUTHORIZED` | API key/JWT tidak valid |
| 404 | `NOT_FOUND` | Resource tidak ditemukan |
| 422 | `VALIDATION_ERROR` | Schema tidak sesuai |
| 429 | `RATE_LIMITED` / `QUOTA_EXCEEDED` | Terlalu banyak request / kuota Gemini habis |
| 500 | `INTERNAL_ERROR` | Bug server |
| 503 | `AI_UNAVAILABLE` | Gemini/embedding tidak tersedia |
| 504 | `AI_TIMEOUT` | Timeout ke Gemini |

#### Non-fungsional

- Timeout: Gemini 10 s; FastAPI 15 s; Node 20 s; retry 1x dengan backoff.
- Rate limit: mis. 10 chat/menit per session; 30 klasifikasi/menit per IP.
- Logging: `request_id`, latency, intent, fallback, model version; **tanpa isi pesan/PII**.
- Versioning: `/v1`; `model_version`/`index_version` di respons `/health`.
- Swagger: contoh request/response lengkap; bisa dicoba langsung.

---

### 7.8 Matriks Perbandingan Model (syarat TECH-CHECKLIST)

| Task | Config A | Config B | Config C | Metrik utama | Split |
|---|---|---|---|---|---|
| **Prediksi harga (utama)** | Ridge/Linear | Random Forest | XGBoost/LightGBM | R², MAE, RMSE, MAPE | GroupKFold by subdistrict |
| Clustering (opsional) | K-Prototypes | K-Means (one-hot) | K-Modes / K-Means+SVD | Silhouette, DBI, CH | 20 kamar + stability check |
| Intent | Gemini zero-shot (`gemini-4-hydrogen`) | Gemini few-shot | Gemini 4 Carbon / varian lain / local baseline (opsional) | Accuracy, macro-F1, confusion matrix | Grouped paraphrase split |
| RAG retrieval | Gemini embedding | Local multilingual embedding | Hybrid + reranker | Recall@k, MRR, nDCG@k, precision@k | Query test set |
| Chatbot | Zero-shot prompt | Few-shot + guardrails | RAG vs non-RAG | Factual accuracy, groundedness, refusal accuracy, latency | Golden set |

**Aturan:** setiap perbandingan memakai dataset, split, dan metrik yang sama; tulis parameter dan alasan pemilihan di README/laporan.

---

### 7.9 Keputusan Fitur Tambahan & Side Quest

| Fitur / side quest | Nilai | Biaya | Keputusan |
|---|---|---|---|
| **Prediksi harga (model utama)** | **Tinggi** — model terlatih + output 20 kamar | Medium | **Kerjakan sebagai fokus utama (revisi scope)** |
| **RAG vector DB** | **Tinggi** — grounding, update mudah, evaluasi terukur | **Medium** — embedding, index, evaluasi | **Kerjakan — disetujui; corpus 20 kamar UMKM + FAQ/policy + data pertanyaan** |
| Klasifikasi intent 8 kelas | Tinggi — wajib | Medium | Kerjakan (main) |
| Prompt template + few-shot | Tinggi | Rendah | Kerjakan (main) |
| Uji 10+ pertanyaan out-of-context | Tinggi | Rendah | Kerjakan (main) |
| Kontrak API + error handling + Swagger | Tinggi | Rendah | Kerjakan (main) |
| Class balance + hyperparameter tuning + held-out test | Tinggi | Rendah | Kerjakan (main) |
| **Clustering / segmentasi** | Medium — pendukung interpretasi | Medium | **Opsional**; laporan/notebook, bukan fitur user-facing |
| **Kamar paling diminati** | Medium — fitur tim | Medium | **Skip untuk Andi**; PIC Darren/PIC UMKM |
| Model sentimen | Rendah untuk MVP; **data tidak ada** (tanpa teks ulasan) | Tinggi (butuh dataset baru) | **Skip** kecuali ada data baru |
| Hosting LLM lokal | Nilai tambah | Sangat tinggi (GPU/hosting) | **Skip** untuk 4 minggu |
| WhatsApp Cloud API | Tinggi untuk UMKM | Medium–tinggi (verifikasi, kuota) | **Skip**; tombol WhatsApp cukup |
| Telegram integration | Medium | Rendah–medium | Opsional jika waktu |
| Tampilkan model tambahan di dashboard | Medium | Rendah | Opsional; bisa tampilkan harga/clustering |

**Aturan:** side quest tidak boleh mengorbankan main quest. Jika waktu habis, tunda clustering/side quest lain; **prediksi harga tetap prioritas** karena menjadi model utama (revisi scope).

---

### 7.10 Pemetaan TECH-CHECKLIST ke Rencana Andi

#### Main Quest (wajib)

| Item checklist | Rencana Andi | Bukti |
|---|---|---|
| Menjelaskan masalah di README | Tulis bagian problem, pengguna, dan batasan model | README |
| Membangun model AI sesuai data DS | **Prediksi harga** training Mamikos → inference 20 kamar (model utama); intent via Gemini; clustering opsional. | Notebook, artifact, laporan |
| Preprocessing sebelum model | Pipeline `preprocess.py` + prompt/eval preprocessing + dokumentasi | Kode + README |
| Mencantumkan sumber data/library/API | Attribution Mamikos (price only), Gemini, scikit-learn, dll. | README |
| Fitur generatif dengan API proprietary | Chatbot Gemini + retrieval/guardrails | Kode + bukti uji |
| Bandingkan minimal 2 model/config | Tabel model harga (Ridge/RF/XGBoost), intent (Gemini configs), RAG | Laporan + README |
| REST API FastAPI online | `/chat`, `/classify-intent`, `/predict-price` | URL + Swagger |

#### Side Quest (nilai tambah)

| Item | Status rencana |
|---|---|
| Cek keseimbangan kelas + penanganan | Ya — untuk evaluasi intent; imbalance ditangani lewat few-shot + macro-F1 |
| Augmentasi/hyperparameter tuning | Ya — prompt tuning (temperature/few-shot/model) + hyperparameter harga/clustering |
| Uji holdout dengan metrik sesuai | Ya — macro-F1, R²/MAE, Recall@k |
| Model tambahan (sentimen) | Tidak — data tidak tersedia |
| Tampilkan model tambahan di web/dashboard | Opsional — clustering/harga |
| RAG (generation + embedding + vector DB) | **Ya — disetujui; corpus 20 kamar UMKM + FAQ/policy + data pertanyaan** |
| Intent classifier ≥4 intent | Ya — 8 intent via Gemini |
| Routing berdasarkan intent | Ya — RAG/FAQ, klarifikasi, eskalasi, refusal |
| Prompt terstruktur + few-shot | Ya |
| Menolak pertanyaan di luar konteks | Ya + uji ≥10 |
| Uji chatbot ≥10 out-of-context di README | Ya |
| Kontrak API dengan Full-stack | Ya — target minggu 1; info belum tersedia, jadwalkan meeting |
| Handling invalid input & AI failure | Ya — error envelope, timeout, fallback |
| Integrasi Telegram/WhatsApp Cloud API | Tidak — di luar scope Project Plan |
| Dokumentasi API (Swagger/OpenAPI) | Ya |

---

## 8. Timeline 4 Minggu dari Sisi Andi

| Minggu | Fokus Andi | Output | Gate |
|---|---|---|---|
| **1** | Alignment, kontrak API, environment, dummy data, data source config, taxonomy intent, uji Gemini, RAG decision | API contract draft, dummy 20 kamar + FAQ/policy, README skeleton, RAG decision | **Gate 0**: kontrak API draft/blocker; data dummy & split jelas; RAG disetujui |
| **2** | Preprocessing, **prediksi harga v1 (training Mamikos → inference 20 kamar)**, intent Gemini prompt v1, RAG index v1, chatbot prompt v1, FastAPI skeleton | Model harga v1 + tabel prediksi 20 kamar, prompt intent v1, index + retrieval test, endpoint health | **Gate 1** (data siap), **Gate 3** (harga ≥2 model + metrik), **Gate 4** (intent v1 terukur) |
| **3** | Finalisasi model harga, intent, chatbot + RAG + guardrails, deploy FastAPI, integrasi Node, E2E test | Chatbot online, endpoint terintegrasi, laporan uji, model harga final | **Gate 5** (RAG index 20 kamar), **Gate 6** (chatbot), **Gate 7** (serving online) |
| **4** | Clustering opsional, dokumentasi, laporan, demo PIC, perbaikan, handover | README lengkap, semua laporan, bukti uji, paket serah terima | **Gate 2** (clustering opsional), **Gate 8** (dokumentasi), final review |

**Catatan:** Project Plan menargetkan alur wajib stabil akhir minggu 3. Chatbot generatif termasuk wajib, jadi integrasinya harus selesai minggu 3. Prediksi harga adalah **model utama**; RAG disetujui dengan corpus 20 kamar; clustering hanya pendukung/opsional.

---

## 9. Risiko dan Mitigasi (Fokus GenAI)

| Risiko | Dampak | Mitigasi | PIC |
|---|---|---|---|
| Persepsi legal dataset Mamikos | Pekerjaan bisa tidak diakui | Sudah disetujui untuk **training prediksi harga**; dokumentasikan penggunaan, atribusi, jangan republikasi; tidak dipakai di RAG | Andi + Azim |
| Project Plan menandai prediksi harga sebagai "tambahan" | Scope dianggap tidak sesuai | Catat revisi scope: harga menjadi model utama Andi; tunjukkan kontribusinya ke use case | Andi + Azim |
| Dummy data bukan data asli | Jawaban chatbot/prediksi tidak valid untuk klaim bisnis | Labeli dummy; jangan klaim akurasi 20 kamar; ganti via `ROOMS_PATH`/`ROOMS_SOURCE` saat data asli siap | Andi + Bondan |
| Corpus RAG 20 kamar belum lengkap | Jawaban kosong/salah | Dummy sudah tersedia; kunci data asli dari PIC minggu 1; fallback structured retrieval | Andi + Bondan |
| Intent Gemini tidak memenuhi syarat "model terlatih" TECH-CHECKLIST | Main quest dianggap kurang | **Prediksi harga (Mamikos) menjadi bukti model terlatih**; local baseline opsional | Andi + Azim |
| R² < 0,80 | Target model utama tidak tercapai | Laporkan aktual; jelaskan keterbatasan; jangan klaim lulus; fokus ke kualitas model | Andi |
| Dataset intent kecil/imbalanced/leakage | Metrik tidak valid | Group parafrasa, few-shot seimbang, macro-F1, labeling guideline, second reviewer | Andi + Abhista |
| Gemini quota/timeout | Chatbot gagal | Fallback FAQ, retry, monitor, API key cadangan, pesan jelas | Andi |
| Halusinasi chatbot | Informasi salah | Context-only prompt, post-check, refusal, evaluasi golden set | Andi |
| Index RAG basi | Harga/status salah | Refresh on change, `updated_at`, structured retrieval untuk fakta | Andi + Fawwaz |
| Kontrak API belum tersedia/berubah | Integrasi rusak | Jadwalkan meeting minggu 1; pakai draft 7.7; versioning; contract test; sync mingguan | Andi + Full-stack |
| Deployment cold start | UX buruk | Keep-alive, min instance, preload model/index | Andi + Azim |
| Scope creep side quest | Main quest terbengkalai | Gate side quest; main quest dulu; approval tertulis | Andi + Azim |
| Hanya satu AI engineer | Bottleneck | Timebox, reuse library, minta data prep ke DS, jangan over-engineer | Andi |
| Data pribadi/secret bocor | Pelanggaran | No PII di index/log/prompt; `.env`; review before commit | Andi |

---

## 10. Definition of Done & Bukti

### 10.1 Per deliverable

- **Prediksi harga (utama)**: pipeline + artifact, split group/spatial, R²/MAE/RMSE/MAPE, residual/importance, model card, tabel prediksi 20 kamar, endpoint, disclaimer.
- **Clustering (opsional)**: notebook/script reproducible, ≥2 config, tabel Silhouette/DBI/CH, profil cluster, alasan pemilihan, keterbatasan.
- **Intent**: dataset card, split anti-leakage, ≥2 config Gemini (zero-shot vs few-shot/model variant), accuracy/precision/recall/macro-F1/confusion matrix, confidence JSON, prompt config, endpoint.
- **RAG**: corpus 20 kamar UMKM + FAQ/policy + data pertanyaan, index version, retrieval test set + Recall@k/MRR/nDCG, RAG vs non-RAG comparison, arsitektur, refresh procedure.
- **Chatbot**: prompt + few-shot + guardrails, fallback, uji ≥10 out-of-context + faktual + ambigu + failure, tabel hasil, bukti chat.
- **FastAPI**: semua endpoint, Pydantic, error codes, auth, CORS, rate limit, Swagger, deployment URL, integration test.
- **Dokumentasi**: README (problem, sumber data, preprocessing, perbandingan, cara run), laporan, API docs, test notes.

### 10.2 Bukti yang harus dikumpulkan

- Link/URL endpoint + Swagger.
- Screenshot chat (in-context, out-of-context, fallback).
- Tabel metrik aktual (bukan perkiraan).
- Notebook/script + commit hash.
- Test notes: fitur, versi, device, data, langkah, expected, actual, status, bukti, PIC, retest.
- Catatan demo PIC + feedback.
- Pastikan tidak ada API key, password, atau data pribadi di repo/laporan.

---

## 11. Diskusi & Status Keputusan

> Semua pertanyaan open dipusatkan di sini. `CHECKLIST-GENAI.md` hanya menunjuk ke bagian ini agar tidak ada duplikasi.
> Keputusan di bawah sudah disesuaikan dengan arahan Andi dan rekomendasi teknis.

### Keputusan final

| No | Topik | Keputusan | Status |
|---|---|---|---|
| 1 | Kontrak API | Envelope `success/data/error/meta`; AI lewat Node; API key server-to-server; Gemini 10 s / FastAPI 15 s / Node 20 s; error code di 7.7 | **Disetujui**; detail endpoint menunggu Full-stack |
| 2 | Chat history | Node backend menyimpan history; FastAPI stateless; retensi 24 jam; log tanpa PII | **Disetujui** |
| 3 | Sumber fakta kamar | Dummy 20 kamar (4 AC) dulu; ganti via `ROOMS_PATH`/`ROOMS_SOURCE` tanpa ubah kode | **Disetujui**; dummy tersedia |
| 4 | Vector DB + embedding | ChromaDB untuk MVP; pgvector jika Full-stack setuju; bandingkan Gemini vs lokal di retrieval test | **Disetujui sebagai default**; final setelah evaluasi |
| 5 | FAQ/policy | Dummy general dulu; jawaban asli dari PIC via Azim; Abhista variasi pertanyaan; Andi format | **Disetujui**; dummy tersedia |
| 6 | Taksonomi intent | 8 kelas: harga, fasilitas, ketersediaan, lokasi, aturan, keluhan, sapaan, di luar konteks; 40–80 contoh/kelas | **Disetujui**; dummy 40 contoh |
| 7 | Gemini | `gemini-4-hydrogen` default; API key Google AI Studio di `.env`; jangan commit | **Disetujui** |
| 8 | Clustering & harga | Prediksi harga menjadi **model utama** (training Mamikos → inference 20 kamar); clustering hanya pendukung/opsional | **Disetujui (revisi scope)** |
| 9 | Clustering output | Laporan/notebook; Silhouette/DBI/CH; dashboard opsional | **Disetujui** |
| 10 | Price model | R² > 0,80 target; laporkan aktual; jangan pakai popularitas (leakage/bias); MAE/RMSE/MAPE | **Disetujui** |
| 11 | Kamar paling diminati | **Skip untuk Andi**; fitur tim (Darren/PIC) | **Disetujui** |
| 12 | Data readiness | Dummy sekarang; data asli 20 kamar (4 AC) dari PIC via Azim/Bondan; data dictionary dari DS | **Disetujui**; dummy tersedia |
| 13 | Sentimen | Tidak ada teks ulasan; skip side quest sentimen | **Disetujui** |
| 14 | Tampilan RAG/price | RAG di chatbot; price endpoint + UI opsional; clustering laporan | **Disetujui** |
| 15 | Proses & demo | Review Senin/Kamis 30 menit; Azim owner README; test notes format; demo minggu 4 | **Disetujui** |

### Open items (perlu konfirmasi tim/mentor)

| No | Item | Kenapa perlu | Tindakan |
|---|---|---|---|
| 1 | Detail kontrak API | Full-stack belum memberikan info final | Meeting minggu 1; bawa draft 7.7; tulis `API-CONTRACT.md` |
| 2 | Scope approval | Project Plan menandai harga "tambahan"; clustering "wajib" | Catat revisi scope; minta persetujuan Azim/mentor/PIC |
| 3 | Data asli 20 kamar + FAQ/policy | Saat ini dummy | Minta PIC via Azim/Bondan; ganti path/env saat siap |
| 4 | Vector DB/embedding final | Default Chroma + perbandingan | Putuskan setelah retrieval test |

---

## 12. Catatan Penutup

- Prioritaskan **prediksi harga (model utama)**, chatbot generatif, klasifikasi intent, FastAPI online, dan README.
- **RAG disetujui** dengan corpus 20 kamar UMKM + FAQ/policy + data pertanyaan; jangan mengorbankan main quest.
- **Intent memakai Gemini API** (Google AI Studio, `gemini-4-hydrogen`); API key di `.env`.
- **Prediksi harga** adalah model utama (revisi scope): training Mamikos, inference ke 20 kamar; target R² > 0,80, laporkan aktual.
- **Clustering hanya pendukung/opsional**; laporan/notebook, bukan fitur user-facing.
- **Data dummy** 20 kamar (4 AC) + FAQ/policy; ganti sumber lewat env tanpa ubah kode.
- **Data Mamikos hanya untuk training prediksi harga**; bukan untuk chatbot/RAG, dan bukan data UMKM.
- Semua klaim di README harus punya bukti: metrik aktual, notebook, endpoint, screenshot, test notes.
