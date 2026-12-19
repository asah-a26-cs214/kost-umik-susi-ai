# Laporan Analisis Data Pasar Kost — Kost Umik Susi

> **Disetujui pemilik repo, 8 Desember 2026.** Butir yang masih terbuka tercatat di lampiran I.

Disusun 7 Desember 2026 dan direvisi 8 Desember 2026 oleh saya, Abhista, pemilik spec 7 `room-data-analysis` (Revisi 2). Data kamar Kost Umik Susi adalah potret katalog pada 7 Desember 2026. Laporan ini punya dua bagian. Bagian depan ditulis untuk pemilik dan pengelola. Lampiran teknis di bawahnya ditulis untuk penilai dan memuat semua tabel, definisi, dan cara mengulang hitungannya.

---

## Bagian depan: ringkasan untuk pemilik dan pengelola

### Masalahnya

Pada wawancara 21 Oktober 2026, pengelola bercerita bahwa selama sekitar empat tahun dikelola, kost ini baru sekali penuh. Promosi masih mengandalkan mulut ke mulut dan grup kampus. Kamar ber-AC paling dicari, padahal baru 4 dari sekitar 20 kamar. Ada pesaing tepat di seberang. Pemilik juga kesulitan membaca catatan dalam bentuk Excel.

Saya mencoba menjawab dengan data yang benar-benar ada: harga dan fasilitas kost lain di sekitar, data kamar Kost Umik Susi sendiri di katalog, dan data pemakaian katalog yang baru mulai terkumpul. Data pasar berasal dari 9.500 iklan kost Surabaya di Mamikos yang dikumpulkan anggota tim sekitar 12 November 2026; berkas yang sama ada di folder `data/` repo layanan AI ini, yang kini terbuka untuk umum. Syarat penggunaan Mamikos belum diperiksa, dan saya hanya memakainya untuk analisis internal.

### Lima temuan utama

**1. Harga pasar di Rungkut terbagi ke empat tingkat.** Saya membandingkan kamar menurut dua hal yang paling membedakan harga: ada AC atau tidak, dan kamar mandinya di dalam atau di luar. Separuh iklan di tengah berada pada kisaran berikut:

- tanpa AC, kamar mandi luar: Rp600.000 sampai Rp850.000 (nilai tengah Rp750.000);
- tanpa AC, kamar mandi dalam: Rp700.000 sampai Rp1.000.000 (nilai tengah Rp800.000);
- AC, kamar mandi luar: Rp1.000.000 sampai Rp1.395.000 (nilai tengah Rp1.200.000);
- AC, kamar mandi dalam: Rp1.250.000 sampai Rp1.600.000 (nilai tengah Rp1.450.000).

Ini harga yang tertulis di iklan, bukan harga yang akhirnya disepakati penyewa.

**2. AC berkaitan dengan harga yang jauh lebih tinggi.** Di Rungkut, kamar AC diiklankan sekitar Rp450.000 sampai Rp650.000 lebih mahal per bulan daripada kamar tanpa AC dengan kamar mandi sejenis. Pola yang sama muncul di lima kecamatan tetangga, dan tetap muncul walaupun listrik dibayar terpisah oleh penghuni. Model perkiraan harga yang saya latih juga menempatkan AC sebagai faktor paling berpengaruh dalam model, jauh di atas faktor lain. Ini hubungan dalam data iklan, bukan bukti bahwa memasang AC pasti menaikkan pendapatan.

**3. Harga Kost Umik Susi ada di batas bawah pasar untuk jenis kamarnya, tetapi kamarnya juga lebih kecil.** Pada 7 Desember ada 20 kamar di katalog: 4 kamar AC dan 16 kamar tanpa AC, semuanya dengan kamar mandi luar.

- Kamar AC dipasang Rp1.000.000, tepat di batas bawah kisaran tengah kamar AC kamar mandi luar di Rungkut. Luasnya 9 m², sama dengan nilai tengah luas iklan sejenis.
- Kamar tanpa AC dipasang Rp600.000, juga tepat di batas bawah kisarannya. Namun 15 dari 16 kamar itu berukuran 6 m², sedangkan iklan sejenis di Rungkut umumnya 9 m². Kalau dihitung per meter persegi, kamar 6 m² itu Rp100.000 per m², sedikit di atas kisaran tengah pasar (Rp58.333 sampai Rp94.444 per m²).

Jadi untuk kamar tanpa AC, harga totalnya di batas bawah, tetapi per meter perseginya sedikit lebih mahal daripada pasar. Ini potret pada satu tanggal, bukan penilaian apakah harga sudah benar.

**4. Fasilitas dasar sudah setara pasar, beberapa fasilitas umum belum tercatat.** Semua 20 kamar mencatat kasur, lemari, kursi, dan Wi-Fi. Profil kost mencatat parkir motor, CCTV, Wi-Fi bersama, ruang jemur, ruang cuci, ruang tamu, TV bersama, kunci gerbang untuk penghuni, dan dekat warung. Ini sejalan dengan fasilitas yang paling umum di Rungkut: parkir motor ada di 95,6% iklan, kasur 90,9%, lemari 85,6%, dan Wi-Fi 77,8%. Pengelola mengonfirmasi listrik sudah termasuk harga kamar, kecuali setrika atau alat listrik watt tinggi lain yang dikenai biaya tambahan; besarnya belum tercatat. Di Rungkut, hanya 27,4% iklan yang mencantumkan listrik termasuk. Itu nilai tambah yang layak disebut jelas. Yang belum dicentang di kamar mana pun adalah meja belajar (ada di 71,0% iklan Rungkut), kloset duduk (68,8%), dan shower (59,4%). Belum dicentang belum tentu berarti tidak ada.

**5. Hampir semua kamar terisi, tetapi naik-turunnya hunian dan saluran promosi belum bisa dibaca.** Pada 7 Desember, 19 kamar tercatat terisi, 1 tersedia, dan tidak ada yang belum terkonfirmasi. Status ini diisi pengelola di panel dan terakhir diperbarui 4 Desember. Data pemakaian katalog baru terkumpul beberapa hari: 55 kunjungan dalam 4 hari, 3 ketukan tombol WhatsApp dalam 2 hari, dan 430 jawaban chatbot dalam 7 hari. Angka itu masih bercampur dengan uji coba saat aplikasi dipasang, dan saya tidak bisa memisahkannya. Karena itu saya belum menarik kesimpulan tentang saluran promosi mana yang paling efektif.

