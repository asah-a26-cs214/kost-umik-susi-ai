# DESIGN.md

Arah visual untuk katalog publik Kost Umik Susi. Dokumen ini menjadi sumber
kebenaran untuk warna, tipografi, layout, state, dan batas anti-slop.

## Design Read

Reading this as: public room catalog for mobile renters in Surabaya, in a warm
paper and terracotta editorial style, dial ENERGY 2 / RHYTHM 2 / MOTION 2.

Dial: ENERGY 2 / RHYTHM 2 / MOTION 2.

Motif identitas: label kertas kecil dengan kode kamar dan garis terakota,
diulang di kartu, detail, dan filter. Ini yang membuat katalog tetap dikenali
jika logo diganti. Penerapannya: label di sudut kiri atas foto pada kartu,
label besar di atas tabel fakta pada detail, dan label pada chip filter aktif.

## Product

- Nama: Kost Umik Susi.
- Satu kalimat: Katalog online kamar kost di Surabaya yang menampilkan foto,
  harga, fasilitas, dan status kamar dalam satu tautan.
- Tujuan layar ini: membantu calon penghuni menemukan kamar yang cocok dan
  menghubungi pengelola tanpa harus bertanya satu per satu.
- Satu pekerjaan layar: dari daftar kamar ke tombol WhatsApp dalam dua langkah.
- Prediksi harga tidak tampil di katalog publik. Katalog hanya menampilkan
  harga kamar dari PIC. Angka prediksi hanya muncul di UI demo internal
  `/ui/*` dengan label "estimasi pasar" dan disclaimer.

## Audience

- Siapa yang memakai: mahasiswa dan pekerja muda di Surabaya, usia 18 sampai
  30 tahun, dengan budget Rp450 ribu sampai Rp1,5 juta per bulan.
- Konteks pemakaian: membuka tautan dari WhatsApp atau Instagram di HP, sering
  sambil berjalan atau di sela kuliah. Koneksi bisa lambat.
- Hal yang paling penting bagi mereka: harga bulanan, fasilitas utama (AC,
  kamar mandi dalam, WiFi), status tersedia, lokasi kasar, dan cara menghubungi
  pengelola. Foto harus jujur.

## Visual direction

- Tiga kata: hangat, jernih, langsung.
- Arti masing-masing:
  - Hangat: terasa seperti rumah, bukan hotel. Warna tanah dan kertas, sudut
    lembut, bahasa manusia.
  - Jernih: fakta penting terlihat dalam satu layar. Hierarki tegas, tanpa
    dekorasi yang mengalahkan informasi.
  - Langsung: satu aksi utama per layar, yaitu lihat detail atau hubungi
    pengelola.
- Hal yang sengaja dihindari: gradien ungu-biru, glassmorphism, blob 3D,
  kartu seragam dengan ikon generik, slider otomatis, dan angka palsu.

## Color tokens

- Background: `#F7F3EC` (kertas hangat).
- Surface: `#FFFFFF`.
- Surface alt: `#EFE8DC`. Latar filter bar dan baris tabel bergantian.
- Text: `#201B16`.
- Muted text: `#5C5348`.
- Accent: `#A33A1F` (terakota gelap, aman untuk tombol putih).
- Accent hover: `#842C16`.
- Accent soft: `#F6DFD4`. Latar chip filter aktif dan badge status netral.
- Border: `#8A7A66`.
- Border strong: `#6F6253`.
- Danger: `#B3261E`.
- Success: `#1E6B3A`.
- Focus ring: `#201B16`.
- Focus ring companion: `#FFFFFF`.

Kontras yang sudah dihitung:

| Pasangan | Rasio | Status |
| --- | ---: | --- |
| Text `#201B16` di background `#F7F3EC` | 15,44:1 | PASS |
| Muted `#5C5348` di background `#F7F3EC` | 6,82:1 | PASS |
| Muted `#5C5348` di surface `#FFFFFF` | 7,54:1 | PASS |
| Putih di accent `#A33A1F` | 6,60:1 | PASS |
| Border `#8A7A66` di background `#F7F3EC` | 3,75:1 | PASS |
| Border `#8A7A66` di surface `#FFFFFF` | 4,15:1 | PASS |
| Border strong `#6F6253` di background `#F7F3EC` | 5,35:1 | PASS |
| Focus ring `#201B16` di background `#F7F3EC` | 15,44:1 | PASS |
| Focus ring `#201B16` di surface `#FFFFFF` | 17,08:1 | PASS |
| Focus ring `#201B16` di accent `#A33A1F` | 2,59:1 | CONDITIONAL, hanya dengan ring dalam putih |
| Accent `#A33A1F` sebagai teks di background `#F7F3EC` | 5,97:1 | PASS |
| Muted `#5C5348` di surface alt `#EFE8DC` | 6,19:1 | PASS |
| Accent `#A33A1F` di accent soft `#F6DFD4` | 5,16:1 | PASS |
| Danger `#B3261E` di background `#F7F3EC` | 5,90:1 | PASS |
| Success `#1E6B3A` di background `#F7F3EC` | 5,91:1 | PASS |

