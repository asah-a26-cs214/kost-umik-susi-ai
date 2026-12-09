---
title: Kost Umik Susi AI
emoji: 🏠
colorFrom: amber
colorTo: green
sdk: docker
app_port: 7860
pinned: false
---

# Kost Umik Susi AI

Repository AI berada di subfolder monorepo `kost-umik-susi-ai`. Jalankan perintah dari folder ini.

Katalog online uji coba lokal dan layanan AI untuk 20 kamar **Kost Umik Susi**, Surabaya — proyek capstone **ASAH 2026** Tim **A26-CS214**.

> [!NOTE]
> Status: demo lokal. Layanan belum di-deploy ke URL publik. Gemini opsional: tabel evaluasi di dokumen ini berasal dari run tanpa API key, sedangkan smoke test lokal dengan key sudah lolos. Evaluasi penuh Gemini belum dijalankan ulang.

---

## Table of Contents

- [1. Project Overview](#1-project-overview)
  - [Hubungan Antar-Project (Cross-Project Relationship)](#hubungan-antar-project-cross-project-relationship)
- [2. Key Features](#2-key-features)
- [3. Technology Stack](#3-technology-stack)
- [4. System Architecture](#4-system-architecture)
- [5. Project Directory Structure](#5-project-directory-structure)
- [6. Module & Feature Mapping](#6-module--feature-mapping)
- [7. Application Workflow](#7-application-workflow)
- [8. API Documentation](#8-api-documentation)
- [9. Data, Isolasi Etika & Artifacts](#9-data-isolasi-etika--artifacts)
- [10. Configuration & Environment](#10-configuration--environment)
- [11. Installation & Setup](#11-installation--setup)
- [12. Running & Testing](#12-running--testing)
- [13. Important Files & Entry Points](#13-important-files--entry-points)
- [14. Evaluasi Model, Benchmark & Known Limitations](#14-evaluasi-model-benchmark--known-limitations)
- [15. Dokumentasi Tambahan & Tim](#15-dokumentasi-tambahan--tim)

---

## 1. Project Overview

- **Nama Layanan:** `Kost Umik Susi AI Service` (FastAPI `1.0.0`; paket npm UI/E2E: `kost-umik-susi-ai`)
- **Masalah yang Diselesaikan:** Calon penghuni sering harus bertanya berulang tentang harga, fasilitas, status kamar, lokasi, dan aturan kos, sementara pengelola belum memiliki pembanding harga pasar yang cepat.
- **Ruang Lingkup Solusi:**
  1. Katalog 20 kamar yang dapat difilter dan dilihat statusnya melalui UI uji coba terintegrasi.
  2. Chatbot bahasa Indonesia berbasis Hybrid RAG + guardrails yang menjawab dari data kamar, FAQ, dan aturan kos, menolak pertanyaan di luar konteks, dan mengarahkan keluhan ke WhatsApp pengelola (`0813-1089-2977`).
  3. Estimasi harga pasar bulanan per kamar sebagai pembanding internal (bukan harga resmi UMKM) dan segmentasi profil kamar.
- **Yang Tidak Diklaim:**
  - Chatbot tidak melakukan booking atau pembayaran.
  - Harga prediksi bukan harga resmi dan bukan jaminan sewa.
  - Clustering bukan ukuran "kamar paling diminati".
  - Data 20 kamar, 22 FAQ, 16 policy, dan 196 contoh intent saat ini masih **dummy** (`is_dummy: true`), bukan data produksi.

### Hubungan Antar-Project (Cross-Project Relationship)

| Project | Peran | Hubungan dengan `kost-umik-susi-ai` |
|---|---|---|
| [`../kost-umik-be/`](../kost-umik-be/) | Backend REST API (Express 5 + PostgreSQL) | Dirancang sebagai perantara menuju layanan FastAPI ini (`X-Internal-Key` opsional & `ROOMS_SOURCE=api` via `ROOMS_API_URL`). **Catatan ketidakcocokan kontrak:** `kost-umik-be` memanggil `POST {FASTAPI_URL}/chat` dengan `{ message, rooms, property }` dan mengharapkan `{ answer }`, sedangkan service ini mengekspos `POST /api/v1/chat` dengan envelope `{ success, data: { reply, ... }, error, meta }`. Integrasi *live* belum dijalankan. |
| [`../kost-umik-susi-fe/`](../kost-umik-susi-fe/) | Frontend SPA publik & admin (React 19 + Vite 8) | Belum memanggil endpoint AI secara langsung maupun menampilkan widget chatbot. |
| [`../asah-capstone-kost/`](../asah-capstone-kost/) | Implementasi referensi terpadu (Next.js + Firestore + Vertex AI) | **Independen** — berjalan terpisah dan tidak memanggil layanan ini. |

---

## 2. Key Features

| Komponen | Peran | Metode / Model Aktif | Versi Artefak |
|---|---|---|---|
| **Prediksi Harga Pasar** | Estimasi harga pasar bulanan + interval P10–P90 | HistGradientBoosting pada 92 fitur kanonik | `price-hgb-v1` |
| **Klasifikasi Intent** | Menentukan alur jawaban dari 8 kelas intent | TF-IDF + Calibrated LinearSVC (fallback lokal) + mode Gemini opsional | `intent-tfidf-linearsvc-v1` |
| **Hybrid RAG** | Mengambil dokumen relevan dari 62 dokumen UMKM | FAISS (`IndexFlatIP`) + TF-IDF SVD (dim 61) + BM25 + metadata boost | `rag-index-v1-7f8ca5ef93ee` |
| **Chatbot & Guardrails** | Menjawab dengan sitasi `[S1]`/`[S2]`, anti-halusinasi & OOC | Orkestrasi intent, retrieval, Gemini opsional, post-check, fallback deterministik | `1.0.0` |
| **Clustering 20 Kamar** | Segmentasi profil internal (10 fitur tanpa harga) | Agglomerative Ward (`k=4`, stage-gate stability) | `cluster-d-k4-v1` |
| **Integrated Web UI** | 4 tab interaktif + streaming SSE & diagnostik | Jinja2 + Tailwind CSS v4 + vanilla ES modules | — |
| **Mamikos Scraper** | Pengumpulan & normalisasi 9.501 listing Surabaya | Python stdlib only (`fetch_urls`, `scrape_details`, `build_dataset`) | — |

---

## 3. Technology Stack

| Kategori | Paket / Tools | Sumber Manifest |
|---|---|---|
| **Runtime & Web Serving** | Python `3.13`, `fastapi>=0.115.0`, `uvicorn[standard]>=0.30.0`, `pydantic>=2.0.0`, `jinja2>=3.1.0`, `python-dotenv>=1.0.0` | [ai/requirements.txt](ai/requirements.txt) |
| **LLM Opsional** | `google-genai>=1.0.0` *(belum aktif tanpa `GEMINI_API_KEY`)* | [ai/requirements.txt](ai/requirements.txt) |
| **Data & ML** | `pandas>=2.0.0`, `pyarrow>=14.0.0`, `numpy>=1.26.0`, `scikit-learn>=1.4.0`, `joblib>=1.3.0`, `kmodes>=0.12.0`, `matplotlib>=3.7.0` | [ai/requirements-ml.txt](ai/requirements-ml.txt) |
| **RAG & Retrieval** | `faiss-cpu>=1.8.0`, `rank-bm25>=0.2.2`, `sentence-transformers>=3.0.0` | [ai/requirements-ml.txt](ai/requirements-ml.txt) |
| **Testing & UI Build** | `pytest>=8.0.0`, `httpx>=0.27.0`, `tailwindcss@^4.3.5`, `@tailwindcss/cli@^4.3.5`, `playwright@^1.65.1` (Node.js `24`) | [ai/requirements.txt](ai/requirements.txt), [package.json](package.json) |

---

## 4. System Architecture

```mermaid
flowchart TD
  S1["Stage 1: Scraper Mamikos (scraper/) -> data/surabaya_kos.csv"] --> S2["Stage 2: Preprocess & Validate (ai/src/data/) -> kos_surabaya_clean_v2.parquet"]
  S2 --> S3A["Stage 3A: Price Training (ai/src/regression/) -> price_model.joblib"]
  Dummy["Data UMKM Dummy (data/dummy/*.json)"] --> S3B["Stage 3B: RAG Corpus & FAISS (ai/src/rag/) -> ai/indexes/faiss/"]
  Dummy --> S3C["Stage 3C: Clustering & Intent (ai/src/clustering/, ai/src/intent/) -> ai/models/"]
  S3A --> API["Stage 4: FastAPI Serving (ai/src/serving/main.py)"]
  S3B --> API
  S3C --> API
  API -->|"GET / & /ui/static/*"| UI["Jinja2 + Tailwind v4 UI (4 Tab)"]
  API -->|"POST /api/v1/chat & /stream"| Orch["ChatOrchestrator -> Guardrails -> Intent -> Hybrid RAG -> Optional Gemini -> Post-Check / Fallback"]
```

Seluruh respons JSON memakai envelope seragam ([ai/src/serving/envelope.py](ai/src/serving/envelope.py)):

```json
{
  "success": true,
  "data": {},
  "error": null,
  "meta": {"request_id": "req_...", "timestamp": "...", "latency_ms": 1.2}
}
```

---

## 5. Project Directory Structure

| Path | Fungsi |
|---|---|
| [ai/config.py](ai/config.py) & [ai/data_sources.py](ai/data_sources.py) | Konfigurasi `Settings` dari `.env` dan loader data pluggable (`file` / `api`) |
| [ai/chatbot_dummy.py](ai/chatbot_dummy.py) | Prototipe aturan intent lokal dan template jawaban deterministik |
| [ai/src/data/](ai/src/data/) | Preprocessing (`preprocess.py`), validasi 56 aturan (`validate_dataset.py`), EDA (`eda_report.py`) |
| [ai/src/features/](ai/src/features/) | Skema 92 fitur kanonik, guard anti-leakage, dan mapper 20 kamar UMKM ([build_features.py](ai/src/features/build_features.py)) |
| [ai/src/regression/](ai/src/regression/) | Training & inferensi harga (`train_price.py`, `predict_price.py`) |
| [ai/src/intent/](ai/src/intent/) | Validator dataset, prompt Gemini, training TF-IDF + LinearSVC, dan inferensi 3 mode |
| [ai/src/clustering/](ai/src/clustering/) | Pipeline stage-gate 5 tahap clustering 20 kamar ([train_cluster.py](ai/src/clustering/train_cluster.py)) |
| [ai/src/rag/](ai/src/rag/) | Builder corpus 62 dokumen, chunking, embedding, FAISS index, hybrid retriever, dan evaluator |
| [ai/src/chatbot/](ai/src/chatbot/) | Orkestrator, guardrails, context builder, prompt, Gemini client, fallback, dan evaluator |
| [ai/src/serving/](ai/src/serving/) | Aplikasi FastAPI ([main.py](ai/src/serving/main.py)), skema Pydantic ([schemas.py](ai/src/serving/schemas.py)), dependency rate limit & key ([deps.py](ai/src/serving/deps.py)), dan [ui/](ai/src/serving/ui/) |
| [ai/models/](ai/models/) & [ai/indexes/](ai/indexes/) | Artefak model `.joblib`/`.json` serta index FAISS & manifest corpus |
| [ai/tests/](ai/tests/) | 4 modul pytest (58 unit/integration/API tests) |
| [data/](data/) | Dataset pasar (`kos_surabaya_clean_v2.parquet`), [data/dummy/](data/dummy/), dan [data/eval/](data/eval/) |
| [scraper/](scraper/) | Skrip scraping Mamikos Surabaya (`fetch_urls.py`, `scrape_details.py`, `build_dataset.py`, `run_all.sh`) |
| [scripts/e2e_ui.mjs](scripts/e2e_ui.mjs) | Suite E2E Playwright (desktop, mobile, viewport `320px`) |
| [outputs/](outputs/) & [reports/](reports/) | Artefak stage-gate clustering (`00_intake`..`04_profiling`) dan laporan evaluasi/grafik/screenshot |
| [docs/](docs/) | Kontrak API, panduan jalan, dokumentasi KB & prediksi harga v2, mekanisme perhitungan, audit akhir, dan kamus data |

---

## 6. Module & Feature Mapping

| Modul / Fitur | File Utama | Alur & Tanggung Jawab |
|---|---|---|
| **Serving & Middleware** | [ai/src/serving/main.py](ai/src/serving/main.py), [ai/src/serving/deps.py](ai/src/serving/deps.py), [ai/src/serving/envelope.py](ai/src/serving/envelope.py) | CORS, `X-Request-ID`, *sliding-window* `RateLimiter` (30 req/menit), opsional `X-Internal-Key`, dan envelope seragam. |
| **UI Terintegrasi** | [ai/src/serving/ui/router.py](ai/src/serving/ui/router.py), [ai/src/serving/ui/templates/index.html](ai/src/serving/ui/templates/index.html), [ai/src/serving/ui/static/js/app.js](ai/src/serving/ui/static/js/app.js) | 4 tab interaktif: Katalog & Chatbot (SSE), Prediksi Harga Pasar, Inspector Intent, dan Diagnostik RAG. |
| **Pipeline Chatbot** | [ai/src/chatbot/orchestrator.py](ai/src/chatbot/orchestrator.py), [ai/src/chatbot/guardrails.py](ai/src/chatbot/guardrails.py), [ai/src/chatbot/fallback.py](ai/src/chatbot/fallback.py), [ai/src/chatbot/gemini_client.py](ai/src/chatbot/gemini_client.py) | `pre_check` -> `IntentClassifier` -> guardrails kata kunci/biaya/OOC/keluhan/ambigu -> `Retriever` -> opsional `GeminiClient` -> `post_check` fakta harga & kode kamar -> fallback deterministik. |
| **Hybrid RAG** | [ai/src/rag/build_corpus.py](ai/src/rag/build_corpus.py), [ai/src/rag/build_index.py](ai/src/rag/build_index.py), [ai/src/rag/retriever.py](ai/src/rag/retriever.py) | Isolasi 62 dokumen UMKM (0 Mamikos, 0 PII) -> FAISS `IndexFlatIP` (TF-IDF SVD dim 61) + BM25 + boost kode kamar & topik. |
| **Prediksi Harga** | [ai/src/features/build_features.py](ai/src/features/build_features.py), [ai/src/regression/train_price.py](ai/src/regression/train_price.py), [ai/src/regression/predict_price.py](ai/src/regression/predict_price.py) | Memetakan input kamar ke 92 fitur kanonik (anti-leakage) -> `price_model.joblib` -> estimasi IDR + rentang P10–P90. |
| **Klasifikasi Intent** | [ai/src/intent/dataset.py](ai/src/intent/dataset.py), [ai/src/intent/train_intent.py](ai/src/intent/train_intent.py), [ai/src/intent/predict_intent.py](ai/src/intent/predict_intent.py) | Split anti-leakage `template_group_id`, melatih `intent_fallback.joblib`, melayani mode `local_tfidf`, `gemini_zero_shot`, dan `gemini_few_shot`. |
| **Clustering** | [ai/src/clustering/train_cluster.py](ai/src/clustering/train_cluster.py) | 5 tahap (`00_intake`..`04_profiling`) membandingkan 4 algoritma dengan gate stabilitas seed/bootstrap ARI. |

---

## 7. Application Workflow

1. **Workflow Training & Indexing (Offline):** Validasi dataset (`validate_dataset.py`) -> verifikasi skema 92 fitur (`build_features`) -> bangun corpus UMKM (`build_corpus`, 62 dokumen) & index FAISS (`build_index`) -> latih `train_price`, `train_intent`, dan `train_cluster`.
2. **Siklus Request Chatbot (`POST /api/v1/chat` & `/chat/stream`):** Validasi `ChatRequest` (maks 1000 karakter, `extra="forbid"`) -> cek rate limit & `X-Internal-Key` -> `pre_check` (tolak prompt injection) -> klasifikasi intent + guardrails -> jalur cepat untuk pertanyaan ambigu/OOC/keluhan/sapaan -> hybrid retrieval `top_k=6` -> generasi Gemini (jika key tersedia & tidak simulasi error) + `post_check` angka `Rp` & kode kamar -> fallback deterministik bersitasi `[S1]`/`[S2]`.
3. **Workflow Scraping (Offline, Selesai):** `fetch_urls.py` (9.501 URL Surabaya) -> `scrape_details.py` (rate-limited, resumable, lock-file, circuit breaker) -> `build_dataset.py` -> `data/surabaya_kos.{csv,jsonl}`.

---

## 8. API Documentation

Seluruh endpoint JSON mengembalikan envelope standar ([docs/API-CONTRACT.md](docs/API-CONTRACT.md)).

| Method | Path | Auth (`X-Internal-Key`) | Fungsi | Handler |
|---|---|---|---|---|
| `GET` | `/api/v1/health` | Publik | Status layanan (`ok`/`degraded`), versi artefak, status `gemini_configured`, jumlah kamar & dokumen | [ai/src/serving/main.py](ai/src/serving/main.py) |
| `POST` | `/api/v1/chat` | Opsional | Jawaban chatbot RAG dengan intent, sitasi `sources[]`, dan flag `fallback` | [ai/src/serving/main.py](ai/src/serving/main.py) |
| `POST` | `/api/v1/chat/stream` | Opsional | Streaming SSE (`meta`, `token`, `sources`, `done`) untuk UI | [ai/src/serving/main.py](ai/src/serving/main.py) |
| `POST` | `/api/v1/classify-intent` | Opsional | Klasifikasi 8 kelas intent (`local_tfidf`, `gemini_zero_shot`, `gemini_few_shot`) | [ai/src/serving/main.py](ai/src/serving/main.py) |
| `POST` | `/api/v1/predict-price` | Opsional | Estimasi harga pasar bulanan (IDR) beserta rentang P10–P90 | [ai/src/serving/main.py](ai/src/serving/main.py) |
| `GET` | `/api/v1/rooms-analysis` | Opsional | 20 kamar UMKM digabung dengan prediksi harga pasar & label cluster | [ai/src/serving/main.py](ai/src/serving/main.py) |
| `POST` | `/api/v1/retrieve` | Opsional | Inspeksi langsung hasil retrieval Hybrid RAG (`top_k` 1–20) | [ai/src/serving/main.py](ai/src/serving/main.py) |
| `GET` | `/` & `/ui/health-check` | Publik | Integrated UI 4 tab dan halaman diagnostik ringan | [ai/src/serving/ui/router.py](ai/src/serving/ui/router.py) |
| `GET` | `/docs`, `/redoc` | Publik | Dokumentasi OpenAPI / Swagger / ReDoc | FastAPI built-in |

- **Kode Error ([ai/src/serving/envelope.py](ai/src/serving/envelope.py)):** `INVALID_INPUT` (400), `UNAUTHORIZED` (401), `NOT_FOUND` (404), `VALIDATION_ERROR` (422), `RATE_LIMITED` (429), `QUOTA_EXCEEDED` (429), `INTERNAL_ERROR` (500), `AI_UNAVAILABLE` (503), `AI_TIMEOUT` (504).

---

## 9. Data, Isolasi Etika & Artifacts

| Sumber Data | Path | Jumlah | Dipakai Untuk | Tidak Dipakai Untuk |
|---|---|---|---|---|
| Listing Mamikos Surabaya | [data/kos_surabaya_clean_v2.parquet](data/kos_surabaya_clean_v2.parquet) | 9.501 baris (9.371 in-scope) | Training model harga | RAG, chatbot, clustering |
| Kamar UMKM dummy | [data/dummy/umkm_rooms.json](data/dummy/umkm_rooms.json) | 20 kamar (`is_dummy: true`) | RAG, chatbot, clustering | Klaim data produksi |
| FAQ & Policy dummy | [data/dummy/faq.json](data/dummy/faq.json), [data/dummy/policy.json](data/dummy/policy.json) | 22 FAQ, 16 aturan | RAG dan fallback | Klaim aturan resmi |
| Contoh intent dummy | [data/dummy/intent_examples.json](data/dummy/intent_examples.json) | 196 contoh (8 kelas) | Training & evaluasi intent lokal | Klaim performa produksi |
| Query evaluasi RAG | [data/eval/rag_queries.json](data/eval/rag_queries.json) | 83 query (8 kategori) | Benchmark retrieval | — |

- **Audit Isolasi & Etika:** Manifest corpus mencatat `mamikos_docs: 0` dan `pii_findings: 0`. Data Mamikos hanya digunakan untuk riset akademik dan tidak direpublikasi massal.

---

## 10. Configuration & Environment

Template tersedia di [ai/.env.example](ai/.env.example) dan dimuat oleh [ai/config.py](ai/config.py) (dari `.env` atau `ai/.env`):

| Variabel | Default | Fungsi |
|---|---|---|
| `GEMINI_API_KEY` | kosong | API key Google AI Studio (jika kosong, memakai fallback lokal) |
| `GEMINI_MODEL` | `gemini-4-hydrogen` | Nama model Gemini yang digunakan |
| `GEMINI_TIMEOUT_SECONDS` | `10.0` | Timeout pemanggilan Gemini |
| `INTERNAL_API_KEY` | kosong | Jika diisi, endpoint terproteksi mewajibkan header `X-Internal-Key` |
| `ROOMS_SOURCE` | `file` | `file` (JSON lokal) atau `api` (GET `ROOMS_API_URL`) |
| `ROOMS_PATH` | `data/dummy/umkm_rooms.json` | Lokasi JSON kamar saat `ROOMS_SOURCE=file` |
| `ROOMS_API_URL` | kosong | URL endpoint kamar eksternal saat `ROOMS_SOURCE=api` |
| `FAQ_PATH`, `POLICY_PATH`, `INTENT_EXAMPLES_PATH` | `data/dummy/*.json` | Path dataset FAQ, policy, dan intent |
| `CLEAN_MARKET_PARQUET_PATH` | `data/kos_surabaya_clean_v2.parquet` | Path dataset pasar bersih |
| `MODEL_DIR` / `INDEX_DIR` | `ai/models` / `ai/indexes` | Direktori artefak model dan index RAG |
| `EMBEDDING_PROVIDER` / `EMBEDDING_MODEL` / `VECTOR_DB` | `local` / `paraphrase-multilingual-MiniLM-L12-v2` / `faiss` | Konfigurasi provider embedding dan vector store |
| `RATE_LIMIT_PER_MINUTE` | `30` | Batas request per menit per sesi/IP |
| `CORS_ORIGINS` | `http://localhost:8000,http://127.0.0.1:8000` | Origin CORS yang diizinkan |

---

## 11. Installation & Setup

Prasyarat: Python `3.13` dan Node.js `24` (untuk build Tailwind UI & Playwright E2E). Panduan detail ada di [docs/CARA-MENJALANKAN.md](docs/CARA-MENJALANKAN.md).

```bash
# 1. Buat virtualenv & instal dependensi Python
python3 -m venv .venv && source .venv/bin/activate
python3 -m pip install -r ai/requirements.txt
python3 -m pip install -r ai/requirements-ml.txt

# 2. (Opsional) Salin environment file
cp ai/.env.example ai/.env

# 3. Bangun ulang corpus, index RAG, dan model (artefak sudah tersedia di repo)
python3 ai/src/data/validate_dataset.py
python3 -m ai.src.rag.build_corpus
python3 -m ai.src.rag.build_index
python3 -m ai.src.regression.train_price
python3 -m ai.src.intent.train_intent
python3 -m ai.src.clustering.train_cluster

# 4. Build CSS UI (Tailwind v4)
npm install
npm run build:ui
```

---

## 12. Running & Testing

```bash
# Menjalankan server FastAPI (API + UI + Swagger)
python3 -m uvicorn ai.src.serving.main:app --host 127.0.0.1 --port 8000

# Pengujian unit, integrasi model, RAG, chatbot, dan API (58 tests)
python3 -m pytest ai/tests/ -v

# Evaluasi retrieval, chatbot golden set, dan E2E Playwright (saat server berjalan)
python3 -m ai.src.rag.evaluate_retrieval
python3 -m ai.src.chatbot.evaluate_chatbot
node scripts/e2e_ui.mjs
```

Akses lokal: UI `http://127.0.0.1:8000/`, Swagger `http://127.0.0.1:8000/docs`, Health `http://127.0.0.1:8000/api/v1/health`.

---

## 13. Important Files & Entry Points

- [ai/src/serving/main.py](ai/src/serving/main.py) — Entry point FastAPI (`create_app()`, `app`).
- [ai/src/chatbot/orchestrator.py](ai/src/chatbot/orchestrator.py) — Orkestrasi utama chatbot & guardrails.
- [ai/config.py](ai/config.py) & [ai/data_sources.py](ai/data_sources.py) — Konfigurasi environment dan abstraksi sumber data.
- [ai/src/serving/ui/router.py](ai/src/serving/ui/router.py) & [ai/src/serving/ui/templates/index.html](ai/src/serving/ui/templates/index.html) — Entry point UI terintegrasi.
- [docs/API-CONTRACT.md](docs/API-CONTRACT.md), [docs/CARA-MENJALANKAN.md](docs/CARA-MENJALANKAN.md), [docs/MEKANISME-PERHITUNGAN.md](docs/MEKANISME-PERHITUNGAN.md), [docs/AUDIT-CHECKLIST-AKHIR.md](docs/AUDIT-CHECKLIST-AKHIR.md) — Dokumentasi kontrak, panduan, perhitungan, dan audit akhir.

---

## 14. Evaluasi Model, Benchmark & Known Limitations

Seluruh angka di bawah adalah hasil eksekusi aktual yang terdokumentasi di [docs/MEKANISME-PERHITUNGAN.md](docs/MEKANISME-PERHITUNGAN.md) dan folder [reports/](reports/).

### 14.1 Prediksi Harga (9.371 baris, 8.462 grup properti, 5-fold GroupKFold + holdout 20%)

| Model | CV RMSE log | R2 | MAE | RMSE | MAPE |
|---|---:|---:|---:|---:|---:|
| Baseline median | 0.4811 | -0.0937 | Rp429.720 | Rp584.874 | 39.62% |
| Ridge | 0.2793 | 0.6886 | Rp195.895 | Rp312.091 | 17.78% |
| RandomForest | 0.2403 | 0.7203 | Rp182.230 | Rp295.762 | 16.58% |
| **HistGradientBoosting (dipilih)** | **0.2347** | **0.7390** | **Rp180.574** | **Rp285.729** | **16.42%** |

*(Tuning: `learning_rate=0.05`, `max_leaf_nodes=15`, `l2_regularization=0.0` menurunkan CV RMSE log dari `0.2388` ke `0.2347`; bukti di [reports/price_prediction.md](reports/price_prediction.md).)*

### 14.2 Klasifikasi Intent (196 contoh, 8 kelas, split `template_group_id`)

| Config | Model | Accuracy | Macro-P | Macro-R | Macro-F1 | Weighted-F1 |
|---|---|---:|---:|---:|---:|---:|
| A | Gemini zero-shot | not executed (no API key) | - | - | - | - |
| B | Gemini few-shot | not executed (no API key) | - | - | - | - |
| **C** | **TF-IDF + Calibrated LinearSVC (dipilih)** | **0.7368** | **0.7625** | **0.7750** | **0.7436** | **0.7360** |
| D | TF-IDF + LogisticRegression | 0.6842 | 0.7174 | 0.7125 | 0.6833 | 0.6807 |

### 14.3 Retrieval RAG (62 dokumen, 83 query)

| Config | Metode | Recall@5 | MRR | nDCG@5 |
|---|---|---:|---:|---:|
| A | Word TF-IDF + SVD vector-only | 0.872 | 0.799 | 0.807 |
| B | Char n-gram TF-IDF vector-only | 0.809 | 0.655 | 0.681 |
| **C** | **Hybrid char TF-IDF + BM25 + metadata (dipilih)** | **1.000** | **0.948** | **0.966** |

### 14.4 Clustering 20 Kamar (10 fitur tanpa harga)

| Config | Algoritma | k | Silhouette | DBI | CH | ARI seed | ARI bootstrap | Status |
|---|---|---:|---:|---:|---:|---:|---:|---|
| A | K-Prototypes | 4 | 0.5955 | 0.6287 | 23.1 | 0.815 | 0.770 | Tidak lolos stabilitas |
| B | K-Means | 4 | 0.6247 | 0.5876 | 23.6 | 0.872 | 0.920 | Kandidat |
| C | K-Modes | 4 | 0.7891 | 0.4700 | 29.1 | 0.782 | 1.000 | Tidak lolos ARI seed |
| **D** | **Agglomerative Ward (dipilih)** | **4** | **0.6247** | **0.5876** | **23.6** | **1.000** | **0.850** | **Dipilih** |

Segmen hasil: `Premium AC` (4), `Luas Non-AC` (6), `Ekonomis Non-AC` (6), `Standar Non-AC` (4).

### 14.5 Chatbot (Golden Set: 15 faktual, 12 OOC, 5 ambigu, 5 keluhan)

| Metrik | A: Non-RAG baseline | B: RAG + guardrails |
|---|---:|---:|
| Factual accuracy | 14/15 (0.9333) | **15/15 (1.0000)** |
| Refusal accuracy OOC | 10/12 (0.8333) | **12/12 (1.0000)** |
| Keluhan ke WhatsApp | 4/5 (0.8000) | **5/5 (1.0000)** |
| Klarifikasi ambigu | 0/5 | **5/5** |
| Sitasi jawaban faktual | 0/15 | **15/15** |
| Harga palsu | 0 | **0** |
| Latensi rata-rata | 0.075 ms | 3.238 ms |

**Ringkasan Uji 12 Pertanyaan Luar Konteks (OOC):** Config B menolak **12/12** secara sopan (termasuk pertanyaan laptop gaming <10 juta dan kurs USD/Bitcoin yang gagal dijawab sebagai harga kos pada Config A). Detail lengkap ada di [reports/chatbot_test.md](reports/chatbot_test.md).

**Ringkasan Verifikasi:** `pytest` **58 passed, 0 failed** ([ai/tests/](ai/tests/)); `validate_dataset.py` **56/56 PASS**; Playwright E2E **38/38 PASS, 0 console error** ([reports/ui_e2e_results.json](reports/ui_e2e_results.json)).

### 14.6 Known Limitations

1. R2 prediksi harga `0.7390` (di bawah target `0.80`); belum cukup kuat sebagai satu-satunya dasar penetapan harga.
2. Tabel evaluasi Gemini di dokumen ini berasal dari run tanpa API key. Smoke test chat lokal dengan key berhasil (`fallback=false`), tetapi evaluasi penuh 57 test dan perbandingan zero-shot/few-shot belum dijalankan ulang.
3. Seluruh data UMKM (20 kamar, 22 FAQ, 16 policy, 196 contoh intent) adalah dummy.
4. Clustering dengan `n=20` pada 1 lokasi/gender `campur` tidak dapat digeneralisasi dan bukan proksi permintaan.
5. `sentence-transformers` tidak tersedia di cache lokal sehingga retrieval memakai `tfidf-word1-2-svd-61` + BM25 + metadata boost (skor Recall@5=1.000 optimistis karena iterasi pada test set).
6. Belum di-deploy ke URL publik dan belum terhubung *live* dengan `kost-umik-be`; WhatsApp masih sebatas tautan `wa.me` (bukan WhatsApp Cloud API).

---

## 15. Dokumentasi Tambahan & Tim

| Dokumen | Isi |
|---|---|
| [docs/CHATBOT-KB-DAN-PREDIKSI-HARGA-V2.md](docs/CHATBOT-KB-DAN-PREDIKSI-HARGA-V2.md) | Dokumentasi Chatbot Knowledge Base (static/fallback/dynamic-ready) & Model Prediksi Harga v2 (102 fitur, listrik, wilayah) |
| [docs/CARA-MENJALANKAN.md](docs/CARA-MENJALANKAN.md) | Panduan lengkap setup, build, test, dan troubleshooting |
| [docs/API-CONTRACT.md](docs/API-CONTRACT.md) | Kontrak endpoint, envelope, dan kode error |
| [docs/MEKANISME-PERHITUNGAN.md](docs/MEKANISME-PERHITUNGAN.md) | Formula, split, metrik, dan angka aktual |
| [docs/AUDIT-CHECKLIST-AKHIR.md](docs/AUDIT-CHECKLIST-AKHIR.md) | Audit gate akhir dan prioritas lanjutan |
| [docs/KONTEKS-PROJECT.md](docs/KONTEKS-PROJECT.md) | Konteks capstone, peran tim, dan keputusan ruang lingkup |
| [docs/DATA-DICTIONARY.md](docs/DATA-DICTIONARY.md) & [docs/METHODOLOGY-DATA-PROCESSING.md](docs/METHODOLOGY-DATA-PROCESSING.md) | Kamus data 177 kolom dan metodologi pengolahan data |
| [docs/INTENT-DATASET-CARD.md](docs/INTENT-DATASET-CARD.md) & [docs/RAG-CORPUS.md](docs/RAG-CORPUS.md) | Dataset card intent dan skema corpus RAG |
| [DESIGN.md](DESIGN.md), [SCRAPPING.md](SCRAPPING.md), [TECH-CHECKLIST.md](TECH-CHECKLIST.md) | Sistem desain UI, panduan scraping Mamikos, dan checklist GenAI |
| [reports/price_prediction.md](reports/price_prediction.md), [reports/intent_classification.md](reports/intent_classification.md), [reports/rag_retrieval.md](reports/rag_retrieval.md), [reports/clustering.md](reports/clustering.md), [reports/chatbot_test.md](reports/chatbot_test.md), [reports/test_notes.md](reports/test_notes.md) | Laporan evaluasi detail per komponen |

**Tim A26-CS214 (ASAH 2026):** AI Engineer Kurniawan Andi Santoso, berkolaborasi dengan tim Data Science dan Full-Stack sesuai pembagian peran tim.