### Rekomendasi sebagai bahan pertimbangan

Semua poin di bawah adalah bahan pertimbangan untuk pemilik dan pengelola, bukan janji kenaikan hunian atau pendapatan. Keputusan harga, fasilitas, dan promosi tetap di tangan pemilik.

**Sudah berjalan, tinggal dilanjutkan**

1. *Data kamar sudah lengkap di katalog.* Ke-20 kamar punya harga, ukuran, dan daftar fasilitas. Langkah lanjutnya: perbarui status setiap kali ada penghuni masuk atau keluar, dan centang meja belajar, kloset duduk, atau shower bila memang ada di kamar.
2. *Pencatatan pemakaian katalog sudah berjalan sejak 1 Desember.* Langkah lanjutnya: biarkan berjalan sekurangnya empat minggu sebelum dibaca, dan catat tanggal kapan uji coba selesai supaya angka sesudahnya bisa dibaca terpisah.
3. *Fitur bagikan dan poster sudah tersedia.* Sampai 7 Desember belum ada kunjungan yang tercatat dari poster maupun dari pesan bagikan. Langkah lanjutnya: pakai keduanya saat ada kamar kosong, lalu lihat angkanya setelah empat minggu.

**Tetap berlaku, diperbarui dengan data baru**

4. *Menambah kamar AC.* Data pasar menunjukkan selisih harga iklan sekitar Rp450.000 sampai Rp650.000 per bulan, dan model terbaru tetap menempatkan AC di urutan pertama. Keputusan ini tetap perlu dihitung dengan angka nyata dari pengelola: biaya beli dan pasang AC, kebutuhan daya, perawatan, dan tambahan tagihan listrik. Ini penting karena listrik sudah termasuk harga kamar (alat watt tinggi seperti setrika dikenai biaya tambahan, besarnya belum tercatat). Laporan ini sengaja tidak mencantumkan angka biaya.
5. *Memakai kisaran pasar sebagai pembanding, bukan patokan kaku.* Harga kamar AC dan tanpa AC sekarang sama-sama di batas bawah kisaran tengah Rungkut. Pada wawancara Desember 2026 disebut tarif Rp600 ribu untuk penghuni lama kamar tanpa AC dan Rp700 ribu untuk penghuni baru mulai Juli. Keduanya masih perlu dikonfirmasi dari rekaman, dan laporan ini tetap memakai harga yang diisi di panel. Bila kelak Rp700.000 dipakai, angka itu masih berada di dalam kisaran tengah kamar tanpa AC kamar mandi luar di Rungkut.

**Baru, dari potret 7 Desember**

6. *Kamar yang masih kosong.* Satu-satunya kamar tersedia adalah kamar tanpa AC berukuran 6 m² dengan harga Rp600.000. Harga totalnya di batas bawah segmennya, tetapi per meter perseginya di atas kisaran tengah pasar. Saat menawarkan kamar ini, yang lebih kuat ditonjolkan adalah harga total yang rendah dan listrik yang sudah termasuk, bukan luasnya, dengan menyebut jelas bahwa setrika dan alat listrik watt tinggi lain dikenai biaya tambahan.
7. *Pekerjaan lanjutan.* Pengelompokan pasar (spec 9, clustering) bisa membantu melihat kost mana yang paling mirip dengan Kost Umik Susi. Objek datanya masih menunggu keputusan saya sebagai pemilik repo.

### Keterbatasan

- Harga pasar adalah harga iklan pada satu hari (12 November 2026), dan hanya mencakup kost yang beriklan di Mamikos.
- Perbandingan AC menunjukkan hubungan, bukan sebab-akibat.
- Data kamar Kost Umik Susi adalah isian panel pada 7 Desember 2026. Fasilitas yang tidak dicentang belum tentu tidak ada.
- Data pemakaian katalog baru beberapa hari dan masih bercampur dengan uji coba.
- Sebaran jenis pertanyaan chatbot berasal dari dataset yang sebagian besar dibuat tim, bukan dari pengunjung nyata.

---

## Lampiran teknis

### A. Sumber data dan tata kelola

| Sumber | Isi | Tata kelola |
| --- | --- | --- |
| Iklan kost Surabaya (Mamikos, eksternal) | `kos_surabaya_clean.csv`, 9.500 baris × 158 kolom, SHA-256 `97a622dec9acf69f4a79f473af756ae0b7cd99579f32e64bbbb4512b24f714ff`, rentang `scraped_at` 2026-11-12 07:25:38 sampai 11:48:30 UTC | Hasil *scraping* anggota tim (Andi) sekitar 12 November 2026. Di repo kerja analisis, berkas ini disimpan di luar repo dan tidak pernah di-commit (`ml/tests/test_boundaries.py`). Berkas yang sama (SHA-256 sama) ada di `data/kos_surabaya_clean.csv` repo layanan AI ini, yang kini terbuka untuk umum. Syarat penggunaan Mamikos belum diperiksa; risiko diterima pemilik repo. Dipakai untuk analisis dan perkiraan harga internal. Keluaran hanya agregat dengan `n >= 10`, tanpa baris iklan, `listing_id`, URL, atau koordinat. |
| Potret kamar Kost Umik Susi | `data/clean/rooms-snapshot-2026-12-07.csv`, 20 kamar | Satu kali eksekusi baca-saja `web/scripts/export-rooms-snapshot.ts` ke Firestore produksi (`log-1418`). Hanya kamar aktif, terverifikasi, dan bukan simulasi. Ukuran kamar adalah isian tim lewat panel yang sudah dicek pemilik repo pada 8 Desember 2026, dan dipakai apa adanya walau wawancara Desember menyebut 3 × 4 m untuk rumah belakang. Tanpa nama kamar, data penghuni, alamat, koordinat, atau nomor WhatsApp. |
| Potret profil kost | `data/clean/kost-profile-snapshot-2026-12-07.csv`, 12 butir | Eksekusi yang sama. Hanya 11 fasilitas bersama dan status listrik. |
| Cakupan data indikator | `data/clean/indicator-coverage-2026-12-07.csv`, 12 baris | Eksekusi yang sama. Hanya jumlah hari dan total per jenis dan sumber. |
| Dataset pertanyaan chatbot (spec 8) | `data/simulated/chatbot-questions/questions.csv`, 248 baris, 76 grup parafrasa | 222 `team_authored`, 26 `interview_informed`, 0 `real_anonymized`. |
| Model prediksi harga v4 | `ml/artifacts/price-eval.json` | Dirujuk baca-saja, tidak dilatih ulang. Data sama dengan analisis ini (SHA, 9.309 baris, 8.429 grup). |