Ring tinta tanpa ring dalam putih di permukaan accent FAIL (2,59:1). Jangan
mengirim focus ring tinta telanjang di atas terakota.

Aturan status: jangan membedakan status hanya lewat warna. Setiap badge status
memakai teks dan ikon atau pola. Danger dan success hanya untuk status, tidak
untuk brand atau dekorasi.

Aturan focus: dual ring, 2px `#FFFFFF` di dalam dan 2px `#201B16` di luar,
dengan offset 2px. Di background kertas, ring tinta terlihat 15,44:1. Di
permukaan accent, ring putih terlihat 6,60:1. Jangan pernah memakai focus ring
inset di permukaan accent.

## Typography

- Font family:
  - Display: Fraunces, fallback Georgia, serif.
  - Body: Source Sans 3, fallback system-ui, sans-serif.
- Scale: 12 (caption), 14 (meta), 16 (body), 18 (lead), 24 (h2), 32 (h1
  mobile), 40 (h1 desktop).
- Weight: 400 body, 500 label, 600 heading dan harga.
- Line height: 1,15 untuk display, 1,55 untuk body.
- Penggunaan: Fraunces hanya untuk judul halaman, nama kamar, dan angka besar.
  Source Sans 3 untuk body, label, harga, tombol, dan tabel.
- Load font dengan `font-display: swap`. Jika font gagal dimuat, fallback harus
  tetap rapi.

Alasan pemilihan font:

- Fraunces memberi kesan hangat dan lokal seperti papan sewa tulisan tangan,
  bukan serif korporat. Ini yang membawa identitas, bukan warna saja.
- Source Sans 3 adalah humanist sans dengan aperture terbuka dan angka yang
  jelas di 14 sampai 16px. Dipilih untuk keterbacaan harga di HP murah, bukan
  karena mengikuti default Inter atau Geist.

## Layout

- Grid: 4 kolom di mobile, 8 di tablet, 12 di desktop.
- Spacing scale: 4, 8, 12, 16, 24, 32, 48, 64.
- Breakpoints: 0 sampai 479, 480 sampai 767, 768 sampai 1023, 1024 ke atas.
- Max width: 1120px untuk konten, 720px untuk kolom baca.
- Daftar kamar: 1 kolom di mobile, 2 kolom di 768 ke atas, 3 kolom di 1120 ke
  atas.
- Filter di mobile memakai bottom sheet. Di desktop memakai baris inline.
- Tidak boleh ada horizontal overflow di lebar 320px.
- Satu focal point per layar: foto kamar dan harga pada kartu, atau foto besar
  dan tombol WhatsApp pada halaman detail.
- Focal anchor: katalog memakai `h1` "Kamar Kost Umik Susi" di atas grid;
  detail memakai `h1` nama kamar di samping foto utama. Tidak ada elemen lain
  yang memakai ukuran atau warna lebih kuat.
- Whitespace adalah pemisah utama antar section, bukan garis atau shadow.
- Ritme komposisi (RHYTHM 2): tiga jeda yang disengaja.
  1. Filter muncul sebagai bottom sheet full-width di mobile, bukan baris kecil.
  2. Halaman detail memakai dua kolom di desktop: galeri di kiri, tabel fakta
     dan CTA di kanan.
  3. Empty dan error state memakai satu blok full-width dengan satu aksi,
     bukan kartu kecil.

Alasan layout:

- Satu kolom di mobile mengikuti pola scanning jempol dan memberi ruang foto.
- Tiga kolom di desktop memakai lebar layar tanpa berubah menjadi grid padat.
- Bottom sheet menjaga filter tetap dekat dengan jempol dan tidak mendorong
  konten.

## Radius

- 4px: chip fasilitas, badge status, input.
- 8px: tombol, kartu kamar, gambar di dalam kartu.
- 12px: bottom sheet dan dialog.
- Tidak ada bentuk pill untuk tombol, kartu, atau input.

Alasan radius: tiga ukuran mengikuti hierarki ukuran kontrol, bukan dekorasi.
Bentuk pill hanya dipakai jika suatu saat ada kebutuhan status yang benar-benar
bulat.

## Components and states

