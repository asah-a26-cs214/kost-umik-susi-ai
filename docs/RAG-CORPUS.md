# Corpus RAG Kost Umik Susi

Status: **dummy**. Corpus ini dibangun hanya dari data internal UMKM di
`data/dummy/`. Tidak ada listing pasar Mamikos di dalam corpus.

| Item | Nilai |
|---|---|
| Corpus version | `rag-corpus-v2` |
| Chunking version | `rag-chunk-v1` |
| Dokumen dasar | **88** |
| Chunk terindeks | **88** |
| Sumber | `umkm_rooms.json`, `faq.json`, `policy.json` |
| Temuan PII | **0** |
| Temuan Mamikos | **0** |
| Content hash | `0c6de9be7b215649970f3ae3c48ad4760b027527225686b1c8d82218bc63e8d4` |
| File dokumen | `ai/indexes/corpus.jsonl` |
| Dibuat | `2026-12-09T14:33:31+00:00` |

## 1. Komposisi dokumen

| Tipe | Dokumen dasar | Chunk |
|---|---:|---:|
| `room` | 20 | 20 |
| `room_summary` | 3 | 3 |
| `property` | 1 | 1 |
| `faq` | 22 | 22 |
| `policy` | 16 | 16 |
| **Total** | **88** | **88** |

- `room`: satu dokumen utuh per kamar UMKM, berisi kode, tipe, rumah, lantai,
  harga, status, ukuran, pendingin, kamar mandi, fasilitas, dan deskripsi.
- `room_summary`: satu ringkasan per tipe kamar (`Tipe_A`, `Tipe_B`, `Tipe_C`).
- `property`: satu overview lokasi, jumlah kamar, sebaran status, fasilitas
  bersama, dan jarak ke kampus.
- `faq`: satu dokumen per pasangan pertanyaan dan jawaban kanonis.
- `policy`: satu dokumen per aturan. Teks policy saat ini pendek, sehingga
  seluruh policy menghasilkan satu chunk. Chunker tetap mendukung pemecahan
  200 sampai 400 token dengan overlap 50 untuk teks panjang.

## 2. Skema dokumen

Setiap baris `corpus.jsonl` memiliki field berikut:

```json
{
  "doc_id": "room:A1",
  "type": "room",
  "text": "Kamar A1 adalah kamar Tipe A ...",
  "metadata": {
    "room_code": "A1",
    "room_type": "Tipe A",
    "price_monthly": 1500000,
    "status": "tersedia",
    "has_ac": true,
    "source": "data/dummy/umkm_rooms.json",
    "is_dummy": true
  },
  "source": "data/dummy/umkm_rooms.json",
  "updated_at": "2026-11-13",
  "content_hash": "sha256...",
  "chunking_version": "rag-chunk-v1",
  "chunk_id": "room:A1",
  "chunk_index": 0,
  "chunk_count": 1,
  "token_count": 88
}
```

Field `doc_id` adalah identitas logis. Field `chunk_id` adalah identitas chunk
yang dipakai vector index. Untuk dokumen satu chunk, nilainya sama.

## 3. Metadata per tipe

| Tipe | Metadata wajib |
|---|---|
| `room` | `room_code`, `room_type`, `house`, `floor`, `gender`, `size_m2`, `price_monthly`, `status`, `has_ac`, `has_private_bathroom`, `facilities`, `subdistrict` |
| `room_summary` | `room_type`, `room_codes`, `price_min`, `price_max`, `status_counts`, `has_ac_any`, `private_bathroom_count` |
| `property` | `room_count`, `room_codes`, `price_min`, `price_max`, `status_counts`, `shared_facilities`, `subdistrict`, `latitude`, `longitude` |
| `faq` | `faq_id`, `question`, `intent`, `tags` |
| `policy` | `topic`, `rule` |

Semua metadata memuat `source`, `updated_at`, `is_dummy`, dan
`corpus_version`.

## 4. Audit isolasi dan PII

Audit dijalankan otomatis setiap kali corpus dibangun.

1. Sumber yang dibaca hanya tiga file UMKM. Tidak ada pembacaan
   `data/kos_surabaya_clean_v2.parquet` atau file Mamikos lain.
2. Pola `mamikos`, `kos_surabaya_clean`, dan `listing_id` ditolak.
3. Email ditolak.
4. NIK 16 digit ditolak.
5. Nomor telepon yang mirip nomor pribadi ditolak, kecuali nomor pengelola
   yang sudah tercatat pada data UMKM.
6. Hasil audit saat ini: **0 temuan PII** dan
   **0 temuan Mamikos**.

Nomor pengelola tidak dimasukkan ke teks corpus. Jika kontak dibutuhkan,
chatbot memakai tautan eskalasi dari lapisan aplikasi, bukan dari retrieval.

## 5. Aturan pembaruan

1. Ubah data sumber di `data/dummy/` atau endpoint internal.
2. Jalankan `python3 -m ai.src.rag.build_corpus`.
3. Jalankan `python3 -m ai.src.rag.build_index`.
4. Index mendeteksi perubahan lewat hash `doc_id + updated_at + text`.
5. Jika hash berubah, index dibangun ulang karena model TF-IDF dan SVD
   di-fit pada corpus. Untuk corpus kecil ini rebuild lebih murah dan lebih
   aman daripada update parsial yang mengubah ruang vektor.

## 6. Keterbatasan

1. Seluruh fakta kamar, FAQ, dan policy masih dummy dan belum diverifikasi
   pengelola.
2. Corpus tidak memuat foto, denah, atau data pembayaran.
3. Policy yang sangat pendek belum menguji chunking panjang secara nyata.
   Chunker diuji lewat batas token, bukan lewat policy produksi.
4. Corpus tidak memuat data penghuni, data booking, atau kontak pribadi.
5. Status kamar dapat berubah tanpa perubahan teks jika sumber tidak
   memperbarui `updated_at`. Lapisan aplikasi tetap harus membaca status
   terbaru dari sumber terstruktur.

## 7. Reproduksi

```bash
python3 -m ai.src.rag.build_corpus
```

Output:

- `ai/indexes/corpus.jsonl`
- `ai/indexes/corpus_manifest.json`
- `docs/RAG-CORPUS.md`
