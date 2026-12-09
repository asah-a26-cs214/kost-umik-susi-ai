# Mekanisme Perhitungan

Dokumen ini menjelaskan bagaimana setiap angka di laporan dihitung. Tujuannya
agar pembaca bisa memeriksa formula, data, split, dan artefak yang dipakai.
Semua angka di bawah berasal dari file di repository ini, bukan perkiraan.

## 1. Prinsip umum

1. Data pasar Mamikos hanya dipakai untuk training model harga.
2. Data 20 kamar UMKM hanya dipakai untuk inference harga, clustering, RAG, dan
   chatbot.
3. Harga tidak pernah menjadi fitur clustering.
4. Setiap klaim metrik harus punya artefak: JSON, CSV, Markdown, atau model.
5. Tidak ada metrik Gemini yang dilaporkan karena API key tidak tersedia.

## 2. Dataset dan filter

### 2.1 Dataset harga

| Item | Nilai |
|---|---:|
| File | `data/kos_surabaya_clean_v2.parquet` |
| Baris total | 9.501 |
| Kolom | 177 |
| Baris setelah filter scope | 9.371 |
| Grup properti setelah filter | 8.462 |
| `building_year` missing | 1.296 |
| `size_m2` missing | 0 |

Filter scope:

```text
flag_out_of_scope == False
is_kontrakan == False
flag_coord_invalid == False
flag_size_invalid == False
```

### 2.2 Data UMKM

| Item | Nilai |
|---|---:|
| File | `data/dummy/umkm_rooms.json` |
| Kamar | 20 |
| Kamar tersedia | 12 |
| Kamar terisi | 6 |
| Belum dikonfirmasi | 2 |
| Kamar ber-AC | 4 |
| Rentang harga dummy | Rp450.000 sampai Rp1.500.000 |

## 3. Model prediksi harga

### 3.1 Target dan transformasi

Target adalah `price_monthly`. Model dilatih pada skala log:

```text
y_log = ln(1 + price_monthly)
prediction_rupiah = expm1(y_log_prediction)
```

Transformasi log dipakai karena distribusi harga miring ke kanan. Metrik R2,
MAE, RMSE, dan MAPE dihitung setelah `expm1`, pada skala Rupiah.

### 3.2 Fitur

| Kelompok | Jumlah | Contoh |
|---|---:|---|
| Numerik | 10 | `size_m2`, `building_year`, `building_age`, jarak kampus, koordinat |
| Kategorik | 4 | `subdistrict`, `gender_label`, `kost_type_bucket`, `nearest_campus` |
| Boolean | 78 | `has_ac`, `has_private_bathroom`, `fac_*` |
| Total | 92 | 138 kolom setelah one-hot |

Preprocessing dilakukan di dalam pipeline:

- numerik: `SimpleImputer(median)` lalu `RobustScaler`;
- kategorik: `SimpleImputer("unknown")` lalu `OneHotEncoder(handle_unknown="ignore")`;
- boolean: dikonversi ke `float32`.

Imputasi dilakukan per fold, bukan pada file parquet. Ini mencegah kebocoran
informasi dari test fold ke train fold.

### 3.3 Split anti-leakage

| Item | Nilai |
|---|---:|
| Strategi holdout | `GroupShuffleSplit` by `property_group` |
| Test fraction | 0,2 |
| Random state | 42 |
| Train-val rows | 7.478 |
| Train-val groups | 6.769 |
| Test rows | 1.893 |
| Test groups | 1.693 |
| Overlap group train-test | 0 |
| Cross-validation | `GroupKFold(n_splits=5)` |

`property_group` dibentuk dari koordinat exact, koordinat sekitar 11 meter, dan
judul ternormalisasi. Tujuannya agar listing duplikat tidak muncul di train dan
test sekaligus.

### 3.4 Model yang dibandingkan

Seleksi memakai CV RMSE pada skala log. Holdout test tidak dipakai untuk
memilih model atau hyperparameter.

| Model | CV RMSE log | R2 holdout | MAE | RMSE | MAPE | Median AE |
|---|---:|---:|---:|---:|---:|---:|
| Baseline median | 0,481117 | -0,0937 | Rp429.720 | Rp584.874 | 39,62% | Rp350.000 |
| Ridge, alpha 3,0 | 0,279307 | 0,6886 | Rp195.895 | Rp312.091 | 17,78% | Rp130.201 |
| RandomForest | 0,240291 | 0,7203 | Rp182.230 | Rp295.762 | 16,58% | Rp119.088 |
| HistGradientBoosting | 0,234722 | 0,7390 | Rp180.574 | Rp285.729 | 16,42% | Rp117.327 |

