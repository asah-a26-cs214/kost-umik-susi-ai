# Laporan Prediksi Harga Pasar Kamar Kos Surabaya

Dibuat: 2026-12-09T14:59:27.664224+00:00 · Model versi: `price-ensemble-v2`

## 1. Tujuan dan batas klaim

Model memprediksi harga sewa bulanan kamar kos di Surabaya dari atribut fisik,
fasilitas, dan lokasi. Model dilatih pada listing pasar Mamikos dan dipakai
untuk memberi estimasi pasar bagi 20 kamar Kost Umik Susi. Harga 20 kamar saat
ini adalah data dummy, sehingga tabel prediksi tidak boleh dipakai untuk
mengklaim akurasi pada kamar UMKM yang sebenarnya.

> Estimasi harga pasar berbasis listing Mamikos Surabaya. Ini bukan harga resmi Kost Umik Susi dan bukan jaminan harga sewa.

## 2. Data dan protokol anti-leakage

| Item | Nilai |
|---|---|
| Dataset | `data/kos_surabaya_clean_v2.parquet` |
| Baris total | 9,501 |
| Baris setelah filter scope | 9,371 |
| Grup properti | 8,462 |
| Fitur | 102 kolom (`price-features-v2`) |
| Target | `log1p(price_monthly)` |
| Split holdout | 20% grup `property_group` (1,693 grup, 1,893 baris) |
| Train-val | 80% grup (6,769 grup, 7,478 baris) |
| Cross-validation | 5-fold `GroupKFold` pada `property_group` |
| Overlap grup train-test | 0 |

Filter scope yang dipakai: `~flag_out_of_scope & ~is_kontrakan &
~flag_coord_invalid & ~flag_size_invalid`. Semua kolom harga lain, ID, URL,
judul, popularitas, dan status ketersediaan tidak dipakai sebagai fitur. Guard
`assert_no_leakage` dijalankan oleh `build_price_preprocessor`.

## 3. Perbandingan model pada holdout test

Seleksi model memakai RMSE log dari 5-fold GroupKFold pada train-val. Holdout
test tidak dipakai untuk memilih model atau hyperparameter.

| Model | CV RMSE log | R2 | MAE | RMSE | MAPE | Median AE |
|---|---:|---:|---:|---:|---:|---:|
| Baseline median | 0.4811 | -0.0937 | Rp 429.720 | Rp 584.874 | 39.62% | Rp 350.000 |
| Ridge | 0.2789 | 0.6915 | Rp 194.621 | Rp 310.631 | 17.71% | Rp 130.046 |
| RandomForest | 0.2392 | 0.7193 | Rp 181.814 | Rp 296.279 | 16.56% | Rp 118.692 |
| HistGradientBoosting | 0.2329 | 0.7424 | Rp 177.322 | Rp 283.853 | 16.15% | Rp 115.624 |
| VotingEnsemble **dipilih** | 0.2317 | 0.7448 | Rp 175.094 | Rp 282.522 | 15.96% | Rp 114.969 |

Model terpilih: **VotingEnsemble** dengan hyperparameter
`{"weights": [3, 2, 2, 1], "estimators": ["hgb1", "hgb2", "et", "rf"]}`.

Target R2 > 0.80 tidak tercapai. Angka ini dilaporkan apa adanya.

## 4. Pengaruh tuning

| Model | CV RMSE log default | CV RMSE log terbaik | Delta |
|---|---:|---:|---:|
| Baseline median | 0.4811 | 0.4811 | +0.0000 |
| Ridge | 0.2789 | 0.2789 | +0.0000 |
| RandomForest | 0.2392 | 0.2392 | +0.0000 |
| HistGradientBoosting | 0.2366 | 0.2329 | -0.0037 |
| VotingEnsemble | 0.2317 | 0.2317 | +0.0000 |

Delta negatif berarti tuning menurunkan error log. Tuning dilakukan hanya di
dalam train-val.

## 5. Feature importance permutasi

Permutasi dilakukan pada holdout test dengan 3 pengulangan dan metrik
`neg_root_mean_squared_error` pada skala log. Nilai lebih tinggi berarti fitur
lebih penting.

| Fitur | Rata-rata | Simpangan |
|---|---:|---:|
| has_ac | 0.147488 | 0.000871 |
| fac_room_ac | 0.011804 | 0.000602 |
| size_m2 | 0.007646 | 0.000518 |
| fac_bath_k_mandi_luar | 0.007056 | 0.000659 |
| has_hot_water | 0.006799 | 0.000726 |
| dist_nearest_campus_km | 0.005811 | 0.000452 |
| has_car_parking | 0.005544 | 0.001012 |
| has_private_bathroom | 0.005410 | 0.000477 |
| fac_bath_shower | 0.004163 | 0.000713 |
| electricity_included | 0.003983 | 0.000098 |
| building_year | 0.003250 | 0.000295 |
| gender_label | 0.003154 | 0.000310 |
| fac_bath_kloset_jongkok | 0.002876 | 0.000319 |
| fac_room_tv | 0.002618 | 0.000512 |
| latitude | 0.002078 | 0.000369 |

## 6. Interval prediksi P10-P90

Interval dihitung dari kuantil residual holdout pada skala Rupiah:

- Residual P10: Rp -231.230
- Residual P90: Rp 275.419
- Cakupan interval pada holdout: 79.93%

Prediksi `low` dan `high` adalah `predicted + residual P10/P90`, dibatasi
minimal nol. Interval ini mencerminkan variasi residual model, bukan jaminan
harga.

