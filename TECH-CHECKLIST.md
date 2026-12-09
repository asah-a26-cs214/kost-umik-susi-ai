# TECH CHECKLIST - Gen AI

Status diisi berdasarkan bukti file, metrik, atau pengujian yang benar-benar
dijalankan. Item yang belum diuji tidak dicentang.

## Main Quest (Minimum Viable Product) / Checklist Wajib

- [x] Menjelaskan permasalahan yang mau diselesaikan oleh model yang akan dibuat di README.
  - Bukti: `README.md` bagian 1 dan 2. Masalah: informasi kamar tersebar, pertanyaan berulang, dan tidak ada pembanding harga pasar.
- [x] Membangun model AI yang disesuaikan dengan keadaan data yang disediakan oleh tim Data Science.
  - Bukti: `ai/src/regression/train_price.py`, `ai/src/intent/train_intent.py`, `ai/src/clustering/train_cluster.py`. Dataset 9.501 listing dan 20 kamar dummy.
- [x] Menerapkan tahapan preprocessing data sebelum digunakan oleh model AI.
  - Bukti: `ai/src/data/preprocess.py`, `ai/src/data/validate_dataset.py` (56/56 checks PASS), `docs/METHODOLOGY-DATA-PROCESSING.md`.
- [x] Diperbolehkan menggunakan API data publik, sumber data, dataset, library, maupun data pribadi apa pun, dengan mencantumkan sumber setiap item yang digunakan di README.
  - Bukti: `README.md` bagian 5, tabel data, library, dan API. Atribusi Mamikos dan status Gemini tercatat.
- [x] Membangun fitur tambahan generatif AI yang memanfaatkan API model proprietary seperti ChatGPT, Gemini, dll.
  - Bukti: `ai/src/chatbot/gemini_client.py` dan `ai/src/chatbot/prompt.py` telah diuji langsung menggunakan `GEMINI_MODEL=gemini-3.5-flash-lite` (konfigurasi lokal di `ai/.env` yang masuk `.gitignore`). Uji `GeminiClient.generate()`, `ChatOrchestrator.answer()` (tanya harga `1363.8 ms`, tanya aturan `845.1 ms`), dan `gemini_zero_shot` (`'tanya_harga'`) berjalan sukses. Catatan: pada `pytest`, 1 test (`test_gemini_intent_mode_reports_not_configured`) gagal karena memang mengasumsikan `GEMINI_API_KEY` kosong.
- [x] Membandingkan minimal 2 model atau konfigurasi dengan metrik yang sama, lalu menuliskan tabel perbandingan dan alasan pemilihan model terbaik di README.
  - Bukti: `README.md` bagian 8. Lima tabel: harga 4 model, intent 4 config, RAG 3 config, clustering 4 config, chatbot 2 config. Angka aktual.
- [ ] Bekerja sama dengan anggota tim dari Full-stack dalam mengembangkan REST API menggunakan FastAPI atau Flask untuk melakukan serving model AI yang dapat diakses secara online oleh back-end aplikasi.
  - Status: belum dicentang untuk kata "online". FastAPI berjalan lokal di `127.0.0.1:8000`, kontrak ada di `docs/API-CONTRACT.md`, dan 58 test lulus. Deployment online belum diuji dan belum ada URL publik.

## Side Quest / Checklist Opsional (Nilai Tambah)

### Pengembangan Model AI

- [x] Memeriksa keseimbangan jumlah data antarkelas pada dataset dari tim Data Science dan menanganinya JIKA tidak seimbang, lalu menjelaskan penanganannya di README.
  - Bukti: `reports/intent_dataset_summary.json`. Kelas 22 sampai 33 contoh, rasio maksimum 1.5, `class_weight="balanced"`, split berbasis `template_group_id`. Penjelasan di `README.md` bagian 8.6.
- [x] Menerapkan teknik untuk meningkatkan kinerja model, seperti augmentasi data atau penyetelan hyperparameter, lalu menuliskan pengaruhnya terhadap hasil model di README.
  - Bukti: tuning HistGradientBoosting menurunkan CV RMSE log dari 0.2388 ke 0.2347. Grid dan hasil di `reports/price_prediction.md` bagian 4 dan `README.md` bagian 8.6.
- [x] Menguji model menggunakan data uji yang disisihkan dengan metrik yang sesuai dengan jenis tugasnya, seperti F1-score untuk klasifikasi atau precision@k untuk rekomendasi, lalu menuliskan hasilnya di README.
  - Bukti: harga R2 0.7390, MAE Rp180.574 pada holdout 1.893 baris; intent macro-F1 0.7436 pada 57 test held-out; RAG Recall@5 1.000 pada 83 query. Semua di `README.md` bagian 8.
