# API Contract: Kost Umik Susi AI Service

Status: **draft beku untuk implementasi internal**. Kontrak ini menjadi acuan
FastAPI, UI demo internal, dan integrasi tim Full-stack. Perubahan setelah
implementasi harus lewat versioning (`/api/v2`) atau catatan perubahan tertulis.

- Base URL lokal: `http://localhost:8000/api/v1`
- Swagger: `http://localhost:8000/docs`
- OpenAPI: `http://localhost:8000/openapi.json`
- Format: JSON UTF-8, kecuali endpoint streaming (`text/event-stream`).
- Auth: `X-Internal-Key` opsional. Jika `INTERNAL_API_KEY` di server diisi,
  request tanpa key yang benar mendapat `401 UNAUTHORIZED`.
- Timeout: Gemini 10 detik, FastAPI 15 detik. Retry Gemini maksimal 1 kali.
- Tidak ada API key yang boleh muncul di HTML, JavaScript, atau response API.

## 1. Envelope

Semua endpoint JSON memakai envelope yang sama.

Sukses:

```json
{
  "success": true,
  "data": {},
  "error": null,
  "meta": {
    "request_id": "req_01H...",
    "timestamp": "2026-11-14T08:00:00Z",
    "latency_ms": 142.5
  }
}
```

Gagal:

```json
{
  "success": false,
  "data": null,
  "error": {
    "code": "INVALID_INPUT",
    "message": "Pesan tidak boleh kosong.",
    "details": []
  },
  "meta": {
    "request_id": "req_01H...",
    "timestamp": "2026-11-14T08:00:00Z",
    "latency_ms": 2.1
  }
}
```

Kode error:

| HTTP | Code | Kapan |
|---:|---|---|
| 400 | `INVALID_INPUT` | Pesan kosong, terlalu panjang, atau parameter tidak masuk akal |
| 401 | `UNAUTHORIZED` | `X-Internal-Key` salah saat proteksi aktif |
| 404 | `NOT_FOUND` | Resource tidak ditemukan |
| 422 | `VALIDATION_ERROR` | Schema Pydantic tidak sesuai |
| 429 | `RATE_LIMITED` | Melebihi batas request per menit |
| 429 | `QUOTA_EXCEEDED` | Kuota Gemini habis |
| 500 | `INTERNAL_ERROR` | Bug server |
| 503 | `AI_UNAVAILABLE` | Model/indeks/Gemini tidak tersedia |
| 504 | `AI_TIMEOUT` | Gemini melewati 10 detik |

## 2. GET `/api/v1/health`

Response `data`:

```json
{
  "status": "ok",
  "service": "kost-umik-susi-ai",
  "version": "1.0.0",
  "price_model_version": "price-hgb-v1",
  "intent_model_version": "intent-tfidf-v1",
  "index_version": "rag-2026-11-14",
  "gemini_configured": false,
  "rooms_total": 20,
  "rooms_available": 12,
  "corpus_docs": 62,
  "checks": {
    "price_model": true,
    "intent_model": true,
    "rag_index": true
  }
}
```

`status` bernilai `ok` atau `degraded`. `degraded` dipakai jika salah satu
artefak belum ada, tetapi layanan tetap bisa menjawab lewat fallback.

## 3. POST `/api/v1/chat`

Request:

```json
{
  "session_id": "demo-session-1",
  "message": "Ada kamar AC yang kosong?",
  "history": [
    {"role": "user", "content": "Halo"},
    {"role": "assistant", "content": "Halo, ada yang bisa dibantu?"}
  ],
  "context": {"room_code": "A1"},
  "mode": "rag",
  "simulate": null
}
```

- `message`: 1 sampai 1000 karakter.
- `history`: maksimal 12 item; server hanya memakai 6 giliran terakhir.
- `context.room_code`: opsional, harus salah satu `A1` sampai `B12`.
- `mode`: `rag` (default), `non_rag`, atau `fallback_only`.
- `simulate`: `null`, `timeout`, atau `quota_exceeded`. Hanya untuk demo
  ketahanan UI.

Response `data`:

```json
{
  "reply": "Ada, Kamar A1 (AC) sedang tersedia dengan harga Rp1.500.000/bulan.",
  "intent": "tanya_ketersediaan",
  "confidence": 0.91,
  "sources": [
    {
      "doc_id": "room:A1",
      "type": "room",
      "title": "Kamar A1",
      "score": 0.87,
      "updated_at": "2026-11-13"
    }
  ],
  "fallback": false,
  "mode": "rag",
  "latency_ms": 180.2,
  "request_id": "req_01H..."
}
```

Aturan:

- `sources` kosong untuk `di_luar_konteks`.
- `fallback: true` jika Gemini tidak dikonfigurasi, timeout, kuota habis, atau
  post-check menemukan angka yang tidak ada di konteks.
- `keluhan` selalu mengarahkan ke WhatsApp pengelola dan tetap menyertakan
  sumber aturan/kontak bila ada.

## 4. POST `/api/v1/chat/stream`

Request sama dengan `/chat`. Response `text/event-stream` dengan urutan event:

```
event: meta
data: {"request_id":"req_...","mode":"rag"}

event: token
data: {"text":"Ada, "}

event: sources
data: {"sources":[...],"intent":"tanya_ketersediaan","confidence":0.91,"fallback":false}

event: done
data: {"latency_ms":180.2}
```

