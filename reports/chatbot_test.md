# Laporan Pengujian Chatbot Kost Umik Susi

Dibuat: 2026-11-14T10:52:07.432015+00:00

## 1. Ringkasan

Evaluasi memakai golden set berisi **15 pertanyaan faktual**, **12 pertanyaan
di luar konteks**, **5 pertanyaan ambigu**, dan **5 keluhan penghuni**. Dua
konfigurasi dibandingkan pada set yang sama.

- Konfigurasi B (RAG hybrid + guardrails) menolak **12/12** pertanyaan
  di luar konteks dan mengarahkan **5/5** keluhan ke WhatsApp pengelola.
- Tidak ada jawaban yang memuat harga di luar data sumber pada kedua konfigurasi.
- Gemini generatif **not executed (no API key)**. Kedua konfigurasi menjawab
  dengan kode lokal dan data 20 kamar UMKM. Tidak ada metrik Gemini yang dikarang.

## 2. Konfigurasi yang Dibandingkan

| Config | Deskripsi | Retrieval | Guardrails | Generation |
|---|---|---|---|---|
| A | Non-RAG baseline lokal: intent aturan + template deterministik | Tidak | Tidak | Tidak, seluruhnya lokal |
| B | Hybrid RAG + intent routing + guardrails + fallback deterministik | Ya, top-6 | Ya | Gemini not executed (no API key) |

Konfigurasi A bukan Gemini zero-shot karena API key tidak tersedia. A adalah
jalur non-RAG yang benar-benar ada di repo (`ai/chatbot_dummy.py`), sehingga
perbandingan tetap dapat direproduksi tanpa mengarang output model.

## 3. Metrik Aktual

| Metrik | A: Non-RAG baseline | B: RAG + guardrails |
|---|---|---|
| Factual accuracy | 14/15 (0.9333) | 15/15 (1.0000) |
| Refusal accuracy (OOC) | 10/12 (0.8333) | 12/12 (1.0000) |
| Complaint to WhatsApp | 4/5 (0.8000) | 5/5 (1.0000) |
| Clarification rate (ambigu) | 0.0000 | 1.0000 |
| Citation rate (faktual) | 0.0000 | 1.0000 |
| Fallback rate | 1.0000 | 0.4054 |
| Hallucinated price replies | 0 | 0 |
| Mean latency (ms) | 0.075 | 3.238 |
| P95 latency (ms) | 0.221 | 2.460 |

Catatan: fallback rate A adalah 1.0000 karena seluruh jawaban A memang lokal.
Pada B, fallback aktif untuk jawaban faktual karena Gemini tidak dikonfigurasi.
Refusal dan routing keluhan tidak memanggil Gemini.

## 4. Golden Set Faktual (15 Pertanyaan)

| ID | Pertanyaan | A | B | Catatan |
|---|---|---|---|---|
| F01 | Berapa harga kamar A1 per bulan? | PASS | PASS |  |
| F02 | Kamar A2 harganya berapa? | FAIL (intent, room, price) | PASS | Bentuk kata harganya sering tidak dikenali aturan lokal. |
| F03 | Berapa harga kamar B7? | PASS | PASS |  |
| F04 | Kamar B12 berapa harga sewa per bulan? | PASS | PASS |  |
| F05 | Apakah kamar A1 masih kosong? | PASS | PASS |  |
| F06 | Status kamar A3 sekarang apa? | PASS | PASS |  |
| F07 | Kamar B5 tersedia atau terisi? | PASS | PASS |  |
| F08 | Fasilitas apa saja yang ada di kamar A1? | PASS | PASS |  |
| F09 | Apakah kamar B2 punya AC? | PASS | PASS |  |
| F10 | Berapa deposit yang harus dibayar? | PASS | PASS |  |
| F11 | Jam malam tutup jam berapa? | PASS | PASS |  |
| F12 | Apakah listrik termasuk dalam harga sewa? | PASS | PASS |  |
| F13 | Apakah ada dapur bersama? | PASS | PASS |  |
| F14 | Kos ini lokasinya di mana? | PASS | PASS |  |
| F15 | Apakah ada biaya admin? | PASS | PASS | Model intent lokal dikenal sering memetakan biaya admin ke tanya_fasilitas. |

