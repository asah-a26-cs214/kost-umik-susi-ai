# Spec 9 — Pola pembayaran sintetis

**Data simulasi. SIMULASI — bukan data usaha Kost Umik Susi.**

Tujuan latihan ini adalah membantu pengelola memahami cara memeriksa catatan jatuh tempo secara manual. Tidak ada penilaian terhadap orang atau perkiraan tunggakan usaha.

## Data dan waktu pengamatan

**[asumsi]** 200 kode kontrak buatan, enam tagihan per kontrak, Januari–Juni 2026. Empat skenario sama besar mencakup tepat waktu, kadang terlambat, sering terlambat dan belum lunas. Nominal diacak terpisah dari skenario. Tidak ada demografi. Validasi memeriksa label, tanggal, nominal dan satu tagihan per kontrak per bulan sebelum pelatihan.

Per 31 Mei, R mengukur hari sejak jatuh tempo terakhir yang terlewat (152 jika selalu tepat waktu), F menghitung tagihan terlambat dan M adalah sisa tagihan dibagi total yang sudah ditagihkan. Rasio mengurangi pengaruh perbedaan harga. Median hari terlambat dihitung dari keterlambatan positif atau nol jika tidak ada. Lama tunggakan terbuka berhenti pada tanggal acuan. Proporsi tepat waktu hanya untuk deskripsi agar frekuensi tidak digunakan dua kali.

## Perbandingan

**[asumsi]** StandardScaler satu kali pada empat fitur yang sama. K-Means (20 inisialisasi) dan Agglomerative (Ward) masing-masing tiga kelompok, jarak Euclidean. Seed 42. Stabilitas membandingkan label penuh terhadap pelatihan ulang pada 20 subsampel identik berisi 80% kontrak tanpa pengembalian menggunakan Adjusted Rand Index (ARI).

| Metode | Silhouette ↑ | Davies-Bouldin ↓ | Calinski-Harabasz ↑ | ARI rata-rata | ARI terendah |
| --- | ---: | ---: | ---: | ---: | ---: |
| K-Means | 0,655 | 0,601 | 418,970 | 0,998 | 0,983 |
| Agglomerative | 0,643 | 0,613 | 405,473 | 0,852 | 0,741 |

**K-Means** dipilih untuk ilustrasi menurut Silhouette tertinggi. Jika seri, urutkan menurut Davies-Bouldin terendah lalu Calinski-Harabasz tertinggi. Panah menunjukkan arah yang lebih baik. ARI mendekati satu menunjukkan kelompok lebih konsisten ketika sebagian sampel dikeluarkan.

## Profil dan pemeriksaan periode berikutnya

Nilai berikut adalah rata-rata per kelompok. R dan median keterlambatan dalam hari, F dalam jumlah tagihan, M dalam persen. Juni baru dibuka setelah pengelompokan. Kode G hanya berlaku dalam satu metode.

| Metode | Grup | n | R | F | M (%) | Median hari | Tepat waktu Jan–Mei (%) | Terlambat Juni (%) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| K-Means | G0 | 77 | 146,71 | 0,17 | 0,00 | 2,64 | 96,62 | 9,09 |
| K-Means | G1 | 86 | 36,87 | 3,52 | 2,79 | 14,11 | 29,53 | 61,63 |
| K-Means | G2 | 37 | 34,97 | 4,05 | 52,97 | 53,58 | 18,92 | 94,59 |
| Agglomerative | G0 | 38 | 34,74 | 4,08 | 52,63 | 52,30 | 18,42 | 92,11 |
| Agglomerative | G1 | 82 | 143,07 | 0,28 | 0,00 | 3,13 | 94,39 | 12,20 |
| Agglomerative | G2 | 80 | 33,88 | 3,60 | 2,50 | 14,43 | 28,00 | 62,50 |

![Keterlambatan simulasi selama pembentukan kelompok dan pada Juni](figures/clustering-comparison.png)

Pada K-Means, G2 memiliki rata-rata porsi belum lunas tertinggi (52,97%). Dalam latihan, mulai dengan mencocokkan bukti pembayaran dengan tanggal serta sisa nominal di buku sebelum melakukan tindak lanjut manual.

Pola ini dipengaruhi pembangkit dan jendela pengamatan pendek. Empat skenario pembangkit tidak harus bertepatan dengan tiga kelompok. Data Juni hanya pemeriksaan deskriptif satu bulan. Hasil ini tidak membuktikan kemampuan memprediksi keterlambatan atau kelayakan seorang penghuni.

Jalankan `python -m pipelines.clustering_comparison` dari `ml/`. [Metrik dan sidik matriks](../../data/data-science/simulated/clustering-comparison/results.json) • [Kamus data](../../data/data-science/data-dictionary.md).