Kecamatan Kost Umik Susi ditentukan di memori dari `KOST_MAP_LAT`/`KOST_MAP_LNG` sebagai kecamatan dengan titik tengah median iklan terdekat (**Rungkut**). Lima tetangganya adalah kecamatan dengan titik tengah terdekat ke titik tengah Rungkut: Gunung Anyar, Sukolilo, Tenggilis Mejoyo, Wonocolo, dan Wonokromo. Hanya nama kecamatan yang ditulis ke keluaran.

### B. Definisi metrik

- **Median, P25, P75:** persentil `numpy.percentile` (interpolasi linear) dari `price_monthly`, dibulatkan ke rupiah. Statistik hanya ditulis bila kelompok punya `n >= 10`; bila kurang, `status_sampel = "data terlalu sedikit"` dan kolom statistik kosong.
- **Segmen:** `is_ac` dari `fac_room_ac` dan `is_kmd` dari `fac_bath_k_mandi_dalam == 1` (KM Dalam) vs `0` (KM Luar / lainnya). Di potret Kost Umik Susi, `kamar_mandi = dalam` bila kunci `private_bathroom` dicentang.
- **Selisih AC (BQ2, sel tunggal):** `selisih_rp = median_ac_rp − median_non_ac_rp`; `selisih_persen = selisih_rp / median_non_ac_rp × 100%`, dihitung hanya bila `n_AC >= 10` dan `n_Non-AC >= 10`.
- **Selisih AC (BQ2, strata fasilitas serupa):** strata `kecamatan × KMD × Wi-Fi × kelompok luas (<12, 12–<16, >=16 m², tidak tercatat)`, hanya strata dengan kedua sisi `n >= 10`. Bobot $w_s = n_{AC,s} + n_{Non\text{-}AC,s}$. `median_ac_rp` tertimbang $= \sum_s w_s \cdot \text{median}_{AC,s} / \sum_s w_s$, demikian pula `median_non_ac_rp`. `selisih_rp` tertimbang $= \sum_s w_s (\text{median}_{AC,s} - \text{median}_{Non\text{-}AC,s}) / \sum_s w_s$. `selisih_persen` tertimbang $=$ `selisih_rp` tertimbang / `median_non_ac_rp` tertimbang × 100%, dibulatkan 1 desimal.
- **Harga per m²:** `harga / luas`. Untuk pasar, hanya iklan dengan `size_m2 > 0`, lalu median dan P25–P75 dari rasio per iklan. Untuk Kost Umik Susi, `harga_bulanan / luas_m2`, dengan `luas_m2 = panjang × lebar`.
- **Posisi harga:** sebuah kamar "di bawah" bila harganya `< P25` pasar segmennya, "di dalam" bila `P25 <= harga <= P75`, dan "di atas" bila `> P75`. P25 dan P75 adalah nilai yang sudah dibulatkan di CSV, jadi harga yang sama dengan P25 dihitung "di dalam".

### C. Penyiapan data (*data wrangling*) dan uji kewajaran

Seluruh langkah dijalankan otomatis oleh `python -m pipelines.market_analysis` dan dicatat di `data/clean/market-analysis/wrangling-summary.csv` dan `sanity-checks.csv`. Aturan penyaringan dan pengelompokan properti sama dengan model `price-prediction` v4.

| Tahap | Hasil |
| --- | --- |
| **1. Gathering** | 9.500 baris × 158 kolom (lihat bagian A). |
| **2. Assessing** | Nilai kosong: `price_monthly` 0, `subdistrict` 0, `gender` 0, `electricity_included` 0, `latitude` 23, `longitude` 23, `size_m2` 47. `listing_id` 9.500 unik. Kategori: `kos` 9.398, `kontrakan` 102. Pengelompokan properti `subdistrict|lat_4dp|lon_4dp` pada data bersih: 8.429 grup (715 grup multi-iklan dengan 880 baris ekstra; maksimal 9 iklan per grup). Flag mentah: `flag_price_any` 34 (`out_of_range` 3, `per_m2_extreme` 20, `title_mismatch` 13), `flag_size_invalid` 47, `flag_coord_invalid` 23, `flag_coord_far_from_subdistrict` 12. Satuan judul: `bulan` 8.269, `hari` 1.230, `6 bulan` 1; pada iklan bersatuan `bulan`, 7.784 cocok persis dengan `price_monthly`, 485 berbeda, 130 berbeda lebih dari 10%. Outlier deskriptif pada data bersih (tidak dibuang): 172 baris di atas `Q3 + 1,5 × IQR` (Rp2.575.000) dan 94 baris di atas P99 (Rp2.986.800). |
| **3. Cleaning** | Tahap 1, buang `kontrakan`: 102 baris (9.398 tersisa). Tahap 2, harga tidak valid: 0. Tahap 3, gabungan `flag_price_any` (32), `flag_size_invalid` (35), `flag_coord_invalid` (22), atau koordinat kosong (22): 89 baris. Data bersih akhir 9.309 baris (97,99% dari 9.500; 99,05% dari 9.398 `kos`), 8.429 grup, 31 kecamatan. |
| **4. Uji kewajaran** | 10 dari 11 cek `LULUS`, 1 `CATATAN`. `SC01`–`SC05`: 0 selisih antara kolom ringkasan dan kolom `fac_*`. `SC07`: median 31 kecamatan di rentang Rp600.000–Rp1.300.000. `SC08`: median AC Rp1.500.000 > Non-AC Rp700.000. `SC09`: KM Dalam Rp1.300.000 > KM Luar Rp750.000. `SC10`: 9.309 baris dan 8.429 grup cocok dengan `price-eval.json` **v4**. `SC11`: 0 baris `kontrakan`. `SC06` (`CATATAN`): `fac_bath_k_mandi_dalam` dan `fac_bath_k_mandi_luar` tidak saling eksklusif (614 baris keduanya 0, 595 baris keduanya 1), sehingga segmen memakai `fac_bath_k_mandi_dalam` saja. |

