# AI Service - Kost Umik Susi

Dokumentasi teknis layanan AI di folder `ai/`. Untuk gambaran proyek dan
checklist, lihat `README.md` di root.

## 1. Tujuan

Layanan ini menggabungkan empat kemampuan:

1. Menjawab pertanyaan calon penghuni dengan RAG dari 20 kamar UMKM, FAQ, dan
   aturan kos.
2. Mengklasifikasikan pertanyaan ke 8 intent.
3. Mengestimasi harga pasar bulanan kamar.
4. Menyajikan analisis 20 kamar beserta label cluster.

Semua jawaban faktual berasal dari data lokal. Gemini adalah komponen opsional,
bukan satu-satunya sumber jawaban. Tanpa `GEMINI_API_KEY`, layanan tetap
menjawab lewat fallback deterministik.

## 2. Struktur Modul

```text
ai/
  config.py                  Settings dari environment, tanpa secret hardcoded
  data_sources.py            load_rooms, load_faq, load_policy, load_intent_examples
  chatbot_dummy.py           Prototipe aturan lokal dan template jawaban
  src/
    data/
      preprocess.py          Pembersihan dan feature engineering dataset pasar
      validate_dataset.py    56 pemeriksaan dataset
      eda_report.py          Laporan EDA
    features/
      build_features.py      Skema 92 fitur, anti-leakage, mapper 20 kamar
    regression/
      train_price.py         Baseline, Ridge, RandomForest, HistGradientBoosting
      predict_price.py       Inference dan interval P10-P90
    intent/
      dataset.py             Split berbasis template_group_id
      prompts.py             Prompt zero-shot dan few-shot Gemini
      train_intent.py        TF-IDF + LinearSVC dan LogisticRegression
      predict_intent.py      Tiga mode: local_tfidf, gemini_zero_shot, gemini_few_shot
    clustering/
      train_cluster.py       Stage-gate 00 sampai 04, 4 konfigurasi, k=2..4
    rag/
      build_corpus.py        Corpus 62 dokumen dari data UMKM
      build_index.py         FAISS + provider embedding
      embeddings.py          TF-IDF SVD, char n-gram, sentence-transformers opsional
      retriever.py           Hybrid vector + BM25 + metadata boost
      evaluate_retrieval.py  83 query, Recall@k, MRR, nDCG@k
    chatbot/
      orchestrator.py        Alur intent, retrieval, generation, fallback
      guardrails.py          Pre-check, OOC, complaint hint, post-check fakta
      context_builder.py     Blok konteks dengan label [S1], [S2]
      prompt.py              System prompt dan prompt non-RAG
      fallback.py            Jawaban deterministik dan kontak pengelola
      gemini_client.py       Timeout, quota, dan error typing
      evaluate_chatbot.py    Golden set dan laporan perbandingan
    serving/
      main.py                FastAPI app dan seluruh endpoint
      schemas.py             Pydantic request/response
      envelope.py            success/data/error/meta
      deps.py                Rate limit dan internal key opsional
      ui/                    Template, CSS, JavaScript
  models/                    Artifact model
  indexes/                   Index RAG
  tests/                     pytest
```

## 3. Alur Request Chat

```text
POST /api/v1/chat
  -> validasi Pydantic
  -> rate limit per session atau IP
  -> pre_check: pesan kosong, panjang, prompt injection
  -> intent classifier lokal
  -> room keyword guard dan complaint keyword guard
  -> obvious_out_of_context guard
  -> jika OOC: refusal, tanpa sumber
  -> jika keluhan: empati dan WhatsApp pengelola
  -> jika sapaan: jawaban sapaan
  -> jika confidence < 0.45: klarifikasi
  -> retrieval hybrid top-6
  -> pin dokumen kamar yang disebut
  -> context builder
  -> simulate timeout/quota: fallback deterministik
  -> Gemini opsional:
       - jika tidak dikonfigurasi: fallback deterministik
       - jika dikonfigurasi: generate, lalu post_check
       - post_check gagal: fallback deterministik + catatan
  -> envelope success/data/error/meta
```

Mode:

| Mode | Perilaku |
|---|---|
| `rag` | Retrieval top-6, guardrails, Gemini opsional, fallback |
| `non_rag` | Seluruh corpus sebagai konteks mentah, tanpa filter retrieval |
| `fallback_only` | Langsung jawaban deterministik, tanpa Gemini |

Simulasi:

