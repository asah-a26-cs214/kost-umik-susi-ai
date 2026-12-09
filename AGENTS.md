# AGENTS.md

Project: ASAH 2026 capstone A26-CS214, Kost Umik Susi, Surabaya.

## Konteks

Katalog online kamar kost untuk calon penghuni, ditambah AI service FastAPI
(prediksi harga, intent classification, chatbot RAG). Dokumen konteks lengkap
ada di `docs/KONTEKS-PROJECT.md`.

## Aturan kerja

### UI

1. Baca `DESIGN.md` sebelum menyentuh UI. Jangan membuat arah visual kedua.
2. Gunakan skill `ui-taste-antislop` sebagai orkestrator.
3. Muat `ui-taste` untuk arah dan workflow, lalu `antislop` untuk filter.
4. Muat `antislop-ui`, `antislop-human`, `antislop-layoutmobile`, dan
   `antislop-copywriting` sesuai pekerjaan.
5. Jalankan anti-slop Delivery Gate sebelum menyatakan UI selesai.
6. Jangan pakai em dash di copy UI. Ini aturan R-02.
7. Jangan mengarang metrik, testimoni, harga, atau status kamar.

### Data

1. Dataset Mamikos hanya untuk training prediksi harga.
2. Jangan memakai Mamikos untuk RAG, chatbot, atau clustering tanpa approval.
3. Data 20 kamar UMKM saat ini adalah dummy. Jangan klaim sebagai data nyata.
4. Harga prediksi adalah estimasi pasar, bukan harga resmi UMKM.
5. Clustering bukan proksi "kamar paling diminati".

### Secret

1. Jangan menulis API key, token, atau password ke repo, config, skill, atau chat.
2. Gunakan `.env` atau file di `~/.config/opencode/secrets/`.
3. Jangan menampilkan isi `auth.json` atau file secret.

## Struktur

- `ai/`: pipeline AI, model, RAG, FastAPI.
- `data/`: dataset mentah, bersih, dan dummy UMKM.
- `scraper/`: pengambil data Mamikos.
- `reports/`: laporan analisis dan model.
- `docs/`: konteks project, rencana, dan dokumentasi teknis.

## Skill

- Project: `.opencode/skills/` dan `.agents/skills/`.
- Global: `~/.config/opencode/skills/`.
- Jangan menghapus `LICENSE` atau `NOTICE` dari skill pihak ketiga.
- Update anti-slop dengan `npx antislop-ai --update`, ui-taste dengan
  `npx skills update -p -y`.
