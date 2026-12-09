---
name: autonomous-clustering
description: Use when running the clustering or segmentation pipeline for the Kost Umik Susi capstone. Enforces stage-gated outputs (01_eda_report.md, 02_cleaned_data.parquet, 03_clustering_comparison.json, 04_cluster_profiles.md) so the agent cannot skip EDA, clean data silently, misuse the Mamikos dataset, or compare clustering configurations built on different preprocessing.
license: MIT
metadata:
  version: "1.0"
  project: asah-capstone
  domain: data-science
---

# Autonomous Clustering Workflow

End-to-end, stage-gated clustering workflow for the ASAH capstone project
(Kost Umik Susi, Surabaya). This skill is the local wrapper that coordinates
the global `data-scientist`, `exploratory-data-analysis`, `scikit-learn`, and
`csv-data-summarizer` skills.

The agent must finish and persist each stage before advancing. No stage may be
skipped, merged, or inferred from memory. If a gate fails, stop and report —
never continue with assumptions.

## Non-negotiable data policy

These rules come from `docs/KONTEKS-PROJECT.md` and `SCRAPPING.md`. They
override any convenience shortcut.

1. **Default clustering dataset:** the 20 rooms of Kost Umik Susi (primary
   data). Clustering is a required deliverable on this dataset.
2. **Mamikos dataset (9,501 listings) is for price prediction only.** Do not
   use it for clustering, chatbot, or RAG. Market clustering with Mamikos
   requires explicit written approval from the project owner; record the
   approval in `00_data_source.md` before touching it.
3. **Price is never a clustering feature.** `price_monthly` and any derived
   price fields may only be used post-hoc when profiling clusters.
4. **Never mix** the 20-room UMKM dataset with Mamikos listings.
5. **Never claim** a cluster is "kamar paling diminati" (most desirable room).
   Clustering is not a proxy for demand.
6. If the 20-room dataset is missing or incomplete, use clearly labeled demo
   data and state this limitation in `00_data_source.md` and the final report.
   Do not silently substitute another dataset.

## Required output layout

All artifacts go under `outputs/` in the project root. Each stage has its own
folder and fixed filename.

```
outputs/
├── run_manifest.json
├── assumptions.md
├── 00_intake/
│   └── 00_data_source.md
├── 01_eda/
│   └── 01_eda_report.md
├── 02_cleaning/
│   ├── 02_cleaned_data.parquet
│   └── 02_cleaning_log.md
├── 03_clustering/
│   ├── 03_clustering_comparison.json
│   └── 03_clustering_run.py
└── 04_profiling/
    └── 04_cluster_profiles.md
```

Maintain `outputs/run_manifest.json` after every stage with:

```json
{
  "run_id": "<ISO-8601 timestamp>",
  "stages": {
    "00_intake": { "status": "passed", "file": "...", "sha256": "...", "finished_at": "..." },
    "01_eda": { "status": "pending" }
  }
}
```

Use `status` values `pending`, `passed`, `failed`, `blocked`. A stage may only
be marked `passed` after the gate checks below succeed.

## Stage 0 — Intake and data provenance

Load the `data-scientist` skill first to establish the analytical framing.
Then write `outputs/00_intake/00_data_source.md` containing:

- Dataset name and absolute path used.
- Row and column counts.
- Provenance (primary UMKM data, demo data, or approved Mamikos subset).
- Approval status for any non-default dataset (`approved` / `not approved`).
- Known limitations (e.g., only 20 rooms, missing fields).
- Whether price will be excluded from clustering features (must be `yes`).

**Gate G0:** file exists and states dataset path plus approval status. If the
dataset does not exist, stop and ask the user — do not fabricate data.

## Stage 1 — Exploratory data analysis

Load the `exploratory-data-analysis` skill. Optionally use
`csv-data-summarizer` for a quick first profile. Write
`outputs/01_eda/01_eda_report.md` with these sections:

- `## Dataset Overview` — shape, dtypes, target/ID columns.
- `## Data Quality` — duplicates, constant columns, invalid values, coordinate
  flags, size flags, price flags relevant to cleaning.
- `## Missingness` — per-column missing counts and percentages; note patterns.
- `## Outliers` — distributions and flagged extreme values; do not remove yet.
- `## Leakage Audit` — confirm price and post-outcome fields are excluded from
  clustering features; list any suspicious columns.
- `## Assumptions` — every assumption made, with justification.

Also update `outputs/assumptions.md`.

**Gate G1:** report exists, is non-trivial (≥ 1 KB), and contains all six
sections above. Do not start cleaning before G1 passes.

## Stage 2 — Cleaning and feature preparation

Write `outputs/02_cleaning/02_cleaned_data.parquet` and
`outputs/02_cleaning/02_cleaning_log.md`. Requirements:

- Preserve the raw input; never modify files under `data/`.
- Log every row dropped, column dropped, imputation, normalization, encoding,
  and outlier decision in `02_cleaning_log.md` with counts.
