# Laporan Clustering 20 Kamar Kost Umik Susi

Dibuat: 2026-11-14T10:21:44.117585+00:00 · Dataset: 20 kamar UMKM dummy · Mamikos: tidak dipakai

## 1. Ringkasan

Pipeline stage-gate `autonomous-clustering` selesai. Sebanyak 20 kamar
disegmentasi dengan 10 fitur fisik dan fasilitas tanpa harga. Konfigurasi
terpilih adalah **D (agglomerative-ward) dengan
k=4**.

- Silhouette: **0.624696**
- Davies-Bouldin: **0.58758**
- Calinski-Harabasz: **23.557785**
- ARI seed: **1.0**
- ARI bootstrap: **0.84971**

## 2. Kepatuhan stage-gate

| Stage | Artefak | Status |
|---|---|---|
| 00 intake | `outputs/00_intake/00_data_source.md` | passed |
| 01 EDA | `outputs/01_eda/01_eda_report.md` | passed |
| 02 cleaning | `outputs/02_cleaning/02_cleaned_data.parquet` + `02_cleaning_log.md` | passed |
| 03 clustering | `outputs/03_clustering/03_clustering_comparison.json` + `03_clustering_run.py` | passed |
| 04 profiling | `outputs/04_profiling/04_cluster_profiles.md` | passed |

Hash feature matrix: `f334330153be0bf060212c5a6f6b79c7431b452eb151e394005ca4765b07a751`. Semua
konfigurasi memakai matriks sumber yang sama. K-Prototypes dan K-Modes memakai
representasi kategorik native, sedangkan K-Means dan Ward memakai one-hot.
Perbedaan ruang representasi dicatat dan metrik Euclidean untuk K-Prototypes
dan K-Modes adalah aproksimasi.

## 3. Perbandingan konfigurasi

| Config | Algoritma | k | Silhouette | DBI | CH | ARI seed | ARI bootstrap | Ukuran cluster |
|---|---|---:|---:|---:|---:|---:|---:|---|
| A | k-prototypes | 2 | 0.5179 | 0.7026 | 16.2 | 0.559 | 0.062 | 3, 17 |
| A | k-prototypes | 3 | 0.4561 | 0.8640 | 19.8 | 0.817 | 0.582 | 10, 7, 3 |
| A | k-prototypes | 4 | 0.5955 | 0.6287 | 23.1 | 0.815 | 0.770 | 6, 4, 7, 3 |
| B | k-means | 2 | 0.5175 | 0.8008 | 18.7 | 0.826 | 0.842 | 16, 4 |
| B | k-means | 3 | 0.4936 | 0.7545 | 20.4 | 0.598 | 0.536 | 6, 4, 10 |
| B | k-means | 4 | 0.6247 | 0.5876 | 23.6 | 0.872 | 0.920 | 6, 4, 6, 4 |
| C | k-modes | 2 | 0.3530 | 1.5895 | 5.0 | 0.260 | 0.418 | 12, 8 |
| C | k-modes | 3 | 0.5877 | 0.6401 | 25.2 | 0.659 | 0.623 | 10, 4, 6 |
| C | k-modes | 4 | 0.7891 | 0.4700 | 29.1 | 0.782 | 1.000 | 4, 6, 6, 4 |
| D | agglomerative-ward | 2 | 0.5175 | 0.8008 | 18.7 | 1.000 | 0.866 | 16, 4 |
| D | agglomerative-ward | 3 | 0.4936 | 0.7545 | 20.4 | 1.000 | 0.508 | 10, 4, 6 |
| D **dipilih** | agglomerative-ward | 4 | 0.6247 | 0.5876 | 23.6 | 1.000 | 0.850 | 4, 6, 6, 4 |

Aturan seleksi: filter konfigurasi dengan ARI seed minimal 0.90 dan ARI
bootstrap minimal 0.80, lalu pilih silhouette tertinggi. Holdout tidak
digunakan karena ini unsupervised. Harga tidak dipakai pada tahap ini.
Random seed tetap: 42. Runtime fitting per konfigurasi
berkisar 0.000130 sampai 0.017250 detik;
nilai per konfigurasi tercatat di JSON.

## 4. Profil segmen

| Segmen | n | Porsi | Median harga post-hoc | Median m2 | AC | Kamar mandi dalam | Kamar |
|---|---:|---:|---:|---:|---:|---:|---|
| Ekonomis Non-AC | 6 | 30.0% | Rp 475,000 | 6.5 | 0/6 | 0/6 | B7, B8, B9, B10, B11, B12 |
| Standar Non-AC | 4 | 20.0% | Rp 675,000 | 8.5 | 0/4 | 0/4 | A5, A6, A7, A8 |
| Luas Non-AC | 6 | 30.0% | Rp 600,000 | 9.0 | 0/6 | 1/6 | A3, A4, B3, B4, B5, B6 |
| Premium AC | 4 | 20.0% | Rp 1,350,000 | 11.5 | 4/4 | 4/4 | A1, A2, B1, B2 |

Harga di kolom profil adalah **post-hoc** dan tidak membentuk cluster.

## 5. Alasan pemilihan

Konfigurasi D (agglomerative-ward) dengan k=4 dipilih karena memiliki silhouette tertinggi di antara konfigurasi yang lolos ambang stabilitas (seed ARI >= 0.90 dan bootstrap ARI >= 0.80). Nilai aktual: silhouette 0.624696, DBI 0.58758, CH 23.557785, ARI seed 1.0, ARI bootstrap 0.84971. Selisih silhouette terhadap kandidat berikutnya 0.1071. Kandidat dengan silhouette lebih tinggi tetapi tidak lolos ambang stabilitas: C k=4 silhouette 0.789103 ARI seed 0.781748. Segmen yang terbentuk: 0=Premium AC, 1=Luas Non-AC, 2=Ekonomis Non-AC, 3=Standar Non-AC. Label diberikan dari urutan kekayaan fasilitas, bukan dari harga. Harga hanya dibaca post-hoc untuk profiling.

## 6. Keterbatasan

1. n=20, metrik internal tidak stabil dan tidak dapat digeneralisasi ke pasar.
2. Seluruh kamar di satu lokasi dan berlabel gender campur.
3. Harga dan status adalah data dummy.
4. Cluster bukan proksi permintaan atau kamar paling diminati.
5. Metrik Euclidean untuk K-Prototypes dan K-Modes adalah aproksimasi.
6. Label segmen adalah alat komunikasi internal.

## 7. Artefak

| Artefak | Path |
|---|---|
| Manifest | `outputs/run_manifest.json` |
| Data source | `outputs/00_intake/00_data_source.md` |
| EDA | `outputs/01_eda/01_eda_report.md` |
| Data bersih | `outputs/02_cleaning/02_cleaned_data.parquet` |
| Cleaning log | `outputs/02_cleaning/02_cleaning_log.md` |
| Perbandingan | `outputs/03_clustering/03_clustering_comparison.json` |
| Script reproduksi | `outputs/03_clustering/03_clustering_run.py` |
| Profil | `outputs/04_profiling/04_cluster_profiles.md` |
| Model bundle | `ai/models/cluster_model.joblib` |
| Metadata | `ai/models/cluster_meta.json` |
| Assignment | `ai/models/cluster_assignments.json` |
| Asumsi | `outputs/assumptions.md` |