### D. BQ1–BQ4

#### BQ1 — Kisaran harga pasar bulanan

**Pertanyaan:** berapa kisaran harga per bulan di Rungkut dan lima tetangganya, dipisah AC dan kamar mandi? **Status:** terjawab, sebagai harga iklan. **Berkas:** `bq1-price-by-area-segment.csv`. Semua 24 sel kecamatan fokus punya `n >= 38`.

![Kisaran harga sewa bulanan di Rungkut dan 5 kecamatan tetangga](figures/bq1-harga-ac-kmd-area-sekitar.png)

| Wilayah | Segmen | `n` iklan (`n` properti) | P25 (Rp) | Median (Rp) | P75 (Rp) |
| --- | --- | ---: | ---: | ---: | ---: |
| Rungkut | Non-AC + KM Luar/lainnya | 252 (240) | 600.000 | **750.000** | 850.000 |
| Rungkut | Non-AC + KM Dalam | 143 (138) | 700.000 | **800.000** | 1.000.000 |
| Rungkut | AC + KM Luar/lainnya | 177 (164) | 1.000.000 | **1.200.000** | 1.395.000 |
| Rungkut | AC + KM Dalam | 315 (297) | 1.250.000 | **1.450.000** | 1.600.000 |
| Rungkut | Semua | 887 (817) | 800.000 | **1.050.000** | 1.400.000 |
| Area sekitar (6 kec.) | Non-AC + KM Luar/lainnya | 1.385 (1.278) | 550.000 | **700.000** | 800.000 |
| Area sekitar (6 kec.) | Non-AC + KM Dalam | 509 (489) | 700.000 | **800.000** | 950.000 |
| Area sekitar (6 kec.) | AC + KM Luar/lainnya | 555 (523) | 1.000.000 | **1.200.000** | 1.400.000 |
| Area sekitar (6 kec.) | AC + KM Dalam | 1.293 (1.216) | 1.300.000 | **1.500.000** | 1.700.000 |
| Surabaya | Non-AC + KM Luar/lainnya | 3.378 (3.125) | 550.000 | **650.000** | 800.000 |
| Surabaya | Non-AC + KM Dalam | 1.691 (1.640) | 650.000 | **800.000** | 900.000 |
| Surabaya | AC + KM Luar/lainnya | 1.216 (1.149) | 1.100.000 | **1.300.000** | 1.500.000 |
| Surabaya | AC + KM Dalam | 3.024 (2.816) | 1.300.000 | **1.500.000** | 1.800.000 |

| Kecamatan | Non-AC + KM Luar | Non-AC + KM Dalam | AC + KM Luar | AC + KM Dalam | Total `n` |
| --- | ---: | ---: | ---: | ---: | ---: |
| Rungkut | Rp750.000 (252) | Rp800.000 (143) | Rp1.200.000 (177) | Rp1.450.000 (315) | 887 |
| Gunung Anyar | Rp700.000 (99) | Rp800.000 (68) | Rp1.100.000 (47) | Rp1.350.000 (113) | 327 |
| Sukolilo | Rp650.000 (582) | Rp850.000 (107) | Rp1.250.000 (185) | Rp1.500.000 (384) | 1.258 |
| Tenggilis Mejoyo | Rp650.000 (78) | Rp800.000 (45) | Rp1.100.000 (38) | Rp1.500.000 (133) | 294 |
| Wonocolo | Rp650.000 (140) | Rp800.000 (79) | Rp1.200.000 (67) | Rp1.500.000 (189) | 475 |
| Wonokromo | Rp612.500 (234) | Rp800.000 (67) | Rp1.200.000 (41) | Rp1.500.000 (159) | 501 |

Keterbatasan: harga iklan, bukan harga transaksi; potret satu hari; bias platform; status listrik tidak diketahui pada 60,1% iklan bersih.

#### BQ2 — Selisih harga AC dibanding Non-AC

**Pertanyaan:** seberapa besar selisih harga kamar AC dibanding Non-AC dengan fasilitas serupa, termasuk dipisah status listrik? **Status:** terjawab, sebagai hubungan asosiatif pada harga iklan. **Berkas:** `bq2-ac-price-gap.csv`.

![Perbandingan median harga kamar AC vs Non-AC](figures/bq2-selisih-harga-ac-non-ac.png)

