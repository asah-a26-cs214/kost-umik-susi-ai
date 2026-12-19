# Kamus data

Setiap berkas data di `data/` dicatat di sini: sumber, lisensi, tanggal dibuat atau diunduh, dan arti tiap kolom (`CLAUDE.md` bagian 8). Data simulasi disimpan di `data/simulated`, diberi label di dalam berkas dan di tampilan, dan tidak dilaporkan sebagai data usaha.

## `data/simulated/owner-action-demo.json`

**Data simulasi.** Agregat fiktif dibuat lokal pada 14 Desember 2026.
Jalankan `python -m pipelines.owner_action_demo` dari `ml/` tanpa masukan data usaha.
Tidak ada unduhan atau lisensi pihak ketiga. Hanya dipakai untuk demo Ringkasan.

**[asumsi]** `seed` 42, `is_simulated` selalu benar, `label` menyatakan simulasi.
`start` dan `end` adalah awal dan akhir November 2026 WIB. Hitungan yang
dibangkitkan meliputi `pending` (1–3 laporan masuk belum selesai), `available`
(2–5 kamar tersedia pada akhir bulan), dan `unanswered` (3–9 pertanyaan yang
perlu ditinjau). Angka tidak masuk ke rekap usaha.

## `data/simulated/channel-demo.json`

**Data simulasi.** Jalankan `python -m pipelines.channel_demo` dari `ml/`.
Contoh dibuat lokal pada 14 Desember 2026 tanpa unduhan atau lisensi pihak ketiga.
`seed` 42, `label` keterangan simulasi, `is_simulated` benar pada berkas dan
setiap baris `records`. `day` adalah hari WIB, `visits` dan `clicks` jumlah
kunjungan dan klik per sumber (`poster`, `bagikan`, `tautan`, `langsung`).

**[asumsi]** Periode berlangsung dari 6 Oktober sampai 30 November 2026.
Kunjungan harian diacak antara 0 dan 5 sesuai sumber. Peluang klik contoh
20% per kunjungan. Pada 28 hari kedua poster tidak menerima kunjungan dan
teks bagikan tidak menerima klik. Skenario ini hanya untuk demo Indikator.

## `data/simulated/promotion-experiment-lab/`

**Data simulasi.** Dibuat lokal 14 Desember 2026 dari `ml/` dengan
`python -m pipelines.promotion_experiment`. Tanpa unduhan atau lisensi pihak
ketiga. Seed 42 menghasilkan dua alokasi acak terpisah. **[asumsi]** 800
paparan independen per varian dalam tiap skenario.

| Berkas atau kolom | Arti |
| --- | --- |
| `effect.csv`, `null.csv` | Masing-masing 1600 paparan untuk skenario dengan perbedaan dan tanpa perbedaan peluang. |
| `exposure_id` | Kode unik paparan buatan dalam skenario, tanpa pengenal orang. |
| `variant` | A untuk harga dan ketersediaan, B untuk fasilitas dan keterangan biaya. |
| `channel`, `day` | Kanal contoh (grup, poster, tautan) dan tanggal acak 1–28 November 2026. |
| `clicked` | 1 jika diklik, 0 jika tidak. Peluang 10% kecuali B pada skenario efek (15%). |
| `scenario`, `is_simulated`, `label` | `effect` atau `null`, penanda benar dan keterangan simulasi. |
| `results.json` | `design` memuat peluang, taraf, daya, kebutuhan serta rencana sampel. `scenarios` menyimpan jumlah, proporsi, B − A, perubahan relatif, interval 95%, z, nilai p, keputusan dan alasan jika metrik tidak dapat dihitung. |

Hanya untuk demonstrasi metode. Tidak dipakai sebagai data kunjungan atau klik usaha.

## `data/simulated/clustering-comparison/`

**Data simulasi.** Dibuat lokal pada 14 Desember 2026. Dari `ml/`,
`python -m pipelines.clustering_comparison` membuat semua berkas dengan seed 42.
Data dibuat sendiri tanpa unduhan atau lisensi pihak ketiga. `is_simulated`
selalu benar dan `label` menyatakan simulasi. `synthetic_contract_id` hanya
kode buatan. Tanpa pekerjaan, nama, kontak, nomor rekening atau pengenal orang.

**[asumsi]** 200 kontrak, enam bulan mulai Januari 2026, jatuh tempo tanggal
5, pelunasan penuh atau belum ada. Setiap skenario mendapat 50 kontrak.
Peluang terlambat 0%, 25%, 80% atau 85%. Jika terlambat, peluang belum
lunas masing-masing 0%, 0%, 5% atau 55%. Selisih hari pembayaran yang
sudah masuk diacak dari 4 hari lebih awal sampai 25 hari terlambat.
Tagihan Rp750.000, Rp900.000 atau Rp1.100.000 dipilih terpisah dari pola.

| Berkas | Kolom dan batas |
| --- | --- |
| `contracts.csv` | Satu baris per kode. `start_month` bulan pertama. |
| `bills.csv` | `billing_month` bulan tagihan, `due_day` jatuh tempo, `paid_day` tanggal masuk (kosong jika belum bayar), `amount_due` dan `amount_paid` rupiah simulasi, `days_late` hari terlambat sampai pelunasan atau 30 Juni. |
| `features.csv` | Per 31 Mei. `recency` hari sejak jatuh tempo terakhir yang terlambat (152 jika tidak pernah), `frequency` jumlahnya, `unpaid` rupiah belum lunas, `unpaid_share` proporsinya terhadap total tagihan, `median_late` median lama keterlambatan positif (0 jika tidak ada), `on_time_share` proporsi tepat waktu. |
| `results.json` | Konfigurasi, kolom fitur, sidik SHA-256 matriks baku, tiga skor internal, ARI subsampel, profil grup dan `later_late_share` (proporsi terlambat Juni). `choice` pilihan ilustrasi atau `reason` alasan skor ditahan. |

Skor dan visualisasi hanya menjelaskan data buatan. Tidak dipakai untuk
menilai orang, mengurutkan kamar atau mengirim pengingat.

## `data/simulated/maintenance-budget-forecast/`

**Data simulasi.** Sumber lokal buatan 14 Desember 2026, tanpa unduhan atau
lisensi pihak ketiga. Dari `ml/` jalankan `python -m pipelines.maintenance_budget`.
Seed 42. Setiap baris CSV bertanda `is_simulated` benar dan memuat `label`.

| Berkas | Kolom dan satuan |
| --- | --- |
| `assets.csv` | `room_code` kode simulasi, `has_ac` keberadaan AC, `last_service` tanggal servis terakhir, `service_interval_months` interval bulan. |
| `events.csv` | `event_id` kode pekerjaan, `room_code`, `category`, `reported_day` tanggal laporan, `done_day` tanggal selesai, `cost` rupiah buatan, `maintenance_type` terjadwal atau perbaikan. |
| `monthly.csv` | `month` bulan selesai, `event_count` jumlah pekerjaan, `maintenance_cost` total rupiah, `scheduled_cost` bagian terjadwal. |
| `schedule.csv` | `room_code`, `scenario` jadwal aset atau interval AC alternatif, `interval` bulan, `next_due` pemeriksaan berikutnya, `overdue` sudah jatuh tempo, `checks_six_months` kebutuhan pemeriksaan enam bulan. |
| `results.json` | `pareto` total, porsi, kumulatif per kategori. `forecast` menyimpan batas latihan, prediksi dan aktual tiap bulan uji, MAE dan RMSE rupiah, WAPE sebagai rasio, pilihan ilustrasi dan prediksi berikut. |

**[asumsi]** Desember 2023 hingga November 2026. Dari 20 aset, empat ber-AC.
Pemeriksaan setiap tiga atau enam bulan. Hingga tercapai 240 kejadian, tambahkan
perbaikan air, listrik, pintu atau atap berbobot 4, 3, 2, 1. Biaya per jenis
berasal dari rentang `COSTS` di `ml/pipelines/maintenance_budget/data.py`
dalam kelipatan Rp5.000, tanpa acuan tarif teknisi. Jadwal fisik dan
estimasi bulanan hanya untuk demonstrasi.

## `web/lib/server/price-context.json`

Turunan terbatas untuk kartu pengelola Q7A, dibuat 14 Desember 2026 dari `data/clean/market-analysis/posisi-harga-kost.csv` dan `bq1-price-by-area-segment.csv`. Lihat [asal data spec 7](../../reports/data-science/laporan-analisis-data.md). Potret pasar 12 November 2026. Syarat sumber eksternal belum diperiksa, pemakaian hanya internal sesuai izin spec 7 dan prediksi harga. Tidak ada akses iklan mentah atau unduhan baru.

Jalankan dari `ml` dengan `python -m pipelines.market_analysis.price_context --output-dir ../web/lib/server`. Ekspor deterministik. `district` dan `marketDate` menentukan kecamatan dan tanggal iklan. Di tiap `segments`, `hasAc` dan `privateBathroom` membedakan kelompok. `count` menghitung iklan, `sized` menghitung yang memiliki ukuran. `monthly` dalam Rp per bulan, `area` dalam m² dan `perM2` dalam Rp per m² per bulan memuat P25, median dan P75 masing-masing. Kuartil yang sama dengan tarif historis tetap merupakan statistik iklan. Tidak ada isian bawaan.

## `data/simulated/chat-answer-grounding-audit/`

**SIMULASI — bukan data usaha Kost Umik Susi.** Templat buatan proyek, 14 Desember 2026. Tanpa data pengunjung, unduhan, materi pihak luar atau penggunaan ulang riwayat. Dari `ml` jalankan `python -m pipelines.answer_audit` dengan seed 42.

- `pairs.csv` berisi 180 baris. `case_id` adalah kode kasus, `topic` topik, `source_fact` fakta JSON buatan, `source_changed` penanda fakta lebih baru dari jawaban, `answer` klaim, `expected_label` kelas acuan, `paraphrase_group` grup kalimat, `split` pengembangan atau uji. Semua bertanda `is_simulated` dan `label`.
- `metrics.json` menyimpan hasil per bagian termasuk jumlah, cakupan dan ID kesalahan. `first-run.json` mengarsipkan evaluasi awal sebelum penanganan ajakan klarifikasi, tanpa ditimpa saat dijalankan ulang. Lihat laporan simulasi.

## `data/simulated/room-occupancy-cycles/`

**SIMULASI — bukan data usaha Kost Umik Susi.** Buatan proyek pada 14 Desember 2026, tanpa unduhan, lisensi pihak ketiga, kontrak atau identitas penghuni. Dari `ml`, jalankan `python -m pipelines.occupancy_cycles` dengan seed 42.

- `daily.csv` memuat 20 kode fiktif × 365 hari 2025. `room_code`, `date`, `status` akhir hari, `has_ac`, `house` dan `same_day_changes` (jumlah perubahan status hari itu). Durasi teoritis 30–180 hari terisi dan 1–30 hari kosong dengan koreksi serta beberapa hari belum terkonfirmasi.
- `maintenance.csv` memuat 80 perawatan buatan menurut `room_code`, `category`, `reported_day`, `done_day` bila selesai dan `status`. Dua belas laporan air dipusatkan pada tiga kode untuk menunjukkan pengulangan.
- `cycles.json` berisi hitungan dan median harian per kode untuk uji silang dengan web. Nilai median kosong berarti tidak ada siklus yang selesai. `is_simulated` dan `label` menandai setiap baris sumber dan ringkasan. Laporan simulasi.

## `data/simulated/natural-language-room-search/`

**SIMULASI — bukan data usaha Kost Umik Susi.** Templat berbahasa Indonesia buatan proyek pada 14 Desember 2026, tanpa masukan pengunjung atau unduhan eksternal. Jalankan `python -m pipelines.catalog_search` dari `ml`, seed 42.

- `queries.csv` berisi 100 permintaan valid, 25 ambigu dan 25 di luar cakupan. `query` adalah kalimat sintetis. `expected_status`, `expected_ac`, `expected_bathroom`, `expected_price_limit` (rupiah bulanan), `expected_operator` (lt eksklusif, lte inklusif), `expected_availability` berisi acuan. Kosong berarti kriteria tidak diterapkan. `paraphrase_group` mengikat lima variasi, `split` menentukan pengembangan atau uji.
- `metrics.json` berisi metrik klasifikasi, cakupan nilai per kriteria, akurasi nominal dan operator, kecocokan lengkap dan daftar ketidakcocokan. Baris kalimat dan berkas metrik memuat `is_simulated` dan `label`. Laporan pengujian luring.

## `data/simulated/sample-room.json`