Jika gagal setelah stream dimulai, kirim `event: error` dengan envelope error.
Klien wajib menutup `EventSource` setelah `done`.

## 5. POST `/api/v1/classify-intent`

Request:

```json
{
  "text": "Harga kamar AC berapa?",
  "mode": "local_tfidf"
}
```

- `mode`: `gemini_few_shot`, `gemini_zero_shot`, atau `local_tfidf`.
- Jika Gemini tidak dikonfigurasi, server otomatis memakai `local_tfidf` dan
  mengisi `fallback: true`.

Response `data`:

```json
{
  "intent": "tanya_harga",
  "confidence": 0.82,
  "reason": "Pertanyaan menyebut harga dan AC.",
  "top_k": [
    {"intent": "tanya_harga", "score": 0.82},
    {"intent": "tanya_fasilitas", "score": 0.11}
  ],
  "fallback": true,
  "mode": "local_tfidf",
  "latency_ms": 3.4
}
```

## 6. POST `/api/v1/predict-price`

Request:

```json
{
  "subdistrict": "Sukolilo",
  "gender_label": "putri",
  "kost_type_bucket": "standar",
  "size_m2": 12.0,
  "building_year": 2018,
  "facilities": ["AC", "Kasur", "WiFi", "K. Mandi Dalam"],
  "has_ac": true,
  "has_private_bathroom": true,
  "has_wifi": true,
  "has_hot_water": false,
  "has_car_parking": false,
  "is_furnished": true
}
```

Response `data`:

```json
{
  "predicted_price": 1550000,
  "currency": "IDR",
  "range": {"low": 1300000, "high": 1800000},
  "model_version": "price-hgb-v1",
  "feature_contributions": [
    {"feature": "size_m2", "impact": 120000},
    {"feature": "has_ac", "impact": 95000}
  ],
  "disclaimer": "Estimasi harga pasar berdasarkan 9.501 listing Mamikos Surabaya, bukan tarif resmi Kost Umik Susi."
}
```

`feature_contributions` boleh kosong jika model tidak mendukung kontribusi
per fitur. Harga selalu bilangan bulat Rupiah dan dibulatkan ke ribuan terdekat.

## 7. GET `/api/v1/rooms-analysis`

Response `data`:

```json
{
  "rooms": [
    {
      "room_code": "A1",
      "room_type": "Tipe A",
      "house": "depan",
      "floor": 1,
      "gender": "campur",
      "size_m2": 12.0,
      "status": "tersedia",
      "has_ac": true,
      "facilities": ["Kasur", "AC", "K. Mandi Dalam"],
      "actual_dummy_price": 1500000,
      "predicted_market_price": 1480000,
      "price_diff": -20000,
      "market_positioning": "Sesuai pasar",
      "cluster_label": "Standar Nyaman",
      "is_dummy": true,
      "updated_at": "2026-11-13"
    }
  ],
  "meta": {
    "rooms_total": 20,
    "rooms_available": 12,
    "is_dummy": true,
    "price_model_version": "price-hgb-v1",
    "cluster_model_version": "cluster-kmeans-v1"
  }
}
```

Catatan: `meta` di dalam `data` adalah metadata domain. Envelope tetap punya
`meta` transport di level atas.

## 8. POST `/api/v1/retrieve` (khusus UI demo internal)

Request:

```json
{"query": "AC kamar depan", "top_k": 5}
```

Response `data`:

```json
{
  "query": "AC kamar depan",
  "results": [
    {
      "doc_id": "room:A1",
      "type": "room",
      "title": "Kamar A1",
      "text": "Kamar A1 ...",
      "score": 0.84,
      "metadata": {"room_code": "A1", "status": "tersedia"}
    }
  ]
}
```

## 9. Halaman UI demo internal

| Method | Path | Fungsi |
|---|---|---|
| GET | `/` | Aplikasi UI demo internal |
| GET | `/ui/health-check` | Halaman diagnostik ringan |
| GET | `/ui/static/*` | CSS, JS, font |

UI wajib memanggil `/api/v1/*` dari browser. Tidak ada key di klien.

## 10. Contoh curl

```bash
curl -s http://localhost:8000/api/v1/health | python3 -m json.tool

curl -s -X POST http://localhost:8000/api/v1/chat \
  -H 'Content-Type: application/json' \
  -d '{"session_id":"demo","message":"Ada kamar AC yang kosong?"}' \
  | python3 -m json.tool

curl -s -X POST http://localhost:8000/api/v1/classify-intent \
  -H 'Content-Type: application/json' \
  -d '{"text":"Jam malam tutup jam berapa?","mode":"local_tfidf"}' \
  | python3 -m json.tool
```

## 11. Kompatibilitas

Kontrak ini kompatibel dengan draft `docs/KONTEKS-PROJECT.md` bagian 7.7.
Perbedaan yang disengaja:

- envelope penuh `success/data/error/meta` dipakai di semua endpoint;
- endpoint `/api/v1/chat/stream`, `/api/v1/rooms-analysis`, dan
  `/api/v1/retrieve` ditambahkan untuk kebutuhan UI demo internal;
- `gemini_configured: false` adalah kondisi sah, bukan error.
