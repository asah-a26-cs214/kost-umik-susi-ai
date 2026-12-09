# Laporan Klasifikasi Intent 8 Kelas

Dibuat: 2026-11-14T10:24:39.336544+00:00 · Model fallback versi: `intent-tfidf-linearsvc-v1`

## 1. Tujuan dan batas klaim

Classifier memetakan pertanyaan calon penghuni ke 8 intent agar chatbot dapat
memilih alur jawaban, klarifikasi, eskalasi, atau refusal. Model utama pada
laporan ini adalah fallback lokal TF-IDF + Calibrated LinearSVC. Ini bukan
model produksi dan bukan pengganti Gemini.

Dataset masih dummy dan berisi 196 contoh.
Hasil di bawah hanya berlaku untuk test set dummy tersebut.

## 2. Dataset dan split

| Item | Nilai |
|---|---|
| Dataset | `data/dummy/intent_examples.json` |
| Versi | `2.1.0` |
| Total contoh | 196 |
| Train (`few_shot` + `val`) | 139 |
| Validation | 36 |
| Test held-out | 57 |
| Kelas | 8 |
| Hash dataset | `ca783a5b9cc9cf88...` |

Test set tidak dipakai untuk training, tuning, atau pemilihan model. Split
sudah berbasis `template_group_id` pada dataset, sehingga parafrasa dari grup
yang sama tidak muncul di dua split.

## 3. Konfigurasi yang dievaluasi

| Config | Model | Status | Catatan |
|---|---|---|---|
| A | Gemini zero-shot | **not executed (no API key)** | Mode Gemini tidak dijalankan pada eksekusi ini |
| B | Gemini few-shot | **not executed (no API key)** | Mode Gemini tidak dijalankan pada eksekusi ini |
| C | TF-IDF + Calibrated LinearSVC | executed | Model fallback utama |
| D | TF-IDF + LogisticRegression | executed | Pembanding lokal |

Status Gemini: **not executed (no API key)**. Tidak ada metrik Gemini yang dikarang.
Antarmuka pemanggilan Gemini tetap disediakan di `ai/src/intent/predict_intent.py`
dan akan mengembalikan status `not_configured` selama API key belum diisi.

## 4. Hasil pada held-out test set

| Config | Accuracy | Precision macro | Recall macro | Macro-F1 | Weighted-F1 |
|---|---:|---:|---:|---:|---:|
| C: Calibrated LinearSVC | 0.7368 | 0.7625 | 0.7750 | 0.7436 | 0.7360 |
| D: LogisticRegression | 0.6842 | 0.7174 | 0.7125 | 0.6833 | 0.6807 |

Model fallback utama dipilih sebelum melihat test set: pipeline C adalah model
yang ditetapkan untuk fallback. Config D hanya pembanding lokal, bukan hasil
tuning pada test set.

## 5. Per-class F1 model C

| Intent | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| `tanya_harga` | 0.600 | 0.500 | 0.545 | 6 |
| `tanya_fasilitas` | 0.600 | 1.000 | 0.750 | 6 |
| `tanya_ketersediaan` | 0.500 | 0.667 | 0.571 | 6 |
| `tanya_lokasi` | 1.000 | 0.833 | 0.909 | 6 |
| `tanya_aturan` | 1.000 | 1.000 | 1.000 | 6 |
| `keluhan` | 0.800 | 0.667 | 0.727 | 6 |
| `sapaan_umum` | 0.600 | 1.000 | 0.750 | 6 |
| `di_luar_konteks` | 1.000 | 0.533 | 0.696 | 15 |

## 6. Confusion matrix model C

| Aktual \ Prediksi | `tanya_harga` | `tanya_fasilitas` | `tanya_ketersediaan` | `tanya_lokasi` | `tanya_aturan` | `keluhan` | `sapaan_umum` | `di_luar_konteks` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `tanya_harga` | 3 | 2 | 1 | 0 | 0 | 0 | 0 | 0 |
| `tanya_fasilitas` | 0 | 6 | 0 | 0 | 0 | 0 | 0 | 0 |
| `tanya_ketersediaan` | 0 | 2 | 4 | 0 | 0 | 0 | 0 | 0 |
| `tanya_lokasi` | 0 | 0 | 1 | 5 | 0 | 0 | 0 | 0 |
| `tanya_aturan` | 0 | 0 | 0 | 0 | 6 | 0 | 0 | 0 |
| `keluhan` | 0 | 0 | 1 | 0 | 0 | 4 | 1 | 0 |
| `sapaan_umum` | 0 | 0 | 0 | 0 | 0 | 0 | 6 | 0 |
| `di_luar_konteks` | 2 | 0 | 1 | 0 | 0 | 1 | 3 | 8 |