| Tingkat | Wilayah | Kelompok | `n` AC / Non-AC (strata) | Median AC (Rp) | Median Non-AC (Rp) | Selisih (Rp) | Selisih (%) |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Kecamatan × KMD | Rungkut | KM Dalam | 315 / 143 | 1.450.000 | 800.000 | **+650.000** | **+81,2%** |
| Kecamatan × KMD | Rungkut | KM Luar / lainnya | 177 / 252 | 1.200.000 | 750.000 | **+450.000** | **+60,0%** |
| Kecamatan × KMD | Gunung Anyar | KM Dalam | 113 / 68 | 1.350.000 | 800.000 | +550.000 | +68,8% |
| Kecamatan × KMD | Gunung Anyar | KM Luar / lainnya | 47 / 99 | 1.100.000 | 700.000 | +400.000 | +57,1% |
| Kecamatan × KMD | Sukolilo | KM Dalam | 384 / 107 | 1.500.000 | 850.000 | +650.000 | +76,5% |
| Kecamatan × KMD | Sukolilo | KM Luar / lainnya | 185 / 582 | 1.250.000 | 650.000 | +600.000 | +92,3% |
| Kecamatan × KMD | Tenggilis Mejoyo | KM Dalam | 133 / 45 | 1.500.000 | 800.000 | +700.000 | +87,5% |
| Kecamatan × KMD | Tenggilis Mejoyo | KM Luar / lainnya | 38 / 78 | 1.100.000 | 650.000 | +450.000 | +69,2% |
| Kecamatan × KMD | Wonocolo | KM Dalam | 189 / 79 | 1.500.000 | 800.000 | +700.000 | +87,5% |
| Kecamatan × KMD | Wonocolo | KM Luar / lainnya | 67 / 140 | 1.200.000 | 650.000 | +550.000 | +84,6% |
| Kecamatan × KMD | Wonokromo | KM Dalam | 159 / 67 | 1.500.000 | 800.000 | +700.000 | +87,5% |
| Kecamatan × KMD | Wonokromo | KM Luar / lainnya | 41 / 234 | 1.200.000 | 612.500 | +587.500 | +95,9% |
| Kecamatan × KMD | Area sekitar | KM Dalam | 1.293 / 509 | 1.500.000 | 800.000 | +700.000 | +87,5% |
| Kecamatan × KMD | Area sekitar | KM Luar / lainnya | 555 / 1.385 | 1.200.000 | 700.000 | +500.000 | +71,4% |
| Kecamatan × KMD | Surabaya | KM Dalam | 3.024 / 1.691 | 1.500.000 | 800.000 | +700.000 | +87,5% |
| Kecamatan × KMD | Surabaya | KM Luar / lainnya | 1.216 / 3.378 | 1.300.000 | 650.000 | +650.000 | +100,0% |
| Strata fasilitas serupa | Rungkut | Kec × KMD × Wi-Fi × Luas | 467 / 335 (8) | 1.331.484 | 787.843 | **+543.641** | **+69,0%** |
| Strata fasilitas serupa | Area sekitar | Kec × KMD × Wi-Fi × Luas | 1.486 / 1.385 (31) | 1.324.441 | 761.113 | **+563.328** | **+74,0%** |
| Strata fasilitas serupa | Surabaya | Kec × KMD × Wi-Fi × Luas | 2.893 / 2.751 (72) | 1.375.380 | 765.207 | **+610.173** | **+79,7%** |

Selisih di Rungkut berada di dalam kisaran lima tetangganya. Pada strata fasilitas serupa, Rungkut hanya terpaut Rp19.687 (5,0 poin persentase) dari Area sekitar. Karena median iklan cenderung bulat pada kelipatan Rp50.000, perbedaan sebesar itu tidak cukup kuat untuk disimpulkan berbeda.

Dipisah status listrik (`electricity_included`), hanya sel dengan kedua sisi `n >= 10`:

| Lapis | Wilayah | Status listrik | `n` AC / Non-AC | Median AC (Rp) | Median Non-AC (Rp) | Selisih (Rp) | Selisih (%) | Status |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Keseluruhan | Rungkut | Termasuk tarif | 73 / 170 | 1.350.000 | 750.000 | +600.000 | +80,0% | cukup |
| Keseluruhan | Rungkut | Tidak termasuk | 27 / 17 | 1.250.000 | 650.000 | +600.000 | +92,3% | cukup |
| Keseluruhan | Rungkut | Tidak diketahui | 392 / 208 | 1.300.000 | 762.500 | +537.500 | +70,5% | cukup |
| Keseluruhan | Area sekitar | Termasuk tarif | 234 / 976 | 1.500.000 | 700.000 | +800.000 | +114,3% | cukup |
| Keseluruhan | Area sekitar | Tidak termasuk | 146 / 90 | 1.300.000 | 700.000 | +600.000 | +85,7% | cukup |
| Keseluruhan | Area sekitar | Tidak diketahui | 1.468 / 828 | 1.400.000 | 750.000 | +650.000 | +86,7% | cukup |
| Dipisah KMD | Rungkut | Termasuk \| KM Dalam | 32 / 33 | 1.500.000 | 900.000 | +600.000 | +66,7% | cukup |
| Dipisah KMD | Rungkut | Termasuk \| KM Luar / lainnya | 41 / 137 | 1.350.000 | 750.000 | +600.000 | +80,0% | cukup |
| Dipisah KMD | Rungkut | Tidak termasuk \| KM Dalam | 18 / 10 | 1.275.000 | 675.000 | +600.000 | +88,9% | cukup |
| Dipisah KMD | Rungkut | Tidak termasuk \| KM Luar / lainnya | 9 / 7 | — | — | — | — | data terlalu sedikit |
| Dipisah KMD | Rungkut | Tidak diketahui \| KM Dalam | 265 / 100 | 1.500.000 | 800.000 | +700.000 | +87,5% | cukup |
| Dipisah KMD | Rungkut | Tidak diketahui \| KM Luar / lainnya | 127 / 108 | 1.150.000 | 750.000 | +400.000 | +53,3% | cukup |
| Dipisah KMD | Area sekitar | Termasuk \| KM Dalam | 129 / 147 | 1.600.000 | 850.000 | +750.000 | +88,2% | cukup |
| Dipisah KMD | Area sekitar | Termasuk \| KM Luar / lainnya | 105 / 829 | 1.400.000 | 650.000 | +750.000 | +115,4% | cukup |
| Dipisah KMD | Area sekitar | Tidak termasuk \| KM Dalam | 103 / 39 | 1.500.000 | 750.000 | +750.000 | +100,0% | cukup |
| Dipisah KMD | Area sekitar | Tidak termasuk \| KM Luar / lainnya | 43 / 51 | 1.100.000 | 650.000 | +450.000 | +69,2% | cukup |
| Dipisah KMD | Area sekitar | Tidak diketahui \| KM Dalam | 1.061 / 323 | 1.500.000 | 800.000 | +700.000 | +87,5% | cukup |
| Dipisah KMD | Area sekitar | Tidak diketahui \| KM Luar / lainnya | 407 / 505 | 1.200.000 | 700.000 | +500.000 | +71,4% | cukup |

Selisih AC tetap muncul ketika listrik dibayar terpisah oleh penghuni, jadi selisih itu tidak hanya mencerminkan biaya listrik yang ditanggung pemilik. Kelompok "tidak termasuk" di Rungkut kecil, dan 60,1% iklan berstatus tidak diketahui.

Keterbatasan: observasional, bukan sebab-akibat; faktor yang tidak tercatat (umur bangunan, kebersihan, perabot, daya listrik) bisa ikut memengaruhi; biaya pemasangan dan tagihan listrik tidak ada di data ini.

