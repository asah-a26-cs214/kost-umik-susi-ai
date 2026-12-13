# Feature Selection & Multikolinearitas v3 · Tahap 3

Sumber notebook: [03_heatmap_multikolinearitas_feature_selection.ipynb](../notebooks/03_heatmap_multikolinearitas_feature_selection.ipynb)
· Ringkasan JSON: [feature_selection_v3.json](feature_selection_v3.json)
· Gambar: [figures/feature_selection_v3/](figures/feature_selection_v3/)
· Dataset input: `data/kos_surabaya_clean_v3.parquet` (**9.348 baris, 8.444 grup properti, 104 kandidat fitur, 0 NaN**).

---

## 1. Re-EDA: Heatmap Korelasi setelah Cleaning v3

### 1.1 Numerik (Spearman)
![Heatmap Numerik](figures/feature_selection_v3/01_heatmap_numeric_spearman.png)

- Korelasi tertinggi ke `log1p(price_monthly)`: `facility_feature_count` (0,49), `facility_total` (0,46), `building_year` / `building_age` (±0,29), `size_m2` (0,28).
- Terlihat jelas duplikasi linear: `building_year ↔ building_age` (**r = −1,00**) dan `facility_total ↔ facility_feature_count` (**r = 0,99**).
- `latitude ↔ dist_city_center_km` (r = −0,79) dan `longitude ↔ dist_nearest_campus_km` (r = −0,52) berkorelasi moderat-kuat karena geometri Surabaya.

### 1.2 Fitur Boolean Teratas (25 Fitur)
![Heatmap Boolean Top 25](figures/feature_selection_v3/02_heatmap_boolean_top25.png)

- Pendorong harga terkuat: `has_ac` / `fac_room_ac` (**r = 0,78**), `fac_bath_shower` (0,55), `fac_bath_kloset_duduk` (0,49), `fac_bath_kloset_jongkok` (−0,49), `has_hot_water` (0,46), `has_private_bathroom` (0,45), `has_car_parking` (0,45).
- Pasangan duplikat 100% (`r = 1,00`): `has_ac = fac_room_ac`, `has_private_bathroom = fac_bath_k_mandi_dalam`, `has_wifi = fac_share_wifi`, `has_car_parking = fac_park_parkir_mobil`.
- Pasangan sangat tinggi lainnya: `has_hot_water ↔ fac_bath_air_panas` (0,95), `fac_bath_k_mandi_luar ↔ has_private_bathroom` (−0,74), `fac_bath_kloset_duduk ↔ fac_bath_kloset_jongkok` (−0,66).

### 1.3 Blok `fac_near_*` (Kolinearitas Ekstrem)
![Heatmap Blok fac_near](figures/feature_selection_v3/03_heatmap_fac_near_block.png)

- Seluruh 8 flag `fac_near_*` saling berkorelasi sangat tinggi (**r = 0,63 – 0,97**), tetapi korelasinya terhadap `log_price` sangat lemah (**|r| = 0,03 – 0,06**).
- `near_facility_count` dan `near_info_available` sendiri berkorelasi **r = 0,97** (penyebab sisa 2 fitur `VIF > 10` di bawah).

### 1.4 Fitur Kategorik (Kruskal-Wallis η²_H)

