# Dataset Card: Intent Klasifikasi Kost Umik Susi

Status: **dummy terkurasi**. Dataset ini bukan data produksi dan belum
diverifikasi oleh penghuni atau pengelola. Ganti dengan dataset dari PIC tanpa
mengubah kode validasi.

| Item | Nilai |
|---|---|
| File | `data/dummy/intent_examples.json` |
| Versi dataset | `2.1.0` |
| Tanggal update | `2026-11-14` |
| Jumlah contoh | **196** |
| Jumlah kelas | **8** |
| Jumlah template group | **55** |
| Rasio kelas | **1.50 : 1** (batas 1 : 1.5) |
| Kebocoran grup antar-split | **0** |
| Validator | `python3 -m ai.src.intent.dataset` |

## 1. Tujuan dan penggunaan

Dataset dipakai untuk merancang prompt few-shot, memilih contoh retrieval,
mengukur klasifikasi intent, dan menguji routing chatbot. Dataset **bukan**
sumber fakta harga, fasilitas, atau status kamar. Fakta hanya berasal dari
corpus RAG UMKM.

## 2. Taksonomi 8 kelas dan batas kelas

| Intent | Definisi | Contoh pemicu | Bukan kelas ini |
|---|---|---|---|
| `tanya_harga` | Biaya sewa, deposit, listrik, air, admin, pembayaran, nego. | "Berapa sewa per bulan?", "Depositnya berapa?" | Status kamar, aturan tamu. |
| `tanya_fasilitas` | Fasilitas kamar atau bersama. | "Ada AC?", "WiFi kencang?" | Aturan memakai dapur. |
| `tanya_ketersediaan` | Ketersediaan, status kamar, booking, survei. | "Kamar B2 kosong?", "Cara booking?" | Harga kamar. |
| `tanya_lokasi` | Alamat, peta, jarak, akses, lingkungan. | "Dekat UBAYA?", "Alamatnya di mana?" | Aturan kos. |
| `tanya_aturan` | Aturan tamu, jam malam, masak, hewan, gender, minimal sewa. | "Boleh bawa tamu?", "Jam malam?" | Harga deposit. |
| `keluhan` | Laporan kerusakan atau gangguan yang sudah terjadi. | "AC rusak", "WiFi lambat". | Pertanyaan apakah ada AC. |
| `sapaan_umum` | Sapaan, pembuka, terima kasih, penutup. | "Halo", "Makasih infonya". | Pertanyaan faktual. |
| `di_luar_konteks` | Topik di luar kos. | Resep, cuaca, politik, coding, kesehatan. | Pertanyaan tentang kos. |

Aturan batas yang dipakai:

1. Pertanyaan biaya selalu `tanya_harga`, termasuk deposit dan listrik.
2. Pertanyaan ketersediaan fisik atau proses sewa selalu
   `tanya_ketersediaan`, termasuk booking dan survei.
3. Kalimat yang menyatakan masalah yang sedang dialami selalu `keluhan`,
   bukan `tanya_fasilitas`.
4. Sapaan yang langsung diikuti pertanyaan faktual diberi label sesuai
   pertanyaan faktualnya. Sapaan murni tetap `sapaan_umum`.
5. Topik umum yang tidak bisa dijawab dari corpus UMKM diberi label
   `di_luar_konteks`.

## 3. Distribusi kelas aktual

| Intent | Contoh | Porsi | few_shot | val | test | Grup |
|---|---:|---:|---:|---:|---:|---:|
| `tanya_harga` | 22 | 11.2% | 12 | 4 | 6 | 6 |
| `tanya_fasilitas` | 22 | 11.2% | 12 | 4 | 6 | 6 |
| `tanya_ketersediaan` | 22 | 11.2% | 12 | 4 | 6 | 6 |
| `tanya_lokasi` | 22 | 11.2% | 12 | 4 | 6 | 6 |
| `tanya_aturan` | 31 | 15.8% | 17 | 8 | 6 | 10 |
| `keluhan` | 22 | 11.2% | 12 | 4 | 6 | 6 |
| `sapaan_umum` | 22 | 11.2% | 12 | 4 | 6 | 6 |
| `di_luar_konteks` | 33 | 16.8% | 14 | 4 | 15 | 9 |
| **Total** | **196** | **100%** | **103** | **36** | **57** | **55** |