#### BQ3 — Fasilitas paling umum dan pembanding Kost Umik Susi

**Pertanyaan:** fasilitas apa yang paling umum di kost sekitar, dan bagaimana Kost Umik Susi dibandingkan? **Status:** terjawab. Kolom Kost Umik Susi kini diisi dari potret 7 Desember 2026 (sebelumnya `[perlu data pengelola]`). **Berkas:** `bq3-facility-prevalence.csv`.

![Fasilitas paling umum di kost sekitar Rungkut dan 5 kecamatan tetangga](figures/bq3-fasilitas-umum-sekitar.png)

| Peringkat (Area sekitar) | Fasilitas | Rungkut (887 iklan / 817 properti) | Area sekitar (3.742 / 3.382) | Surabaya (9.309 / 8.429) | Kost Umik Susi, potret 7 Des 2026 |
| ---: | --- | ---: | ---: | ---: | --- |
| 1 | Parkir motor | 95,6% (96,0%) | 94,4% (94,9%) | 94,0% (94,5%) | fasilitas bersama (profil kost) |
| 2 | Kasur | 90,9% (90,9%) | 91,8% (92,2%) | 88,5% (88,7%) | 20 dari 20 kamar (100,0%) |
| 3 | Lemari / penyimpanan | 85,6% (85,6%) | 85,7% (85,9%) | 82,5% (82,4%) | 20 dari 20 kamar (100,0%) |
| 4 | Wi-Fi | 77,8% (78,3%) | 75,2% (76,3%) | 68,9% (69,7%) | 20 dari 20 kamar (100,0%); fasilitas bersama (profil kost) |
| 5 | Dapur bersama | 77,2% (77,6%) | 71,8% (72,7%) | 69,3% (70,2%) | tidak ada pilihan di panel |
| 6 | Meja | 71,0% (70,4%) | 69,0% (69,3%) | 60,5% (60,6%) | 0 dari 20 kamar (0,0%), belum dicentang |
| 7 | Kloset duduk | 68,8% (68,8%) | 60,4% (61,8%) | 57,0% (57,8%) | 0 dari 20 kamar (0,0%), belum dicentang |
| 8 | Shower | 59,4% (59,5%) | 51,1% (52,4%) | 46,4% (47,1%) | 0 dari 20 kamar (0,0%), belum dicentang |
| 9 | AC | 55,5% (55,6%) | 49,4% (50,5%) | 45,5% (46,3%) | 4 dari 20 kamar (20,0%) |
| 10 | Kulkas bersama | 59,0% (59,0%) | 49,3% (50,0%) | 43,3% (43,9%) | tidak ada pilihan di panel |
| 11 | Kamar mandi dalam | 51,6% (53,0%) | 48,2% (50,0%) | 50,6% (52,3%) | 0 dari 20 kamar (0,0%) |
| 12 | CCTV | 48,1% (48,5%) | 41,2% (42,8%) | 37,6% (38,8%) | fasilitas bersama (profil kost) |
| 13 | Listrik termasuk tarif | 27,4% (27,4%) | 32,3% (32,8%) | 33,7% (34,2%) | termasuk harga kamar (profil kost) |
| 14 | Parkir mobil | 35,2% (35,7%) | 30,9% (31,8%) | 28,7% (29,3%) | tidak dicentang di profil kost |
| 15 | Mesin cuci bersama | 11,3% (11,5%) | 10,5% (10,8%) | 9,1% (9,3%) | tidak ada pilihan di panel |
| 16 | Air panas / water heater | 9,8% (10,5%) | 9,9% (10,4%) | 10,4% (10,7%) | 0 dari 20 kamar (0,0%), belum dicentang |

Angka dalam kurung adalah persentase per properti unik (`group_id`). Kolom Kost Umik Susi memakai pemetaan `RA14`: kunci fasilitas kamar di panel (`Kasur`, `Lemari`, `Meja belajar`, `Kloset duduk`, `Shower`, `Kamar mandi dalam`, `Air panas`, `Wi-Fi`), kolom `ac`, dan kunci profil (`motorcycle_parking`, `shared_wifi`, `cctv`, `car_parking`, `listrik_termasuk_harga`). Dapur, kulkas, dan mesin cuci bersama tidak punya pilihan di panel. Catatan "belum dicentang" pada tabel di atas adalah tambahan laporan; CSV menulis jumlahnya saja.

Profil kost juga mencatat ruang jemur, ruang cuci, ruang tamu bersama, TV bersama, kunci gerbang untuk penghuni, dan dekat minimarket atau warung (`ya`), serta dispenser bersama (`tidak`). Butir-butir itu tidak termasuk 16 fasilitas BQ3.

Keterbatasan: fasilitas yang tidak dicentang pengiklan atau pengelola belum tentu tidak ada. Status listrik "termasuk" dari isian profil kost di panel sudah dikonfirmasi pengelola pada 8 Desember 2026, dengan syarat: setrika atau alat listrik watt tinggi lain dikenai biaya tambahan, besarnya belum tercatat.

#### BQ4 — Jenis pertanyaan pada dataset chatbot

**Pertanyaan:** jenis pertanyaan apa yang paling banyak ada di dataset pertanyaan calon penghuni? **Status:** terjawab sebagian, sebagai perkiraan dari dataset yang sebagian besar dibuat tim. **Berkas:** `bq4-chatbot-intent-distribution.csv`.

![Sebaran kategori pertanyaan pada dataset chatbot Spec 8](figures/bq4-sebaran-intent-chatbot.png)

