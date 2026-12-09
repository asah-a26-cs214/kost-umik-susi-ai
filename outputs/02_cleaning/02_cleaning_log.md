# 02 - Cleaning Log Clustering

## Ringkasan baris

| Item | Jumlah |
|---|---:|
| Baris input | 20 |
| Baris dihapus | 0 |
| Baris output | 20 |
| Kolom input view mentah | 15 |
| Kolom output bersih | 16 |
| Fitur clustering | 10 |

Tidak ada baris yang dihapus. Seluruh 20 kamar dipertahankan.

## Kolom yang tidak dibawa ke fitur

| Kolom | Keputusan | Alasan |
|---|---|---|
| `description` | drop dari fitur | Teks bebas, berpotensi memuat harga |
| `available_from` | drop dari fitur | Ketersediaan, bukan atribut fisik |
| `updated_at` | drop dari fitur | Metadata |
| `is_dummy` | drop dari fitur | Metadata |
| `gender` | drop dari fitur | Konstan `campur` |
| `status` | simpan untuk audit | Bukan fitur, bukan target |
| `price_monthly` | simpan untuk post-hoc | Dilarang menjadi fitur |
| `facilities_normalized` | simpan untuk audit | Teks turunan, bukan fitur langsung |

## Normalisasi fasilitas

Aturan: casefold, hapus titik/koma/slash, rapikan spasi, lalu map ke nama
kanonik. Contoh: `K. Mandi Dalam` menjadi `k_mandi_dalam`, `Kipas Angin`
menjadi `kipas_angin`.

| Fasilitas ternormalisasi | Jumlah kamar |
|---|---:|
| `jemuran` | 20 |
| `kasur` | 20 |
| `kursi` | 20 |
| `lemari` | 20 |
| `meja` | 20 |
| `parkir_motor` | 20 |
| `wifi` | 20 |
| `ventilasi` | 16 |
| `kipas_angin` | 16 |
| `jendela` | 16 |
| `k_mandi_luar` | 15 |
| `k_mandi_dalam` | 5 |
| `ac` | 4 |
| `shower` | 4 |
| `tv` | 4 |
| `dispenser` | 2 |
| `kulkas` | 2 |

## Imputasi dan indikator missing

| Kolom | Missing | Tindakan |
|---|---:|---|
| `room_type` | 0 | fallback `unknown` plus indikator `room_type_missing` |
| `size_m2` | 0 | tidak ada imputasi, tidak ada missing |
| `floor` | 0 | tidak ada imputasi, tidak ada missing |

Indikator `room_type_missing` disimpan di parquet untuk audit, tetapi tidak
masuk ke 10 fitur clustering karena seluruh nilainya nol pada dataset ini.

## Encoding dan scaling

- Parquet menyimpan nilai mentah yang sudah dinormalisasi.
- Konfigurasi A memakai K-Prototypes: numerik `StandardScaler`, kategorik native.
- Konfigurasi B dan D memakai one-hot untuk kategorik dan `StandardScaler` untuk numerik.
- Konfigurasi C memakai K-Modes pada kategorik saja.
- Scaling dan encoding dilakukan di stage 3 agar parquet tetap menjadi sumber tunggal.

## Keputusan outlier

Tidak ada outlier IQR pada `size_m2`. Terdapat 3 outlier harga IQR, yaitu
kamar ber-AC premium. Tidak ada winsorization atau penghapusan baris. Dengan
n=20, setiap baris mewakili satu kamar nyata (dummy) dan harus tetap terlihat.
Harga juga bukan fitur clustering.

## Feature matrix

Fitur final (10):

`size_m2`, `facility_total`, `floor`, `has_ac`, `has_private_bathroom`, `has_tv`, `has_kulkas`, `has_dispenser`, `house`, `room_type`

Assertion: tidak ada nama fitur yang mengandung `price`. Hash feature matrix:
`f334330153be0bf060212c5a6f6b79c7431b452eb151e394005ca4765b07a751`.

## Gate G2

Status: **passed**. Parquet dapat dibaca, jumlah baris 20 sama dengan input
dikurangi 0 drop, feature list tidak memuat harga, cleaning log ada, dan hash
matriks tercatat.