- [ ] Melatih model tambahan yang melengkapi solusi, misalnya model klasifikasi sentimen ulasan pelanggan dengan minimal 2 kelas, yaitu positif dan negatif.
  - Status: belum dicentang. Tidak ada dataset ulasan, sehingga model sentimen tidak dibuat.
- [x] Menampilkan hasil model tambahan di aplikasi web tim atau di dasbor tim Data Science.
  - Bukti: prediksi harga dan label cluster 20 kamar tampil di UI melalui `/api/v1/rooms-analysis` dan tab prediksi. Catatan: yang ditampilkan adalah model harga dan clustering, bukan model sentimen.

### Fitur AI Generatif dan Model Pendukung

- [x] Membangun sistem RAG yang terdiri dari model generation (API proprietary atau SLM/LLM open-source yang di-host lokal), model embedding, dan vector database (ChromaDB, FAISS, Pinecone, Weaviate).
  - Bukti: corpus 62 dokumen, embedding TF-IDF SVD dan char n-gram, index FAISS, retriever hybrid, dan context builder. Recall@5 1.000. Generation Gemini **not executed (no API key)**; jawaban aktual memakai fallback deterministik. Lihat `reports/rag_retrieval.md` dan `ai/src/rag/`.
- [x] Menjadikan model AI yang dilatih di Main Quest sebagai model klasifikasi intent dengan minimal 4 intent, seperti tanya produk, pemesanan, keluhan, dan lainnya.
  - Bukti: 8 kelas intent, model `intent-tfidf-linearsvc-v1`, macro-F1 0.7436. Lihat `reports/intent_classification.md`.
- [x] Menggunakan hasil klasifikasi untuk mengarahkan pertanyaan ke alur yang sesuai, misalnya pertanyaan produk dijawab oleh sistem RAG dan keluhan diteruskan ke pemilik usaha.
  - Bukti: `ai/src/chatbot/orchestrator.py` routing ke refusal, klarifikasi, RAG, keluhan ke WhatsApp. Diuji di `ai/tests/test_rag_and_chatbot.py` (12 OOC, 5 keluhan).
- [x] Menyusun prompt terstruktur (template, few-shot) agar hasil konsisten dengan gaya bahasa usaha.
  - Bukti: `ai/src/chatbot/prompt.py` dan `ai/src/intent/prompts.py`. Prompt Gemini belum dijalankan tanpa API key; template lokal tetap dipakai.
- [x] Membatasi chatbot agar menolak pertanyaan di luar konteks usaha dengan sopan.
  - Bukti: `ai/src/chatbot/guardrails.py`, 12/12 OOC ditolak di `reports/chatbot_test.md`.
- [x] Menguji chatbot menggunakan minimal 10 pertanyaan di luar konteks dan menuliskan hasilnya di README.
  - Bukti: 12 pertanyaan di `README.md` bagian 9 dan tabel lengkap di `reports/chatbot_test.md`. Config B 12/12, Config A 10/12.

> **Note:** Menggunakan SLM/LLM open-source yang di-host secara lokal sebagai komponen generation mendapat nilai tambah, selama model dapat diakses oleh tim Web (Fullstack).

### Penyajian dan Integrasi Model

- [ ] Menyepakati kontrak API bersama tim Full-stack, meliputi endpoint, format request/response, dan kode error, sebelum pengembangan dimulai.
  - Status: belum dicentang. `docs/API-CONTRACT.md` sudah ada dan dipakai oleh test, tetapi bukti persetujuan tertulis dengan tim Full-stack belum tersedia di repo.
- [x] Menangani input yang tidak valid dan kegagalan layanan AI, termasuk saat API model generatif lambat atau mencapai batas kuota gratis, dengan pesan yang jelas bagi pengguna.
  - Bukti: 400 `INVALID_INPUT`, 401 `UNAUTHORIZED`, 422 `VALIDATION_ERROR`, 429 `RATE_LIMITED` di `ai/tests/test_api_and_ui.py`. Simulasi `timeout` dan `quota_exceeded` 15/15 fallback aktif di `reports/chatbot_test.md`.
- [ ] Mengintegrasikan solusi ke kanal yang dipakai UMKM, seperti Telegram atau WhatsApp. Untuk WhatsApp, tim dapat menggunakan nomor uji gratis dari WhatsApp Cloud API.
  - Status: belum dicentang. Chatbot menampilkan tautan `wa.me` ke pengelola, tetapi WhatsApp Cloud API belum diintegrasikan dan belum diuji.
- [x] Menyediakan dokumentasi API yang dapat dicoba langsung, seperti Swagger atau OpenAPI.
  - Bukti: `GET /docs` 200 dan `GET /openapi.json` memuat 7 path API. Diuji di `ai/tests/test_api_and_ui.py`. Kontrak lengkap di `docs/API-CONTRACT.md`.