| Hal | Isi |
| --- | --- |
| Jenis | **Data simulasi.** Bukan data Kost Umik Susi. |
| Sumber | Dibuat tim di repo ini pada 19 November 2026 untuk uji nyata pratinjau tautan (task 21 dan 23, spec `project-foundation`, requirement 22.9). |
| Lisensi | Tidak berlaku; tidak diambil dari pihak lain. |
| Dipakai oleh | `web/scripts/seed-sample-room.ts` (`npm run seed-sample-room`). |
| Foto | Path foto diberikan saat skrip dijalankan; foto hanya yang diizinkan pemilik repo (Q5). Skrip membuang EXIF dan lokasi GPS dan tidak mengunggah berkas asli. Untuk task 23 dipakai gambar buatan `data/simulated/foto-contoh.jpg` (lihat di bawah). |

Kolom:

| Kolom | Tipe | Arti |
| --- | --- | --- |
| `label` | teks | Label simulasi. Skrip berhenti bila tidak diawali "DATA SIMULASI". |
| `createdOn` | tanggal (YYYY-MM-DD) | Tanggal berkas dibuat. |
| `room.code` | teks | Kode kamar contoh: `CONTOH-01`. |
| `room.name` | teks atau null | Nama kamar; tidak diisi. |
| `room.roomType` | teks | Tipe kamar: "Standar". Dipilih tim untuk uji **[asumsi, bukan fakta UMKM]**. |
| `room.monthlyPrice` | bilangan bulat rupiah | 750000. Ditetapkan pemilik repo sebagai data simulasi, bukan tarif Kost Umik Susi. |
| `room.facilities` | daftar kunci fasilitas baku | `bed`, `wardrobe`, `desk`, yang tampil sebagai "Kasur", "Lemari", "Meja belajar". Dipilih tim untuk uji **[asumsi, bukan fakta UMKM]**. Sejak 23 November 2026 berupa kunci dari daftar baku `web/lib/schemas/facilities.ts`, bukan teks bebas (spec `room-management`). |
| `room.otherFacilities` | daftar teks | Kosong. Fasilitas di luar daftar baku, tanpa "AC" (AC ada di `room.hasAc`). |
| `room.houseLocation` | `front` atau `back` | `front` (rumah depan). Dipilih tim untuk uji **[asumsi, bukan fakta UMKM]**. |
| `room.hasAc` | boolean | `false`. Dipilih tim untuk uji **[asumsi, bukan fakta UMKM]**. |
| `room.dataSource` | `simulated` | Sumber data kamar. Menjadi penanda "Data simulasi" di halaman dan pratinjau (7.5, 18.4). |
| `room.statusSource` | `simulated` | Sumber status hunian. Menjadi penanda "Status hunian simulasi.". |
| `photo.altText` | teks | Teks alternatif foto contoh. |

Status hunian tidak ada di berkas: kamar baru selalu "belum terkonfirmasi" (`unconfirmed`), dan kamar ditandai `verified` oleh skrip setelah fotonya tersimpan.

## `data/simulated/foto-contoh.jpg`

| Hal | Isi |
| --- | --- |
| Jenis | **Gambar buatan untuk data simulasi.** Bukan foto kamar Kost Umik Susi. |
| Sumber | Dibuat di repo ini pada 19 November 2026 dengan `sharp` dari SVG (Q5, task 23; keputusan pemilik repo). Isi SVG dan perintahnya ada di `docs/testing/project-foundation.md`, bagian task 23. |
| Lisensi | Tidak berlaku; buatan sendiri. |
| Isi | JPEG 1600 × 1200, latar abu-abu muda polos, tulisan "FOTO CONTOH" dan "Bukan foto kamar asli - data simulasi". Tanpa orang, tempat, atau data pribadi. |
| Dipakai oleh | `npm run seed-sample-room -- --photo ..\data\simulated\foto-contoh.jpg` di task 23; diperiksa lolos `processPhoto` oleh `web/tests/sample-room.test.ts`. |

## Dataset pertanyaan chatbot

| Hal | Isi |
| --- | --- |
| Jenis & pengungkapan sumber | **Gabungan pertanyaan berbasis topik wawancara primer UMKM (`interview_informed`, 26 baris) dan data dummy buatan tim berbantuan asisten AI (`team_authored`, 222 baris), seluruhnya ditinjau pemilik repo (`Abhista`, 100%).** Belum ada pertanyaan asli calon penghuni (`real_anonymized = 0`). Penggunaan data dummy berlabel jelas dibolehkan keputusan pemilik repo 29 November 2026 (`docs/keputusan.md`), dan tidak dilaporkan sebagai data usaha Kost Umik Susi maupun bukti performa pada data nyata (`CLAUDE.md` bagian 8 dan 9). |
| Lokasi sumber | 1. `data/simulated/chatbot-questions/questions.csv` — khusus pertanyaan buatan tim (`source_type = team_authored` atau `interview_informed`).<br>2. `data/clean/chatbot-questions/questions.csv` — opsional (saat ini baru `.gitkeep`, masih kosong); khusus pertanyaan nyata berizin pengelola yang sudah ditulis ulang tanpa identitas (`source_type = real_anonymized`). Pipeline menggabungkan keduanya dan menolak ketidakcocokan folder terhadap `source_type`. |
| Berkas turunan & tinjauan | `data/simulated/chatbot-questions/train.csv`, `test.csv`, `split-summary.json` (hasil pipeline `split`, tetap di folder `simulated` selama ada baris `team_authored`/`interview_informed`), serta 7 berkas tinjauan pemilik repo di `data/simulated/chatbot-questions/review/<intent>.md`. |
| Lisensi / izin | Buatan sendiri di repo ini; tidak diambil atau di-scrape dari pihak lain maupun platform properti yang dikecualikan (`CLAUDE.md` bagian 6, 8, 10). Baris `interview_informed` mengacu pada topik ringkasan wawancara pengelola `docs/wawancara/2026-11-24-pengelola.md` (rekaman dan transkrip tidak disimpan di repo). Pertanyaan nyata (jika kelak ditambahkan ke `data/clean/chatbot-questions/`) hanya boleh masuk dengan izin eksplisit pengelola dan anonimisasi penuh. |
| Tanggal dibuat / diperbarui | 25 November 2026; direvisi 27 November 2026 (+20 baris `interview_informed`), 28 November 2026 (pra-tinjauan audit struktur grup & +12 baris `team_authored`), dan 29 November 2026 (pengembalian ke `pending`, +7 baris `interview_informed` `Q243`–`Q249`, penjaga angka wawancara Q12, penyelesaian sesi tinjauan pemilik repo 14 giliran atas seluruh 76 grup → 248 baris 100% `reviewed` oleh `Abhista`, dan dokumentasi final Task 9). |
| Format berkas | CSV berenkode UTF-8 tanpa BOM, pemisah koma (`,`), header eksplisit 8 kolom, akhiran baris LF (`\n`, dijaga `.gitattributes`). |
| Kebersihan data | Bebas data pribadi (nama asli, nomor HP/WA, email, deretan ≥9 digit rekening/NIK/KTP/NIM, tautan chat/sosmed pribadi), bebas nominal harga contoh wawancara dan daftar tertutup angka wawancara terlarang (Q12, `CLAUDE.md` bagian 8) pada seluruh baris dataset, serta bebas nama platform properti yang dikecualikan. |

### Kategori intent dan aturan pelabelan tunggal

Model klasifikasi hanya menebak **topik** pertanyaan; bisa atau tidaknya pertanyaan dijawab ditentukan oleh chatbot saat berjalan dari fakta yang tersedia (Jawaban 1). Kolom `answerable` mencatat potret ketersediaan data pada katalog **saat dataset dibuat** dan **nilainya dapat berubah bila UMKM menambah data di kemudian hari** (misalnya bila data aturan kost ditambahkan untuk `house_rules`). Nilai `unknown` pada `docs/api-contract.md` bagian 4.3 hanya keluaran runtime saat keyakinan rendah dan **bukan** label kelas dataset.

| `intent` | `answerable` (saat dibuat) | Cakupan inklusi | Batas eksklusi |
| --- | --- | --- | --- |
| `price` | `yes` | Harga sewa bulanan, kisaran harga, kamar termurah/termahal, perbandingan harga AC vs non-AC atau rumah depan vs belakang, serta pertanyaan *"harga itu sudah dapat apa saja"* bila intinya menanyakan **angka harga**. | Negosiasi/diskon/cicilan/cara bayar (`out_of_scope`); biaya listrik/air, biaya tambahan alat listrik, atau deposit (`house_rules`); pertanyaan *"harga segitu dapat apa aja"* bila harga sudah dianggap diketahui dan menanyakan isi fasilitas (`facilities`). |
| `facilities` | `yes` | Fasilitas kamar yang tercatat di katalog: AC, Wi-Fi, kasur, lemari, meja belajar, kamar mandi (termasuk kombinasi AC + kamar mandi dalam), kipas angin, rincian fasilitas tipe kamar, serta pertanyaan *"harga segitu dapat apa aja"* bila harga sudah dianggap diketahui, tidak menanyakan angka harga, dan tidak menyinggung listrik/biaya tambahan (`PG_FACILITIES_01`). | Parkir, hewan peliharaan, memasak, listrik/air, biaya tambahan alat listrik, keamanan umum (`house_rules`); pertanyaan yang menanyakan angka harga (`price`); pertanyaan yang menanyakan apakah kamar berfasilitas tertentu masih kosong saat ini (`availability`). |
| `availability` | `yes` | Ketersediaan kamar saat ini (kosong/tersedia, terisi, sisa kamar, kamar AC/non-AC, kamar dengan kamar mandi dalam termasuk untuk keluarga, kamar nomor tertentu, atau rumah depan/belakang yang kosong, waktu pembaruan status). | Permintaan booking/tahan kamar, minta dikabari saat kosong, atau daftar tunggu (`out_of_scope`); sekadar menanyakan apakah fasilitas tersedia tanpa menanyakan kamar kosong (`facilities`). |
| `location_and_contact` | `yes` | Alamat kost, wilayah/kecamatan, posisi kost (pinggir jalan besar atau masuk gang), rute dan patokan jalan, pembagian rumah depan/belakang, tautan peta/share lokasi, permintaan nomor WA & cara menghubungi pengelola, jam balas pengelola, berbagi tautan/QR katalog. | Permintaan kontak pribadi penghuni (`out_of_scope`); parkir/jam malam (`house_rules`). |
| `ambiguous_or_general` | `clarify` | Pertanyaan terlalu umum, samar, sapaan tanpa topik spesifik, merujuk kamar tanpa atribut yang jelas, permintaan rekomendasi umum, atau pesan potongan yang hanya menyebut atribut kamar (`AC`, `non-AC`, `rumah depan`/`belakang`) tanpa menanyakan harga, fasilitas, ketersediaan, atau lokasi (misalnya *"Yang AC kak?"*, *"Kalau yang non-AC kak?"*, *"Nek sing rumah ngarep piye kak?"*). | Pertanyaan yang sudah menanyakan topik spesifik (harga, fasilitas, ketersediaan, lokasi, aturan kost, atau transaksi). |
| `house_rules` | `no` | Aturan dan info umum kost yang saat ini belum tercatat di data kamar: jam malam, listrik/air, *"harga itu sudah termasuk apa saja"* bila intinya listrik atau biaya tambahan, biaya alat listrik (batas watt, setrika, *rice cooker*, laptop), tamu, parkir, khusus putra/putri/campur, deposit, hewan peliharaan, memasak/dapur, keamanan/CCTV, lingkungan sekitar kost, sekamar berdua (boleh/tidak, satu atau dua kasur, biaya orang kedua). | Permintaan transaksi/layanan di luar cakupan aplikasi (`out_of_scope`); info tempat di sekitar kampus di luar lingkungan kost (`out_of_scope`). |
| `out_of_scope` | `no` | Permintaan di luar cakupan (`CLAUDE.md` bagian 6): booking/pesan kamar, pembayaran/DP/transfer/QRIS/e-wallet, negosiasi/cicilan, info pribadi/tetangga penghuni, keluhan perbaikan, janjian survei/lihat kamar lewat chat, kwitansi/pembukuan, pendaftaran akun, minta dikabari/antre kamar kosong, pertanyaan apakah yang membalas bot, atau topik di luar kost (termasuk tempat makan sekitar kampus). | Pertanyaan informasi aturan kost dan lingkungan sekitar kost (`house_rules`). |

**Urutan prioritas pelabelan tunggal (pertanyaan campuran, Q1):**

