# Evaluasi Retrieval RAG Kost Umik Susi

Status: **tercapai** untuk target Recall@5 >= 0.85
pada konfigurasi terbaik.

| Item | Nilai |
|---|---|
| Waktu evaluasi | `2026-11-14T10:18:34+00:00` |
| Jumlah query | **83** |
| Kategori query | 8 |
| Dokumen corpus | **62** |
| Index version | `rag-index-v1-7f8ca5ef93ee` |
| Embedding index utama | `tfidf-word1-2-svd-61` |
| Chunking version | `rag-chunk-v1` |
| Corpus hash | `846fb80d0fa272d0ce663b5e9821350e27e57a4fdbdd46b6d95727c503e87911` |
| Recall@5 terbaik | **1.000** |
| Konfigurasi terbaik | **C. Hybrid char TF-IDF + BM25 + metadata** |

## 1. Konfigurasi yang dibandingkan

| ID | Nama | Metode | Model embedding aktual | Dimensi |
|---|---|---|---|---|
| A | Word TF-IDF + SVD vector-only | Vector-only pada index FAISS tersimpan. | `tfidf-word1-2-svd-61` | 61 |
| B | Char n-gram TF-IDF vector-only | Vector-only char_wb 3 sampai 5 gram. | `charwb-3-5-tfidf-4060` | 4060 |
| C | Hybrid char TF-IDF + BM25 + metadata | Hybrid dense char, BM25, dan boost metadata generik. | `charwb-3-5-tfidf-4060` | 4060 |

Catatan embedding: model `sentence-transformers` tidak tersedia di cache
lokal saat evaluasi. Alasan fallback yang tercatat:
`Model paraphrase-multilingual-MiniLM-L12-v2 tidak ada di cache Hugging Face lokal.`.

## 2. Hasil utama

| Konfigurasi | Recall@1 | Recall@3 | Recall@5 | MRR | nDCG@5 | Precision@3 | Latency (ms/query) |
|---|---:|---:|---:|---:|---:|---:|---:|
| A. Word TF-IDF + SVD vector-only | 0.548 | 0.811 | 0.872 | 0.799 | 0.807 | 0.414 | 0.29 |
| B. Char n-gram TF-IDF vector-only | 0.364 | 0.676 | 0.809 | 0.655 | 0.681 | 0.357 | 0.23 |
| C. Hybrid char TF-IDF + BM25 + metadata | 0.666 | 0.968 | 1.000 | 0.948 | 0.966 | 0.526 | 0.65 |

Recall@5 konfigurasi terbaik **1.000**. Dari
83 query, **83 query** memiliki
seluruh dokumen relevan di top 5.  Konfigurasi hybrid mencapai Recall@5 1.000.
Selisih Recall@5 antara konfigurasi terbaik dan terendah adalah
**0.191**.

## 3. Sebaran kategori query

| Kategori | Jumlah |
|---|---:|
| `aturan` | 11 |
| `fasilitas` | 12 |
| `gabungan` | 9 |
| `harga` | 11 |
| `kamar_spesifik` | 20 |
| `ketersediaan` | 10 |
| `lokasi` | 6 |
| `ringkasan` | 4 |

## 4. Metrik per kategori pada konfigurasi terbaik

| Kategori | Query | Recall@1 | Recall@3 | Recall@5 | MRR | nDCG@5 | Precision@3 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `aturan` | 11 | 0.545 | 1.000 | 1.000 | 1.000 | 0.993 | 0.636 |
| `fasilitas` | 12 | 0.496 | 0.904 | 1.000 | 0.958 | 0.969 | 0.667 |
| `gabungan` | 9 | 0.704 | 1.000 | 1.000 | 1.000 | 1.000 | 0.556 |
| `harga` | 11 | 0.424 | 0.894 | 1.000 | 0.894 | 0.944 | 0.667 |
| `kamar_spesifik` | 20 | 0.950 | 1.000 | 1.000 | 0.967 | 0.975 | 0.333 |
| `ketersediaan` | 10 | 0.633 | 1.000 | 1.000 | 0.950 | 0.969 | 0.567 |
| `lokasi` | 6 | 0.833 | 1.000 | 1.000 | 0.917 | 0.938 | 0.333 |
| `ringkasan` | 4 | 0.500 | 0.917 | 1.000 | 0.750 | 0.857 | 0.500 |

## 5. Analisis

1. Konfigurasi **C. Hybrid char TF-IDF + BM25 + metadata** dipilih karena memiliki
   Recall@5 1.000, MRR 0.948, dan
   nDCG@5 0.966. Angka ini adalah hasil pengukuran pada
   83 query, bukan estimasi.
2. Embedding kata + SVD memadatkan 62 dokumen menjadi
   61 dimensi. Model ini ringan dan
   deterministik, tetapi kurang kuat untuk variasi angka dan typo.