Hyperparameter HGB terpilih:

```text
learning_rate = 0,05
max_leaf_nodes = 15
l2_regularization = 0,0
```

Tuning menurunkan CV RMSE log dari 0,238833 menjadi 0,234722. Model terpilih
disimpan sebagai `ai/models/price_model.joblib`, versi `price-hgb-v1`.

### 3.5 Formula metrik

Dengan `y` adalah harga aktual dan `ŷ` adalah prediksi:

```text
MAE      = (1/n) * Σ |y_i - ŷ_i|
RMSE     = sqrt((1/n) * Σ (y_i - ŷ_i)^2)
MAPE     = (100/n) * Σ (|y_i - ŷ_i| / y_i)
Median AE = median(|y_i - ŷ_i|)
R2       = 1 - (Σ (y_i - ŷ_i)^2 / Σ (y_i - mean(y))^2)
```

R2 pada skala log juga dicatat: **0,784338**. R2 pada skala Rupiah adalah
**0,738971**. Keduanya sah, tetapi menjawab pertanyaan yang berbeda. Laporan
utama memakai R2 Rupiah agar mudah dibaca.

### 3.6 Interval prediksi

Interval memakai kuantil residual holdout:

```text
low  = prediction + P10(residual)
high = prediction + P90(residual)
```

Nilai aktual:

| Item | Nilai |
|---|---:|
| P10 residual | Rp-252.741,54 |
| P90 residual | Rp+281.057,57 |
| Coverage interval | 79,93% |

Artinya, interval P10-P90 mencakup sekitar 79,93% residual pada holdout. Ini
bukan jaminan untuk kamar baru.

### 3.7 Kenapa R2 0,7390 belum 0,80

Faktor yang terlihat dari data:

- harga listing pasar tidak seragam untuk atribut yang mirip;
- `building_year` hilang pada 1.296 baris setelah filter;
- fitur lokasi hanya kecamatan, koordinat, dan jarak;
- tidak ada data kondisi interior, kualitas bangunan, atau foto;
- 20 kamar UMKM hanya untuk inference, bukan ground truth training.

Target 0,80 tidak diklaim tercapai. Model tetap dipakai karena lebih baik dari
baseline dan Ridge, tetapi status gate tetap PARTIAL.

## 4. Clustering 20 kamar

### 4.1 Data dan fitur

| Item | Nilai |
|---|---:|
| Dataset | 20 kamar UMKM dummy |
| Fitur | 10 |
| Harga sebagai fitur | Tidak |
| Hash matriks fitur | `f334330153be0bf060212c5a6f6b79c7431b452eb151e394005ca4765b07a751` |

Fitur:

```text
size_m2, facility_total, floor,
has_ac, has_private_bathroom, has_tv, has_kulkas, has_dispenser,
house, room_type
```

Preprocessing:

- numerik: `StandardScaler`;
- kategorik: one-hot untuk K-Means dan Agglomerative, native untuk K-Prototypes
  dan K-Modes;
- `room_type` missing diisi `unknown` dan diberi indikator;
- semua konfigurasi memakai matriks hash yang sama.

### 4.2 Konfigurasi

| Config | Algoritma | Representasi |
|---|---|---|
| A | K-Prototypes | numerik + kategorik native |
| B | K-Means | numerik discale + one-hot |
| C | K-Modes | kategorik saja |
| D | Agglomerative Ward | numerik discale + one-hot |

`k` diuji 2 sampai 4. Ada 12 konfigurasi. Random seed 42.

### 4.3 Formula metrik

Silhouette untuk satu titik:

```text
s(i) = (b(i) - a(i)) / max(a(i), b(i))
```

`a(i)` adalah jarak rata-rata ke cluster sendiri, `b(i)` adalah jarak rata-rata
ke cluster terdekat lain. Nilai akhir adalah rata-rata `s(i)`. Semakin tinggi
semakin baik.

Davies-Bouldin Index:

```text
DBI = (1/k) * Σ max_{j != i} ((s_i + s_j) / d(c_i, c_j))
```