1. `out_of_scope` — jika kalimat meminta transaksi atau layanan di luar cakupan (misalnya *"Kamar AC yang kosong bisa langsung saya booking dan bayar DP sekarang?"* -> `out_of_scope`; meminta dikabari atau masuk antrean kamar kosong -> `out_of_scope`, sedangkan menanyakan apakah ada kamar kosong -> `availability`).
2. `house_rules` — jika fokus utama menanyakan aturan/ketentuan umum kost, termasuk pertanyaan *"harga itu sudah termasuk apa saja"* bila intinya menanyakan listrik atau biaya tambahan (misalnya *"Kamar yang tersedia harganya sudah termasuk listrik dan air belum?"* atau *"Harga sewa kamar itu sudah termasuk apa saja, apakah listrik ikut atau masih ada biaya tambahan?"* -> **`house_rules`**).
3. **Pertanyaan inti** di antara empat kategori fakta kamar (`price`, `availability`, `facilities`, `location_and_contact`). Untuk bentuk *"harga itu sudah dapat/termasuk apa saja"* yang tidak menyinggung listrik atau biaya tambahan, label mengikuti inti pertanyaannya:
   - bila menanyakan angka harga -> **`price`** (contoh: *"Kamar AC yang kosong harganya berapa?"* dan *"Harga kamar per bulan di sini berapa dan harga segitu sudah dapat apa saja?"* -> **`price`**);
   - bila harga sudah dianggap diketahui, tidak menanyakan angka harga, dan tidak menyinggung listrik/biaya tambahan -> **`facilities`** (contoh: *"Harga segitu udah dapat apa aja kak?"* -> **`facilities`**, grup `PG_FACILITIES_01`).
   Pemecah seri tetap (`availability` > `price` > `facilities` > `location_and_contact`) **hanya** dipakai apabila inti pertanyaan benar-benar tidak jelas.
4. `ambiguous_or_general` — bila tidak menanyakan topik spesifik mana pun, termasuk pesan yang hanya menyebut atribut kamar (`AC`, `non-AC`, `rumah depan`/`belakang`) tanpa menanyakan harga, fasilitas, ketersediaan, atau lokasi (misalnya *"Yang AC kak?"*, *"Kalau yang non-AC kak?"*, *"Nek sing rumah ngarep piye kak?"*).

### Kolom CSV (`questions.csv`, `train.csv`, `test.csv`)

| Urutan | Kolom | Tipe / format | Arti & aturan |
| --- | --- | --- | --- |
| 1 | `id` | teks `^[A-Z][A-Z0-9_-]{2,31}$` | Pengenal unik baris lintas sumber gabungan (di `simulated`: rentang `Q001`–`Q250` dengan `Q098` dan `Q222` dihapus saat sesi tinjauan → 248 baris; `R001` dst. bila ada `clean`). |
| 2 | `text` | teks UTF-8 (1–500 code point) | Kalimat pertanyaan calon penghuni berbahasa Indonesia (tanpa spasi tepi atau baris baru); teks ternormalisasi unik di seluruh gabungan. |
| 3 | `intent` | enum 7 nilai | Salah satu dari tujuh kategori intent resmi pada tabel di atas (`unknown` ditolak). |
| 4 | `paraphrase_group` | teks `^PG_[A-Z0-9_]+$` | Pengenal kelompok parafrasa bermakna sama. Semua baris pada satu grup wajib punya `intent` dan `answerable` identik serta selalu ditempatkan utuh di `train.csv` atau utuh di `test.csv`. |
| 5 | `answerable` | `yes` \| `clarify` \| `no` | Keadaan keterjawaban terhadap data katalog saat dataset dibuat (dapat berubah bila UMKM menambah data). |
| 6 | `source_type` | `team_authored` \| `interview_informed` \| `real_anonymized` | Penanda asal pertanyaan; wajib cocok dengan folder (`team_authored` atau `interview_informed` di `simulated`; `real_anonymized` di `clean`). `interview_informed` berarti ditulis tim berdasarkan topik ringkasan wawancara pengelola (bukan kutipan langsung dan bukan chat calon penghuni). |
| 7 | `review_status` | `pending` \| `reviewed` | Status peninjauan pemilik repo. Baris baru/revisi selalu `pending`; `reviewed` hanya diisi lewat `review-apply` sesudah keputusan eksplisit pemilik repo per grup dalam sesi tinjauan. |
| 8 | `reviewed_by` | teks (2–40 karakter) atau kosong | Inisial pemilik repo tanpa `@` dan tanpa deretan ≥6 digit (tidak pernah nama asisten); wajib kosong saat `pending` dan wajib terisi saat `reviewed`. |

### Metode pembagian dan perintah pipeline

- **Pemisahan data latih dan uji:** terstratifikasi menurut `intent` berdasarkan `paraphrase_group` dengan rasio target 80% latih / 20% uji, `seed = 42` (`random.Random(42)`), minimal 2 grup dan minimal 5 contoh uji per kategori, dengan 0 kebocoran grup parafrasa dan 0 kebocoran teks ternormalisasi. Seluruh 8 kolom dipertahankan di `train.csv` dan `test.csv`.
- **Perintah pipeline (dijalankan dari folder `ml/` dengan `ml/.venv`):**
  - Validasi sumber gabungan: `python -m pipelines.chatbot_dataset validate`
  - Ekspor 7 berkas tinjauan pemilik repo: `python -m pipelines.chatbot_dataset review-export`
  - Terapkan hasil tinjauan pemilik repo: `python -m pipelines.chatbot_dataset review-apply --reviewer "<inisial>"`
  - Pembagian deterministik latih/uji: `python -m pipelines.chatbot_dataset split` (bawaan `--seed 42 --test-ratio 0.2`)

### Ringkasan keadaan dataset final (29 November 2026 — Task 8 & 9 selesai)

> **Status pembagian: FINAL (`final_reviewed`, `ready_for_spec_10: true`).** Seluruh 76 grup (248 baris) telah ditinjau dan disetujui secara eksplisit oleh pemilik repo (`Abhista`, `pending = 0`), dan pembagian deterministik `seed = 42` (`train.csv`, `test.csv`, `split-summary.json`) memiliki 0 kebocoran grup parafrasa dan 0 kebocoran teks ternormalisasi. Penanda `ready_for_spec_10: true` hanya menyatakan dataset sudah siap; pelaksanaan spec 10 (`question-classification`) tetap menunggu keputusan Andi.

- **Total sumber gabungan:** **248 baris, 76 grup parafrasa** (rasio maks/min `44 / 30 = 1,47 : 1` ≤ `1,5 : 1`; ukuran grup berkisar 2–7 variasi, dengan mayoritas 69 dari 76 grup berukuran 2–4 variasi; `house_rules` memiliki ruang 1 baris lagi sebelum batas `1,5 : 1`).
- **Berdasarkan `source_type`:** `team_authored = 222`, `interview_informed = 26`, `real_anonymized = 0` (`dataset_kind = "simulated_only"`).
- **Status peninjauan label:** `reviewed = 248` (`100%`), `pending = 0` (`fully_reviewed = true`, `reviewers = {"Abhista": 248}`). Hasil audit asisten AI sebelumnya (`Gemini-Antigravity`, 28 November 2026) **tidak berlaku sebagai tinjauan resmi** dan hanya berstatus **pra-tinjauan** (`docs/keputusan.md`, 29 November 2026).

| `intent` | `answerable` | Total baris | Total grup | `train.csv` (baris / grup) | `test.csv` (baris / grup) |
| --- | --- | ---: | ---: | ---: | ---: |
| `price` | `yes` | 33 | 11 | 27 / 9 | 6 / 2 |
| `facilities` | `yes` | 37 | 11 | 29 / 9 | 8 / 2 |
| `availability` | `yes` | 36 | 11 | 29 / 9 | 7 / 2 |
| `location_and_contact` | `yes` | 35 | 10 | 29 / 8 | 6 / 2 |
| `ambiguous_or_general` | `clarify` | 33 | 10 | 27 / 8 | 6 / 2 |
| `house_rules` | `no` | 44 | 13 | 36 / 10 | 8 / 3 |
| `out_of_scope` | `no` | 30 | 10 | 23 / 8 | 7 / 2 |
| **Total** | — | **248** | **76** | **200 / 61** | **48 / 15** |

Kebocoran pembagian (`seed = 42`): `overlapping_groups = 0`, `overlapping_normalized_texts = 0`.

### Sumber dan keterbatasan (pelaporan jujur)

- **Sumber data:** **26 baris `interview_informed`** ditulis tim berdasarkan topik yang disebut pengelola dalam wawancara rekaman 24 November 2026 (data primer UMKM; ringkasannya di `docs/wawancara/2026-11-24-pengelola.md`, sedangkan rekaman dan transkrip tidak disimpan di repo), dan **222 baris `team_authored`** disusun tim dengan bantuan asisten AI sebagai data dummy yang dibolehkan keputusan pemilik repo 29 November 2026 (`docs/keputusan.md`, berdasarkan `docs/project-plan.md` baris 79, 85, dan 93 serta panduan penyelenggara program Asah). Sesuai `CLAUDE.md` bagian 8 dan 9, data dummy ini **tidak dilaporkan sebagai data usaha Kost Umik Susi** dan **tidak dijadikan bukti performa pada data nyata**.
- **Belum ada chat asli & bukan kutipan langsung:** belum ada pertanyaan asli calon penghuni (`real_anonymized = 0`). Baris `interview_informed` bukan kutipan langsung dari rekaman wawancara: seluruhnya ditulis ulang oleh tim tanpa mencantumkan angka belum pasti dari wawancara.
- **Arti `dataset_kind = "simulated_only"`:** nilai `dataset_kind = "simulated_only"` pada `split-summary.json` adalah **istilah teknis pipeline** yang berarti folder `data/clean/chatbot-questions/` masih kosong (`real_anonymized = 0`), **bukan** berarti seluruh isi dataset adalah karangan tim (26 baris `interview_informed` berasal dari topik wawancara primer UMKM).
- **Peninjau kedua:** di repo pembanding pribadi ini, peninjau kedua adalah pemilik repo (`Abhista`, 100% baris / 76 grup); dataset **belum ditinjau Andi** sesuai peran tim pada `docs/project-plan.md` baris 49 dan 130. Audit AI sebelumnya hanya berstatus pra-tinjauan.
- **Ukuran data uji kecil (R3.5; Jawaban 4):** `test.csv` hanya memuat **48 baris / 15 grup** (sekitar **2 grup per kategori**, atau 3 grup untuk `house_rules`, dengan 6–8 contoh per kategori). Satu kesalahan prediksi menggeser recall kelas tersebut sekitar 12,5–17 poin persentase, sehingga skor evaluasi spec 10 mudah berubah dan wajib dilaporkan apa adanya beserta keterbatasan ini.
- **Kemiripan templat antargrup & pasangan batas tipis:** grup-grup pada kategori `availability` saling mirip antargrup (misalnya `Q062`–`Q070` 0,75 dan `Q061`–`Q072` 0,70) karena hanya berbeda keterangan AC/non-AC/rumah depan/belakang, sehingga skor `availability` di spec 10 dapat tampak lebih tinggi karena templat yang mirip. Selain itu terdapat pasangan batas tipis (`Q211` di `price` vs `Q243` di `facilities`) serta konvensi `"ada gak"` (`facilities` vs `availability` yang bisa bermakna ganda di chat nyata); keduanya dicatat untuk pelaporan spec 10 dan penanganan fakta di spec 11 (`docs/testing/chatbot-question-dataset.md`).

## Ekspor CSV Indikator Usaha (`/pengelola/indikator/unduh`)

Dua format CSV UTF-8 (tanpa BOM, pemisah koma `,`, akhiran baris LF `\n`, pelolosan RFC 4180) yang dihasilkan oleh route khusus pengelola `GET /pengelola/indikator/unduh?jenis=status|harian` (spec `business-indicators`, disetujui pemilik repo 1 Desember 2026) sebagai data primer terstruktur untuk analisis usaha Kost Umik Susi dan spec 7 (`room-data-analysis`). Kedua format bebas data pribadi (tanpa UID, email, nomor HP, nama penghuni, IP, user agent, atau ID pengunjung).

### 1. Riwayat status kamar (`?jenis=status`)

| Hal | Isi |
| --- | --- |
| Sumber Firestore | Koleksi `roomStatusEvents` (ditulis atomik di transaksi yang sama dengan `rooms.ts`) digabung atribut rumah dan AC dari koleksi `rooms`. |
| Nama berkas | `kost-umik-susi-riwayat-status-YYYY-MM-DD.csv` (tanggal unduh dalam WIB). |
| Urutan baris | Menaik menurut waktu server `at`, lalu `kode`, lalu ID dokumen event. |

