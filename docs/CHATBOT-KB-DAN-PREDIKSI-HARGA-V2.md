# Dokumentasi Chatbot Knowledge Base & Prediksi Harga Kos v2

Dokumen ini merangkum arsitektur terbaru **Chatbot Knowledge Base** (static + fallback + dynamic-ready) dan **Model Prediksi Harga Pasar v2 (`price-ensemble-v2`, 102 fitur)** pada `kost-umik-susi-ai`.

---

## 1. Chatbot Knowledge Base (Static, Fallback, & Dynamic-Ready)

### 1.1 Sumber Data Terkurasi
Seluruh pengetahuan statis diekstrak dan dinormalisasi dari sumber terverifikasi proyek:
- **Wawancara pengelola** (24 Nov 2026 & Des 2026, termasuk konfirmasi listrik 8 Des 2026)
- **FAQ publik terverifikasi** (`faq-public-2026-12-04.json`, 17 entri + 4 entri kurasi tambahan)
- **Potret profil kost** (`kost-profile-snapshot-2026-12-07.csv`)
- **Agregat analisis pasar Surabaya** (`bq1`–`bq4` & `posisi-harga-kost.csv`, tanpa baris listing mentah dan tanpa nama platform eksternal)

### 1.2 Struktur Modular (`data/knowledge/` & `ai/src/knowledge/loader.py`)
| Berkas | Lapisan | Isi Utama |
|---|---|---|
| `data/knowledge/property_profile.json` | Static | Profil terverifikasi Kost Umik Susi: kost putra, Kec. Rungkut Kota Surabaya (sekitar UPN Veteran), rumah depan/belakang, fasilitas umum & bersama, listrik, jadwal survei. |
| `data/knowledge/static_faq.json` | Static | 21 FAQ terverifikasi (jenis kost, sekamar berdua, tanpa jam malam, tamu laki-laki/perempuan, merokok, hewan kecuali anjing, survei 08.00–12.00, akses mobil, tanpa DP/deposit, harga pas, tanpa jaminan identitas, Wi-Fi, CCTV, listrik & biaya tambahan alat watt tinggi seperti setrika, pertimbangan memilih kost, kebijakan privasi). |
| `data/knowledge/market_insights.json` | Static | 4 dokumen wawasan pasar Surabaya (kisaran harga Rungkut, faktor penentu harga, fasilitas umum pasar, cakupan 31 kecamatan & 8 kampus) dengan disclaimer *bukan tarif resmi Kost Umik Susi*. |
| `data/knowledge/fallback_guidance.json` | Fallback | Template respons terstruktur untuk 7 skenario: `dynamic_availability_unavailable`, `dynamic_price_unavailable`, `insufficient_knowledge`, `out_of_scope`, `privacy_refusal`, `clarification`, dan `complaint`. |

### 1.3 Mekanisme Fallback, Privasi, & Kesiapan Dynamic DB
- **Corpus & Index RAG:** Total **88 dokumen** (`26` dokumen static KB baru + `62` dokumen lama), `0` temuan PII, `0` kebocoran platform eksternal, diindeks dengan FAISS (`IndexFlatIP`) + BM25.
- **Anti-fabrikasi data dinamis:** `DynamicKnowledgeAdapter` (`ai/src/knowledge/loader.py`) berstatus `dynamic_db_connected = False` selama `ROOMS_SOURCE != "api"`. Pertanyaan ketersediaan kamar *real-time* (tanpa kode kamar spesifik) tidak menggunakan data dummy sebagai ketersediaan aktual, melainkan mengarahkan ke WhatsApp pengelola (`0813-1089-2977`).
- **Guard privasi:** Permintaan nomor rekening, bukti pembayaran, atau data pribadi penghuni/pengelola langsung ditolak (`privacy_guard`) tanpa memanggil LLM.
- **Integrasi masa depan:** Saat backend PostgreSQL (`kost-umik-be`) siap, cukup set `ROOMS_SOURCE=api` dan `ROOMS_API_URL` tanpa merombak pipeline static KB.

---

## 2. Prediksi Harga Kos v2 (`price-ensemble-v2`)

### 2.1 Hasil Retraining & Perbandingan v1 vs v2
Pelatihan menggunakan dataset bersih pasar Surabaya (`data/kos_surabaya_clean_v2.parquet`, **9.371 baris valid / 8.462 grup properti**) dengan split anti-leakage `GroupShuffleSplit` (80/20 per `property_group`, `0` overlap) dan seleksi model murni berdasarkan 5-fold `GroupKFold` CV RMSE log.