| Fitur | η²_H (sebelum v3) | η²_H (sesudah v3) | Catatan |
|---|---:|---:|---|
| `electricity_included` | 0,0912 | **0,2246** | Naik tajam setelah imputasi grup `(subdistrict, has_ac)` (zero leakage target) |
| `kost_type_bucket` | 0,0744 | **0,0774** | Lebih rapi setelah pemisahan `label_internal`, `ac`, `vip`, dll. |
| `subdistrict` | 0,0344 | 0,0343 | Berasosiasi kuat dengan `nearest_campus` (Cramér's V = **0,712**) |
| `gender_label` | 0,0159 | 0,0158 | Efek kecil tetapi signifikan |
| `nearest_campus` | 0,0116 | 0,0118 | Efek kecil |

---

## 2. Penanganan Multikolinearitas (VIF Sebelum vs Sesudah)

![VIF Before vs After](figures/feature_selection_v3/04_vif_before_after.png)

| Metrik VIF (Numerik + Boolean) | Sebelum Pruning (99 fitur) | Sesudah Pruning (79 fitur) |
|---|---:|---:|
| Fitur dengan `VIF > 100` (banyak `inf`) | **85** | **0** |
| Fitur dengan `VIF > 10` | **89** | **2** (`near_info_available` 16,9; `near_facility_count` 16,3) |
| Fitur dengan `VIF > 5` | **92** | **5** (+ `latitude`, `dist_nearest_campus_km`, `dist_city_center_km`) |
| Median VIF | `inf` | **1,41** |

**Fitur yang dipangkas untuk mengatasi multikolinearitas (20 fitur):**
- **Identik linear (5):** `fac_room_ac`, `fac_bath_k_mandi_dalam`, `fac_share_wifi`, `fac_park_parkir_mobil`, `building_year`.
- **Komposit / komplemen kuat (6):** `facility_total`, `fac_bath_air_panas`, `fac_room_water_heater`, `is_furnished`, `fac_bath_k_mandi_luar`, `fac_bath_kloset_jongkok`.
- **Blok `fac_near_*` (8):** seluruh `fac_near_*`.
- **Jumlah linear eksak dari seluruh flag (1):** `facility_feature_count` (`VIF = inf` terhadap flag penyusunnya).

> **Catatan lanjutan untuk Tahap 4:** Karena `near_info_available` dan `near_facility_count` masih berkorelasi `0,97` (sisa 2 fitur `VIF > 10`), cukup simpan salah satunya (`near_facility_count`) sehingga **semua fitur memiliki `VIF < 10`** (max ≈ 8,8).

---

## 3. Seleksi Fitur Statistik (Filter)

Dari 79 fitur low-VIF:
- **Hampir konstan (< 1% atau > 99%):** `fac_room_microwave`, `fac_bath_bathtub`, `size_m2_was_imputed`, `fac_room_wifi` (4 fitur).
- **Tidak signifikan (Mann-Whitney Bonferroni `p > 0,05`):** `fac_share_joglo`, `fac_park_parkir_motor`, `fac_park_parkir_sepeda`, `fac_room_dapur_pribadi`, `size_m2_was_imputed`, `fac_share_mushola`, `fac_share_jual_makanan`, `fac_room_wifi`, `fac_share_r_cuci` (9 fitur).
- Menghasilkan set inti **`C_selected_core`**: **68 numerik/boolean + 5 kategorik = 73 fitur**.

---

## 4. Uji Ablasi 5-Fold `GroupKFold` & Feature Importance

![Feature Set Ablation](figures/feature_selection_v3/05_feature_set_ablation.png)

| Set Fitur | Jumlah | Ridge CV R² | Ridge RMSE log | HGB CV R² | HGB RMSE log |
|---|---:|---:|---:|---:|---:|
| `A_all_104` (v3 penuh) | 104 | 0,7081 | 0,2348 | **0,7548** | **0,2202** |
| `B_low_vif` (tanpa multikolinearitas) | 84 | 0,7040 | 0,2364 | 0,7511 | 0,2223 |
| `C_selected_core` (low-VIF + signifikan) | 73 | 0,7026 | 0,2367 | 0,7510 | 0,2223 |
| `D_selected_plus_eng` (+ interaksi `ac_x_elec`, dll.) | 78 | 0,7089 | 0,2344 | 0,7491 | 0,2235 |
| `E_selected_plus_eng_knn` (+ **in-fold spatial KNN**) | 82 | **0,7230** | **0,2296** | 0,7518 | 0,2217 |

![Permutation Importance](figures/feature_selection_v3/06_permutation_importance_top25.png)

**Insight penting untuk Tahap 4 (Training & Perbandingan Model):**
1. **Model linear (`Ridge`) naik drastis** dengan fitur interaksi & *in-fold spatial KNN*: R² melonjak **`0,7026 → 0,7230`** (+0,0204).
2. **`spatial_knn_15_same_ac_logp` masuk peringkat #3 fitur terpenting** (di bawah `has_ac` dan `premium_count`), membuktikan bahwa sinyal lokasi halus (tetangga terdekat sesama AC / non-AC) jauh lebih informatif dibanding nama kecamatan saja.
3. Pada `HGB` default, membuang 31 fitur (`A → C`) sedikit menurunkan R² (`0,7548 → 0,7510`, hanya −0,0038) — namun **dataset v3 sendiri sudah jauh lebih bersih** sehingga tanpa tuning pun HGB default sudah melampaui holdout model lama (`0,7448`).
4. Oleh karena itu, di **Tahap 4** kita akan membandingkan secara adil (pada split `GroupShuffleSplit` + 5-fold `GroupKFold` yang identik):
   - **Set Low-VIF Clean + Spatial KNN** (ideal untuk model linear & neural/regularized)
   - **Set Full Cleaned v3 + Spatial KNN** (ideal untuk model tree-boosting & ensemble)
   - Berbagai kandidat model: `Ridge`, `ElasticNet`, `RandomForest`, `ExtraTrees`, `HistGradientBoosting`, `MLP`, dan `Voting/Stacking Ensemble` (plus cek library gradient boosting tambahan jika tersedia).
