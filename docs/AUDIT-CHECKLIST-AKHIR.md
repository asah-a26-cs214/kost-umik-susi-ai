# Audit Akhir Implementasi dan Checklist Gen AI

Tanggal audit: 2026-11-18
Dasar: `docs/CHECKLIST-GENAI.md`, `docs/implementation-plan/`, dan artefak di
`reports/`, `ai/`, `outputs/`, serta `ai/tests/`.

## 1. Jawaban singkat

Seluruh rangkaian implementation plan sudah punya implementasi yang berjalan:
data, fitur, RAG, model harga, clustering, intent, chatbot, FastAPI, UI, test,
dan dokumentasi. Namun proyek **belum 100%** pada seluruh gate Gen AI.

Status ringkas:

- **Selesai dan terverifikasi lokal:** Gate 1, 2, 5, 6, 8.
- **Selesai sebagian:** Gate 0, 3, 4, 7, 9, 10.
- **Gagal total:** tidak ada gate yang gagal total.
- **Belum dieksekusi karena faktor eksternal:** Gemini API, deployment online,
  integrasi Node backend, WhatsApp Cloud API, demo formal dengan PIC.

## 2. Status gate

| Gate | Status | Alasan | Bukti |
|---|---|---|---|
| Gate 0 | PARTIAL | Kontrak API dan environment ada, persetujuan tertulis tim Full-stack belum ada | `docs/API-CONTRACT.md`, `ai/config.py` |
| Gate 1 | PASS | Dataset bersih, 56/56 checks, fitur UMKM 20 baris | `reports/validation_report_v2.txt`, `reports/feature_mapping_summary.json` |
| Gate 2 | PASS | Clustering 20 kamar, 4 konfigurasi, harga bukan fitur | `outputs/run_manifest.json`, `reports/clustering.md` |
| Gate 3 | PARTIAL | Model harga valid, R2 0,7390 di bawah target 0,80 | `reports/price_prediction.md` |
| Gate 4 | PARTIAL | Intent lokal Macro-F1 0,7436. Key Gemini sudah tersedia dan smoke test chat lolos, tetapi evaluasi penuh zero/few-shot belum dijalankan ulang | `reports/intent_classification.md` |
| Gate 5 | PASS | 62 dokumen, 0 Mamikos, 0 PII, Recall@5 1,000 | `reports/rag_retrieval.md` |
| Gate 6 | PASS | OOC 12/12, keluhan 5/5, faktual 15/15, fallback teruji | `reports/chatbot_test.md` |
| Gate 7 | PARTIAL | API dan UI lokal lulus, online dan Node backend belum diuji | `reports/ui_e2e_results.json` |
| Gate 8 | PASS | README, laporan, test notes, checklist, screenshot tersedia | `README.md`, `reports/test_notes.md` |
| Gate 9 | PARTIAL | Clustering dan tampilan model sudah; sentimen, Telegram, WhatsApp Cloud API belum | `docs/CHECKLIST-GENAI.md` bagian 11b |
| Gate 10 | PARTIAL | Paket file tersedia, demo formal dengan PIC belum dicatat | `reports/test_notes.md` |

## 3. Yang benar-benar masih perlu dikembangkan

### Prioritas 0: penentu kelulusan gate

1. **Jalankan Gemini untuk intent dan chatbot**
   - `GEMINI_API_KEY` sudah terisi di `ai/.env`; smoke test chat mengembalikan `fallback=false`.
   - Jalankan `/Users/revzly/miniforge3/bin/python3 -m ai.src.intent.train_intent` untuk Config A dan B.
   - Jalankan `python3 -m ai.src.chatbot.evaluate_chatbot`.
   - Bandingkan Gemini zero-shot, Gemini few-shot, dan local TF-IDF pada test
     set yang sama.
   - Catat latency, token usage, biaya per 100 request, dan error parsing JSON.
   - Menutup Gate 4 dan memperkuat Gate 6.

2. **Naikkan R2 harga atau sepakati target baru**
   - Target awal R2 > 0,80, aktual 0,7390.
   - Kandidat perbaikan: fitur lokasi yang lebih halus, interaksi AC dan ukuran,
     penanganan `building_year` yang lebih baik, analisis residual per
     kecamatan dan price band, serta penambahan fitur yang tidak bocor.
   - Jangan memakai `price_monthly`, `price_per_m2`, popularitas, atau
     `available_room` sebagai fitur.
   - Jika target tetap tidak tercapai, tulis keputusan resmi untuk menerima
     angka aktual. Menutup Gate 3.

3. **Deploy online dan integrasi Node backend**
   - Pilih platform, pasang HTTPS, secret manager, worker Uvicorn, health check.
   - Uji `GET /api/v1/health` dari internet.
   - Uji integrasi backend Node ke `/api/v1/*`, CORS, auth, timeout, dan cold
     start.
   - Menutup Gate 7.