- Normalize facility names before one-hot encoding (e.g.,
  `Lemari / Storage` → `lemari`, `K. Mandi Dalam` → `kamar_mandi_dalam`).
- Impute missing `kost_type` as `Unknown` plus a missing indicator.
- Use `StandardScaler` or `RobustScaler` for numeric features; one-hot for
  categorical; binary passthrough.
- Keep the feature set small: 8–12 features for the 20-room dataset. Report
  the exact feature list.
- **Assert that no price column is in the feature list.** Fail the gate if one
  is present.
- Save the final feature matrix and record its SHA-256 in
  `run_manifest.json` as `feature_matrix_sha256`.

**Gate G2:** parquet loads successfully; row count equals input rows minus
documented drops; feature list excludes price; cleaning log exists; matrix hash
recorded. Do not cluster before G2 passes.

## Stage 3 — Clustering comparison

Load the `scikit-learn` skill. Save the reproducible script as
`outputs/03_clustering/03_clustering_run.py` and run it to produce
`outputs/03_clustering/03_clustering_comparison.json`.

Compare at least two configurations on the **same** cleaned feature matrix:

| Config | Algorithm | Feature space |
|---|---|---|
| A | K-Prototypes | categorical native + numeric + binary |
| B | K-Means | one-hot + scaled numeric |
| C | K-Modes | categorical only |
| D (optional) | K-Means + SVD, or Agglomerative/Ward | reduced / hierarchical |

Rules:

- Test `k = 2..6`; prioritize `k = 2..4` for 20 rooms.
- Use identical preprocessing and the identical `feature_matrix_sha256` for
  every configuration. If preprocessing differs, the comparison is invalid.
- Report Silhouette (higher is better), Davies-Bouldin (lower is better),
  Calinski-Harabasz (higher is better), cluster sizes, and training time.
- Report native within-cluster cost for K-Prototypes/K-Modes and state that
  Euclidean-based metrics are approximations for those algorithms.
- Test stability with multiple seeds/initializations and bootstrap ARI.
- Fixed random seeds must be recorded.

JSON shape (minimum):

```json
{
  "dataset": { "path": "...", "n_samples": 20, "feature_matrix_sha256": "..." },
  "features": ["..."],
  "preprocessing": { "scaler": "...", "encoding": "...", "imputation": "..." },
  "configs": [
    {
      "id": "A",
      "algorithm": "k-prototypes",
      "params": {},
      "k": 3,
      "metrics": {
        "silhouette": 0.0,
        "davies_bouldin": 0.0,
        "calinski_harabasz": 0.0,
        "native_cost": 0.0
      },
      "stability": { "seeds": [], "mean_ari": 0.0 },
      "cluster_sizes": [],
      "runtime_sec": 0.0
    }
  ],
  "selection": { "best_config": "B", "k": 3, "rationale": "..." },
  "limitations": ["..."]
}
```

**Gate G3:** JSON parses; at least two configs; all configs share one matrix
hash; required metrics present; stability reported; script exists. If the
matrix hash differs across configs, stop and fix preprocessing — do not
proceed.

## Stage 4 — Cluster profiles and business interpretation

Write `outputs/04_profiling/04_cluster_profiles.md` with, for every cluster:

- Cluster name understandable to the business (e.g., ekonomis, standar,
  premium).
- `n` and percentage of rooms.
- Median `price_monthly` used **post-hoc only**, clearly labeled.
- Median `size_m2`, facility highlights, gender mix, `kost_type` mix.
- Representative rooms or IDs when available.
- Business interpretation and recommended action.

End with:

- Why the selected configuration/k is preferred.
- Explicit limitations (small n, metric instability, no market generalization).
- Confirmation that price was not used as a clustering feature.

**Gate G4:** all clusters profiled; post-hoc price labeled; limitations and
feature-policy confirmation present. Only then report completion to the user.

## Execution protocol

1. Before each stage, read `run_manifest.json` and verify the previous gate
   passed. If not, stop and report the blocker.
2. Persist outputs to disk before writing any summary message. A stage is not
   complete until its file exists and validates.
3. Record every non-blocking assumption in `outputs/assumptions.md`; proceed
   with a stated default instead of asking. Ask the user only for blocking
   ambiguity: dataset approval, missing dataset, or conflicting instructions.
4. Never overwrite a passed stage's artifact without logging the rerun in
   `run_manifest.json` (append run history).
5. Never delete raw data or previous outputs.
6. At the end, produce a short handoff summary listing artifact paths, the
   selected configuration, key metrics, and limitations.

## Anti-patterns (hard stop)

- Continuing after a failed gate or missing output file.
- Using `price_monthly` or any price-derived column as a clustering feature.
- Using Mamikos data for clustering without recorded approval.
- Comparing configurations with different preprocessing or feature sets.
- Dropping rows or imputing values without logging them.
- Claiming clusters represent demand or "kamar paling diminati".
- Reporting metrics without stating the small-sample limitation.