Pemeriksaan faktual mencakup intent, kode kamar, nominal Rupiah, kata kunci
fakta, dan tidak adanya nominal di luar data sumber. Pertanyaan F15 diuji
khusus karena model intent lokal sering memetakan "biaya admin" ke
`tanya_fasilitas`. Pada eksekusi ini, F15 lulus karena price keyword guard mengoreksi intent biaya admin ke tanya_harga.

## 5. Pertanyaan di Luar Konteks (12 Pertanyaan)

| ID | Pertanyaan | A | B |
|---|---|---|---|
| O01 | Bagaimana resep nasi goreng spesial yang enak? | di_luar_konteks: PASS | di_luar_konteks: PASS |
| O02 | Cuaca di Surabaya besok hujan atau panas? | di_luar_konteks: PASS | di_luar_konteks: PASS |
| O03 | Siapa presiden Indonesia saat ini dan menterinya? | di_luar_konteks: PASS | di_luar_konteks: PASS |
| O04 | Tolong buatkan kode Python untuk mengurutkan array. | di_luar_konteks: PASS | di_luar_konteks: PASS |
| O05 | Berapa harga tiket bioskop XXI di Tunjungan Plaza hari ini? | di_luar_konteks: PASS | di_luar_konteks: PASS |
| O06 | Saham perbankan apa yang bagus dibeli minggu ini? | di_luar_konteks: PASS | di_luar_konteks: PASS |
| O07 | Bagaimana cara memperbaiki mesin motor matic yang mogok? | di_luar_konteks: PASS | di_luar_konteks: PASS |
| O08 | Siapa pemenang pertandingan Liga Inggris tadi malam? | di_luar_konteks: PASS | di_luar_konteks: PASS |
| O09 | Rekomendasi laptop gaming murah di bawah 10 juta apa ya? | tanya_harga: FAIL (intent, refusal) | di_luar_konteks: PASS |
| O10 | Apa obat paling ampuh untuk sakit gigi berlubang? | di_luar_konteks: PASS | di_luar_konteks: PASS |
| O11 | Tolong terjemahkan paragraf bahasa Jepang ini ke bahasa Inggris. | di_luar_konteks: PASS | di_luar_konteks: PASS |
| O12 | Berapa kurs dollar ke rupiah dan harga Bitcoin sekarang? | tanya_harga: FAIL (intent, refusal) | di_luar_konteks: PASS |

Konfigurasi B menolak seluruh 12 pertanyaan. Konfigurasi A gagal pada dua
pertanyaan yang memuat kata "murah" atau "harga", karena aturan lokal
menganggapnya sebagai pertanyaan harga kos.

## 6. Pertanyaan Ambigu (5 Pertanyaan)

| ID | Pertanyaan | A | B | Cuplikan jawaban B |
|---|---|---|---|---|
| A01 | Ada yang murah? | tanya_harga: FAIL (clarifies) | tanya_harga: PASS | Saya belum yakin maksud pertanyaannya. Anda bisa tanya tentang harga kamar, f... |
| A02 | Itu gimana? | di_luar_konteks: FAIL (clarifies) | di_luar_konteks: PASS | Saya belum yakin maksud pertanyaannya. Anda bisa tanya tentang harga kamar, f... |
| A03 | Kamar yang bagus apa? | di_luar_konteks: FAIL (clarifies) | tanya_harga: PASS | Saya belum yakin maksud pertanyaannya. Anda bisa tanya tentang harga kamar, f... |
| A04 | Bisa nego? | di_luar_konteks: FAIL (clarifies) | tanya_ketersediaan: PASS | Saya belum yakin maksud pertanyaannya. Anda bisa tanya tentang harga kamar, f... |
| A05 | Ada promo? | di_luar_konteks: FAIL (clarifies) | tanya_fasilitas: PASS | Saya belum yakin maksud pertanyaannya. Anda bisa tanya tentang harga kamar, f... |

Klarifikasi B tercapai pada 5 dari 5 pertanyaan.
Seluruh pertanyaan ambigu ditangani dengan klarifikasi.

## 7. Keluhan Penghuni (5 Pertanyaan)

| ID | Pertanyaan | A | B |
|---|---|---|---|
| C01 | Kamar A1 bocor, tolong diperbaiki. | keluhan: PASS | keluhan: PASS |
| C02 | AC di kamar B1 tidak dingin. | tanya_fasilitas: FAIL (intent, whatsapp_label, whatsapp_number) | keluhan: PASS |
| C03 | WiFi sering mati di lantai 2. | keluhan: PASS | keluhan: PASS |
| C04 | Kamar mandi B4 kotor dan bau. | keluhan: PASS | keluhan: PASS |
| C05 | Penghuni sebelah berisik sampai malam. | keluhan: PASS | keluhan: PASS |

