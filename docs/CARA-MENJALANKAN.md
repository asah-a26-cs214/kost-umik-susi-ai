# Cara Menjalankan Backend dan Frontend

Dokumen ini menjelaskan cara menjalankan layanan AI dan UI demo internal dari
kondisi repository saat ini. Repository AI berada di subfolder monorepo
`kost-umik-susi-ai`. Semua perintah dijalankan dari folder itu:

```bash
cd /Users/revzly/Desktop/dev/project/asah-capstone/kost-umik-susi-ai
```

## 1. Arsitektur singkat

- Backend: FastAPI di `ai/src/serving/main.py`.
- Frontend: HTML, CSS, dan JavaScript di `ai/src/serving/ui/`.
- Frontend tidak memakai dev server terpisah. FastAPI menyajikan halaman `/`
  dan aset `/ui/static/*`.
- CSS dibangun dengan Tailwind CSS v4 dari
  `ai/src/serving/ui/static/css/input.css` menjadi `app.css`.
- Semua panggilan browser menuju `/api/v1/*`. API key tetap di server.

## 2. Prasyarat

| Kebutuhan | Versi yang dipakai |
|---|---|
| Python | 3.13.13 |
| Node.js | 24.12.0 |
| npm | 11.6.2 atau lebih baru |
| OS | macOS, Linux, atau Windows dengan shell yang setara |

Cek versi:

```bash
python3 --version
node --version
npm --version
```

Jika `python3` menunjuk ke Python 3.9 dari Command Line Tools, pakai
interpreter Miniforge secara eksplisit:

```bash
/Users/revzly/miniforge3/bin/python3 --version
/Users/revzly/miniforge3/bin/python3 -m pip install -r ai/requirements.txt
/Users/revzly/miniforge3/bin/python3 -m pip install -r ai/requirements-ml.txt
```

## 3. Instalasi dependensi

Disarankan memakai virtual environment agar package tidak bercampur dengan
Python sistem.

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --upgrade pip
python3 -m pip install -r ai/requirements.txt
python3 -m pip install -r ai/requirements-ml.txt
npm install
```

Di Windows, aktivasi virtual environment memakai:

```powershell
.venv\Scripts\activate
```

`ai/requirements-ml.txt` memuat pandas, scikit-learn, FAISS, rank-bm25,
kmodes, dan sentence-transformers. Pipeline utama memakai FAISS dan TF-IDF,
bukan ChromaDB.

## 4. Konfigurasi environment

Salin contoh environment:

```bash
cp ai/.env.example ai/.env
```

Isi variabel yang diperlukan di `ai/.env`:

```dotenv
GEMINI_API_KEY=
# Ganti dengan model yang tersedia di akun Gemini Anda.
GEMINI_MODEL=gemini-4-hydrogen
ROOMS_SOURCE=file
ROOMS_PATH=data/dummy/umkm_rooms.json
FAQ_PATH=data/dummy/faq.json
POLICY_PATH=data/dummy/policy.json
MODEL_DIR=ai/models
INDEX_DIR=ai/indexes
EMBEDDING_PROVIDER=local
EMBEDDING_MODEL=paraphrase-multilingual-MiniLM-L12-v2
VECTOR_DB=faiss
INTERNAL_API_KEY=
RATE_LIMIT_PER_MINUTE=30
```

Catatan:

- `GEMINI_API_KEY` boleh kosong. Chatbot tetap berjalan dengan RAG dan fallback
  deterministik.
- Jangan commit `ai/.env`. File itu sudah masuk `.gitignore`.
- `INTERNAL_API_KEY` kosong berarti endpoint lokal tidak meminta
  `X-Internal-Key`. Jika diisi, semua request API harus mengirim header itu.

## 5. Membangun artefak data dan model

Jalankan berurutan. Langkah ini hanya perlu diulang jika data atau model
berubah.

```bash
# 1. Validasi dataset harga
python3 ai/src/data/validate_dataset.py

# 2. Feature mapper 20 kamar UMKM
python3 -m ai.src.features.build_features

# 3. Validasi dataset intent
python3 -m ai.src.intent.dataset

# 4. Corpus RAG
python3 -m ai.src.rag.build_corpus

# 5. Vector index FAISS
python3 -m ai.src.rag.build_index

# 6. Evaluasi retrieval
python3 -m ai.src.rag.evaluate_retrieval

# 7. Model harga
python3 -m ai.src.regression.train_price

# 8. Model intent lokal
python3 -m ai.src.intent.train_intent

# 9. Clustering 20 kamar
python3 -m ai.src.clustering.train_cluster
```

Artefak yang dihasilkan:

| Artefak | Lokasi |
|---|---|
| Model harga | `ai/models/price_model.joblib` |
| Metadata harga | `ai/models/price_model_meta.json` |
| Model intent | `ai/models/intent_fallback.joblib` |
| Metadata intent | `ai/models/intent_meta.json` |
| Model clustering | `ai/models/cluster_model.joblib` |
| Assignment cluster | `ai/models/cluster_assignments.json` |
| Corpus RAG | `ai/indexes/corpus.jsonl` |
| Index FAISS | `ai/indexes/faiss/corpus.faiss` |
| Manifest index | `ai/indexes/index_manifest.json` |

## 6. Build frontend

CSS frontend memakai Tailwind v4. Jalankan setiap kali file HTML atau JS
mengubah class Tailwind:

```bash
npm run build:ui
```

Perintah itu menjalankan:

```bash
tailwindcss -i ai/src/serving/ui/static/css/input.css \
  -o ai/src/serving/ui/static/css/app.css --minify