4. **Bekukan kontrak API dengan tim Full-stack**
   - Review `docs/API-CONTRACT.md` bersama Azim, Fawwaz, dan Darren.
   - Catat persetujuan tertulis atau tautan review.
   - Menutup Gate 0.

### Prioritas 1: kualitas dan bukti

5. **Demo formal dengan PIC**
   - Jadwalkan demo 20 kamar, chatbot, prediksi harga, dan tabel cluster.
   - Catat feedback PIC, tanggal, peserta, dan tindak lanjut.
   - Menutup Gate 10.

6. **Audit label intent oleh dua reviewer**
   - Ambil sampel 30 sampai 50 contoh.
   - Hitung agreement dan catat contoh yang ambigu.
   - Ini belum dilakukan dan merupakan risiko kualitas, bukan blocker teknis.

7. **Evaluasi per subdistrict dan price band**
   - Laporan harga baru memuat metrik global.
   - Tambahkan MAE, RMSE, dan MAPE per kecamatan serta per rentang harga.
   - Ini membantu menjelaskan kegagalan model dan prioritas fitur.

8. **Visualisasi clustering PCA atau UMAP**
   - Saat ini profil cluster berupa tabel dan teks.
   - Tambahkan plot 2D untuk presentasi, dengan label bahwa n=20 dan tidak
     dapat digeneralisasi.

### Prioritas 2: nilai tambah opsional

9. **Model sentimen ulasan**
   - Belum ada dataset ulasan.
   - Perlu data berlabel positif dan negatif sebelum model dibuat.
   - Jika tidak ada data, jangan mengarang dataset.

10. **WhatsApp Cloud API atau Telegram**
    - Saat ini hanya tautan `wa.me`.
    - Integrasi Cloud API membutuhkan nomor uji, token, dan webhook.
    - Telegram membutuhkan bot token dan kanal yang disetujui.

11. **Embedding neural, reranker, dan RAGAS**
    - Retrieval sekarang memakai TF-IDF SVD, char n-gram, dan BM25.
    - Jika kualitas jawaban dinilai kurang, coba sentence-transformers yang
      tersedia di cache, lalu reranker, lalu evaluasi RAGAS.
    - Ini bukan blocker karena Recall@5 sudah di atas target.

12. **Git repository dan commit hash**
    - Folder ini bukan git repository.
    - Untuk bukti formal, buat repo, commit artefak kode dan laporan, lalu
      catat hash commit di README.
    - Jangan commit `ai/.env`, `auth.json`, atau file secret.

## 4. Yang sudah selesai dan tidak perlu diulang

- Feature mapper 20 kamar dan guard anti-leakage.
- Dataset intent 196 contoh, 55 group, split anti-leakage.
- Corpus RAG 62 dokumen dan index FAISS.
- Model harga 4 konfigurasi dan tabel 20 kamar.
- Clustering 12 konfigurasi dengan stage-gate.
- Model intent lokal dan antarmuka tiga mode.
- Chatbot dengan retrieval, sitasi, guardrails, refusal, keluhan, dan fallback.
- FastAPI 7 endpoint, envelope, rate limit, Swagger, dan UI.
- UI 4 modul, detail respons OOC, reset chat, dan tombol Coba chatbot.
- pytest 58 passed, validasi dataset 56/56, E2E 38/38.
- README, panduan menjalankan, mekanisme perhitungan, test notes, dan checklist.

## 5. Item checklist yang tidak perlu dikejar

Beberapa item di `docs/CHECKLIST-GENAI.md` adalah rencana awal dan bukan
kebutuhan produk saat ini:

- Hosting LLM lokal: di luar scope 4 minggu.
- Model sentimen: tidak ada data ulasan.
- Telegram: tidak dipilih dalam scope.
- WhatsApp Cloud API: Project Plan memilih tautan `wa.me`, bukan Cloud API.
- Notebook terpisah: implementasi sudah berupa script Python yang reproducible.
- Git branch convention: belum relevan karena folder belum menjadi repo git.

Item di atas tetap tidak dicentang. Audit ini tidak mengubah statusnya menjadi
selesai.

## 6. Verifikasi ulang

```bash
python3 -m pytest ai/tests/ -q
# 58 passed

python3 ai/src/data/validate_dataset.py
# 56 checks, 0 failed

python3 -m ai.src.chatbot.evaluate_chatbot
# Config B: faktual 15/15, refusal 12/12, keluhan 5/5, klarifikasi 5/5

node scripts/e2e_ui.mjs
# 38/38 PASS, 0 console error
```

## 7. Kesimpulan

Implementation plan sudah dieksekusi sampai tingkat kode, model, API, UI, dan
bukti uji. Proyek belum layak disebut 100% karena empat hal utama: Gemini belum
dijalankan, R2 masih 0,7390, layanan belum online, dan persetujuan kontrak serta
demo PIC belum tercatat. Tidak ada klaim palsu bahwa semua gate sudah lulus.
