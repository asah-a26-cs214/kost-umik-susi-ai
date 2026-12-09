# Test Notes - Kost Umik Susi AI

Dibuat: 2026-11-14
Lingkungan: macOS 15.3 arm64, Python 3.13.13, Node.js v24.12.0, Chromium
Playwright 1.65.1. Server diuji pada `http://127.0.0.1:8000`.

Semua hasil di bawah adalah hasil eksekusi aktual pada repository ini. Tidak ada
status PASS yang diberikan tanpa bukti file, metrik, atau screenshot.

Hasil pytest final: 58 passed, 0 failed. E2E final: 38/38 PASS, 0 console error.

| Fitur | Versi | Device/Browser | Data Uji | Langkah | Expected | Actual | Status | Bukti | PIC |
|---|---|---|---|---|---|---|---|---|---|
| Unit test fitur harga dan anti-leakage | Python 3.13.13, pytest 9.1.1 | CLI | 92 fitur harga, 20 kamar UMKM dummy | `python3 -m pytest ai/tests/test_features_and_models.py -v` | Semua test lulus, tidak ada kolom leakage | 7 test lulus, `assert_no_leakage` menolak `price_monthly`, `listing_id`, `url`, `room_title` | PASS | `ai/tests/test_features_and_models.py` | Andi (AI) |
| Mapper 20 kamar UMKM | Python 3.13.13 | CLI | `data/dummy/umkm_rooms.json` | Jalankan test mapper | 20 baris, kolom identik dengan skema, tidak ada NaN tak terduga | 20 baris, 92 kolom, `size_m2` dan fitur lokasi terisi, `building_year` NaN dengan penanda missing | PASS | `ai/tests/test_features_and_models.py`, `reports/feature_mapping_summary.json` | Andi (AI) |
| Prediksi harga 20 kamar dan disclaimer | Model `price-hgb-v1` | CLI | 20 kamar UMKM dummy | Prediksi seluruh kamar lewat `predict_price` | Harga bulat positif, `low <= predicted <= high`, disclaimer Mamikos | 20/20 prediksi valid, rentang P10-P90 valid, disclaimer memuat "bukan harga resmi" | PASS | `ai/tests/test_features_and_models.py`, `reports/umkm_20_rooms_price_predictions.csv` | Andi (AI) |
| Clustering 20 kamar tanpa harga | Model `cluster-d-k4-v1` | CLI | 20 kamar UMKM dummy | Baca `cluster_assignments.json`, `cluster_meta.json`, `run_manifest.json` | 20 assignment, 4 cluster, harga tidak menjadi fitur, semua gate passed | 20 assignment, 4 label, 10 fitur tanpa harga, 5 stage passed, silhouette 0.624696 | PASS | `reports/clustering.md`, `outputs/run_manifest.json` | Andi (AI) |
| Intent classifier 8 kelas | Model `intent-tfidf-linearsvc-v1` | CLI | 8 contoh kalimat, 1 per kelas | `IntentClassifier.classify` mode `local_tfidf` | 8/8 kelas terprediksi, top-3 tersedia | 8/8 contoh benar, top-3 tersedia, macro-F1 held-out 0.7436 tercatat | PASS | `ai/tests/test_features_and_models.py`, `reports/intent_classification.md` | Andi (AI) |
| Corpus RAG tanpa Mamikos dan PII | Index `rag-index-v1-7f8ca5ef93ee` | CLI | 62 dokumen corpus | Scan `documents.jsonl` dan manifest | 0 dokumen Mamikos, 0 PII | 62 dokumen, 20 room, 3 room summary, 1 property, 22 FAQ, 16 policy; 0 Mamikos; 0 PII | PASS | `ai/tests/test_rag_and_chatbot.py`, `ai/indexes/index_manifest.json` | Andi (AI) |
| Retriever top-k dan filter kamar | Index `rag-index-v1-7f8ca5ef93ee` | CLI | Query kamar A1, aturan jam malam, filter B12 | Panggil `Retriever.search` | Top-k menurun, dokumen relevan muncul | `room:A1` peringkat 1; `policy:jam_malam` dan `faq:faq-011` di top-3; `room:B12` peringkat 1 saat filter | PASS | `ai/tests/test_rag_and_chatbot.py`, `reports/rag_retrieval.md` | Andi (AI) |
| Guardrail post-check harga dan kamar palsu | Orchestrator `1.0.0` | CLI | Jawaban palsu `Rp9.999.999`, kamar `A9` | Panggil `post_check` dan orchestrator dengan Gemini palsu | Harga dan kamar palsu ditolak, jawaban diganti fallback | Harga 9999999 tertangkap; kamar A9 tertangkap; jawaban Gemini palsu diganti dan diberi catatan | PASS | `ai/tests/test_rag_and_chatbot.py` | Andi (AI) |
| Refusal 12 pertanyaan luar konteks | Orchestrator `1.0.0` | CLI | 12 pertanyaan OOC | Panggil `ChatOrchestrator.answer` mode `rag` | 12/12 ditolak sopan, tanpa sumber | 12/12 intent `di_luar_konteks`, 0 sumber, balasan sopan | PASS | `ai/tests/test_rag_and_chatbot.py`, `reports/chatbot_test.md` | Andi (AI) |
| Routing 5 keluhan ke WhatsApp | Orchestrator `1.0.0` | CLI | 5 keluhan penghuni | Panggil orchestrator | 5/5 intent `keluhan`, nomor WhatsApp muncul | 5/5 lulus, nomor 0813-1089-2977 muncul | PASS | `ai/tests/test_rag_and_chatbot.py`, `reports/chatbot_test.md` | Andi (AI) |
| Fallback simulasi timeout dan kuota | Orchestrator `1.0.0` | CLI | 15 pertanyaan faktual x 2 mode | Panggil `simulate=timeout` dan `simulate=quota_exceeded` | `fallback=true`, mode `fallback_only`, jawaban tetap faktual | 15/15 fallback aktif pada tiap mode, 0 harga palsu, factual 15/15 | PASS | `reports/chatbot_evaluation.json`, `reports/chatbot_test.md` | Andi (AI) |
| API health, chat, stream, intent, price, rooms, retrieve | FastAPI 0.140.1, Starlette 1.3.1 | TestClient | Payload kontrak API | `python3 -m pytest ai/tests/test_api_and_ui.py -v` | Semua endpoint 200 dan envelope valid | Semua endpoint lulus; stream mengirim `meta`, `token`, `sources`, `done`; health 20 kamar, 12 tersedia, 62 dokumen | PASS | `ai/tests/test_api_and_ui.py` | Andi (AI) |
| Envelope error 400, 401, 422, 429 | FastAPI 0.140.1 | TestClient | Pesan kosong, room code Z9, payload price kosong, rate limit 2/menit, internal key | Kirim request invalid | Kode dan HTTP status sesuai kontrak | 400 `INVALID_INPUT`, 401 `UNAUTHORIZED`, 422 `VALIDATION_ERROR`, 429 `RATE_LIMITED` | PASS | `ai/tests/test_api_and_ui.py` | Andi (AI) |
| Integrated UI `GET /` | UI `1.0.0` | Desktop 1440x900, mobile 390x844, 320x720, Chromium headless | 20 kartu kamar, chat, price, intent, diagnostik | `node scripts/e2e_ui.mjs` | HTML memuat judul, tidak overflow, chat dan fallback bekerja | 38/38 PASS, 0 console error, screenshot desktop/mobile/320px | PASS | `reports/ui_e2e_results.json`, `reports/ui_desktop.png`, `reports/ui_mobile.png` | Andi (AI) |
| Detail respons out-of-context | UI `1.0.0` | Chromium headless 1440x900 | 10 pertanyaan OOC | Klik "Lihat respons" pada baris pertama | Dialog menampilkan jawaban aktual, intent, confidence, mode, fallback, dan sumber | Dialog terbuka, teks respons lebih dari 120 karakter, Escape menutup dialog | PASS | `scripts/e2e_ui.mjs`, `reports/ui_e2e_results.json` | Andi (AI) |
| Swagger dan OpenAPI | FastAPI 0.140.1 | TestClient | Schema OpenAPI | `GET /docs`, `GET /openapi.json` | Halaman Swagger dan 7 path API tersedia | `/docs` 200, 7 path ditemukan, UI tidak memuat API key | PASS | `ai/tests/test_api_and_ui.py` | Andi (AI) |
| Evaluasi chatbot RAG vs non-RAG | Orchestrator `1.0.0` | CLI | 15 faktual, 12 OOC, 5 ambigu, 5 keluhan | `python3 -m ai.src.chatbot.evaluate_chatbot` | Metrik aktual tercatat, bukan karangan | B: factual 15/15, refusal 12/12, keluhan 5/5, klarifikasi 5/5, sitasi 15/15, 0 harga palsu, latensi rata-rata 3.238 ms; A: factual 14/15, refusal 10/12, keluhan 4/5 | PASS | `reports/chatbot_test.md`, `reports/chatbot_evaluation.json` | Andi (AI) |
| Gemini generation dan intent Gemini | Tidak tersedia | CLI | Golden set dan 8 kelas intent | Coba mode Gemini | Metrik Gemini aktual | `not executed (no API key)`; tidak ada metrik Gemini yang dikarang | NOT EXECUTED | `reports/chatbot_test.md`, `reports/intent_classification.md` | Andi (AI) |
| Target R2 prediksi harga | Model `price-hgb-v1` | CLI | 1.893 baris holdout, 1.693 grup | Baca laporan dan metadata | R2 > 0.80 | R2 0.7390, MAE Rp180.574, RMSE Rp285.729, MAPE 16.42% | PARTIAL | `reports/price_prediction.md` | Andi (AI) |
| WhatsApp Cloud API | Tidak terpasang | Tidak diuji | Tidak ada nomor uji | Tidak dijalankan | Integrasi Cloud API | Belum diintegrasikan; UI hanya memakai tautan `wa.me` ke pengelola | NOT EXECUTED | `ai/src/chatbot/fallback.py`, `README.md` | Andi (AI) |
| Deployment online | Tidak diuji | Tidak diuji | Tidak ada URL publik | Tidak dijalankan | URL publik dan curl online | Layanan hanya berjalan lokal di `127.0.0.1:8000` | NOT EXECUTED | `docs/implementation-plan/EXECUTION-PHASE-4.md` | Andi (AI) |
| Audit secret di klien | UI `1.0.0` | CLI dan browser | HTML, `app.js`, `api.js` | Scan string `GEMINI_API_KEY`, `INTERNAL_API_KEY`, `AIza` | Tidak ada key di klien | 0 temuan pada HTML dan aset JS | PASS | `ai/tests/test_api_and_ui.py` | Andi (AI) |

## Catatan

1. Status PASS pada evaluasi chatbot lokal: faktual 15/15, refusal 12/12,
   keluhan 5/5, klarifikasi 5/5, sitasi 15/15, 0 harga palsu, latensi rata-rata
   3.238 ms. Gemini generatif belum dijalankan karena tidak ada API key dan
   dicatat sebagai NOT EXECUTED pada baris terpisah.
2. Status PARTIAL pada model harga berarti model berjalan dan artifact valid,
   tetapi target R2 > 0.80 tidak tercapai.
3. Status NOT EXECUTED berarti fitur tidak dijalankan karena tidak ada API key,
   nomor uji, atau URL deployment. Item ini tidak dicentang di checklist.
4. Screenshot E2E dihasilkan ulang dengan `node scripts/e2e_ui.mjs` setelah
   perubahan guardrail. Hasil terbaru 38/38 PASS.