| Urutan | Kolom | Tipe / format | Arti |
| --- | --- | --- | --- |
| 1 | `kode` | teks (`roomCode`) | Kode unik kamar, misalnya `A-01`. |
| 2 | `rumah` | `depan` \| `belakang` \| kosong | Lokasi rumah kamar (`houseLocation` dari dokumen `rooms`). Kosong bila metadata kamar tidak tersedia. |
| 3 | `ac` | `ya` \| `tidak` \| kosong | Status pendingin udara (`hasAc` dari dokumen `rooms`). |
| 4 | `jenis` | `created` \| `status` \| `verified` \| `active` | Jenis peristiwa: pembuatan kamar (`created`), pembaruan/konfirmasi status (`status`), perubahan status verifikasi (`verified`), atau nonaktif/aktif kembali (`active`). |
| 5 | `dari` | teks atau kosong | Nilai sebelum perubahan. Selalu kosong pada peristiwa `created`. |
| 6 | `ke` | teks | Nilai sesudah perubahan (`unconfirmed`, `available`, `occupied`, `draft`, `verified`, `active`, `inactive`). Pada `jenis = active` dengan `ke = active` (aktifkan kembali), status kamar di `rooms.ts` ikut kembali menjadi `unconfirmed`. |
| 7 | `tanggal_wib` | `YYYY-MM-DDTHH:mm:ss+07:00` | Waktu server peristiwa dalam zona Waktu Indonesia Barat (offset tetap `+07:00`). |
| 8 | `simulasi` | `ya` \| `tidak` | Salinan penanda simulasi kamar (`dataSource === "simulated" \|\| statusSource === "simulated"`) saat transaksi terjadi. Baris `simulasi = ya` **wajib dikeluarkan** dari laporan kinerja usaha nyata. |
| 9 | `masa_uji_coba` | `ya` \| `tidak` \| kosong | Sejak kontrak 0.22 (spec `owner-insights`, 8 Desember 2026). `ya` bila tanggal WIB peristiwa sebelum **Tanggal mulai data resmi** (`siteSettings/kostProfile.officialDataFrom`), `tidak` mulai tanggal itu, kosong bila tanggal belum diisi. Baris `ya` adalah masa uji coba aplikasi, bukan data usaha resmi. |

**Batas data riwayat status:**
- Pencatatan dimulai sejak fitur `business-indicators` diaktifkan; **tidak ada backfill** untuk riwayat sebelum tanggal tersebut.
- Sejak kontrak 0.23 (`room-management` R12.10, 8 Desember 2026): event kamar yang dokumennya sudah dihapus tidak ikut di berkas. Bila ada yang dilewati, baris terakhir adalah baris keterangan: `jenis = keterangan`, `ke` = "{n} baris riwayat dilewati karena kamarnya sudah dihapus", kolom lain kosong. Saring baris ini (`jenis != "keterangan"`) sebelum analisis. Event aslinya tetap di `roomStatusEvents`.
- Konfirmasi ulang status yang sama (`dari = available`, `ke = available`) dicatat sebagai baris peristiwa `status` terpisah sebagai tanda pengelola memastikan ulang ketersediaan.
- Tidak memuat identitas pengelola (UID/email) maupun data penghuni.

### 2. Rekap harian kunjungan & klik (`?jenis=harian`)

| Hal | Isi |
| --- | --- |
| Sumber Firestore | Gabungan koleksi `visitDays/{YYYY-MM-DD}` (kunjungan halaman publik dan pemakaian saringan) dan field `bySource` pada `whatsappClickDays/{YYYY-MM-DD}` (klik tombol WhatsApp per sumber). |
| Nama berkas | `kost-umik-susi-rekap-harian-YYYY-MM-DD.csv` (tanggal unduh dalam WIB). |
| Urutan baris | Menaik menurut tanggal kalender WIB (`YYYY-MM-DD`); untuk setiap tanggal tercatat dikeluarkan 4 baris sumber (`poster`, `bagikan`, `tautan`, `langsung`) diikuti 1 baris `saringan_harian`. |

| Urutan | Kolom | Tipe / format | Arti |
| --- | --- | --- | --- |
| 1 | `tanggal` | `YYYY-MM-DD` | Tanggal kalender WIB (`UTC+7`, hari berganti pukul `17:00 UTC`). |
| 2 | `sumber` | `poster` \| `bagikan` \| `tautan` \| `langsung` \| `saringan_harian` | Saluran asal pengunjung dari daftar tertutup (`?dari=poster`, `?dari=bagikan`, `?dari=tautan` dari QR/tombol `"Salin tautan"` yang dibagikan pengunjung, atau kunjungan langsung; `?dari=label` lama diperlakukan sebagai `langsung`), atau baris ringkasan saringan harian (`saringan_harian`). |
| 3 | `kunjungan` | bilangan bulat >= 0, atau kosong pada `saringan_harian` | Jumlah kunjungan halaman publik (`/` dan `/kamar/<kode>`) dari sumber tersebut pada tanggal WIB itu (dideduplikasi per kunci halaman/saringan dalam satu sesi tab). |
| 4 | `klik` | bilangan bulat >= 0, atau kosong pada `saringan_harian` | Jumlah ketukan tombol WhatsApp di halaman kamar dari sumber tersebut pada tanggal WIB itu (`whatsappClickDays.bySource`). |
| 5 | `saringan` | kosong pada baris sumber; `ac=<n>;kmd=<n>;rumah=<n>;tersedia=<n>` pada `saringan_harian` | Jumlah pemakaian tiap saringan katalog `/` pada tanggal WIB itu. Ditempatkan pada baris `saringan_harian` terpisah agar penjumlahan `kunjungan`, `klik`, maupun counter saringan di pandas tidak pernah terhitung ganda. |
| 6 | `masa_uji_coba` | `ya` \| `tidak` \| kosong | Sejak kontrak 0.22 (spec `owner-insights`). Sama untuk kelima baris satu tanggal: `ya` bila `tanggal` sebelum `officialDataFrom` profil kost, `tidak` mulai tanggal itu, kosong bila belum diisi. |

**Batas data rekap harian:**
- **Bukan jumlah penyewa atau pemesanan:** `kunjungan` dan `klik` hanya mencatat interaksi browser di katalog dan ketukan tombol WhatsApp.
- **Hanya saat JavaScript aktif:** pengunjung tanpa JavaScript atau dengan pemblokir `sendBeacon`/`fetch` tidak tercatat, sehingga angka merupakan batas bawah dan bisa tidak lengkap.
- **Kunjungan & klik pengelola dikecualikan:** permintaan dengan cookie sesi pengelola sah (atau saat sesi tidak bisa diperiksa) tidak dihitung.
- **Tanpa identitas pengunjung:** tidak menyimpan IP, user agent, referrer, atau ID pengunjung; kunjungan/klik berulang dari pengunjung yang membuka tab baru tetap terhitung.
- **Tanpa backfill klik lama:** klik WhatsApp dari hari sebelum `business-indicators` aktif hanya memiliki `counts` per kamar dan tidak memiliki `bySource`, sehingga tidak muncul pada kolom `klik` per sumber.

Berkas yang diunduh sebelum kontrak 0.22 tidak punya kolom `masa_uji_coba`
(8 kolom untuk `status`, 5 kolom untuk `harian`). Kolom baru selalu di akhir,
jadi pembacaan per nama kolom tetap berlaku.

## Riwayat chatbot di Firestore (spec `owner-insights`, 8 Desember 2026)

Data operasional, bukan dataset latih. Tidak diekspor ke CSV dan tidak ada di
repo.

### Field `chatEvents.nearestTopic`

Topik terdekat pertanyaan menurut `kost-ml` (`nearest_topic`, kontrak 0.22),
dari daftar tertutup 19 nilai: `faq:<topik FAQ>` (15 topik `kost-faq`),
`shared_facility`, `room`, `location`, `other`. `null` untuk peristiwa
sebelum 0.22, untuk sapaan dan penjaga privasi, dan bila `kost-ml` tidak bisa
dihubungi. Dipakai tabel "Topik chatbot yang belum terjawab" di
`/pengelola/indikator`. Bukan teks pertanyaan.

### Koleksi `chatAnswers`

| Field | Tipe | Arti |
| --- | --- | --- |
| `text` | teks, maks. 2.000 karakter | Teks **jawaban** chatbot setelah disamarkan: alamat kost dari konfigurasi menjadi `[alamat]`; nomor telepon atau rekening (9 digit atau lebih), email, dan tautan peta atau `wa.me` menjadi `[disamarkan]`. |
| `replyType` | teks | Jenis jawaban kontrak 0.11 (`answer`, `no_data`, `handoff`, `fallback`, dan lainnya). |
| `answerPath` | `retrieval` \| `keyword` \| `computed` \| `fallback` \| `null` | Jalur jawaban. `fallback` juga dipakai bila `kost-ml` tidak bisa dihubungi. |
| `sourceIds` | daftar teks, maks. 10 | Id potongan yang dipakai: kode kamar, `profile-<id>`, `summary-<id>`, atau `faq:<id dokumen faqEntries>`. |
| `day` | `YYYY-MM-DD` | Tanggal WIB. |
| `createdAt` | timestamp server | Waktu simpan. |
| `expiresAt` | timestamp | `createdAt` + 90 hari, untuk kebijakan TTL Firestore (penghapusan otomatis, biasanya dalam 24 jam setelah lewat). |

Tidak disimpan: pertanyaan pengunjung, riwayat percakapan, ID pengunjung,
cookie, IP, user agent. Security rules menolak semua akses klien.

### Koleksi `maintenanceLogs`

Catatan perawatan kamar yang hanya diisi pengelola di `/pengelola/perawatan`
(spec `maintenance-log`, keputusan pemilik repo 8 Desember 2026). Sumber data:
isian pengelola. Tidak tampil di halaman publik dan tidak dikirim ke `kost-ml`.

| Field | Tipe | Arti |
| --- | --- | --- |
| `location` | teks | Kode kamar yang tercatat di `rooms`, atau `shared` untuk area bersama. |
| `category` | `electricity` \| `water` \| `bathroom` \| `furniture` \| `door_lock` \| `internet` \| `other` | Kategori (label: Listrik, Air, Kamar mandi, Perabot, Pintu/kunci, Internet, Lainnya). |
| `note` | teks, 1–200 karakter | Keterangan singkat. Ditolak bila memuat pola nomor telepon (9 digit atau lebih) atau email. |
| `status` | `reported` \| `in_progress` \| `done` | Dilaporkan, Dikerjakan, Selesai. |
| `reportedDay` | `YYYY-MM-DD` | Tanggal lapor (WIB), tidak lebih lambat dari hari ini. |
| `doneDay` | `YYYY-MM-DD` \| `null` | Tanggal selesai (WIB); hanya terisi bila `status` `done`, tidak lebih awal dari `reportedDay`. |
| `createdAt`, `updatedAt` | timestamp server | Waktu dibuat dan diperbarui. |

Tidak ada field nama atau kontak penghuni dan tidak ada biaya. Dokumen tidak
dihapus oleh aplikasi dan tidak punya TTL. Security rules menolak semua akses
klien.

## Dataset harga kost Surabaya (eksternal — di luar repo)

> **Peringatan tata kelola (keputusan pemilik repo, 2 Desember 2026):** berkas ini **sengaja disimpan di luar repo** dan **tidak boleh disalin atau di-commit ke repo** (dilindungi `.gitignore` serta penjaga `ml/tests/test_boundaries.py`). Hanya dipakai untuk analisis dan perkiraan harga pasar internal sebagai bahan pertimbangan pemilik Kost Umik Susi — bukan harga resmi dan tidak dipublikasikan ulang.