## 7. Pembanding random split (optimistis)

Evaluasi tambahan memakai random split baris 80/20, bukan group split. Hasil ini
hanya pembanding dan tidak dipakai untuk seleksi.

| Metrik | Nilai |
|---|---:|
| R2 | 0.6579 |
| MAE | Rp 189.523 |
| RMSE | Rp 358.299 |
| MAPE | 16.91% |

Selisih dengan group holdout tidak dapat ditafsirkan sebagai optimism bias
karena kedua evaluasi memakai training set yang berbeda dan seed yang sama.
Pada seed ini random split tidak lebih tinggi dari group holdout. Group holdout
tetap protokol utama karena mencegah properti yang sama muncul di dua sisi
split.

## 8. Estimasi pasar untuk 20 kamar Kost Umik Susi

Semua harga aktual di bawah adalah **dummy**, bukan harga resmi. Selisih
dihitung sebagai prediksi pasar dikurangi harga dummy. `market_positioning`
memakai rasio prediksi/aktual: di bawah 0.90 berarti harga dummy di atas
estimasi pasar, di atas 1.10 berarti harga dummy di bawah estimasi pasar.

| Kamar | Tipe | AC | m2 | Harga dummy | Estimasi pasar | Selisih | Posisi |
|---|---|---:|---:|---:|---:|---:|---|
| A1 | Tipe A | Ya | 12 | Rp 1.500.000 | Rp 1.632.791 | +132.791 | sesuai estimasi pasar |
| A2 | Tipe A | Ya | 11 | Rp 1.400.000 | Rp 1.629.412 | +229.412 | di bawah estimasi pasar |
| A3 | Tipe B | Tidak | 10 | Rp 850.000 | Rp 903.777 | +53.777 | sesuai estimasi pasar |
| A4 | Tipe B | Tidak | 10 | Rp 800.000 | Rp 753.772 | -46.228 | sesuai estimasi pasar |
| A5 | Tipe B | Tidak | 9 | Rp 700.000 | Rp 746.699 | +46.699 | sesuai estimasi pasar |
| A6 | Tipe B | Tidak | 9 | Rp 700.000 | Rp 746.699 | +46.699 | sesuai estimasi pasar |
| A7 | Tipe B | Tidak | 8 | Rp 650.000 | Rp 742.115 | +92.115 | di bawah estimasi pasar |
| A8 | Tipe B | Tidak | 8 | Rp 650.000 | Rp 742.115 | +92.115 | di bawah estimasi pasar |
| B1 | Tipe A | Ya | 12 | Rp 1.300.000 | Rp 1.630.525 | +330.525 | di bawah estimasi pasar |
| B2 | Tipe A | Ya | 11 | Rp 1.250.000 | Rp 1.624.487 | +374.487 | di bawah estimasi pasar |
| B3 | Tipe B | Tidak | 9 | Rp 600.000 | Rp 746.699 | +146.699 | di bawah estimasi pasar |
| B4 | Tipe B | Tidak | 9 | Rp 600.000 | Rp 746.699 | +146.699 | di bawah estimasi pasar |
| B5 | Tipe B | Tidak | 8 | Rp 550.000 | Rp 742.115 | +192.115 | di bawah estimasi pasar |
| B6 | Tipe B | Tidak | 8 | Rp 550.000 | Rp 742.115 | +192.115 | di bawah estimasi pasar |
| B7 | Tipe C | Tidak | 7 | Rp 500.000 | Rp 730.700 | +230.700 | di bawah estimasi pasar |
| B8 | Tipe C | Tidak | 7 | Rp 500.000 | Rp 730.700 | +230.700 | di bawah estimasi pasar |
| B9 | Tipe C | Tidak | 7 | Rp 500.000 | Rp 730.700 | +230.700 | di bawah estimasi pasar |
| B10 | Tipe C | Tidak | 6 | Rp 450.000 | Rp 730.718 | +280.718 | di bawah estimasi pasar |
| B11 | Tipe C | Tidak | 6 | Rp 450.000 | Rp 730.718 | +280.718 | di bawah estimasi pasar |
| B12 | Tipe C | Tidak | 6 | Rp 450.000 | Rp 730.718 | +280.718 | di bawah estimasi pasar |

Sebaran posisi: 15 kamar di bawah estimasi pasar, 5 kamar sesuai estimasi pasar. Rentang estimasi pasar:
Rp 730.700 sampai
Rp 1.632.791.

## 9. Artefak

| Artefak | Path |
|---|---|
| Pipeline terbaik | `ai/models/price_model.joblib` |
| Metadata model | `ai/models/price_model_meta.json` |
| Prediksi 20 kamar | `reports/umkm_20_rooms_price_predictions.csv` |
| Laporan ini | `reports/price_prediction.md` |

## 10. Keterbatasan

1. Harga listing pasar tidak seragam dan dapat memuat biaya tambahan yang tidak
   terlihat di fitur.
2. `building_year` hilang pada 1,296 baris
   setelah filter. Imputasi median dilakukan di dalam pipeline per fold.
3. Split group mengurangi kebocoran properti, tetapi tidak menjamin generalisasi
   ke kecamatan yang benar-benar baru.
4. 20 kamar UMKM masih dummy dan seluruhnya berada di satu lokasi, sehingga
   perbandingan prediksi versus harga aktual belum bisa diukur.
5. Interval P10-P90 adalah interval residual, bukan interval kepercayaan formal.
6. Model memprediksi harga bulanan. Harga mingguan, harian, atau paket lain
   tidak divalidasi.
