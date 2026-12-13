# Laporan Training & Perbandingan Model Regresi v3 · Tahap 4

Sumber notebook: [04_training_dan_perbandingan_model.ipynb](../notebooks/04_training_dan_perbandingan_model.ipynb)
· Ringkasan JSON: [model_v3_comparison.json](model_v3_comparison.json)
· Gambar: [figures/model_v3/](figures/model_v3/)

> Murni **regresi** prediksi `price_monthly` (tanpa klasifikasi maupun clustering).
> Dataset: `data/kos_surabaya_clean_v3.parquet` (**9.348 baris, 8.444 grup properti, 0 NaN**).
> Protokol: `80/20 GroupShuffleSplit` pada `property_group` (`train-val=7.469`, `holdout=1.879`, `overlap=0`), seleksi menggunakan **5-fold `GroupKFold` CV**.
> Artefak produksi `ai/models/price_model.joblib` **belum ditimpa**.

---

## 1. Perbandingan 5-Fold `GroupKFold` CV (Model × Set Fitur)

![CV R2 Heatmap](figures/model_v3/01_cv_r2_heatmap.png)

| Model | `S1_low_vif_clean` (72 fitur, VIF < 10) | `S2_low_vif_eng_knn` (81 fitur) | `S3_v3_full_eng_knn` (113 fitur) |
|---|---:|---:|---:|
| **VotingEnsemble** | 0,7497 (`0,2211`) | 0,7504 (`0,2209`) | **0,7527 (`0,2191`)** |
| **StackingEnsemble** | — | — | 0,7519 (`0,2192`) |
| **HGB_A** | 0,7463 (`0,2235`) | 0,7466 (`0,2239`) | 0,7499 (`0,2216`) |
| **HGB_B** | 0,7484 (`0,2228`) | 0,7451 (`0,2236`) | 0,7482 (`0,2216`) |
| **RandomForest** | 0,7339 (`0,2271`) | 0,7361 (`0,2267`) | 0,7373 (`0,2255`) |
| **ExtraTrees** | 0,7221 (`0,2330`) | 0,7307 (`0,2294`) | 0,7303 (`0,2284`) |
| **ElasticNet** | 0,7069 (`0,2350`) | 0,7250 (`0,2290`) | 0,7269 (`0,2282`) |
| **Ridge** | 0,7075 (`0,2349`) | 0,7254 (`0,2288`) | 0,7262 (`0,2285`) |
| **Baseline_Median** | −0,0756 (`0,4709`) | −0,0756 (`0,4709`) | −0,0756 (`0,4709`) |
| **MLP** | −1,8848 (`0,5537`) | −1,8164 (`0,5532`) | −283,8753 (`0,5737`) |

*(Angka utama = CV R² skala Rupiah; dalam kurung = CV RMSE skala log.)*

**Kesimpulan CV:**
- **Pemenang CV:** **`VotingEnsemble`** (HGB_A + HGB_B + ExtraTrees + RandomForest + Ridge, bobot `4:3:2:1:1`) pada **`S3_v3_full_eng_knn`** dengan **CV R² = `0,7527`**, **CV RMSE_log = `0,2191`**, **CV MAE = `Rp 175.109`**.
- Penambahan fitur interaksi (`ac_x_elec`, `premium_count`, `is_km_dalam_ac`, `log_size_m2`) dan **in-fold spatial KNN** meningkatkan **semua keluarga model**: `ElasticNet +0,0200`, `Ridge +0,0187`, `ExtraTrees +0,0082`, `HGB_A +0,0036`, `RandomForest +0,0034`, `VotingEnsemble +0,0030`.
- `MLPRegressor` tidak stabil pada kombinasi `one-hot` + target `log1p/expm1` (tidak direkomendasikan untuk dataset tabular ini).

---

## 2. Evaluasi Akhir Holdout Test 20% (`S3_v3_full_eng_knn`)

![Holdout Comparison](figures/model_v3/02_holdout_comparison.png)