| Hal | Isi |
| --- | --- |
| Nama berkas rujukan | `kos_surabaya_clean.csv` (disimpan di luar repo; dibaca pipeline `pipelines.price_prediction` dan `pipelines.market_analysis` lewat `--data <path>` atau env `PRICE_DATA_PATH`, tanpa nilai bawaan yang menunjuk ke dalam repo). |
| Sumber | Hasil *scraping* iklan kamar kost di Kota Surabaya dari platform **Mamikos** oleh anggota tim (**Andi**), sekitar 12 November 2026. |
| Status lisensi & kepatuhan | **Syarat penggunaan (*Terms of Service*) Mamikos belum diperiksa**; risiko hukum dan operasional diterima pemilik repo (`docs/keputusan.md`, 2 Desember 2026). Data tidak dipublikasikan ulang dan tidak disimpan di repo. |
| Rentang `scraped_at` | `2026-11-12T07:25:38+00:00` s.d. `2026-11-12T11:48:30+00:00` (satu kali pengambilan pada 12 November 2026, ~4 jam 23 menit). |
| Ukuran | **9.500 baris** × **158 kolom** (`12.553.240` byte, UTF-8). |
| SHA-256 berkas | `97a622dec9acf69f4a79f473af756ae0b7cd99579f32e64bbbb4512b24f714ff` |
| Cara mendapatkan berkas | Diminta langsung ke pemilik repo secara luring; tidak tersedia untuk diunduh dari repo. |
| Dipakai oleh | Pipeline luring `python -m pipelines.price_prediction --data <path>` (spec `price-prediction`) dan `python -m pipelines.market_analysis --data <path>` (spec 7 `room-data-analysis`). Suite `pytest` memakai data sintetis kecil buatan test, bukan potongan data ini. |

### Kolom yang dipakai oleh `pipelines.price_prediction`

Pipeline hanya memakai kolom target, tiga flag penyaringan kualitas, kolom pembentuk `group_id`, dan **86 kolom fitur masukan** (Iterasi 1: `82`; Iterasi 2–3: `84` + `2` lokasi turunan = `86`; Iterasi 4: ditambah `nearest_campus` & `dist_nearest_campus_km` menjadi `86` masukan + `2` lokasi turunan = `88` fitur terolah) yang seluruhnya juga dapat diisi untuk kamar Kost Umik Susi:

| Peran | Kolom | Tipe / nilai | Arti & aturan pakai |
| --- | --- | --- | --- |
| Target | `price_monthly` | bilangan bulat rupiah (`> 0`) | Harga sewa bulanan yang tercantum di iklan (rupiah per bulan). Baris dengan nilai kosong, non-numerik, atau `<= 0` dibuang. |
| Penyaringan cakupan (Iterasi 3) | `property_category` | `kos` \| `kontrakan` | Jenis properti pada iklan (`kos = 9.398`, `kontrakan = 102` di data mentah). Mulai Iterasi 3 (`PP13`), seluruh baris `kontrakan` (rumah sewa utuh) dibuang di Tahap 1 sebelum pembagian data agar model dan analisis hanya mencakup pasar kamar kost (tidak dipakai sebagai fitur). |
| Penyaringan kualitas | `flag_price_any`, `flag_size_invalid`, `flag_coord_invalid` | boolean (`True` / `False`) | Flag kualitas dari tahap pembersihan awal. Baris dibuang bila salah satu bernilai `True` (tidak dipakai sebagai fitur). |
| Pengelompokan anti-bocor & fitur lokasi (Iterasi 2) | `latitude`, `longitude`, `subdistrict` | float koordinat + teks kecamatan | Dipakai membentuk `group_id = "<subdistrict_norm>\|<lat:.4f>\|<lon:.4f>"` agar kamar dari properti yang sama tidak terpecah antara data latih dan uji. Pada Iterasi 2 (`PP9`), `latitude` dan `longitude` (sesudah `flag_coord_invalid` dibuang) juga masuk sebagai fitur numerik sekaligus dipakai `LocationFeatureTransformer` di dalam pipeline (fit per fold saja) untuk membentuk `dist_to_subdistrict_center_km` (jarak haversine ke median kecamatan) dan `listing_density_1km` (kepadatan iklan radius 1 km berbasis matriks sel grid agregat `0,0025°` tanpa menghitung `group_id` sama pada data fit; artefak model hanya menyimpan statistik agregat tanpa koordinat iklan individual). |
| Fitur kategorikal (4) | `subdistrict` | teks (31 kecamatan di Kota Surabaya) | Kecamatan lokasi kost. |
| Fitur kategorikal (4) | `gender` | kategori string (`"0"` campur, `"1"` putra, `"2"` putri) | Jenis penghuni kost; diperlakukan sebagai kategori (bukan angka berurutan). |
| Fitur kategorikal (4) | `electricity_included` | `termasuk` \| `tidak` \| `tidak_diketahui` | Keterangan apakah tarif iklan sudah termasuk listrik. |
| Fitur kategorikal (4) | `nearest_campus` | `ITS` \| `UBAYA` \| `UINSA` \| `UK_Petra` \| `UNAIR_B` \| `UNAIR_C` \| `UNESA_Ketintang` \| `UPN_Veteran` | Kampus terdekat di antara 8 kampus Surabaya (ditambahkan pada Iterasi 4, `PP15`). |
| Fitur numerik masukan (5) | `size_m2`, `facility_total`, `latitude`, `longitude`, `dist_nearest_campus_km` | float / bilangan bulat | Luas kamar (m²), jumlah total fasilitas tercatat, koordinat lokasi valid (Iterasi 2), serta jarak garis lurus ke kampus terdekat dalam km (Iterasi 4, `0,01–16,24 km` pada data bersih). |
| Fitur turunan dalam pipeline (2) | `dist_to_subdistrict_center_km`, `listing_density_1km` | float (km) & cacah `>= 0` | Dihitung murni dari data fit di tiap fold oleh `LocationFeatureTransformer` (Iterasi 2). |
| Fitur biner fasilitas (77) | `fac_room_*` (23), `fac_bath_*` (10), `fac_share_*` (33), `fac_park_*` (3), `fac_near_*` (8) | biner `0` / `1` | Indikator ketersediaan tiap fasilitas kamar (mis. `fac_room_ac`, `fac_room_kasur`, `fac_room_lemari_storage`, `fac_room_meja`), kamar mandi (mis. `fac_bath_k_mandi_dalam`, `fac_bath_kloset_duduk`, `fac_bath_shower`), bersama (mis. `fac_share_wifi`, `fac_share_dapur`, `fac_share_cctv`), parkir (`fac_park_parkir_motor`, `fac_park_parkir_mobil`, `fac_park_parkir_sepeda`), dan lingkungan sekitar (`fac_near_*`). |

**Kolom yang dilarang masuk fitur** (bocor target atau tidak tersedia untuk Kost Umik Susi, diperiksa oleh penjaga otomatis di pipeline dan `pytest`): semua kolom harga lain dan turunannya (`price_yearly`, `price_quarterly`, `price_weekly`, `price_daily`, `price_semiannual`, `title_price`, `title_price_unit`, `price_per_m2`, `price_title_time`, `price_remark`, `price_monthly_source`, `price_tag`), seluruh `offers_*`, seluruh `flag_*`, metrik popularitas/platform (`rating`, `review_count`, `view_count`, `love_count`, `is_booking`, `is_mamirooms`, `goldplus_status`, `level_name`, `available_room`, `booking_type`, `room_tier`), serta pengenal/teks mentah (`url`, `listing_id`, `room_title`, `scraped_at`, `property_group`, `kost_type`, `room_type_clean`).

### Keterbatasan dataset harga

- **Harga iklan bukan harga transaksi:** `price_monthly` adalah harga penawaran di iklan, bukan harga sewa akhir setelah tawar-menawar atau diskon jangka panjang.
- **Potret satu waktu (*single-snapshot*):** seluruh 9.500 baris diambil dalam rentang ~4,5 jam pada 12 November 2026 sehingga tidak menangkap perubahan harga musiman (mis. tahun ajaran baru) maupun inflasi.
- **Bias platform:** hanya mencakup kost Surabaya yang beriklan di Mamikos; kost tradisional sekitar kampus yang hanya mengandalkan spanduk atau rekomendasi mulut ke mulut tidak terwakili.
- **Ketidaklengkapan keterangan listrik & penyaringan `kontrakan`:** pada subset bersih kos-saja (`9.309` baris, setelah `102` baris mentah `property_category = kontrakan` dikeluarkan pada Tahap 1 — `14` di antaranya juga bertanda flag kualitas sehingga dampak bersih terhadap `9.397` baris di v1/v2 adalah `-88` baris), `electricity_included` masih didominasi `tidak_diketahui` (`5.598` baris / `60,1%`; `termasuk = 3.141`, `tidak = 570`).
- **Syarat penggunaan belum diperiksa:** kepatuhan terhadap *Terms of Service* Mamikos belum diaudit; dataset tidak boleh dipublikasikan ulang atau disalin ke repo.

## Agregat Analisis Pasar (`data/clean/market-analysis/*.csv`) — Spec 7 `room-data-analysis`

Enam berkas CSV **agregat murni** (UTF-8 tanpa BOM, pemisah koma `,`, akhiran baris LF `\n`) yang dibangkitkan secara deterministik oleh `python -m pipelines.market_analysis --data <path-csv-eksternal> --kost-env <path-env-lokal> --seed 42` untuk laporan `docs/analysis/laporan-analisis-data.md` (disetujui pemilik repo 8 Desember 2026) dan 4 grafik di `docs/analysis/figures/`. Sejak Revisi 2 (7 Desember 2026), dengan `--rooms-snapshot` dan `--kost-profile-snapshot` (potret di bagian "Potret Kost Umik Susi" di bawah), pipeline menulis berkas ke-7 `posisi-harga-kost.csv`, grafik ke-5 `posisi-harga-kamar-kost.png`, dan mengisi kolom `kost_umik_susi` di BQ3.

| Hal | Isi |
| --- | --- |
| Sumber masukan | 1. Dataset eksternal `kos_surabaya_clean.csv` di luar repo (Mamikos, 12 November 2026, SHA-256 `97a622dec9acf69f4a79f473af756ae0b7cd99579f32e64bbbb4512b24f714ff`); baris `property_category = kontrakan` (`102` mentah; dampak bersih `-88`) dikeluarkan di Tahap 1 sehingga BQ1–BQ3 memakai **`9.309` baris bersih kos-saja** (`8.429` grup properti unik).<br>2. Dataset pertanyaan chatbot Spec 8 (`data/simulated/chatbot-questions/questions.csv` + opsional `data/clean/chatbot-questions/questions.csv`; saat ini `222 team_authored` + `26 interview_informed` + `0 real_anonymized`).<br>3. Rujukan baca-saja `ml/artifacts/price-eval.json` (model `price-prediction` aktif kos-saja, **v4** sejak Revisi 2; sebelumnya v3; tanpa pelatihan ulang).<br>4. Nama kecamatan fokus (`Rungkut`) ditentukan di memori dari `KOST_MAP_LAT`/`KOST_MAP_LNG` env lokal scratchpad + 5 tetangga terdekat (`Gunung Anyar`, `Sukolilo`, `Tenggilis Mejoyo`, `Wonocolo`, `Wonokromo`).<br>5. (Revisi 2) Potret Kost Umik Susi `data/clean/rooms-snapshot-2026-12-07.csv` dan `data/clean/kost-profile-snapshot-2026-12-07.csv`, dibaca lewat argumen path. Pipeline tidak menyentuh Firestore. |
| Aturan privasi & agregasi | **Tidak ada baris per iklan**, tidak ada `listing_id`, `url`, `room_title`, `group_id`, koordinat iklan, alamat resmi, nomor WhatsApp, maupun koordinat Kost Umik Susi. Setiap baris ringkasan wajib memenuhi `n >= 10` (untuk BQ2, kedua sisi `n_ac >= 10` **dan** `n_non_ac >= 10`); kelompok di bawah ambang diberi `status_sampel = "data terlalu sedikit"` dengan angka statistik dikosongkan (`""`). |
| Tanggal dibangkitkan | 7 Desember 2026 (Revisi 2, `seed = 42`, deterministik; `log-1422`). Angka BQ1, BQ2 (selain baris rujukan model), BQ4, dan `wrangling-summary.csv` sama dengan Revisi 1 (2 Desember 2026). |
| Pemanggil notebook | `ml/notebooks/analisis-pasar.ipynb` (notebook tipis pemanggil pipeline). |

### 1. `data/clean/market-analysis/wrangling-summary.csv`
Ringkasan terstruktur tahap `gathering`, `assessing`, dan `cleaning` (`29` baris, termasuk `tahap_1_dibuang_kontrakan = 102` dan `jumlah_baris_bersih_akhir = 9309`).

| Kolom | Tipe | Arti |
| --- | --- | --- |
| `tahap` | `gathering` \| `assessing` \| `cleaning` | Tahap penyiapan data. |
| `metrik` | teks | Nama indikator yang diukur (jumlah baris, SHA-256, nilai kosong, duplikasi `group_id`, flag kualitas, outlier, konsistensi harga judul, pembuangan `kontrakan`, dan tahapan penyaringan). |
| `nilai` | teks | Nilai agregat terukur. |
| `satuan` | teks | Satuan pengukuran (`baris`, `kolom`, `iklan`, `grup_dan_baris`, `teks`, `hex`, `waktu_utc`). |
| `catatan` | teks | Penjelasan singkat metode atau konteks batas data. |