- Komponen utama:
  - Kartu kamar: foto 4:3, badge status, nama kamar, harga bulanan, maksimal
    tiga chip fasilitas, dan tautan "Lihat detail". Kartu sengaja seragam
    karena tujuannya membandingkan harga; variasi datang dari foto dan badge
    status, bukan ukuran kartu.
  - Detail kamar: galeri, tabel fakta (harga, ukuran, fasilitas, status,
    rumah), catatan lokasi, dan tombol WhatsApp. Halaman detail punya tautan
    "Kembali ke katalog" ke route katalog `/`, bukan `#katalog`, agar tidak
    menggantung di route kedua.
  - Tombol WhatsApp: nama aksesibel "Hubungi pengelola via WhatsApp untuk kamar
    {room_code}", `target="_blank"`, dan `rel="noopener noreferrer"`. Pesan
    awal ditampilkan sebagai preview satu baris di bawah tombol sebelum
    pengguna membuka WhatsApp.
  - Filter: gender, rentang harga, AC, dan status.
  - Header: nama kost, tautan "Katalog" ke `#katalog`, dan tombol WhatsApp.
  - Footer: nama kost, kecamatan, tautan WhatsApp, dan tahun. Tanpa kolom
    template Product / Company / Resources / Legal.
  - Kontak: bagian `#kontak` berisi nama pengelola, tautan
    `https://wa.me/6281310892977` dari PIC di `docs/KONTEKS-PROJECT.md`, jam
    respons 08.00-20.00, dan pesan awal
    "Halo Umik Susi, saya mau tanya kamar {room_code}."
  - Pagination: 20 kamar ditampilkan semua di MVP. Jika data bertambah, pakai
    tombol "Muat lebih banyak" dengan state loading, bukan nomor halaman.
- Navigasi: hanya tautan ke bagian yang ada. Di satu halaman, "Katalog" menuju
  `#katalog` dan "Hubungi" menuju `#kontak`. Tidak ada tautan "Fitur" atau
  "Tentang" yang belum punya halaman.
- Dokumen: setiap halaman punya `<title>` unik, misalnya "Katalog Kamar |
  Kost Umik Susi" dan "Kamar A1 | Kost Umik Susi", serta landmark `header`,
  `nav`, `main`, dan `footer`.
- Ikon: tidak ada ikon dekoratif. Chip fasilitas memakai teks. Jika ikon
  diperlukan, gunakan glyph garis 16px buatan sendiri dengan label teks, dan
  tulis alasannya. Jangan memakai grid ikon generik atau ikon gaya Lucide tanpa
  alasan.
- State:
  - Default: border 1px `#8A7A66`, background surface.
  - Hover: border menguat ke `#6F6253` dan kartu naik 1px. Tidak memakai scale.
  - Focus: dual ring 2px `#FFFFFF` dalam dan 2px `#201B16` luar, offset 2px,
    selalu terlihat.
  - Active: turun 1px, tanpa perubahan warna mendadak.
  - Disabled: opacity 0,5, `cursor: not-allowed`, dan atribut native
    `disabled` untuk `button` atau `input`. `aria-disabled="true"` hanya untuk
    widget custom.
  - Loading: skeleton dengan rasio tetap, bukan layar kosong. Shimmer default
    maksimal 1,2 detik per siklus dan berhenti saat konten muncul. Di
    `prefers-reduced-motion: reduce`, skeleton statis tanpa shimmer.
  - Empty: pesan "Belum ada kamar yang cocok" dan tombol reset filter.
  - Error: pesan "Data kamar belum bisa dimuat", tombol coba lagi, dan tautan
    WhatsApp.
- Badge status: "Tersedia" dengan titik penuh, "Terisi" dengan pola garis,
  "Belum dikonfirmasi" dengan tanda tanya. Setiap badge memakai teks, bukan
  warna saja.
- State halaman detail:
  - Loading: skeleton untuk galeri dan tabel fakta.
  - Not found: "Kamar tidak ditemukan" dan tautan kembali ke katalog.
  - Error: "Detail kamar belum bisa dimuat", tombol coba lagi, dan tautan
    WhatsApp.
- Bottom sheet filter: ditutup dengan tombol X, Escape, atau swipe down. Setelah
  ditutup, focus kembali ke tombol "Filter".

## Assets

- Logo: nama "Kost Umik Susi" dalam Fraunces, teks saja. Tidak membuat logo
  baru tanpa instruksi.
- Foto kamar: hanya dari PIC. Jika belum ada, pakai placeholder netral
  berlabel "Foto menyusul" dengan kode kamar. Jangan memakai foto stok yang
  terlihat seperti kamar asli.
- Data demo: banner full-width di atas grid dengan teks "Data kamar masih demo,
  bukan data final PIC." dan chip "Data demo" di header kartu. Banner dan chip
  hilang otomatis saat `ROOMS_SOURCE` bukan dummy.
- Tidak membuat avatar, foto orang, testimoni, atau nama palsu.
- Peta: tautan atau embed nyata saat data lokasi tersedia. Jika belum ada,
  tampilkan nama kecamatan sebagai teks, bukan peta palsu.

## Motion