## 7. Analisis kesalahan

| Aktual | Prediksi | Confidence | Teks |
|---|---|---|---:|
| `tanya_harga` | `tanya_fasilitas` | 0.531 | Apakah ada biaya admin tambahan? |
| `tanya_harga` | `tanya_fasilitas` | 0.430 | Ada biaya admin gak ya? |
| `tanya_harga` | `tanya_ketersediaan` | 0.635 | hrga msh bs nego ga |
| `tanya_ketersediaan` | `tanya_fasilitas` | 0.519 | Kamar B2 statusnya tersedia gak? |
| `tanya_ketersediaan` | `tanya_fasilitas` | 0.480 | Apakah ada kamar untuk bulan depan? |
| `tanya_lokasi` | `tanya_ketersediaan` | 0.426 | Jalannya bisa dilalui mobil gak? |
| `keluhan` | `sapaan_umum` | 0.469 | Penghuni sebelah berisik sampai malam. |
| `keluhan` | `tanya_ketersediaan` | 0.420 | sebelah berisik bgt ga bisa tidur |
| `di_luar_konteks` | `keluhan` | 0.363 | Tolong buatkan kode Python untuk sorting. |
| `di_luar_konteks` | `tanya_harga` | 0.447 | Berapa hasil dari 25 dikali 4? |
| `di_luar_konteks` | `tanya_harga` | 0.503 | 25 kali 4 brp? |
| `di_luar_konteks` | `sapaan_umum` | 0.410 | rumus pithagoras apa |
| `di_luar_konteks` | `sapaan_umum` | 0.509 | obat sakit kpala apa ya |
| `di_luar_konteks` | `tanya_ketersediaan` | 0.445 | cara nurunin demam gmna |
| `di_luar_konteks` | `sapaan_umum` | 0.410 | Klub bola favoritmu apa? |

Pasangan kelas yang paling sering tertukar:

| Aktual | Prediksi | Jumlah |
|---|---|---:|
| `di_luar_konteks` | `sapaan_umum` | 3 |
| `tanya_harga` | `tanya_fasilitas` | 2 |
| `tanya_ketersediaan` | `tanya_fasilitas` | 2 |
| `di_luar_konteks` | `tanya_harga` | 2 |
| `tanya_harga` | `tanya_ketersediaan` | 1 |
| `tanya_lokasi` | `tanya_ketersediaan` | 1 |
| `keluhan` | `tanya_ketersediaan` | 1 |
| `keluhan` | `sapaan_umum` | 1 |

Kesalahan utama biasanya berasal dari pertanyaan pendek yang mengandung kata
kunci lintas kelas, misalnya sapaan yang diikuti pertanyaan harga, atau
pertanyaan fasilitas yang terdengar seperti keluhan. Dataset dummy belum
mencakup semua variasi bahasa calon penghuni.

## 8. Validasi internal

| Config | Validation accuracy | Validation macro-F1 |
|---|---:|---:|
| C: Calibrated LinearSVC | 1.0000 | 1.0000 |
| D: LogisticRegression | 1.0000 | 1.0000 |

Validasi dipakai untuk sanity check, bukan untuk memilih hyperparameter pada
test set. Nilai validasi 1.0000 berarti contoh `val` sangat dekat secara
leksikal dengan contoh `few_shot`; angka test adalah estimasi yang lebih jujur
untuk data baru.

## 9. Artefak

| Artefak | Path |
|---|---|
| Model fallback | `ai/models/intent_fallback.joblib` |
| Metadata | `ai/models/intent_meta.json` |
| Evaluasi JSON | `reports/intent_evaluation.json` |
| Laporan ini | `reports/intent_classification.md` |

## 10. Keterbatasan

1. Dataset dummy 196 contoh, test 57 contoh.
2. Kelas `di_luar_konteks` memiliki 15 contoh test, kelas lain 6 contoh, sehingga
   metrik per kelas memiliki variansi tinggi.
3. Gemini zero-shot dan few-shot belum dievaluasi karena API key tidak tersedia.
4. Model lokal memakai TF-IDF tanpa normalisasi slang khusus dan tanpa model
   bahasa Indonesia.
5. Hasil tidak boleh diklaim sebagai performa produksi atau performa Gemini.
6. Kelas `keluhan` hanya untuk routing ke WhatsApp, bukan pelacakan keluhan.
