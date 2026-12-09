# Asumsi Pipeline Clustering

1. Dataset default adalah 20 kamar Kost Umik Susi dari `data/dummy/umkm_rooms.json`.
   Dataset ini berstatus dummy dan bukan data produksi.
2. Dataset Mamikos tidak dipakai untuk clustering dan tidak ada approval yang
   diperlukan karena dataset default UMKM yang dipakai.
3. `price_monthly` bukan fitur clustering. Harga hanya dibaca post-hoc untuk
   profiling.
4. `status`, `available_from`, dan `description` bukan fitur karena merupakan
   status operasional atau teks bebas.
5. Seluruh kamar berada di satu lokasi dan berlabel gender `campur`, sehingga
   lokasi dan gender tidak dipakai sebagai fitur.
6. Fasilitas dinormalisasi ke nama kanonik sebelum dihitung. `facility_total`
   adalah jumlah fasilitas unik per kamar.
7. `floor` diperlakukan sebagai ordinal 1 dan 2.
8. Tidak ada baris yang dihapus dan tidak ada outlier yang dibuang. Dengan n=20,
   setiap kamar penting.
9. Feature set dibatasi 10 fitur agar rasio sampel-fitur tetap wajar.
10. k diuji pada 2, 3, dan 4. Konfigurasi dipilih dari stabilitas dan metrik
    internal, bukan dari keinginan mendapatkan jumlah segmen tertentu.
11. Label segmen diberikan dari urutan kekayaan fasilitas, bukan dari harga.
12. Cluster tidak boleh ditafsirkan sebagai permintaan, popularitas, atau kamar
    paling diminati.
13. Random seed 42 dipakai untuk split, inisialisasi, dan bootstrap.
14. Metrik Silhouette, DBI, dan CH dihitung pada representasi Euclidean. Untuk
    K-Prototypes dan K-Modes, nilai tersebut adalah aproksimasi.

Konfigurasi terpilih pada run ini: D dengan k=4.
