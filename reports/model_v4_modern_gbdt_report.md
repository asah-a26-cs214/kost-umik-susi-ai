# Laporan Paired Benchmark (`v2` vs `v3`) & GBDT Modern · Tahap 5

Sumber notebook: [05_benchmark_gbdt_modern_dan_paired_v2_v3.ipynb](../notebooks/05_benchmark_gbdt_modern_dan_paired_v2_v3.ipynb)
· Ringkasan JSON: [model_v4_modern_gbdt.json](model_v4_modern_gbdt.json)
· Gambar: [figures/model_v4/](figures/model_v4/)

> Murni **regresi** `price_monthly` (tanpa klasifikasi maupun clustering).
> Perbandingan 100% ***apples-to-apples***: seluruh model (`v2` lama dan `v3` modern) dievaluasi pada **9.348 baris, 5-fold `GroupKFold`, dan holdout 20% yang persis sama** (di-join via `listing_id`, `overlap = 0`).

---

## 1. Perbandingan Paired 5-Fold `GroupKFold` OOF (`n = 7.469`) & Holdout (`n = 1.879`)

![Paired v2 vs v3 Modern GBDT](figures/model_v4/01_paired_v2_vs_v3_modern_gbdt.png)

| Model | OOF R² | OOF R²_log | OOF RMSE_log | OOF MAE | Holdout R² | Holdout R²_log | Holdout MAE | Holdout MAPE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **`v3_SuperEnsemble`** *(terbaik)* | **0,7578** | **0,7862** | **0,2171** | **Rp 173.224** | **0,7300** | **0,7821** | **Rp 181.648** | **16,37%** |
| `v3_CatBoost` *(single terbaik)* | 0,7568 | 0,7850 | 0,2178 | Rp 174.172 | 0,7285 | 0,7810 | Rp 182.531 | 16,45% |
| `v3_SklearnVoting` | 0,7510 | 0,7804 | 0,2201 | Rp 175.676 | 0,7251 | 0,7764 | Rp 184.218 | 16,65% |
| `v3_LightGBM` | 0,7509 | 0,7773 | 0,2216 | Rp 177.196 | 0,7298 | 0,7779 | Rp 184.491 | 16,63% |
| **`v2_OldPipeline_Voting`** *(baseline lama)* | **0,7508** | **0,7808** | **0,2199** | **Rp 175.497** | **0,7256** | **0,7753** | **Rp 183.876** | **16,65%** |
| `v3_XGBoost` | 0,7507 | 0,7784 | 0,2211 | Rp 176.956 | 0,7280 | 0,7778 | Rp 184.641 | 16,64% |
| `v3_HGB` | 0,7482 | 0,7766 | 0,2220 | Rp 178.201 | 0,7230 | 0,7730 | Rp 187.232 | 16,95% |
| `v3_ExtraTrees` | 0,7330 | 0,7646 | 0,2279 | Rp 181.509 | 0,7095 | 0,7623 | Rp 190.030 | 17,20% |

**Bobot optimal `v3_SuperEnsemble` (dioptimasi murni pada OOF MSE log):**
- **`v3_CatBoost`: `68,6%`**
- `v3_ExtraTrees`: `14,0%`
- `v3_XGBoost`: `9,5%`
- `v3_LightGBM`: `4,3%`
- `v3_HGB`: `3,7%`

**Delta peningkatan `v3_SuperEnsemble` vs `v2_OldPipeline_Voting` (split identik):**
- **OOF R²:** `+0,0069` (`0,7508 → 0,7578`)
- **OOF R²_log:** `+0,0055` (`0,7808 → 0,7862`)
- **OOF MAE:** `−Rp 2.273` (`Rp 175.497 → Rp 173.224`)
- **OOF RMSE:** `−Rp 3.810` (`Rp 271.994 → Rp 268.184`)
- **Holdout R²:** `+0,0044` (`0,7256 → 0,7300`) | **Holdout R²_log:** `+0,0068` (`0,7753 → 0,7821`) | **Holdout Median AE:** **`Rp 112.723`**

---

## 2. Mengapa `CatBoost` Unggul Telak Sebagai Model Tunggal?

1. **Native Ordered Target Encoding:** `CatBoost` memproses kolom kategorik (`subdistrict`, `kost_type_bucket`, `electricity_included`, `ac_x_elec`, `nearest_campus`, `gender_label`) secara langsung tanpa *sparse one-hot explosion*, sehingga menangkap interaksi lokasi × tipe × listrik jauh lebih tajam dibanding `XGBoost`, `LightGBM`, maupun `HGB`.
2. **Cepat & Stabil:** 5 fold hanya butuh **22,9 detik** di CPU lokal dan langsung mengungguli seluruh ensemble lama `v2`.

---

## 3. Analisis Error per Segmen Harga (`v3_SuperEnsemble` OOF)

![Error by Price Segment](figures/model_v4/02_error_by_price_segment.png)

| Segmen Harga | Jumlah (`n`) | MAE | Rata-rata Bias (`Prediksi − Aktual`) | MAPE |
|---|---:|---:|---:|---:|
| Ekonomi (`≤ Rp 750 rb`) | 2.675 | Rp 102.078 | `+Rp 63.336` | 18,5% |
| **Menengah (`Rp 750 rb – 1,5 jt`)** | **3.461** | **Rp 161.175** | **`−Rp 8.022`** *(hampir 0!)* | **14,6%** |
| **Atas (`Rp 1,5 jt – 2,5 jt`)** | **1.202** | **Rp 287.290** | `−Rp 182.707` | **14,9%** |
| Premium (`> Rp 2,5 jt`) | **131** *(1,7%)* | Rp 897.732 | **`−Rp 889.498`** | **28,6%** |

**Insight kunci untuk presentasi ke reviewer:**
- Model sangat presisi dan nyaris tanpa bias di segmen target utama UMKM Surabaya (**Rp 750 rb – 1,5 jt**: MAPE **`14,6%`**, bias hanya `−Rp 8 rb`).
- Penyebab utama R² mentok di `~0,76` adalah **segmen premium `> Rp 2,5 jt`** (hanya 131 sampel / 1,7% data, tetapi *under-predict* hampir Rp 890 rb karena atribut kualitas visual/renovasi interior tidak tercatat di listing teks).

---

## 4. Ringkasan Rekomendasi Pipeline Produksi

1. Artefak produksi `ai/models/price_model.joblib` saat ini **sengaja belum ditimpa** agar integrasi FE/BE/HF Space yang sedang live tidak terganggu (karena `CatBoost`/`XGBoost`/`LightGBM` belum ada di `ai/requirements-hf.txt`).
2. Jika ingin mempromosikan model baru ke produksi:
   - **Opsi paling bersih & cepat:** **`v3_CatBoost` tunggal** (OOF R² **`0,7568`**, selisih hanya `0,0010` dari `SuperEnsemble`, jauh lebih ringan & mudah di-deploy karena hanya 1 library tambahan `catboost`).
   - **Opsi akurasi maksimum:** **`v3_SuperEnsemble`** (OOF R² **`0,7578`**, butuh `catboost`, `xgboost`, `lightgbm`).