| Metrik (Holdout Test, `n = 1.893`) | Model v1 (`price-hgb-v1`, 92 fitur) | Model v2 (`price-ensemble-v2`, 102 fitur) | Perubahan |
|---|---:|---:|---|
| **Model Terpilih** | `HistGradientBoosting` | **`VotingEnsemble`** (`2×HGB + ExtraTrees + RF`, bobot `3:2:2:1`) | Menang di CV |
| **CV RMSE (log)** | `0.2347` | **`0.2317`** | Membaik |
| **Holdout R² (Rupiah)** | `0.7390` | **`0.7448`** | **+0.0058** |
| **Holdout R² (log)** | `0.784` | **`0.7920`** | Mendekati `0.80` |
| **MAE** | Rp 180.574 | **Rp 175.094** | Turun Rp 5.480/bln |
| **RMSE** | Rp 285.729 | **Rp 282.522** | Turun Rp 3.207/bln |
| **MAPE** | `16.42%` | **`15.96%`** | Tembus < 16% |
| **Median AE** | Rp 117.327 | **Rp 114.969** | Turun Rp 2.358/bln |

> **Catatan jujur tentang `R² > 0.80`:** Target `R² > 0.80` pada skala Rupiah asli belum tercapai karena noise alami harga iklan (kualitas interior/renovasi, kebersihan, dan subjektivitas pemilik tidak tercatat di tabel, serta ~48,9% iklan berlabel listrik `tidak_diketahui`).

### 2.2 Pengaruh Status Listrik (`electricity_included`)
Fitur `electricity_included` (`termasuk`, `tidak`, `tidak_diketahui`) kini aktif end-to-end di model, API, dan UI.

**Pola pada dataset (9.371 baris valid):**
| Tipe Kamar | Status Listrik | Jumlah Data | Median Harga Pasar |
|---|---|---:|---:|
| **Ber-AC** | **Termasuk harga sewa** | 660 | **Rp 1.585.000** |
| **Ber-AC** | **Bayar sendiri (`tidak`)** | 937 | **Rp 1.400.000** *(lebih murah Rp 185 rb)* |
| **Ber-AC** | Tidak diketahui | 2.671 | Rp 1.500.000 |
| **Non-AC** | Termasuk harga sewa | 2.560 | Rp 700.000 |
| **Non-AC** | Bayar sendiri (`tidak`) | 632 | Rp 750.000 |
| **Non-AC** | Tidak diketahui | 1.911 | Rp 700.000 |

**Uji sensitivitas model `price-ensemble-v2`** *(ceteris paribus: Rungkut, 12 m², putra, Kasur + Lemari + Wi-Fi + KM Dalam)*:
- **Kamar ber-AC:** Listrik **termasuk** → **Rp 1.190.788** vs **bayar sendiri (`tidak`)** → **Rp 1.129.205** *(lebih murah ~Rp 61.583/bulan)*.
- **Kamar Non-AC:** Listrik **termasuk** → **Rp 725.796** vs **bayar sendiri (`tidak`)** → **Rp 723.289** *(selisih tipis ~Rp 2.507/bulan karena beban listrik tanpa AC kecil)*.

### 2.3 Cakupan 102 Fitur & Dropdown Wilayah
- **Wilayah bertingkat (`GET /api/v1/price-options`):**
  - **Provinsi:** `Jawa Timur` (default)
  - **Kota/Kabupaten:** `Kota Surabaya` (default)
  - **Kecamatan:** **31 kecamatan valid** dari dataset training dengan **default `Rungkut`** (sesuai lokasi aktual Kost Umik Susi). Mengubah kecamatan otomatis menyinkronkan koordinat median (`latitude`, `longitude`), `dist_city_center_km`, `nearest_campus` (8 kampus Surabaya, default `UPN_Veteran`), dan `dist_nearest_campus_km`.
  - **Keterbatasan wilayah:** Tingkat **Kelurahan/Desa** belum tersedia di database maupun dataset training sehingga tidak dibuat daftar fiktif.
- **Kategori Input pada `POST /api/v1/predict-price`:**
  1. Wilayah & kampus (`province`, `city`, `subdistrict`, `nearest_campus`, `dist_nearest_campus_km`)
  2. Karakteristik kamar & bangunan (`gender_label`, `kost_type_bucket`, `electricity_included`, `length_m`, `width_m`, `size_m2`, `building_year`)
  3. **77 fitur biner fasilitas (`facility_flags`):** 23 kamar (`fac_room_*`), 10 kamar mandi (`fac_bath_*`, KM Dalam vs KM Luar kondisional), 3 parkir (`fac_park_*`), 33 bersama (`fac_share_*`), dan 8 lingkungan sekitar (`fac_near_*` + `near_facility_count`).
  4. **Validasi & backward compatibility:** Kunci tidak dikenal/leakage pada `facility_flags` ditolak (`400 INVALID_INPUT`); payload lama (`facilities: list[str]`) tetap didukung penuh.
