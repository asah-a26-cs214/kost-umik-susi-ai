# 04 - Profil Cluster 20 Kamar Kost Umik Susi

Konfigurasi terpilih: **D (agglomerative-ward), k=4**.
Silhouette 0.624696, DBI 0.58758,
CH 23.557785, ARI seed 1.0,
ARI bootstrap 0.84971.

Harga pada bagian ini dibaca **post-hoc** setelah cluster terbentuk. Harga tidak
pernah dipakai untuk membentuk cluster.

## Segmen Ekonomis Non-AC (cluster 2)

- Jumlah kamar: **6 (30.0%)**.
- Harga bulanan median **post-hoc, bukan fitur clustering**: Rp 475,000 (rentang Rp 450,000 sampai Rp 500,000).
- Ukuran median: 6.5 m2. Fasilitas unik median: 11.
- Fasilitas: AC 0/6, kamar mandi dalam 0/6, TV 0/6, kulkas 0/6, dispenser 0/6.
- Gender: {'campur': 6}. Tipe kamar: tipe_c (6). Rumah: belakang (6).
- Status operasional untuk audit: tersedia (3), terisi (2), belum_terkonfirmasi (1).
- Kamar: B7, B8, B9, B10, B11, B12.
- Interpretasi bisnis: Segmen dasar tanpa AC dan mayoritas kamar mandi luar. Nilai utamanya adalah harga terjangkau dan fasilitas bersama.
- Rekomendasi: Pertahankan sebagai pilihan hemat. Komunikasikan fasilitas bersama seperti WiFi, dapur, parkir motor, dan area jemur.

## Segmen Standar Non-AC (cluster 3)

- Jumlah kamar: **4 (20.0%)**.
- Harga bulanan median **post-hoc, bukan fitur clustering**: Rp 675,000 (rentang Rp 650,000 sampai Rp 700,000).
- Ukuran median: 8.5 m2. Fasilitas unik median: 11.
- Fasilitas: AC 0/4, kamar mandi dalam 0/4, TV 0/4, kulkas 0/4, dispenser 0/4.
- Gender: {'campur': 4}. Tipe kamar: tipe_b (4). Rumah: depan (4).
- Status operasional untuk audit: tersedia (2), terisi (1), belum_terkonfirmasi (1).
- Kamar: A5, A6, A7, A8.
- Interpretasi bisnis: Segmen dasar tanpa AC dan mayoritas kamar mandi luar. Nilai utamanya adalah harga terjangkau dan fasilitas bersama.
- Rekomendasi: Pertahankan sebagai pilihan hemat. Komunikasikan fasilitas bersama seperti WiFi, dapur, parkir motor, dan area jemur.

## Segmen Luas Non-AC (cluster 1)

- Jumlah kamar: **6 (30.0%)**.
- Harga bulanan median **post-hoc, bukan fitur clustering**: Rp 600,000 (rentang Rp 550,000 sampai Rp 850,000).
- Ukuran median: 9.0 m2. Fasilitas unik median: 11.
- Fasilitas: AC 0/6, kamar mandi dalam 1/6, TV 0/6, kulkas 0/6, dispenser 0/6.
- Gender: {'campur': 6}. Tipe kamar: tipe_b (6). Rumah: belakang (4), depan (2).
- Status operasional untuk audit: tersedia (4), terisi (2).
- Kamar: A3, A4, B3, B4, B5, B6.
- Interpretasi bisnis: Segmen non-AC dengan ukuran di atas segmen ekonomis. Privasi kamar mandi dalam hanya dimiliki sebagian kecil kamar, sehingga nilai utamanya adalah ruang yang lebih lega.
- Rekomendasi: Tonjolkan ukuran kamar dan fasilitas bersama. Posisikan harga sedikit di atas segmen ekonomis.

## Segmen Premium AC (cluster 0)

- Jumlah kamar: **4 (20.0%)**.
- Harga bulanan median **post-hoc, bukan fitur clustering**: Rp 1,350,000 (rentang Rp 1,250,000 sampai Rp 1,500,000).
- Ukuran median: 11.5 m2. Fasilitas unik median: 12.
- Fasilitas: AC 4/4, kamar mandi dalam 4/4, TV 4/4, kulkas 2/4, dispenser 2/4.
- Gender: {'campur': 4}. Tipe kamar: tipe_a (4). Rumah: depan (2), belakang (2).
- Status operasional untuk audit: tersedia (3), terisi (1).
- Kamar: A1, A2, B1, B2.
- Interpretasi bisnis: Segmen dengan fasilitas paling lengkap. AC dan kamar mandi dalam menjadi pembeda utama. Segmen ini layak diposisikan sebagai pilihan atas.
- Rekomendasi: Pertahankan fasilitas AC, TV, kulkas, dan dispenser. Gunakan segmen ini sebagai acuan harga atas internal, bukan sebagai klaim permintaan.


## Mengapa konfigurasi ini dipilih

Konfigurasi D (agglomerative-ward) dengan k=4 dipilih karena memiliki silhouette tertinggi di antara konfigurasi yang lolos ambang stabilitas (seed ARI >= 0.90 dan bootstrap ARI >= 0.80). Nilai aktual: silhouette 0.624696, DBI 0.58758, CH 23.557785, ARI seed 1.0, ARI bootstrap 0.84971. Selisih silhouette terhadap kandidat berikutnya 0.1071. Kandidat dengan silhouette lebih tinggi tetapi tidak lolos ambang stabilitas: C k=4 silhouette 0.789103 ARI seed 0.781748. Segmen yang terbentuk: 0=Premium AC, 1=Luas Non-AC, 2=Ekonomis Non-AC, 3=Standar Non-AC. Label diberikan dari urutan kekayaan fasilitas, bukan dari harga. Harga hanya dibaca post-hoc untuk profiling.

## Keterbatasan

1. n=20 kamar, sehingga metrik internal sensitif terhadap satu kamar saja.
2. Seluruh kamar berada di satu lokasi dan berlabel gender campur.
3. Harga dan status adalah data dummy.
4. Segmentasi tidak mengukur permintaan, popularitas, atau kamar paling diminati.
5. K-Prototypes dan K-Modes memakai metrik Euclidean sebagai aproksimasi.
6. Label segmen adalah alat komunikasi internal, bukan label resmi UMKM.

## Konfirmasi kebijakan fitur

- `price_monthly` tidak ada di `FEATURES` dan tidak dipakai saat fitting.
- Assertion `build_cleaned` memeriksa substring `price` pada nama fitur.
- Dataset Mamikos tidak dipakai untuk clustering.
- Harga hanya muncul pada profil post-hoc di atas.