- Yang bergerak: bottom sheet filter (180ms), hover kartu (120ms), dan fade
  gambar (200ms).
- Alasannya: memberi orientasi, bukan hiasan.
- Reduced-motion fallback: matikan transform, sisakan perubahan opacity maksimal
  80ms.

## Accessibility

- Target kontras: 4,5:1 untuk body, 3:1 untuk teks besar dan batas UI penting.
- Keyboard path: skip link, header, filter, daftar kamar, pagination, footer.
- Focus order mengikuti urutan visual. Tidak ada focus trap kecuali di sheet.
- Label: setiap input punya label terlihat. Error dihubungkan dengan
  `aria-describedby`.
- Tap target minimal 44x44 CSS px.
- Bahasa halaman: `lang="id"`.
- Jangan memakai `user-scalable=no` atau `maximum-scale=1`.
- Gambar kamar punya alt yang menyebut kamar dan fasilitas utama.
- Setiap kontrol memakai elemen native (`button`, `a href`, `input`, `select`)
  dan punya nama aksesibel.
- Base layer memberi `cursor: pointer` pada kontrol aktif dan
  `cursor: not-allowed` pada kontrol disabled.
- Motion mengikuti `prefers-reduced-motion`. Tidak ada gerakan lebih dari 5
  detik tanpa kontrol pause.

## Performance

- Setiap `img`, `video`, dan `iframe` punya `width` dan `height` atau
  `aspect-ratio`.
- Ruang untuk konten yang datang terlambat sudah disediakan.
- Foto kamar utama memakai `<img>` di HTML, bukan `loading="lazy"`, dengan
  `fetchpriority="high"`.
- Tidak ada script pihak ketiga yang memblokir render di `<head>`. Script
  non-kritis memakai `defer` atau `async`.
- Jangan melaporkan skor Lighthouse atau Web Vitals yang belum diukur.
- Font: self-host Fraunces dan Source Sans 3 sebagai woff2 di origin yang sama.
  Preload Fraunces saja dengan `<link rel="preload" as="font" crossorigin>`.
  Jangan memakai stylesheet Google Fonts di `<head>`.

## Theme

- MVP memakai light theme saja.
- Alasan: calon penghuni membuka katalog di siang hari, sering di luar ruangan,
  dan butuh foto serta harga yang terbaca jelas di layar murah. Dark mode
  setengah jadi lebih buruk daripada tidak ada.
- Tidak ada theme toggle di MVP. Jika toggle ditambahkan nanti, kedua mode
  wajib lolos gate yang sama.

## Anti-slop constraints

- Pola yang dilarang di project ini: gradient hero, glassmorphism, blob 3D,
  grid ikon generik, kartu seragam tanpa hierarki, slider otomatis, dan shadow
  berlapis di semua kartu.
- Contoh copy yang tidak boleh: "Wujudkan hunian impian Anda", "Unlock the
  power of comfort", "Solusi hunian masa kini", "99% penghuni puas".
- Data yang tidak boleh dikarang: jumlah kamar tersedia, testimoni, rating,
  harga resmi, dan metrik performa.
- Harga prediksi wajib diberi label "estimasi pasar".
- Data dummy wajib diberi label "data demo" sampai data asli dari PIC masuk.
- Jangan memakai em dash di copy UI.

## Decision reasons

- Palette: kertas hangat mengurangi silau dan membiarkan foto kamar menjadi
  fokus. Terakota terasa lokal dan menghindari biru SaaS generik.
- Tipografi: Fraunces memberi karakter, Source Sans 3 menjaga harga tetap
  terbaca.
- Layout: satu kolom mobile mengikuti scanning jempol, tiga kolom desktop
  memakai ruang tanpa menjadi padat.
- Radius: 4, 8, dan 12 mengikuti ukuran kontrol, bukan dekorasi.
- Motion: hanya untuk orientasi, dengan fallback reduced-motion.
- Light-only: alasan pemakaian siang hari dan keterbacaan foto.
- Border: `#8A7A66` dipilih karena lolos 3:1 di background dan surface.
- Focus: tinta `#201B16` menjaga sistem tetap hangat, dengan ring putih di
  permukaan accent agar tetap terlihat.
- Whitespace: jarak antar section memakai skala spacing, bukan garis atau
  shadow, agar hierarki terasa tenang.

## References

- `docs/KONTEKS-PROJECT.md`
- `docs/ProjectPlan.pdf`
- `docs/UseCase.pdf`
- UI internal: `/` dari `ai/src/serving/main.py`
- Bukti UI: `reports/ui_desktop_chat.png`, `reports/ui_desktop_price.png`,
  `reports/ui_desktop_intent.png`, `reports/ui_mobile.png`,
  `reports/ui_mobile_320.png`
- Gate UI: `reports/ui_verification.md`