### 2. `data/clean/market-analysis/sanity-checks.csv`
Hasil uji kewajaran dan konsistensi kolom (`11` pemeriksaan, `SC01`–`SC11`, termasuk `SC10` kecocokan terhadap `price-eval.json` (v4 sejak Revisi 2) dan `SC11` verifikasi `0` baris `kontrakan`).

| Kolom | Tipe | Arti |
| --- | --- | --- |
| `kode_cek` | teks (`SC01`–`SC11`) | Pengenal pemeriksaan. |
| `pemeriksaan` | teks | Uraian konsistensi/kewajaran yang diuji. |
| `status` | `LULUS` \| `CATATAN` | Status hasil pemeriksaan (`CATATAN` menandai temuan kualitas jujur yang ditangani eksplisit, misalnya tumpang-tindih `k_mandi_dalam` vs `k_mandi_luar`). |
| `nilai_terukur` | teks | Angka hasil pemeriksaan pada data bersih kos-saja. |
| `batas_atau_acuan` | teks | Kriteria kewajaran atau berkas pembanding. |
| `catatan` | teks | Penjelasan dampak atau aturan penanganan. |

### 3. `data/clean/market-analysis/bq1-price-by-area-segment.csv`
Kisaran harga sewa iklan kamar kost bulanan per wilayah dan segmen AC × kamar mandi (`40` baris, kos-saja tanpa `kontrakan`).

| Kolom | Tipe | Arti |
| --- | --- | --- |
| `cakupan` | `kecamatan_fokus` \| `ringkasan_wilayah` | Tingkat agregasi wilayah. |
| `kecamatan` | teks | Nama kecamatan (`Rungkut`, 5 tetangga) atau label ringkasan wilayah (tanpa koordinat). |
| `peran_wilayah` | teks | `kecamatan_kost`, `tetangga_1`..`tetangga_5`, `gabungan_sekitar`, atau `seluruh_surabaya`. |
| `status_ac` | `AC` \| `Non-AC` \| `Semua` | Pemisahan fasilitas pendingin udara (`fac_room_ac == 1` vs `0`). |
| `status_kamar_mandi` | `KM Dalam` \| `KM Luar / lainnya` \| `Semua` | Pemisahan kamar mandi dalam (`fac_bath_k_mandi_dalam == 1` vs `0`, selaras `has_private_bathroom`). |
| `n_iklan` | bilangan bulat | Jumlah iklan kamar kost bersih di kelompok tersebut. |
| `n_grup_properti` | bilangan bulat | Jumlah grup properti unik (`group_id`) di kelompok tersebut. |
| `median_rp`, `p25_rp`, `p75_rp` | bilangan bulat rupiah atau kosong | Median, kuartil bawah (P25), dan kuartil atas (P75) harga iklan per bulan; kosong bila `n_iklan < 10`. |
| `status_sampel` | `cukup` \| `data terlalu sedikit` | Penanda ketercukupan sampel terhadap batas `n >= 10`. |

### 4. `data/clean/market-analysis/bq2-ac-price-gap.csv`
Selisih harga iklan kamar kost AC dibanding Non-AC menurut kecamatan × kamar mandi (`16` baris), status listrik `electricity_included` (`6` baris `wilayah_listrik` + `12` baris `wilayah_listrik_kmd`), strata fasilitas serupa tertimbang (`3` baris), dan `1` baris rujukan baca-saja `price-eval.json` model aktif (**v4** sejak Revisi 2; total `38` baris).