`d(c_i, c_j)` adalah jarak pusat cluster. Semakin rendah semakin baik.

Calinski-Harabasz:

```text
CH = (trace(B) / (k - 1)) / (trace(W) / (n - k))
```

`B` adalah dispersi antar-cluster, `W` adalah dispersi dalam cluster. Semakin
tinggi semakin baik.

Adjusted Rand Index:

```text
ARI = (RI - E[RI]) / (max(RI) - E[RI])
```

ARI membandingkan dua hasil clustering. Nilai 1 berarti identik, 0 berarti
setara acak.

### 4.4 Hasil dan pemilihan

Aturan seleksi:

1. Filter konfigurasi dengan ARI seed minimal 0,90 dan ARI bootstrap minimal 0,80.
2. Pilih Silhouette tertinggi.
3. Tie-break: DBI terendah, CH tertinggi, k terkecil.

Konfigurasi terpilih: **D, Agglomerative Ward, k=4**.

| Metrik | Nilai |
|---|---:|
| Silhouette | 0,624696 |
| Davies-Bouldin | 0,587580 |
| Calinski-Harabasz | 23,557785 |
| ARI seed | 1,000000 |
| ARI bootstrap | 0,849710 |

K-Modes k=4 punya Silhouette lebih tinggi, 0,789103, tetapi ARI seed hanya
0,781748 sehingga tidak lolos ambang stabilitas. K-Means k=4 punya Silhouette
yang sama dengan D, tetapi ARI seed 0,871997 sehingga juga tidak lolos.

Ukuran cluster: 4, 6, 6, 4 kamar. Label:

| Cluster | Label | Jumlah | Median harga post-hoc |
|---|---|---:|---:|
| 0 | Premium AC | 4 | Rp1.350.000 |
| 1 | Luas Non-AC | 6 | Rp600.000 |
| 2 | Ekonomis Non-AC | 6 | Rp475.000 |
| 3 | Standar Non-AC | 4 | Rp675.000 |

Harga hanya dibaca setelah cluster terbentuk. Cluster bukan ukuran permintaan
atau "kamar paling diminati".

## 5. Klasifikasi intent

### 5.1 Dataset

| Item | Nilai |
|---|---:|
| Total contoh | 196 |
| Kelas | 8 |
| Template group | 55 |
| Split few_shot | 103 |
| Split validation | 36 |
| Split test | 57 |
| Train (few_shot + val) | 139 |
| Test held-out | 57 |
| Rasio kelas maksimum | 1,5 : 1 |
| Kebocoran group antar-split | 0 |

Distribusi:

| Intent | Contoh |
|---|---:|
| `tanya_harga` | 22 |
| `tanya_fasilitas` | 22 |
| `tanya_ketersediaan` | 22 |
| `tanya_lokasi` | 22 |
| `tanya_aturan` | 31 |
| `keluhan` | 22 |
| `sapaan_umum` | 22 |
| `di_luar_konteks` | 33 |

Split memakai `template_group_id`, bukan baris acak. Semua parafrasa dari grup
yang sama masuk ke split yang sama. Hash dataset:
`ca783a5b9cc9cf88...`.

### 5.2 Model lokal

Pipeline:

```text
TfidfVectorizer(ngram_range=(1,2), sublinear_tf=True, min_df=1)
CalibratedClassifierCV(LinearSVC(class_weight="balanced"), cv=5, method="sigmoid")
```

Train 139 baris, test 57 baris. Model disimpan sebagai
`ai/models/intent_fallback.joblib`, versi `intent-tfidf-linearsvc-v1`.

### 5.3 Formula metrik

```text
Accuracy        = jumlah prediksi benar / jumlah data
Precision macro = rata-rata precision tiap kelas
Recall macro    = rata-rata recall tiap kelas
F1 macro        = rata-rata F1 tiap kelas
F1 per kelas    = 2 * (precision * recall) / (precision + recall)
```

### 5.4 Hasil aktual

| Metrik | Nilai |
|---|---:|
| Accuracy | 0,736842 |
| Precision macro | 0,762500 |
| Recall macro | 0,775000 |
| Macro-F1 | 0,743612 |
| Weighted-F1 | 0,736040 |

Per-class F1:

| Intent | F1 | Support |
|---|---:|---:|
| `tanya_harga` | 0,545 | 6 |
| `tanya_fasilitas` | 0,750 | 6 |
| `tanya_ketersediaan` | 0,571 | 6 |
| `tanya_lokasi` | 0,909 | 6 |
| `tanya_aturan` | 1,000 | 6 |
| `keluhan` | 0,727 | 6 |
| `sapaan_umum` | 0,750 | 6 |
| `di_luar_konteks` | 0,696 | 15 |

Gemini zero-shot dan few-shot **not executed** karena `GEMINI_API_KEY` tidak
tersedia. Tidak ada angka Gemini di laporan.

## 6. Retrieval RAG

### 6.1 Corpus

| Tipe | Jumlah |
|---|---:|
| `room` | 20 |
| `room_summary` | 3 |
| `property` | 1 |
| `faq` | 22 |
| `policy` | 16 |
| Total | 62 |

Chunking:

- satu dokumen utuh per kamar;
- satu ringkasan per tipe kamar;
- satu ikhtisar properti;
- satu chunk per Q&A;
- policy dipecah 200 sampai 400 token dengan overlap 50.

Audit corpus: 0 dokumen Mamikos, 0 PII.

### 6.2 Embedding dan index

| Config | Embedding | Dimensi |
|---|---|---:|
| A | TF-IDF kata 1-2 gram + TruncatedSVD | 61 |
| B | TF-IDF char_wb 3-5 gram | 4.060 |
| C | Hybrid char TF-IDF + BM25 + metadata boost | 4.060 |

Vektor dinormalisasi L2. Index memakai FAISS `IndexFlatIP`, sehingga inner
product sama dengan cosine similarity untuk vektor ternormalisasi.

Index version: `rag-index-v1-7f8ca5ef93ee`. Dokumen dan provider disimpan di
`ai/indexes/faiss/`.

### 6.3 Formula metrik retrieval

```text
Recall@k    = jumlah dokumen relevan di top-k / jumlah dokumen relevan
Precision@3 = jumlah dokumen relevan di top-3 / 3
MRR         = rata-rata (1 / rank dokumen relevan pertama)
DCG@5       = Σ (relevansi_i / log2(i + 1))
nDCG@5      = DCG@5 / IDCG@5
```

Relevansi biner 1 atau 0 berdasarkan `expected_doc_ids`.

### 6.4 Skor hybrid

Evaluasi konfigurasi C memakai:

```text
score = 0,50 * dense + 0,35 * lexical + 0,45 * metadata_boost
```

`dense` adalah cosine char TF-IDF, `lexical` adalah BM25 yang dinormalisasi,
dan `metadata_boost` adalah tambahan 0,4 atau 0,6 untuk kecocokan kode kamar,
status, AC, aturan, atau lokasi.

Retriever produksi memakai:

```text
score = 0,68 * vector + 0,32 * lexical + structured_boost
```

Boost produksi: kode kamar 0,45, AC 0,12, status tersedia 0,08, aturan 0,16,
lokasi 0,16, dan harga murah maksimal 0,08.

### 6.5 Hasil aktual

| Config | Recall@1 | Recall@3 | Recall@5 | MRR | nDCG@5 | Precision@3 |
|---|---:|---:|---:|---:|---:|---:|
| A: word TF-IDF SVD | 0,5476 | 0,8110 | 0,8717 | 0,7994 | 0,8066 | 0,4137 |
| B: char TF-IDF | 0,3645 | 0,6761 | 0,8094 | 0,6551 | 0,6811 | 0,3574 |
| C: hybrid + boost | 0,6661 | 0,9681 | 1,0000 | 0,9478 | 0,9660 | 0,5261 |

Target Recall@5 minimal 0,85 tercapai. Config A yang vector-only mencapai
0,8717, jadi hasil di atas target tidak hanya bergantung pada boost. Boost
config C diiterasi pada test set yang sama, sehingga angka 1,0000 harus dibaca
sebagai optimistis.

## 7. Chatbot

### 7.1 Alur

```text
pesan
  -> pre-check (kosong, panjang, prompt injection)
  -> klasifikasi intent
  -> guardrail topik (OOC, keluhan, kode kamar, biaya, pertanyaan pendek)
  -> retrieval top-6
  -> context builder ber-sitasi [S1]
  -> Gemini jika tersedia, atau fallback deterministik
  -> post-check harga dan kode kamar
  -> respons + intent + confidence + sources + fallback
```