```

Untuk pengembangan dengan watch:

```bash
npx tailwindcss -i ai/src/serving/ui/static/css/input.css \
  -o ai/src/serving/ui/static/css/app.css --watch
```

File frontend:

- `ai/src/serving/ui/templates/index.html`
- `ai/src/serving/ui/static/css/input.css`
- `ai/src/serving/ui/static/css/app.css`
- `ai/src/serving/ui/static/js/api.js`
- `ai/src/serving/ui/static/js/app.js`
- `ai/src/serving/ui/static/fonts/`

## 7. Menjalankan layanan

```bash
# Di mesin ini, gunakan interpreter Miniforge.
/Users/revzly/miniforge3/bin/python3 -m uvicorn ai.src.serving.main:app \
  --host 127.0.0.1 \
  --port 8000
```

Jika `python3` sudah menunjuk ke Python 3.13, `python3 -m uvicorn ...` cukup.

Buka:

| Halaman | URL |
|---|---|
| UI demo internal | `http://127.0.0.1:8000/` |
| Health check UI | `http://127.0.0.1:8000/ui/health-check` |
| Swagger | `http://127.0.0.1:8000/docs` |
| OpenAPI JSON | `http://127.0.0.1:8000/openapi.json` |
| Health API | `http://127.0.0.1:8000/api/v1/health` |

Untuk development backend dengan auto reload:

```bash
/Users/revzly/miniforge3/bin/python3 -m uvicorn ai.src.serving.main:app --reload --port 8000
```

Jangan memakai `--reload` saat mengukur latensi atau menjalankan E2E formal.

## 8. Mencoba chatbot

1. Buka `http://127.0.0.1:8000/`.
2. Klik `Coba chatbot` di header, atau langsung ke panel `Asisten kamar`.
3. Ketik pertanyaan bebas, misalnya:
   - `Ada kamar AC yang kosong?`
   - `Berapa harga kamar A1 dan fasilitasnya?`
   - `Jam malam tutup jam berapa?`
   - `Apakah listrik dan air sudah termasuk?`
4. Tekan Enter untuk mengirim, atau Shift+Enter untuk baris baru.
5. Klik sumber `[S1]` untuk melihat detail dokumen.
6. Klik `Reset` untuk memulai sesi baru.

Jika `GEMINI_API_KEY` terisi, server memakai Gemini dengan guardrails. Jika
kosong, server memakai RAG lokal dan fallback deterministik. Status mode
ditampilkan di bawah judul panel chat.

## 9. Menguji detail respons out-of-context

1. Buka tab `Diagnostik dan ketahanan`.
2. Klik `Jalankan uji out-of-context`.
3. Setiap pertanyaan tampil sebagai kartu dengan status, intent, dan tombol
   `Lihat respons`.
4. Klik `Lihat respons` untuk membaca jawaban aktual, confidence, mode,
   fallback, latensi, dan sumber.
5. Tutup dialog dengan tombol `Tutup` atau tombol Escape.

## 10. Verifikasi

```bash
# Test unit, integrasi, API, dan UI
python3 -m pytest ai/tests/ -q

# Validasi dataset harga
python3 ai/src/data/validate_dataset.py

# Evaluasi chatbot
python3 -m ai.src.chatbot.evaluate_chatbot

# E2E UI, server harus berjalan di port 8000
node scripts/e2e_ui.mjs
```

E2E membutuhkan Playwright dan Chromium. Jika browser belum ada:

```bash
npx playwright install chromium
```

Hasil terakhir:

- pytest: 58 passed.
- Validasi dataset: 56 checks, 0 failed.
- E2E: 38/38 PASS.
- Chatbot B: faktual 15/15, refusal 12/12, keluhan 5/5, klarifikasi 5/5.

## 11. Troubleshooting

| Gejala | Penyebab | Tindakan |
|---|---|---|
| `Indeks RAG belum ada` | `build_index` belum dijalankan | Jalankan `python3 -m ai.src.rag.build_corpus` lalu `python3 -m ai.src.rag.build_index` |
| `Model harga belum ada` | training belum dijalankan | Jalankan `python3 -m ai.src.regression.train_price` |
| CSS tidak berubah | `app.css` belum dibangun | Jalankan `npm run build:ui` |
| Port 8000 dipakai | proses lain masih hidup | `lsof -i :8000` lalu hentikan proses yang tepat |
| Chatbot selalu fallback | `GEMINI_API_KEY` kosong | Isi key di `ai/.env`, restart server |
| `ModuleNotFoundError: joblib` | `python3` menunjuk ke Python 3.9, bukan Miniforge | Jalankan `/Users/revzly/miniforge3/bin/python3 -m uvicorn ...` atau aktifkan venv yang benar |
| `ModuleNotFoundError` lain | dependensi belum lengkap | Ulangi instalasi requirements dengan interpreter yang sama |
| `401 UNAUTHORIZED` | `INTERNAL_API_KEY` diisi | Kirim header `X-Internal-Key` yang benar |
| Halaman 500 | artefak model/index rusak | Cek log server, jalankan health check |

## 12. Deployment

Repository ini belum di-deploy ke URL publik. Untuk produksi, minimal perlu:

1. Reverse proxy HTTPS di depan Uvicorn.
2. Secret manager untuk `GEMINI_API_KEY` dan `INTERNAL_API_KEY`.
3. Worker Uvicorn atau Gunicorn dengan jumlah worker sesuai CPU.
4. Health check eksternal ke `/api/v1/health`.
5. CORS yang dibatasi ke origin frontend.
6. Integrasi backend Node.js ke `/api/v1/*`.
7. Uji cold start, timeout, dan kuota.

Tanpa langkah tersebut, status deployment tetap belum diuji.