| Kolom | Tipe | Arti & definisi persis (`RA10`, `RA11`) |
| --- | --- | --- |
| `tingkat_perbandingan` | `kecamatan_kmd` \| `wilayah_listrik` \| `wilayah_listrik_kmd` \| `strata_fasilitas_serupa` \| `rujukan_model_v<iterasi>` (kini `rujukan_model_v4`) | Lapisan pembandingan atau baris rujukan model aktif. |
| `wilayah` | teks | Nama kecamatan atau cakupan wilayah (`Rungkut`, 5 tetangga, `Area sekitar`, `Surabaya keseluruhan`). |
| `kelompok_fasilitas` | teks | Definisi kelompok yang disamakan (mis. `KM Dalam`, `Listrik: termasuk tarif`, `Listrik: tidak termasuk tarif \| KM Luar / lainnya`, atau `Strata (kecamatan x KMD x Wi-Fi x kelompok luas)`). |
| `n_ac`, `n_non_ac` | bilangan bulat atau kosong | Jumlah iklan AC dan Non-AC pada sel tunggal (atau jumlah total iklan AC dan Non-AC pada seluruh strata valid yang ikut ditimbang). |
| `jumlah_strata_valid` | bilangan bulat atau kosong | `1` untuk sel tunggal yang lolos syarat `n_ac >= 10` & `n_non_ac >= 10`, `0` bila gagal, atau jumlah strata `s` yang memenuhi `n_ac_s >= 10` & `n_non_ac_s >= 10` pada `strata_fasilitas_serupa`. |
| `median_ac_rp`, `median_non_ac_rp` | bilangan bulat rupiah atau kosong | **Sel tunggal:** median `price_monthly` iklan AC dan Non-AC pada sel tersebut. **Strata tertimbang (`RA10`):** rata-rata tertimbang median antarstrata valid dengan bobot `w_s = n_ac_s + n_non_ac_s`, yaitu `Σ(w_s × median_ac_s) / Σ w_s` dan `Σ(w_s × median_non_ac_s) / Σ w_s`. Kosong bila di bawah ambang `n >= 10`. |
| `selisih_rp` | bilangan bulat rupiah atau kosong | **Sel tunggal:** `median_ac_rp - median_non_ac_rp`. **Strata tertimbang (`RA10`):** `Σ(w_s × (median_ac_s - median_non_ac_s)) / Σ w_s` (identik secara aljabar dengan `median_ac_rp` tertimbang − `median_non_ac_rp` tertimbang). Kosong bila `n < 10`. |
| `selisih_persen` | desimal 1 digit atau kosong | **Sel tunggal maupun strata tertimbang (`RA10`):** `(selisih_rp / median_non_ac_rp) × 100%` dibulatkan 1 desimal (untuk strata tertimbang: **selisih rupiah tertimbang dibagi median Non-AC tertimbang**, bukan rata-rata persen per strata, sehingga 100% konsisten secara aritmetika dengan kolom rupiah pada tabel). Kosong bila `n < 10`. |
| `status_sampel` | `cukup` \| `data terlalu sedikit` \| `rujukan_eval_v<iterasi>` | Status kecukupan sampel (`cukup` hanya bila kedua sisi `n_ac >= 10` dan `n_non_ac >= 10`) atau penanda baris rujukan model aktif (kini `rujukan_eval_v4`). |
| `catatan` | teks | Rumus, pengungkapan hubungan asosiatif (bukan sebab-akibat) dan harga iklan (bukan transaksi), atau rincian *permutation importance* `fac_room_ac` model aktif (v4: peringkat #1 dari 86 fitur). |

### 5. `data/clean/market-analysis/bq3-facility-prevalence.csv`
Persentase keberadaan 16 fasilitas utama pada 3 cakupan wilayah (`48` baris).

| Kolom | Tipe | Arti |
| --- | --- | --- |
| `cakupan` | teks | `Rungkut`, `Area sekitar (Rungkut + 5 tetangga)`, atau `Surabaya keseluruhan`. |
| `kode_fasilitas`, `nama_fasilitas`, `kategori` | teks | Kode baku, label bahasa Indonesia, dan kategori fasilitas. |
| `n_iklan_ada`, `n_iklan_total`, `persen_iklan` | bilangan bulat / desimal 1 digit | Cacah dan persentase iklan yang mencantumkan fasilitas tersebut (`persen_iklan` kosong bila `n_iklan_total < 10`). |
| `n_properti_ada`, `n_properti_total`, `persen_properti` | bilangan bulat / desimal 1 digit | Cacah dan persentase properti unik (`group_id`) yang memiliki fasilitas tersebut. |
| `status_sampel` | `cukup` \| `data terlalu sedikit` | Status ketercukupan sampel terhadap batas `n >= 10`. |
| `kost_umik_susi` | teks | Tanpa potret: `"[perlu data pengelola]"`. Dengan potret (Revisi 2, `RA14`): fasilitas kamar sebagai `"<x> dari <n> kamar (<p>%)"` dari `fasilitas_kamar` atau kolom `ac`; fasilitas profil sebagai `"fasilitas bersama (profil kost)"` atau `"tidak dicentang di profil kost"`; listrik sebagai `"termasuk harga kamar (profil kost)"`, `"tidak termasuk harga kamar (profil kost)"`, atau `"belum diisi di profil kost"`; dapur, kulkas, dan mesin cuci bersama sebagai `"tidak ada pilihan di panel"`. Wi-Fi menggabungkan kunci kamar dan profil, dipisah `;`. Tidak dicentang belum tentu berarti tidak ada. |

### 6. `data/clean/market-analysis/bq4-chatbot-intent-distribution.csv`
Sebaran 7 kategori intent dataset pertanyaan chatbot Spec 8 (`7` baris).

| Kolom | Tipe | Arti |
| --- | --- | --- |
| `intent`, `label_bahasa_indonesia` | teks | Nama kelas intent resmi Spec 8 dan penjelasannya dalam bahasa Indonesia. |
| `answerable_saat_dibuat` | `yes` \| `clarify` \| `no` | Keterjawaban pada data katalog saat dataset Spec 8 dibuat. |
| `n_baris`, `persen_baris`, `n_grup_parafrasa` | bilangan bulat / desimal 1 digit | Jumlah baris, persentase terhadap total, dan jumlah grup parafrasa per intent. |
| `n_team_authored`, `n_interview_informed`, `n_real_anonymized` | bilangan bulat | Rincian asal baris pertanyaan. |
| `status_sampel` | `cukup` \| `data terlalu sedikit` | Status ketercukupan sampel (`n_baris >= 10`). |
| `catatan_sumber` | teks | Pengungkapan eksplisit bahwa mayoritas dataset adalah buatan tim sehingga merupakan perkiraan, bukan perilaku pengunjung nyata. |

### 7. `data/clean/market-analysis/posisi-harga-kost.csv` (Revisi 2, 7 Desember 2026)
Posisi harga kamar Kost Umik Susi terhadap iklan kamar kost di kecamatan Kost Umik Susi (`Rungkut`), per segmen AC × kamar mandi ditambah `Semua` (`5` baris). Hanya ditulis bila `--rooms-snapshot` diberikan. Potret per tanggal, bukan penilaian harga.

| Kolom | Tipe | Arti |
| --- | --- | --- |
| `segmen`, `status_ac`, `status_kamar_mandi` | teks | Segmen seperti BQ1 (`AC`/`Non-AC` × `KM Dalam`/`KM Luar / lainnya`) atau `Semua`. |
| `tanggal_snapshot` | `YYYY-MM-DD` | Tanggal potret, dari nama berkas `rooms-snapshot-<tanggal>.csv`. |
| `n_kamar_kost` | bilangan bulat | Jumlah kamar Kost Umik Susi di segmen (dari potret). |
| `n_tersedia`, `n_terisi`, `n_belum_terkonfirmasi` | bilangan bulat | Jumlah kamar per status; kamar berstatus simulasi tidak dihitung di sini. |
| `n_status_simulasi` | bilangan bulat | Jumlah kamar yang statusnya simulasi. |
| `n_kamar_berharga` | bilangan bulat | Jumlah kamar yang harganya terisi. |
| `harga_kost_min_rp`, `harga_kost_median_rp`, `harga_kost_maks_rp` | rupiah atau kosong | Harga bulanan minimum, median, dan maksimum dari isian panel. |
| `n_di_bawah_p25`, `n_di_p25_p75`, `n_di_atas_p75` | bilangan bulat atau kosong | Jumlah kamar dengan harga `< P25`, `P25 <= harga <= P75`, dan `> P75` pasar segmennya (pakai P25/P75 yang sudah dibulatkan); kosong bila statistik pasar kosong. |
| `n_kamar_berukuran`, `luas_kost_min_m2`, `luas_kost_maks_m2` | bilangan / desimal atau kosong | Jumlah kamar yang luasnya tercatat dan rentang luasnya. |
| `harga_per_m2_kost_min_rp`, `harga_per_m2_kost_maks_rp` | rupiah atau kosong | Rentang `harga_bulanan / luas_m2` kamar yang harga dan luasnya tercatat. |
| `wilayah_pasar` | teks | Nama kecamatan pembanding (`Rungkut`). |
| `n_iklan_pasar`, `median_pasar_rp`, `p25_pasar_rp`, `p75_pasar_rp` | bilangan / rupiah atau kosong | Jumlah iklan dan statistik harga iklan segmen; statistik kosong bila `n_iklan_pasar < 10`. |
| `n_iklan_pasar_berukuran`, `median_luas_pasar_m2`, `p25_luas_pasar_m2`, `p75_luas_pasar_m2` | bilangan / desimal 1 digit atau kosong | Iklan dengan `size_m2 > 0` dan statistik luasnya; kosong bila kurang dari 10. |
| `median_harga_per_m2_pasar_rp`, `p25_harga_per_m2_pasar_rp`, `p75_harga_per_m2_pasar_rp` | rupiah atau kosong | Statistik `price_monthly / size_m2` per iklan; kosong bila kurang dari 10. |
| `status_sampel` | `cukup` \| `data terlalu sedikit` \| `harga cukup; luas data terlalu sedikit` | Ketercukupan sampel sisi pasar. Sisi Kost Umik Susi adalah data katalog sendiri dan ditulis apa adanya. |

## Potret Kost Umik Susi (`data/clean/*-2026-12-07.csv`) — Spec 7 Revisi 2

Tiga berkas ditulis sekali oleh skrip baca-saja `web/scripts/export-rooms-snapshot.ts` (`npm run export-rooms-snapshot`) ke Firestore produksi pada 7 Desember 2026 (`log-1418`, disetujui pemilik repo). Skrip menolak berkas kunci dan memakai kredensial pemilik repo. Tidak ada penulisan ke Firestore. Tidak ada nama kamar, foto, data penghuni, alamat, koordinat, nomor WhatsApp, atau tautan peta. UTF-8 tanpa BOM, akhiran baris LF.

| Hal | Isi |
| --- | --- |
| Sumber | Firestore produksi, koleksi kamar, profil kost (`siteSettings/kostProfile`), `visitDays`, `whatsappClickDays`, `chatEvents` (jendela 30 hari), dan `roomStatusEvents`, lewat fungsi repositori di `web/lib/server`. |
| Lisensi | Data primer milik usaha Kost Umik Susi yang diisi pengelola di panel; dipakai untuk analisis proyek ini. |
| Tanggal | 7 Desember 2026 (tanggal WIB, juga di nama berkas). |

### `data/clean/rooms-snapshot-2026-12-07.csv` (20 baris)
Kamar aktif, terverifikasi, dan `dataSource` bukan `simulated`, urut kode.

| Kolom | Tipe | Arti |
| --- | --- | --- |
| `kode` | teks | Kode kamar (ID dokumen, tampil publik). |
| `rumah` | `depan` \| `belakang` | Lokasi rumah. |
| `ac` | `ya` \| `tidak` | Nilai `hasAc`. |
| `kamar_mandi` | `dalam` \| `luar` | `dalam` bila kunci fasilitas `private_bathroom` dicentang. |
| `panjang_m`, `lebar_m`, `luas_m2` | desimal atau kosong | Ukuran kamar; `luas_m2 = panjang × lebar` (2 desimal), kosong bila salah satu kosong. |
| `harga_bulanan` | rupiah atau kosong | Harga per bulan dari panel. |
| `status` | `tersedia` \| `terisi` \| `belum_terkonfirmasi` | Status kamar. |
| `status_simulasi` | `ya` \| `tidak` | `ya` bila `statusSource = simulated`. |
| `fasilitas_kamar` | teks dipisah `;` | Label fasilitas baku yang dicentang, lalu fasilitas lain. AC tidak termasuk (lihat `ac`). |
| `diperbarui` | ISO 8601 UTC | `updatedAt` dokumen kamar. |

### `data/clean/kost-profile-snapshot-2026-12-07.csv` (12 baris)

| Kolom | Tipe | Arti |
| --- | --- | --- |
| `butir` | teks | 11 kunci fasilitas bersama profil kost, lalu `listrik_termasuk_harga`. |
| `label` | teks | Label di panel. |
| `nilai` | `ya` \| `tidak`, atau `termasuk` \| `tidak` \| `tidak_diketahui` | Dicentang atau tidak; untuk listrik, nilai profil. Profil yang belum pernah disimpan ditulis `tidak` dan `tidak_diketahui`. |

### `data/clean/indicator-coverage-2026-12-07.csv` (12 baris)
Seberapa banyak data indikator yang sudah terkumpul. Hanya jumlah, tanpa rasio atau peringkat saluran. Data pada minggu pemasangan masih bercampur dengan uji coba.

| Kolom | Tipe | Arti |
| --- | --- | --- |
| `jenis` | `kunjungan` \| `klik_whatsapp` \| `chat_30_hari` \| `riwayat_status` | Jenis data. `chat_30_hari` hanya jendela 30 hari WIB terakhir; `riwayat_status` hanya peristiwa `status` non-simulasi. |
| `sumber` | `poster` \| `bagikan` \| `tautan` \| `langsung` \| `semua` | Sumber kunjungan atau klik; `semua` untuk total. |
| `hari_terkumpul` | bilangan bulat | Jumlah hari WIB yang punya data lebih dari 0. |
| `hari_pertama`, `hari_terakhir` | `YYYY-MM-DD` atau kosong | Hari pertama dan terakhir yang punya data. |
| `total` | bilangan bulat | Jumlah seluruhnya. |

## Data uji RAG chatbot (spec `chatbot-rag`, 3 Desember 2026)

Berkas di bagian ini dipakai `python -m pipelines.rag_evaluation` dan `pipelines.chatbot_guardrails --faq-public`. Semuanya bukan data latih model (`used_for_training = false`) dan tidak tampil di katalog.

### 1. `data/rag-eval/faq-public-2026-12-03.json` — salinan FAQ publik

- **Label:** `"salinan FAQ publik per 3 Desember 2026"`.
- **Sumber:** halaman publik `/biaya-dan-aturan` katalog `kost-web` live, diambil dengan satu GET pada 3 Desember 2026. Isinya 17 entri berstatus `verified` dan aktif. Jumlah dan topiknya dicocokkan dengan 17 baris berstatus dikonfirmasi di `docs/wawancara/2026-12-pengelola.md`. Draf #18 dan #19 tidak tampil publik dan tidak ikut. Berkas seed di luar repo tidak dibaca.
- **Lisensi dan sifat:** teks publik milik pengelola yang sudah tampil di katalog, **bukan data pribadi**. Tidak memuat nomor WhatsApp, alamat, koordinat, atau tautan Maps.
- **Keterbatasan:** isi live bisa berbeda bila pengelola mengubah FAQ setelah tanggal salinan. Hasil evaluasi berlaku untuk salinan ini.

| Kolom | Tipe | Arti |
| --- | --- | --- |
| `entries[].id` | `faq-01` … `faq-17` | Id urut sesuai urutan tampil di halaman. Dirujuk oleh `expected_sources` di set pertanyaan. |
| `entries[].topic` | teks (topik FAQ tertutup) | Topik FAQ, sama dengan `faqEntries.topic`. |
| `entries[].question`, `entries[].answer` | teks | Pertanyaan dan jawaban seperti tampil di halaman publik. |

### 1a. `data/rag-eval/faq-public-2026-12-04.json` — salinan FAQ publik setelah perubahan pengelola

- **Label:** `"salinan FAQ publik per 4 Desember 2026"`.
- **Sumber:** halaman publik `/biaya-dan-aturan` katalog `kost-web` live, dibaca dengan GET pada 4 Desember 2026 pukul 03.04 UTC. Isinya 17 entri berstatus `verified` dan aktif. Bentuk kolomnya sama dengan salinan 3 Desember.
- **Perubahan dari salinan 3 Desember:** hanya `faq-09` (topik `pembayaran`). Pemilik repo mengubahnya lewat panel pengelola pada 4 Desember 2026, berstatus terverifikasi dan aktif.
  - Sebelum: pertanyaan dan jawaban menyebut tidak ada DP, tanpa menyebut deposit (lihat salinan 3 Desember).
  - Sesudah: "Apakah ada DP atau deposit (uang jaminan)?", dengan jawaban "Tidak ada DP maupun deposit/uang jaminan."
  - 16 entri lain sama persis (diperiksa dengan diff).
- **Dipakai oleh:** bawaan `pipelines.rag_evaluation`, `pipelines.chat_conversation_evaluation`, `pipelines.owner_independent_evaluation`, dan `pipelines.chatbot_guardrails --faq-public` sejak 4 Desember 2026. Salinan 3 Desember tetap disimpan untuk mereproduksi hasil lama.
- **Berbeda dari live sejak 8 Desember 2026:** pemilik repo mengubah FAQ listrik lewat panel ("Apakah listrik sudah termasuk harga?" — termasuk, dengan biaya tambahan untuk setrika atau alat listrik watt tinggi). Salinan ini tidak memuat perubahan itu dan sengaja tidak diperbarui sekarang, jadi hasil evaluasi yang memakainya tetap bisa diulang. Salinan baru diambil bila evaluasi chatbot dijalankan ulang terhadap FAQ live.
- **Lisensi, sifat, keterbatasan:** sama dengan salinan 3 Desember. Bukan data pribadi; tidak memuat nomor WhatsApp, alamat, koordinat, atau tautan Maps.

### 2. `data/simulated/rag-eval/knowledge-base.json` — kamar dan profil sintetis

- **Label:** `"DATA SIMULASI — kamar dan profil kost sintetis untuk uji RAG, bukan data usaha Kost Umik Susi"`.
- **Sumber:** dibuat tim untuk uji RAG, 3 Desember 2026. Ada 12 kamar `SIM-D1`–`SIM-D4` dan `SIM-B1`–`SIM-B8`. Harga sengaja janggal (misalnya Rp1.234.000) dan tidak memakai Rp600.000 atau Rp700.000 (`CLAUDE.md` bagian 8). Satu kamar tanpa harga, dua berstatus `unconfirmed`, dan satu berstatus simulasi, untuk menguji status "belum terkonfirmasi".
- **Bentuk:** `rooms[]` mengikuti fakta kamar kontrak 4.4 (`code`, `name`, `room_type`, `monthly_price`, `facilities`, `house_location`, `has_ac`, `status`, `status_updated_at`, `is_status_simulated`). `profile` mengikuti field `profile` kontrak 4.4 (`gender`, `shared_facilities` berupa label dari daftar profil kost, `nearest_campus`, `distance_km`). Semua nilainya sintetis.
- **Putaran 2 `chatbot-conversation` (3 Desember 2026):** profil memuat 9 dari 11 pilihan fasilitas bersama panel. "Parkir mobil" dan "TV bersama" sengaja tidak dicentang, untuk menguji bahwa fasilitas yang tidak dicentang tetap dijawab `no_data`. `SIM-D1` dan `SIM-B1` ditambah "Shower", dan `SIM-D1`–`SIM-D3` ditambah "Kloset duduk". "Air panas" dan "Wi-Fi" kamar yang ada di rencana tidak ditambahkan: grup `N05` (air panas) berlabel `none`, dan pertanyaan Wi-Fi dipetakan ke fasilitas bersama.
- **Ukuran kamar (4 Desember 2026, kontrak 0.18):** field opsional `length_m` dan `width_m` (meter, buatan) ditambahkan ke 8 dari 12 kamar, mencakup kamar tersedia, terisi, dan belum terkonfirmasi. `SIM-D4`, `SIM-B4`, `SIM-B6`, dan `SIM-B7` sengaja tanpa ukuran, untuk menguji "ukuran belum tercatat". Angkanya buatan dan tidak menggambarkan kamar Kost Umik Susi.

### 3. `data/simulated/rag-eval/questions.csv` — set pertanyaan uji RAG

- **Label:** setiap baris `source_label = "dibuat tim untuk uji RAG"` dan `used_for_training = false`.
- **Isi:** 201 pertanyaan dalam 79 grup parafrasa: 139 berjawaban (55 grup), 40 tanpa jawaban `none` (15 grup), dan 22 di luar topik `off_topic` (9 grup).
- **Putaran 2 `chatbot-conversation` (3 Desember 2026), ditulis sebelum run:**
  - `profile:shared_facilities` dipetakan secara mekanis ke potongan fasilitas yang ditanyakan:
    - R009 ke kunci gerbang;
    - R034–R036 ke dispenser;
    - R037–R039, R112, dan R113 ke Wi-Fi;
    - R040 dan R042 ke CCTV dan kunci gerbang;
    - R041 ke CCTV;
    - R052 ke ruang jemur;
    - R053 ke ruang cuci dan ruang jemur;
    - R054 ke ruang cuci;
    - R055–R057 ke parkir motor.
  - Grup G34, G37 (R101 dan R103), dan G38 ditambah sumber ringkasan fasilitas kamar.
  - Grup baru:
    - G43–G51: per fasilitas bersama;
    - G52–G55: per fasilitas kamar;
    - N16–N19 (`none`): parkir mobil, TV bersama, fasilitas olahraga, dan TV kamar;
    - N20–N24 (`off_topic`).
  - N01, N02, N12, dan N15 (resep, cuaca, info kampus, hiburan) dilabel ulang dari `none` ke `off_topic`, karena kategori ini baru ada.
  - R133 diganti kalimatnya sebelum run karena sama persis dengan teks pil "Kamar mana yang ada shower?". Pil dijawab lewat sumbernya sendiri, jadi soal itu tidak lagi menguji retrieval.
- **Tumpang tindih:** pipeline menolak pertanyaan yang sama (setelah normalisasi) dengan dataset spec 8 (`data/simulated/chatbot-questions/questions.csv`) atau set *guardrails* (`ml/tests/data/guardrails-questions.json`).
- **Pembagian:** per grup parafrasa, 50/50 dev/test berstrata berjawaban/`none`/`off_topic`, `seed = 42`. Ambang, `k`, dan ambang bawah `out_of_scope_below` hanya dipilih dari dev.

| Kolom | Tipe | Arti |
| --- | --- | --- |
| `question_id` | `R001`… (berjawaban), `N001`… (tanpa jawaban) | Id unik. |
| `group_id` | `G01`…, `N01`… | Grup parafrasa. Satu grup selalu berada di satu bagian split. |
| `question` | teks | Pertanyaan dengan gaya bahasa sehari-hari calon penghuni. |
| `expected_sources` | daftar dipisah `\|`, `none`, atau `off_topic` | Sumber yang benar, dalam bentuk kunci potongan: `faq:faq-NN`, `room:SIM-..`, `profile:gender`, `profile:shared-<slug>` (satu per fasilitas bersama), `profile:nearest_campus`, `room_summary:ac`, `room_summary:availability`, `room_summary:price`, `room_summary:facility-<slug>`. Cukup satu yang terambil. `none` berarti pertanyaannya tentang kost, tetapi jawabannya tidak ada di basis pengetahuan. `off_topic` berarti pertanyaannya sama sekali bukan tentang kost. |
| `source_label` | teks tetap | `dibuat tim untuk uji RAG`. |
| `used_for_training` | `false` | Tidak dipakai melatih model apa pun. |

**Keterbatasan:** pertanyaan buatan tim, bukan pertanyaan pengunjung nyata. Label sumber ditentukan tim. Untuk beberapa pertanyaan tanpa jawaban (misalnya mesin cuci atau dapur), batasnya dengan fasilitas yang ada (ruang cuci) memang tipis.

## Data uji percakapan chatbot (spec `chatbot-conversation`, 3 Desember 2026)

### `data/simulated/chat-conversation/conversations.json` — set percakapan uji

- **Label:** `"dibuat tim untuk uji percakapan"`, `used_for_training = false`. Bukan data latih model dan tidak tampil di katalog.
- **Sumber:** dibuat tim pada 3 Desember 2026 untuk `python -m pipelines.chat_conversation_evaluation`. Label harapan per giliran ditulis dari aturan spec sebelum pipeline pertama kali dijalankan. Satu pesan (C06 giliran 1) diganti sebelum run pertama karena pemeriksaan tumpang tindih pipeline menolaknya.
- **Putaran 2 (3 Desember 2026, keputusan pemilik repo):** `out_of_scope` tidak lagi dihitung untuk handoff. Karena aturan ini, harapan C19#2 dan C20#2 berubah dari `handoff` ke `out_of_scope`. C25–C27 ditambahkan sebelum run untuk tiga urutan hitung handoff yang diminta pemilik:
  - no_data, out_of_scope, lalu no_data menjadi handoff;
  - no_data, answer, lalu no_data tetap no_data;
  - no_data, thanks, lalu no_data menjadi handoff.
- **Isi:** 27 percakapan, 47 giliran, dalam kategori `sapaan`, `terima_kasih`, `lanjutan`, `di_luar_topik`, `tanpa_data`, `handoff_beruntun`, `handoff_langsung`, dan `obrolan_ringan`.
- **Tumpang tindih:** pipeline menolak pesan yang sama (setelah normalisasi) dengan dataset spec 8, set RAG (`data/simulated/rag-eval/questions.csv`), atau set *guardrails*.
- **Basis pengetahuan:** salinan FAQ publik dan kamar serta profil sintetis yang sama dengan data uji RAG di atas.
- **Data pribadi:** tidak ada. Tidak memuat nomor WhatsApp, alamat, koordinat, atau tautan Maps.

| Kolom | Tipe | Arti |
| --- | --- | --- |
| `conversations[].id` | `C01`… | Id percakapan. |
| `conversations[].category` | teks tetap | Kategori percakapan (daftar di atas). |
| `conversations[].turns[].message` | teks | Pesan pengunjung, dikirim berurutan dengan riwayat seperti widget (6 entri terakhir, masing-masing paling panjang 500 karakter). |
| `conversations[].turns[].expected_reply_type` | `greeting`, `thanks`, `smalltalk`, `answer`, `clarify`, `no_data`, `out_of_scope`, `handoff`, `fallback` | Jenis tanggapan yang diharapkan menurut spec `chatbot-conversation`. |

**Keterbatasan:** percakapan buatan tim, bukan percakapan pengunjung nyata. Gemini diganti tiruan dalam evaluasi, jadi isi jawaban tidak dinilai; yang dinilai hanya jenis tanggapan dan sumber yang terambil.

## Data uji independen pemilik repo (spec `chatbot-conversation` R15.4, 3 Desember 2026)

### `data/eval/uji-independen-pemilik/questions.csv` — pertanyaan uji independen

- **Label:** `"uji independen pemilik repo"`, `used_for_training = false`. Bukan data latih model dan tidak tampil di katalog. Terpisah dari set RAG dan set percakapan.
- **Sumber:**
  - Dua pertanyaan asli diketik pemilik repo di situs live pada 3 Desember 2026 (P01, P02; `asal = pemilik repo`).
  - Sebelas parafrasa (P03–P13) dan empat kontrol bukan pertanyaan lokasi (K01–K04) ditulis Claude sebelum run pertama (`asal = parafrasa ditulis Claude` atau `kontrol ditulis Claude`).
- **Dipakai oleh:** `python -m pipelines.owner_independent_evaluation`. Pipeline ini memakai basis pengetahuan sintetis dan salinan FAQ publik yang sama dengan data uji RAG di atas, embedding Vertex AI dengan cache, dan Gemini sungguhan dengan cache di luar repo.
- **Data pribadi:** tidak ada. Tidak memuat nomor WhatsApp, alamat, koordinat, atau tautan Maps. Alamat dalam evaluasi adalah teks sintetis "Alamat simulasi uji independen".

| Kolom | Tipe | Arti |
| --- | --- | --- |
| `question_id` | `P01`…, `K01`… | Id pertanyaan. `P` pertanyaan uji, `K` kontrol. |
| `question` | teks | Pertanyaan, dikirim satu giliran tanpa riwayat. |
| `asal` | `pemilik repo`, `parafrasa ditulis Claude`, `kontrol ditulis Claude` | Siapa yang menulis pertanyaan. |
| `expected` | `answer`, `location`, `not_location` | Jenis tanggapan yang diharapkan. `not_location` lulus untuk jenis apa pun selain `location`. |
| `expected_sources` | kunci potongan atau kosong | Potongan yang diharapkan terambil. Hanya informasi; tidak menentukan lulus. |
| `source_label` | teks tetap | `uji independen pemilik repo`. |
| `used_for_training` | `false` | Tidak pernah dipakai melatih model. |

**Keterbatasan:** 17 pertanyaan, terlalu sedikit untuk angka akurasi umum. Set ini hanya menunjukkan apakah pertanyaan pemilik dan parafrasanya kini terjawab, tanpa menggantikan set RAG maupun set percakapan.

### `data/eval/uji-independen-pemilik-2/questions.csv` — uji independen pemilik repo #2 (4 Desember 2026)

- **Label:** `"uji independen pemilik repo #2"`, `used_for_training = false`. Bukan data latih model dan tidak tampil di katalog. Terpisah dari set #1, set RAG, dan set percakapan.
- **Sumber:** sepuluh pertanyaan asli yang diketik pemilik repo di chatbot live pada 4 Desember 2026 (Q01–Q10, `asal = pemilik repo`), disalin apa adanya tanpa parafrasa. Kolom `expected` dan `room_check` ditulis Claude dari spec `chatbot-conversation` R14.8 dan R16–R18 sebelum run pertama.
- **Tidak lagi independen:** set ini dipakai untuk memperbaiki sistem, jadi hasil sesudah perbaikan bukan ukuran independen (rincian di `README.md` set ini).
- **Dipakai oleh:** `python -m pipelines.owner_independent_evaluation --set 2`, dengan basis pengetahuan sintetis dan salinan FAQ publik 4 Desember 2026.
- **Data pribadi:** tidak ada. Tidak memuat nomor WhatsApp, alamat, koordinat, atau tautan Maps.

| Kolom | Tipe | Arti |
| --- | --- | --- |
| `question_id` | `Q01`–`Q10` | Id pertanyaan. |
| `question` | teks | Pertanyaan pemilik repo, dikirim satu giliran tanpa riwayat. |
| `asal` | `pemilik repo` | Penulis pertanyaan. |
| `expected` | `answer`, `partial`, `location` | `answer` berarti jawaban penuh (tanpa `partial`); `partial` berarti `answer` dengan `partial: true` (kontrak 0.16). |
| `expected_sources` | kunci potongan atau kosong | Hanya informasi; tidak menentukan lulus. |
| `room_check` | `ac=false`, `ac=true`, `cheapest`, dipisah `;`, atau kosong | Aturan kamar yang diperiksa terhadap status kamar sintetis. Semua kode kamar yang disebut harus kamar tersedia (R16). |
| `source_label` | teks tetap | `uji independen pemilik repo #2`. |
| `used_for_training` | `false` | Tidak pernah dipakai melatih model. |

**Keterbatasan:** 10 pertanyaan dan sudah dipakai untuk perbaikan, jadi tidak boleh dibaca sebagai akurasi umum.

### `data/eval/uji-independen-pemilik-3/questions.csv` — uji independen pemilik repo #3 (4 Desember 2026)

- **Label:** `"uji independen pemilik repo #3"`, `used_for_training = false`. Bukan data latih model dan tidak tampil di katalog. Terpisah dari set #1, #2, set RAG, dan set percakapan.
- **Sumber:** tiga pertanyaan yang disebut pemilik repo pada 4 Desember 2026 bersama keputusan lanjutan uji #2 (U01–U03, `asal = pemilik repo`), disalin apa adanya. Kolom `expected` dan `room_check` ditulis Claude dari spec `chatbot-conversation` R19–R22 sebelum run pertama.
- **Tidak independen:** set ini dipakai untuk memperbaiki sistem (rincian di `README.md` set ini).
- **Dipakai oleh:** `python -m pipelines.owner_independent_evaluation --set 3`, dengan basis pengetahuan sintetis dan salinan FAQ publik 4 Desember 2026.
- **Data pribadi:** tidak ada.

| Kolom | Tipe | Arti |
| --- | --- | --- |
| `question_id` | `U01`–`U03` | Id pertanyaan. |
| `question` | teks | Pertanyaan pemilik repo, dikirim satu giliran tanpa riwayat. |
| `asal` | `pemilik repo` | Penulis pertanyaan. |
| `expected` | `answer`, `partial`, `no_data` | U03 `answer` sejak kontrak 0.18 (sebelumnya `no_data` karena ukuran kamar belum publik; riwayat di `README.md` set ini). |
| `expected_sources` | kunci potongan dipisah `\|`, atau kosong | Hanya informasi. |
| `room_check` | `no_codes`, `size_named`, atau kosong | `no_codes`: tidak ada kode kamar di jawaban maupun `room_codes`. `size_named`: ukuran atau luas setidaknya satu kamar tersedia disebut. |
| `source_label` | teks tetap | `uji independen pemilik repo #3`. |
| `used_for_training` | `false` | Tidak pernah dipakai melatih model. |

**Keterbatasan:** 3 pertanyaan dan sudah dipakai untuk perbaikan, jadi tidak boleh dibaca sebagai akurasi umum.