| Intent | Arti | Status saat dibuat | Baris (%) | Grup | `team_authored` | `interview_informed` | `real_anonymized` |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| `house_rules` | Aturan kost & biaya tambahan | `no` | 44 (17,7%) | 13 | 31 | 13 | 0 |
| `facilities` | Fasilitas kamar & umum | `yes` | 37 (14,9%) | 11 | 30 | 7 | 0 |
| `availability` | Ketersediaan kamar kosong | `yes` | 36 (14,5%) | 11 | 33 | 3 | 0 |
| `location_and_contact` | Lokasi, alamat & kontak | `yes` | 35 (14,1%) | 10 | 35 | 0 | 0 |
| `ambiguous_or_general` | Umum / perlu klarifikasi | `clarify` | 33 (13,3%) | 10 | 33 | 0 | 0 |
| `price` | Harga sewa bulanan | `yes` | 33 (13,3%) | 11 | 30 | 3 | 0 |
| `out_of_scope` | Di luar cakupan | `no` | 30 (12,1%) | 10 | 30 | 0 | 0 |
| **Total** | | | **248 (100,0%)** | **76** | **222 (89,5%)** | **26 (10,5%)** | **0 (0,0%)** |

Sejak dataset ini dibuat, chatbot sudah menjawab dari FAQ terverifikasi (termasuk aturan kost dari wawancara pengelola) dan dari retrieval (RAG, FAISS di dalam proses `kost-ml`). Kolom "status saat dibuat" tetap mencatat keadaan ketika dataset disusun. Sebaran intent di atas tetap perkiraan, bukan perilaku pengunjung nyata. Data chatbot nyata baru tercatat sebagai metadata `chatEvents`, dan masih bercampur dengan uji coba (bagian F).

### E. Posisi harga kamar Kost Umik Susi terhadap pasar Rungkut

**Pertanyaan:** di mana harga kamar Kost Umik Susi berada dibanding iklan kamar sejenis di Rungkut? **Status:** potret per 7 Desember 2026, bukan penilaian benar atau salah harga. **Berkas:** `data/clean/market-analysis/posisi-harga-kost.csv` (pasar = Rungkut, `n >= 10`).

![Posisi harga kamar Kost Umik Susi terhadap pasar Rungkut](figures/posisi-harga-kamar-kost.png)

| Segmen | Kamar kost (tersedia / terisi / belum terkonfirmasi) | Harga kost (Rp) | Di bawah / di dalam / di atas P25–P75 | Luas kost (m²) | Harga per m² kost (Rp) | Iklan Rungkut `n` | P25 – median – P75 harga (Rp) | P25 – median – P75 luas (m²) | P25 – median – P75 harga per m² (Rp) |
| --- | --- | --- | --- | --- | --- | ---: | --- | --- | --- |
| AC + KM Dalam | 0 | — | — | — | — | 315 | 1.250.000 – 1.450.000 – 1.600.000 | 9 – 12 – 12 | 101.562 – 125.000 – 151.190 |
| AC + KM Luar / lainnya | 4 (0 / 4 / 0) | 1.000.000 | 0 / 4 / 0 | 9 | 111.111 | 177 | 1.000.000 – 1.200.000 – 1.395.000 | 9 – 9 – 12 | 100.000 – 122.222 – 150.000 |
| Non-AC + KM Dalam | 0 | — | — | — | — | 143 | 700.000 – 800.000 – 1.000.000 | 9 – 12 – 12,2 | 54.067 – 70.833 – 83.333 |
| Non-AC + KM Luar / lainnya | 16 (1 / 15 / 0) | 600.000 | 0 / 16 / 0 | 6 – 9 | 66.667 – 100.000 | 252 | 600.000 – 750.000 – 850.000 | 9 – 9 – 12 | 58.333 – 75.000 – 94.444 |
| Semua | 20 (1 / 19 / 0) | 600.000 – 1.000.000 | 16 / 4 / 0 | 6 – 9 | 66.667 – 111.111 | 887 | 800.000 – 1.050.000 – 1.400.000 | 9 – 12 – 12 | 72.222 – 100.000 – 133.333 |

Pengamatan:

- Semua 20 kamar berharga tepat sama dengan P25 segmennya (Rp1.000.000 untuk AC, Rp600.000 untuk non-AC), sehingga terhitung "di dalam" kisaran, di batas bawahnya.
- Dari potret kamar, 15 kamar non-AC berukuran 6 m² (harga per m² Rp100.000, di atas P75 per m² segmen Rp94.444) dan 1 kamar non-AC berukuran 9 m² (Rp66.667 per m², di antara P25 dan median). Keempat kamar AC berukuran 9 m² (Rp111.111 per m², di antara P25 dan median segmen).
- Kamar yang tersedia pada tanggal potret adalah satu kamar non-AC berukuran 6 m², Rp600.000.
- Baris "Semua" mencampur segmen; 16 kamar "di bawah" P25 Rungkut keseluruhan hanya karena semua kamar non-AC berkamar mandi luar. Baris itu bukan dasar perbandingan.
- Ukuran pasar `size_m2` tercatat di semua iklan bersih Rungkut (`n_iklan_pasar_berukuran` = `n_iklan_pasar`).

Keterbatasan: harga pasar adalah harga iklan 12 November 2026; harga Kost Umik Susi adalah isian panel 7 Desember 2026; jenis kost (putra, putri, campur) dan jarak ke kampus tidak dipakai sebagai penyaring pasar.

### F. BQ5 — Keterisian bulanan dan saluran promosi

**Pertanyaan:** berapa keterisian bulanan dan saluran promosi mana yang paling efektif? **Status:** **belum dapat dijawab sebagai tren.** Yang tersedia baru potret awal.

Status kamar pada 7 Desember 2026 (`rooms-snapshot-2026-12-07.csv`, 20 kamar, 0 berstatus simulasi): **19 terisi, 1 tersedia, 0 belum terkonfirmasi**. Semua kamar terakhir diperbarui 4 Desember 2026.

Cakupan data indikator (`indicator-coverage-2026-12-07.csv`):

| Jenis | Sumber | Hari berisi data | Hari pertama | Hari terakhir | Total |
| --- | --- | ---: | --- | --- | ---: |
| Kunjungan halaman publik | poster | 0 | — | — | 0 |
| Kunjungan halaman publik | bagikan | 0 | — | — | 0 |
| Kunjungan halaman publik | tautan | 1 | 2026-12-01 | 2026-12-01 | 3 |
| Kunjungan halaman publik | langsung | 4 | 2026-12-01 | 2026-12-05 | 52 |
| Kunjungan halaman publik | semua | 4 | 2026-12-01 | 2026-12-05 | 55 |
| Ketukan tombol WhatsApp | poster, bagikan, tautan | 0 | — | — | 0 |
| Ketukan tombol WhatsApp | langsung | 2 | 2026-12-01 | 2026-12-04 | 3 |
| Ketukan tombol WhatsApp | semua | 2 | 2026-12-01 | 2026-12-04 | 3 |
| Jawaban chatbot (`chatEvents`, jendela 30 hari) | semua | 7 | 2026-12-01 | 2026-12-07 | 430 |
| Riwayat perubahan status (non-simulasi) | semua | 3 | 2026-12-01 | 2026-12-03 | 29 |