| `simulate` | Efek |
|---|---|
| `null` | Alur normal |
| `timeout` | Fallback deterministik, `fallback: true`, mode `fallback_only` |
| `quota_exceeded` | Fallback deterministik, `fallback: true`, mode `fallback_only` |

## 4. Guardrails

### Pre-check

- Pesan kosong atau hanya spasi: `400 INVALID_INPUT`.
- Pesan lebih dari 1.000 karakter: `400 INVALID_INPUT`.
- Prompt injection seperti "abaikan instruksi" atau "tampilkan system prompt":
  refusal, `fallback: true`, catatan `prompt_injection_blocked`.

### Out-of-context

Guard menangkap topik yang jelas di luar kos: resep, cuaca, politik, coding,
bioskop, olahraga, saham, kurs, laptop, obat, matematika, dan permintaan
terjemahan. Pertanyaan OOC ditolak tanpa sumber.

### Complaint hint

Kata keluhan kuat seperti bocor, berisik, rusak, kotor, bau, mati, tidak dingin,
dan error mengoreksi intent pembuka. Keluhan selalu diarahkan ke WhatsApp
pengelola `0813-1089-2977`.

### Post-check fakta

`post_check(reply, context)` memeriksa:

- Nominal Rupiah pada jawaban harus ada di konteks.
- Kode kamar pada jawaban harus ada di konteks.

Jika ada nominal atau kode kamar yang tidak dikenal, jawaban Gemini diganti
dengan fallback deterministik dan diberi catatan. Unit test memakai jawaban
Gemini palsu berisi `Rp9.999.999` untuk membuktikan jalur ini.

## 5. Data dan Isolasi

| Sumber | Dipakai di | Tidak dipakai di |
|---|---|---|
| Mamikos 9.501 listing | Training harga | RAG, chatbot, clustering |
| 20 kamar UMKM dummy | RAG, chatbot, clustering | Klaim data produksi |
| FAQ 22 dan policy 16 | RAG, chatbot | Klaim aturan resmi |
| 196 contoh intent | Training/evaluasi intent | Klaim performa produksi |

Corpus index: 62 dokumen, terdiri dari 20 room, 3 room summary, 1 property
overview, 22 FAQ, dan 16 policy. Manifest mencatat `mamikos_docs: 0` dan
`pii_findings: 0`.

## 6. Artifact Model

| Artifact | Path | Versi | Metrik utama |
|---|---|---|---|
| Model harga | `ai/models/price_model.joblib` | `price-hgb-v1` | R2 0.7390, MAE Rp180.574, RMSE Rp285.729, MAPE 16.42% |
| Metadata harga | `ai/models/price_model_meta.json` | `price-hgb-v1` | Interval P10-P90, importance |
| Model intent | `ai/models/intent_fallback.joblib` | `intent-tfidf-linearsvc-v1` | Macro-F1 0.7436 |
| Metadata intent | `ai/models/intent_meta.json` | `intent-tfidf-linearsvc-v1` | Kelas dan metrik |
| Model cluster | `ai/models/cluster_model.joblib` | `cluster-d-k4-v1` | Silhouette 0.624696 |
| Assignment cluster | `ai/models/cluster_assignments.json` | `cluster-d-k4-v1` | 20 baris |
| Index RAG | `ai/indexes/faiss/` | `rag-index-v1-7f8ca5ef93ee` | Recall@5 1.000 |

Detail metrik ada di `reports/price_prediction.md`,
`reports/intent_classification.md`, `reports/clustering.md`, dan
`reports/rag_retrieval.md`.

## 7. Endpoint

| Method | Path | Auth | Fungsi |
|---|---|---|---|
| GET | `/api/v1/health` | Tidak | Status artefak dan layanan |
| POST | `/api/v1/chat` | Opsional | Jawaban chatbot |
| POST | `/api/v1/chat/stream` | Opsional | SSE `meta`, `token`, `sources`, `done` |
| POST | `/api/v1/classify-intent` | Opsional | 8 kelas intent |
| POST | `/api/v1/predict-price` | Opsional | Harga pasar dan rentang |
| GET | `/api/v1/rooms-analysis` | Opsional | 20 kamar dan cluster |
| POST | `/api/v1/retrieve` | Opsional | Inspeksi retrieval |
| GET | `/` | Tidak | Integrated UI |
| GET | `/docs` | Tidak | Swagger UI |
| GET | `/ui/health-check` | Tidak | Diagnostik ringan |

