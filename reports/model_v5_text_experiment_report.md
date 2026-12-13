# Laporan Eksperimen Fitur Teks (`room_title` & `description`) · Tahap 6 (Fase A)

Sumber notebook: [06_eksperimen_fitur_teks_dan_deskripsi.ipynb](../notebooks/06_eksperimen_fitur_teks_dan_deskripsi.ipynb)
· Ringkasan JSON: [model_v5_text_experiment.json](model_v5_text_experiment.json)
· Visualisasi: [01_text_experiment_comparison.png](figures/model_v5/01_text_experiment_comparison.png)

> Murni **regresi** `price_monthly` pada split 80/20 `GroupShuffleSplit` & 5-fold `GroupKFold` yang **100% identik** dengan Tahap 5.
> Audit anti-leakage: **809** pola harga di `description` disanitasi menjadi **0** sebelum ekstraksi fitur.
> Eksekusi dibatasi **4 thread** (aman untuk MacBook Air M4). Artefak produksi **tidak diubah** (`pytest ai/tests/ -q`: **63 passed**).

---

## 1. Kekuatan Sinyal Tag Terstruktur (Track 1)

| Tag Teks (dari `room_title` + `clean_desc`) | `n` (`%`) | Median Ada | Median Tidak | `r` ke `log(harga)` |
|---|---:|---:|---:|---:|
| `txt_is_residence_exclusive` | 966 (10,3%) | Rp 1.550.000 | Rp 900.000 | **0,3247** |
| `txt_is_perumahan_cluster` | 994 (10,6%) | Rp 1.300.000 | Rp 900.000 | 0,1583 |
| `txt_is_coliving_guesthouse` | 347 (3,7%) | Rp 1.500.000 | Rp 950.000 | 0,1544 |
| `txt_is_baru_renov` | 749 (8,0%) | Rp 1.300.000 | Rp 900.000 | 0,1449 |
| `txt_near_main_road` | 2.448 (26,2%) | Rp 1.100.000 | Rp 900.000 | 0,0931 |
| `txt_is_syariah_keluarga` | 697 (7,5%) | Rp 1.050.000 | Rp 950.000 | 0,0459 |
| `txt_is_apartemen_paviliun` | 74 (0,8%) | Rp 1.375.000 | Rp 950.000 | 0,0450 |

---

## 2. Perbandingan Paired 5-Fold `GroupKFold` & Holdout 20% (`SuperEnsemble`)

![Text Experiment Comparison](figures/model_v5/01_text_experiment_comparison.png)

| Mode | OOF R² | OOF R²_log | OOF RMSE_log | OOF MAE | Holdout R² | Holdout R²_log | Holdout MAE |
|---|---:|---:|---:|---:|---:|---:|---:|
| **`T1_Structured_Tags`** *(terbaik)* | **0,7584** | **0,7866** | **0,2169** | **Rp 172.924** | 0,7282 | **0,7820** | Rp 181.929 |
| `T0_Baseline_v3` *(tanpa teks)* | 0,7574 | 0,7858 | 0,2174 | Rp 173.423 | **0,7298** | 0,7816 | **Rp 181.838** |
| `T2_TFIDF_SVD_Ridge` | 0,7563 | 0,7847 | 0,2179 | Rp 174.031 | 0,7260 | 0,7806 | Rp 183.291 |
| `T3_Combined_All` | 0,7558 | 0,7845 | 0,2180 | Rp 174.137 | 0,7258 | 0,7813 | Rp 182.861 |
| `T3_Holdout_NoText` *(simulasi teks kosong di web)* | — | — | — | — | **0,7171** | 0,7721 | Rp 186.356 |

---

## 3. Kesimpulan & Keputusan Arsitektur (Fase B)

1. **Tag terstruktur (`T1_Structured_Tags`) memberi peningkatan kecil namun positif di OOF CV (`0,7574 → 0,7584`, MAE `−Rp 499`)** sekaligus ramah-web (bisa berupa dropdown/chip *Konsep Properti* opsional).
2. **Teks bebas `TF-IDF + SVD + Ridge` (`T2`, `T3`) TIDAK direkomendasikan:** tidak menaikkan R² (justru sedikit turun karena noise teks), tidak memperbaiki error segmen premium (`> Rp 2,5 jt`: MAE `Rp 924.927` vs `T0` `Rp 899.884`), dan **berisiko menurunkan akurasi secara nyata (`0,7298 → 0,7171`) apabila user web mengosongkan kotak deskripsi**.
3. **Konfirmasi empiris untuk reviewer:** Setelah seluruh tahapan — EDA mendalam, cleaning v3 & imputasi grup `(subdistrict, has_ac)`, penanganan multikolinearitas (VIF), feature selection, *in-fold spatial KNN*, modern GBDT (`CatBoost`, `XGBoost`, `LightGBM`), hingga ekstraksi teks anti-leakage — performa jujur pada dataset Mamikos Surabaya konvergen di **OOF R² `0,758` / R²_log `0,787` / MAPE `16,2%`**. Untuk melompati plafon `0,80` dibutuhkan **sinyal modalitas baru (foto kamar / kualitas visual interior)** yang tidak tersedia di teks maupun checkbox.