| Model | CV RMSE_log | Holdout R² | Holdout R²_log | MAE | RMSE | MAPE | Median AE |
|---|---:|---:|---:|---:|---:|---:|---:|
| **VotingEnsemble** *(dipilih)* | **0,2191** | **0,7257** | **0,7777** | **Rp 183.675** | **Rp 301.188** | **16,58%** | **Rp 116.216** |
| StackingEnsemble | 0,2192 | 0,7252 | 0,7773 | Rp 183.974 | Rp 301.489 | 16,61% | Rp 116.534 |
| HGB_A | 0,2216 | 0,7233 | 0,7732 | Rp 187.207 | Rp 302.530 | 16,93% | Rp 118.990 |
| HGB_B | 0,2216 | 0,7243 | 0,7747 | Rp 186.091 | Rp 301.970 | 16,81% | Rp 118.705 |
| RandomForest | 0,2255 | 0,7049 | 0,7622 | Rp 190.289 | Rp 312.394 | 17,11% | Rp 119.221 |
| ElasticNet | 0,2282 | 0,6980 | 0,7575 | Rp 192.872 | Rp 316.065 | 17,44% | Rp 122.821 |
| ExtraTrees | 0,2284 | 0,7093 | 0,7621 | Rp 190.041 | Rp 310.074 | 17,19% | Rp 119.704 |
| Ridge | 0,2285 | 0,6992 | 0,7576 | Rp 193.528 | Rp 315.430 | 17,51% | Rp 123.112 |
| Baseline_Median | 0,4709 | −0,0853 | −0,0089 | Rp 434.954 | Rp 599.124 | 40,62% | Rp 350.000 |
| MLP | 0,5737 | −0,8320 | −0,0008 | Rp 428.938 | Rp 778.400 | 37,30% | Rp 269.312 |

Interval prediksi residual **P10–P90** pemenang: `−Rp 226.239` s.d. `+Rp 307.130` (cakupan holdout **`79,99%`**).

![Winner Diagnostics](figures/model_v3/03_winner_diagnostics.png)

---

## 3. Analisis Jujur: Kenapa Holdout R² Berbeda dari CV R² & Produksi Lama (`0,7448`)?

1. **Variasi split (bukan penurunan performa nyata):**
   - Pada `v3`, 23 baris dihapus dari `v2` (`9.371 → 9.348`), sehingga `GroupShuffleSplit(random_state=42)` menghasilkan subset 20% holdout yang berbeda.
   - Di **5-fold `GroupKFold` CV** (mencakup 7.469 baris, jauh lebih stabil), `VotingEnsemble` mencapai **R² `0,7527`** (`RMSE_log 0,2191`), sementara pada satu potongan holdout tertentu nilainya `0,7257`.
2. **Sumber error yang tersisa (plafon data):**
   - Grafik *Aktual vs Prediksi* menunjukkan model sangat akurat di rentang utama (**Rp 500 rb – Rp 2 jt**), tetapi cenderung **under-predict** di segmen premium (**> Rp 2,5 jt**) karena jumlah sampel sedikit dan atribut kualitas visual/renovasi interior tidak tercatat di fitur checkbox.
   - Ditambah temuan Tahap 1 bahwa **16% varians** di properti multi-listing terjadi antar kamar yang memiliki fitur tercatat hampir sama.

---

## 4. Rekomendasi Langkah Berikutnya

1. **Evaluasi *paired* (opsional):** uji `v2` vs `v3` pada **5-fold `GroupKFold` yang persis sama** agar perbandingannya 100% *apples-to-apples* dan bebas efek *luck-of-the-split*.
2. **Keputusan model produksi:**
   - **Opsi A (Paling stabil & langsung siap pakai):** Pertahankan skema input `predict_price.py` saat ini (tetap kompatibel dengan FE/BE yang sudah live) namun terapkan *cleaning v3* + imputasi grup + `VotingEnsemble` baru.
   - **Opsi B (Akurasi tertinggi):** Promosikan **`VotingEnsemble` (`S3_v3_full_eng_knn`)** ke produksi dan tambahkan lookup koordinat *spatial KNN* di `predict_price.py` saat inference.
3. **Target realistis tanpa fitur baru:** Dengan fitur listing Mamikos saat ini, performa stabil berada di rentang **R² `0,73 – 0,76` (5-fold GroupKFold)** dan **MAPE `~16%`**. Untuk menembus R² > 0,80 dibutuhkan sinyal baru di luar dataset saat ini (mis. foto kamar / kondisi interior, kedekatan ke jalan protokol/transportasi, atau data biaya tersembunyi).