Ambang dan aturan:

- confidence di bawah 0,45 meminta klarifikasi;
- pertanyaan pendek tanpa topik meminta klarifikasi;
- pertanyaan OOC yang jelas ditolak tanpa retrieval;
- keluhan diarahkan ke WhatsApp pengelola;
- kode kamar dan kata topik mengalahkan sapaan pembuka;
- `biaya`, `admin`, `deposit`, `listrik`, dan `air` diarahkan ke `tanya_harga`.

### 7.2 Fallback

Fallback deterministik aktif jika:

- Gemini tidak dikonfigurasi;
- mode `fallback_only`;
- simulasi timeout atau quota;
- Gemini error;
- post-check menemukan harga atau kode kamar yang tidak ada di konteks.

Fallback menyusun jawaban dari data 20 kamar, FAQ, dan policy, lalu menambahkan
label sumber.

### 7.3 Formula evaluasi chatbot

```text
Factual accuracy        = jawaban faktual benar / 15
Refusal accuracy        = OOC ditolak benar / 12
Complaint routing       = keluhan diarahkan ke WhatsApp / 5
Clarification rate      = pertanyaan ambigu yang diklarifikasi / 5
Citation rate           = jawaban faktual dengan sitasi / 15
Hallucinated price      = jumlah jawaban dengan nominal di luar sumber
Fallback rate           = jumlah jawaban fallback / total jawaban
```

Pemeriksaan faktual mencakup intent yang diharapkan, kode kamar, nominal
Rupiah, kata kunci fakta, dan tidak adanya nominal di luar data sumber.

### 7.4 Hasil aktual

| Metrik | A: Non-RAG baseline | B: RAG + guardrails |
|---|---:|---:|
| Factual accuracy | 14/15 (0,9333) | 15/15 (1,0000) |
| Refusal accuracy | 10/12 (0,8333) | 12/12 (1,0000) |
| Complaint to WhatsApp | 4/5 (0,8000) | 5/5 (1,0000) |
| Clarification rate | 0/5 | 5/5 |
| Citation rate | 0/15 | 15/15 |
| Fallback rate | 1,0000 | 0,4054 |
| Hallucinated price | 0 | 0 |
| Mean latency | 0,075 ms | 3,238 ms |
| P95 latency | 0,210 ms | 2,460 ms |

Fallback rate B tinggi karena Gemini tidak dikonfigurasi. Itu bukan error,
tetapi kondisi yang harus dilaporkan.

## 8. UI dan E2E

E2E bukan metrik model. E2E memeriksa:

- halaman termuat tanpa error konsol;
- tidak ada overflow di 1440px, 390px, dan 320px;
- 20 kartu kamar dan filter;
- chat bebas, streaming, sitasi, reset, dan fokus input;
- simulator harga dan tabel 20 kamar;
- inspector intent dan perbandingan tiga mode;
- 10 pertanyaan OOC dan dialog detail respons;
- simulasi timeout, kuota, dan input kosong;
- keyboard focus, label, nama aksesibel, dan cursor pointer.

Hasil terakhir: **38/38 PASS**, 0 console error. Tidak ada skor Lighthouse atau
Web Vitals yang dilaporkan karena belum diukur.

## 9. Reproduksi

| Item | Nilai |
|---|---|
| Random seed | 42 |
| Model harga | `price-hgb-v1` |
| Model intent | `intent-tfidf-linearsvc-v1` |
| Model clustering | `cluster-d-k4-v1` |
| Index RAG | `rag-index-v1-7f8ca5ef93ee` |
| Corpus | 62 dokumen |
| Query evaluasi | 83 |
| Test intent | 57 |
| Holdout harga | 1.893 baris |

Perintah lengkap ada di `docs/CARA-MENJALANKAN.md`.

## 10. Batasan

1. Data 20 kamar, FAQ, dan policy masih dummy.
2. Gemini generatif belum dijalankan.
3. R2 harga 0,7390 di bawah target 0,80.
4. Retrieval memakai TF-IDF dan BM25, bukan embedding neural.
5. Clustering n=20 tidak bisa digeneralisasi ke pasar.
6. Boost retrieval dan guardrail berbasis aturan perlu diuji pada data nyata.
7. Belum ada deployment online atau integrasi Node backend.