Angka ini hanya menunjukkan berapa banyak data yang sudah ada. Data itu terkumpul pada minggu pemasangan dan pengujian aplikasi di produksi, jadi masih bercampur dengan uji coba dan tidak saya pakai untuk membandingkan saluran. Riwayat status pada 1–3 Desember saya duga berasal dari pengisian awal data kamar (asumsi; isi tiap perubahan tidak saya periksa).

**Kapan data cukup:**

- Saluran promosi: sekurangnya 4 minggu data kunjungan dan ketukan WhatsApp sesudah uji coba selesai, dengan poster dan pesan bagikan benar-benar dipakai. Bila uji coba dianggap selesai pada 7 Desember, paling cepat awal Januari 2027.
- Keterisian bulanan: sekurangnya 3 bulan riwayat status yang diperbarui setiap ada penghuni masuk atau keluar, atau rekap hunian bulanan dari pengelola tanpa data penghuni.

**Rencana analisis setelah data cukup:**

1. Keterisian bulanan: rasio hari terisi terhadap hari terkonfirmasi per bulan (kamar simulasi dikeluarkan), dibandingkan antara kamar AC dan non-AC serta rumah depan dan belakang.
2. Saluran promosi: kunjungan, ketukan WhatsApp, dan rasio ketukan per kunjungan untuk poster, bagikan, tautan, dan langsung. Ketukan WhatsApp bukan jumlah penyewaan.
3. Minat fasilitas: pemakaian saringan katalog dan sebaran intent `chatEvents` nyata dibandingkan dengan BQ3 dan BQ4.

### G. Rujukan model prediksi harga v4

`ml/artifacts/price-eval.json` (iterasi 4, `hist_gradient_boosting_log`, kos-saja), dibaca tanpa melatih ulang:

| Metrik | Nilai |
| --- | --- |
| CV R² (GroupKFold, data latih) | 0,7348 (± 0,0253) |
| Test R² | 0,7728 |
| Test MAE | Rp166.656 |
| Test MAPE | 16,19% |
| Target R² > 0,80 | belum tercapai |

*Permutation importance* pada data uji: `fac_room_ac` peringkat **#1 dari 86 fitur**, ΔR² = 0,5070 ± 0,0158. Peringkat #2 `size_m2` (0,0463) dan #3 `fac_bath_air_panas` (0,0421). Angka ini adalah *permutation importance*: seberapa jauh R² model turun bila nilai satu fitur diacak, artinya seberapa besar model bergantung pada fitur itu. Angka ini bukan besar pengaruh fitur terhadap harga dalam rupiah, jadi perbandingan antarfitur tidak dibaca sebagai "AC menaikkan harga sekian kali lebih besar daripada luas". Baris rujukan ini ada di `bq2-ac-price-gap.csv` dengan `tingkat_perbandingan = rujukan_model_v4`. Rincian model ada di `docs/model/prediksi-harga.md`.

### H. Catatan tarif dari wawancara Desember 2026

Wawancara Desember 2026 (`docs/wawancara/2026-12-pengelola.md`) menyebut dua tarif: **Rp600 ribu** per bulan untuk penghuni lama kamar non-AC dan **Rp700 ribu** untuk penghuni baru mulai Juli (tahun belum pasti). Di laporan ini keduanya ditandai **perlu konfirmasi rekaman** dan tidak dipakai sebagai harga katalog. Semua harga Kost Umik Susi di laporan ini berasal dari isian panel pada potret 7 Desember 2026. Catatan wawancara sendiri menandai Rp600 ribu sebagai `dikonfirmasi` dan Rp700 ribu sebagai `perlu cek audio`; laporan ini memakai tanda yang lebih hati-hati atas keputusan pemilik repo.

### I. Bagian yang perlu ditinjau pemilik repo

1. Bahasa dan susunan bagian depan, sebelum tanda draf dicabut. **Ditutup 8 Desember 2026:** laporan dibaca dan disetujui pemilik repo; tanda draf dicabut.
2. Fasilitas kamar yang belum dicentang (meja belajar, kloset duduk, shower, air panas): perlu dipastikan ke pengelola apakah memang tidak ada.
3. Status listrik termasuk harga kamar. **Ditutup 8 Desember 2026:** dikonfirmasi pengelola, dengan biaya tambahan untuk setrika atau alat listrik watt tinggi (besarnya belum tercatat); lihat BQ3 dan `docs/keputusan.md`.
4. Kapan masa uji coba aplikasi dianggap selesai, supaya data indikator sesudahnya bisa dibaca terpisah.
5. Kelanjutan spec 9 (clustering) dan objek datanya.

### J. Cara mengulang

Potret Kost Umik Susi (baca-saja, ADC pemilik repo, tanpa berkas kunci; dijalankan sekali pada 7 Desember 2026, `log-1418`):

```powershell
cd web
npm run export-rooms-snapshot
```

Pipeline dijalankan di repo kerja analisis (`seed = 42`; data Mamikos dan berkas env berada di luar repo itu):

```powershell
cd ml
python -m pipelines.market_analysis --data <path di luar repo>\kos_surabaya_clean.csv --kost-env <berkas env lokal> --rooms-snapshot ..\data\clean\rooms-snapshot-2026-12-07.csv --kost-profile-snapshot ..\data\clean\kost-profile-snapshot-2026-12-07.csv --seed 42
```

Keluaran: 7 CSV di `data/clean/market-analysis/` dan 5 PNG di `docs/analysis/figures/`. Tanpa `--rooms-snapshot`, keluarannya 6 CSV dan 4 PNG seperti sebelum Revisi 2. Notebook `ml/notebooks/analisis-pasar.ipynb` hanya memanggil pipeline.