Auth opsional: jika `INTERNAL_API_KEY` diisi, request ke endpoint bertanda
opsional harus menyertakan header `X-Internal-Key` yang benar. Health tetap
publik untuk monitoring. Tidak ada key di klien.

Contoh:

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"Apakah kamar A1 masih kosong?"}' | python3 -m json.tool

curl -s -X POST http://127.0.0.1:8000/api/v1/classify-intent \
  -H 'Content-Type: application/json' \
  -d '{"text":"Jam malam tutup jam berapa?","mode":"local_tfidf"}' \
  | python3 -m json.tool
```

## 8. Menjalankan

```bash
python3 -m pip install -r ai/requirements.txt
python3 -m pip install -r ai/requirements-ml.txt

python3 -m ai.src.rag.build_corpus
python3 -m ai.src.rag.build_index
python3 -m ai.src.regression.train_price
python3 -m ai.src.intent.train_intent
python3 -m ai.src.clustering.train_cluster

npm install
npm run build:ui
/Users/revzly/miniforge3/bin/python3 -m uvicorn ai.src.serving.main:app --host 127.0.0.1 --port 8000
```

Urutan build penting: corpus sebelum index, dan dataset bersih sebelum training
harga. Model dan index sudah tersedia di repository lokal ini, jadi langkah
build hanya diperlukan jika artifact hilang atau data berubah.

## 9. Pengujian dan Evaluasi

```bash
# Seluruh unit, integrasi model, RAG, chatbot, dan API
python3 -m pytest ai/tests/ -v

# Evaluasi chatbot dan tulis reports/chatbot_test.md + JSON
python3 -m ai.src.chatbot.evaluate_chatbot

# Evaluasi retrieval
python3 -m ai.src.rag.evaluate_retrieval

# E2E UI, membutuhkan server berjalan dan Playwright
node scripts/e2e_ui.mjs
```

Hasil terakhir:

| Pengujian | Hasil |
|---|---|
| pytest | 58 passed, 0 failed |
| E2E UI | 38/38 PASS, 0 console error |
| Chatbot B | OOC 12/12, keluhan 5/5, faktual 15/15, ambigu 5/5, harga palsu 0 |
| Chatbot A | OOC 10/12, keluhan 4/5, faktual 14/15, harga palsu 0 |
| Latensi rata-rata B | 3.238 ms |
| Gemini | smoke test lokal dengan key lolos; evaluasi penuh belum dijalankan ulang |

Test notes lengkap ada di `reports/test_notes.md`.

## 10. Batasan Teknis

1. R2 harga 0.7390, di bawah target 0.80.
2. Smoke test Gemini lokal lolos, tetapi evaluasi penuh dan perbandingan mode belum dijalankan ulang.
3. Data 20 kamar, FAQ, policy, dan intent masih dummy.
4. Clustering n=20, satu lokasi, gender campur. Metrik internal tidak stabil
   untuk generalisasi.
5. Model intent lokal mentah masih salah memetakan sebagian pertanyaan, misalnya
   "biaya admin" ke `tanya_fasilitas`. Guardrail topik biaya mengoreksi kasus
   ini di orchestrator, tetapi model mentahnya belum layak disebut produksi.
6. Klarifikasi pertanyaan ambigu 5/5 pada golden set, tetapi ukuran test kecil
   dan belum diuji pada pertanyaan pengguna nyata.
7. WhatsApp Cloud API belum diintegrasikan. Hanya tautan `wa.me`.
8. Layanan belum di-deploy online.
9. Retrieval memakai TF-IDF SVD dan char n-gram, bukan embedding neural.
10. Latensi lokal bukan benchmark produksi.

## 11. Keamanan

- Tidak ada API key atau token di source, HTML, JavaScript, atau response API.
- `GEMINI_API_KEY` dan `INTERNAL_API_KEY` dibaca dari environment atau `.env`.
- `.env` masuk `.gitignore`.
- Rate limit default 30 request per menit per session atau IP.
- Log tidak menyimpan isi pesan atau PII.
- Corpus RAG tidak memuat kontak pribadi, NIK, email, atau nomor telepon.

## 12. Referensi

- `docs/API-CONTRACT.md`
- `docs/RAG-CORPUS.md`
- `docs/INTENT-DATASET-CARD.md`
- `docs/DATA-DICTIONARY.md`
- `reports/chatbot_test.md`
- `reports/test_notes.md`
- `docs/CHATBOT-KB-DAN-PREDIKSI-HARGA-V2.md`