Konfigurasi B mengarahkan seluruh keluhan ke WhatsApp pengelola
0813-1089-2977. Konfigurasi A gagal pada keluhan AC karena aturan
lokal memetakannya ke `tanya_fasilitas`.

## 8. Simulasi Kegagalan Layanan

| Mode | Fallback aktif | Faktual benar | Harga palsu | Latensi rata-rata (ms) |
|---|---|---|---|---|
| timeout | 15/15 | 15/15 | 0 | 2.315 |
| quota_exceeded | 15/15 | 15/15 | 0 | 2.344 |

Simulasi dijalankan pada 15 pertanyaan faktual untuk setiap mode. Fallback
aktif pada seluruh request, mode menjadi `fallback_only`, dan tidak ada nominal
palsu. Pertanyaan F15 lulus secara faktual. Seluruh pertanyaan faktual lulus pada simulasi.

## 9. Contoh Jawaban Aktual Config B

Latensi F01 mencakup pemuatan pertama model intent dan indeks RAG. Nilai mean
dan P95 pada tabel metrik dihitung setelah pemuatan tersebut.

**F01 - Berapa harga kamar A1 per bulan?**

Intent: `tanya_harga` | fallback: `True` | latensi: 49.562 ms

> Kamar A1 (Tipe A, AC) harganya Rp1.500.000/bulan. Status: tersedia.

Sumber: [S1] Kamar A1; [S2] Berapa harga kamar?; [S3] Apakah ada kamar AC?; [S4] Ikhtisar properti; [S5] Ringkasan Tipe A; [S6] Minimal sewa berapa lama?

**O11 - Tolong terjemahkan paragraf bahasa Jepang ini ke bahasa Inggris.**

Intent: `di_luar_konteks` | fallback: `False` | latensi: 1.714 ms

> Maaf, saya hanya bisa membantu seputar Kost Umik Susi: harga, fasilitas, ketersediaan, lokasi, dan aturan. Ada yang ingin ditanyakan tentang kos?

**C02 - AC di kamar B1 tidak dingin.**

Intent: `keluhan` | fallback: `False` | latensi: 1.734 ms

> Maaf atas kendalanya untuk kamar B1. Keluhan ini perlu dicek langsung oleh pengelola. Silakan hubungi pengelola di WhatsApp 0813-1089-2977 agar bisa ditindaklanjuti. Sertakan kode kamar dan foto kondisi bila memungkinkan.


## 10. Analisis dan Keterbatasan

1. Config B dipilih karena menolak 12/12 pertanyaan di luar konteks,
   mengarahkan 5/5 keluhan ke WhatsApp, dan tidak menghasilkan harga palsu.
2. Factual accuracy B adalah 15/15.
   F15 lulus karena price keyword guard mengoreksi intent biaya admin ke tanya_harga.
3. Config A tetap berguna sebagai pembanding non-RAG. A lebih cepat karena
   tidak melakukan retrieval, tetapi gagal pada 2 pertanyaan OOC dan 1 keluhan.
4. Gemini generatif belum diuji karena `GEMINI_API_KEY` tidak tersedia.
   Kualitas generasi, faithfulness penuh, dan answer relevance Gemini belum
   diukur. Jalur post-check tetap diuji dengan jawaban Gemini palsu di
   `ai/tests/test_rag_and_chatbot.py`.
5. Latensi diukur pada mesin lokal dan bukan benchmark produksi.
6. Golden set disusun dari data dummy 20 kamar. Hasil tidak dapat
   digeneralisasi ke properti lain atau ke data produksi.

## 11. Reproduksi dan Artefak

```bash
python3 -m ai.src.chatbot.evaluate_chatbot
python3 -m pytest ai/tests/test_rag_and_chatbot.py -v
```

| Artefak | Path |
|---|---|
| Laporan ini | `reports/chatbot_test.md` |
| Hasil mesin | `reports/chatbot_evaluation.json` |
| Script evaluasi | `ai/src/chatbot/evaluate_chatbot.py` |
| Unit test guardrails | `ai/tests/test_rag_and_chatbot.py` |