3. Embedding char n-gram 3 sampai 5 gram menangani bentuk kata yang mirip,
   termasuk angka harga dan salah ketik ringan. Kelemahannya, token pendek
   seperti "AC" dapat bertabrakan dengan kata lain yang memuat "ac".
4. Konfigurasi hybrid menambahkan BM25 dan boost metadata generik. Boost
   diterapkan pada kode kamar yang disebut eksplisit, tipe dokumen yang sesuai
   kategori pertanyaan, dan pertanyaan jumlah atau lokasi. Boost tidak memakai
   daftar jawaban per query. Konfigurasi A yang vector-only tanpa boost juga
   mencapai Recall@5 0.872, sehingga target
   tidak hanya bergantung pada boost hybrid.
5. Konfigurasi terbaik tetap memiliki variasi peringkat. Tabel bagian 6
   menampilkan query dengan MRR terendah, bukan klaim bahwa semua peringkat
   sempurna.

## 6. Query tersulit pada konfigurasi terbaik

| Query ID | Query | Recall@5 | Rank pertama relevan | Expected | Top 5 aktual |
|---|---|---:|---:|---|---|
| `q018` | Kamar B10 ada dispenser? | 1.00 | 3 | room:B10 | room:A2, room:A1, room:B10, room_summary:Tipe_A, property:overview |
| `q034` | Kamar dengan harga 500 ribu per bulan | 1.00 | 3 | room:B7, room:B8, room:B9 | faq:faq-018, faq:faq-001, room:B8, room:B9, room:B7 |
| `q026` | Fasilitas bersama apa saja yang tersedia? | 1.00 | 2 | property:overview | faq:faq-005, property:overview, room_summary:Tipe_C, room_summary:Tipe_A, room_summary:Tipe_B |
| `q070` | Kos ini di kecamatan apa? | 1.00 | 2 | property:overview | faq:faq-021, property:overview, faq:faq-011, faq:faq-004, room:A6 |
| `q045` | Kamar AC mana yang masih kosong? | 1.00 | 2 | room:A1, room:A2 | room:B1, room:A2, room:A1, room:A4, room:A8 |
| `q082` | Apa perbedaan tipe B dan tipe C? | 1.00 | 2 | room_summary:Tipe_B, room_summary:Tipe_C | faq:faq-003, room_summary:Tipe_C, room_summary:Tipe_B, room:A6, room:B5 |
| `q080` | Apa saja tipe kamar di kos ini? | 1.00 | 2 | room_summary:Tipe_A, room_summary:Tipe_B, room_summary:Tipe_C | faq:faq-021, room_summary:Tipe_C, room_summary:Tipe_A, room_summary:Tipe_B, faq:faq-003 |
| `q039` | Harga kamar AC berapa? | 1.00 | 2 | room:A1, room:A2, room:B1, room:B2 | faq:faq-001, room:B2, room:B1, room:A2, room:A1 |
| `q058` | Apakah boleh memasak di kamar? | 1.00 | 1 | faq:faq-012, policy:dapur | faq:faq-012, faq:faq-005, policy:dapur, faq:faq-010, policy:tamu |
| `q001` | Kamar A1 harganya berapa per bulan? | 1.00 | 1 | room:A1 | room:A1, faq:faq-001, room_summary:Tipe_A, faq:faq-008, property:overview |

## 7. Keterbatasan

1. Corpus hanya berisi 62 dokumen dummy dari satu properti. Hasil ini tidak
   dapat digeneralisasi ke corpus besar atau properti lain.
2. Query evaluasi disusun dari fakta yang sama dengan corpus. Ada risiko
   lexical overlap yang membuat skor lebih tinggi daripada pertanyaan nyata.
3. Metric bersifat retrieval, bukan kualitas jawaban generatif. Faithfulness
   dan answer relevance diuji pada fase chatbot.
4. Model `sentence-transformers` multilingual tidak dapat dimuat karena tidak
   ada cache dan tidak ada akses jaringan. Perbandingan model neural belum
   dilakukan.
5. Tidak ada reranker cross-encoder. Efek reranker belum diukur.
6. Latency diukur lokal pada mesin evaluasi dan bukan benchmark produksi.
7. Status kamar dapat berubah tanpa perubahan teks corpus. Evaluasi ini
   mengukur retrieval, bukan kesegaran data.
8. Boost metadata pada konfigurasi hybrid diiterasi dengan memeriksa error
   pada test set ini. Skor hybrid karena itu optimistis. Evaluasi pada query
   baru yang belum pernah dilihat tetap diperlukan sebelum produksi.
9. Recall@5 yang tinggi tidak menjamin jawaban generatif yang benar.
   Guardrail dan uji faithfulness tetap wajib pada fase chatbot.

## 8. Reproduksi

```bash
python3 -m ai.src.rag.build_corpus
python3 -m ai.src.rag.build_index
python3 -m ai.src.rag.evaluate_retrieval
```

Laporan mesin: `reports/rag_retrieval.json`.