Jumlah template group per kelas:

| Intent | Grup |
|---|---:|
| `tanya_harga` | 6 |
| `tanya_fasilitas` | 6 |
| `tanya_ketersediaan` | 6 |
| `tanya_lokasi` | 6 |
| `tanya_aturan` | 10 |
| `keluhan` | 6 |
| `sapaan_umum` | 6 |
| `di_luar_konteks` | 9 |

Rasio kelas dihitung dari kelas terbesar dibagi kelas terkecil. Nilai aktual
**1.50 : 1**, di bawah batas **1 : 1.5**. Kelas
`di_luar_konteks` sengaja lebih besar karena dipakai untuk uji refusal dan
guardrail.

## 4. Distribusi split aktual

| Split | Contoh | Porsi |
|---|---:|---:|
| `few_shot` | 103 | 52.6% |
| `val` | 36 | 18.4% |
| `test` | 57 | 29.1% |

Kelas `di_luar_konteks` pada split test: **15 contoh** (syarat
minimal 15). Sebaran lengkap: few_shot 14, val 4,
test 15.

## 5. Distribusi gaya bahasa aktual

| Intent | formal | santai | slang | typo |
|---|---:|---:|---:|---:|
| `tanya_harga` | 6 | 6 | 5 | 5 |
| `tanya_fasilitas` | 6 | 6 | 5 | 5 |
| `tanya_ketersediaan` | 6 | 6 | 5 | 5 |
| `tanya_lokasi` | 6 | 6 | 5 | 5 |
| `tanya_aturan` | 10 | 7 | 6 | 8 |
| `keluhan` | 6 | 6 | 5 | 5 |
| `sapaan_umum` | 6 | 6 | 5 | 5 |
| `di_luar_konteks` | 9 | 8 | 8 | 8 |
| **Total** | **55** | **51** | **44** | **46** |

Gaya `typo` meniru salah ketik yang wajar, bukan merusak kata kunci utama.
Gaya `slang` memakai bentuk percakapan seperti "gak", "brp", "dong". Gaya
`formal` memakai kalimat lengkap. Gaya `santai` berada di antara formal dan
slang.

## 6. Protokol split anti-leakage

1. Unit split adalah `template_group_id`, bukan baris.
2. Semua parafrasa dalam satu grup wajib berada pada split yang sama.
3. Grup dipilih ke `few_shot`, `val`, atau `test` sebelum contoh ditulis.
4. Validator menghitung irisan grup antar-split dan gagal jika ada satu saja.
5. Rasio kelas dijaga saat memilih grup: setiap kelas punya minimal satu grup
   di `few_shot`, `val`, dan `test`, kecuali `di_luar_konteks` yang punya
   porsi test lebih besar.
6. Teks duplikat persis ditolak agar tidak ada kebocoran lewat salinan.

Hasil validasi saat ini: **0 grup bocor**
dan **0 error**.

## 7. Penanganan keseimbangan kelas

1. Kurasi grup dilakukan per kelas, bukan menambah baris acak.
2. Setiap kelas memiliki 22 sampai
   33 contoh.
3. Rasio maksimal 1 : 1.5 dicek otomatis oleh validator.
4. Saat training atau pemilihan few-shot, gunakan sampling stratifikasi per
   kelas dan laporkan macro-F1, bukan accuracy saja.
5. Kelas `di_luar_konteks` diprioritaskan pada test untuk mengukur refusal.

## 8. Keterbatasan

1. Seluruh contoh adalah dummy buatan tim, bukan pertanyaan nyata calon
   penghuni.
2. Distribusi topik belum mewakili semua kecamatan atau semua tipe pencari
   kos.
3. Gaya `typo` tidak mencakup semua pola salah ketik, misalnya penyingkatan
   ekstrem atau campuran bahasa daerah.
4. Label `sapaan_umum` dan pertanyaan singkat dapat tumpang tindih secara
   semantik. Aturan prioritas pada bagian 2 dipakai untuk menjaganya.
5. Dataset ini tidak boleh dipakai untuk mengevaluasi kebenaran fakta. Untuk
   itu gunakan corpus RAG dan test set retrieval.

## 9. Reproduksi

```bash
python3 -m ai.src.intent.dataset
```

Validator menulis ulang dataset card ini dan ringkasan mesin di
`reports/intent_dataset_summary.json`.
