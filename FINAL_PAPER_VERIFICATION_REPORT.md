# FINAL PAPER VERIFICATION REPORT

**Scope:** Read-only evidence verification using repository and experiment artifacts. No DOCX files were accessed, and no source files, datasets, configurations, or historical outputs were modified.

## 1. Dataset registry verification

**Status: PASS**

The authoritative Python registry, `experiments/datasets/registry.py`, contains exactly 16 `DatasetSpec` entries:

1. adult
2. heart-statlog
3. breast-w
4. hepatitis
5. cylinder-bands
6. soybean
7. credit-approval
8. dermatology
9. mushroom
10. credit-g
11. bank-marketing
12. wine-quality-red
13. diabetes
14. house_prices
15. telco-customer-churn
16. pc1

Evidence:

- Registry: `experiments/datasets/registry.py`, `DATASETS` definition.
- Rerun request order: `experiments/results/phase4_rerun_20261127_fixed_v2/run_config.json`, `datasets_requested`.
- Final summary: `experiments/results/phase4_rerun_20261127_fixed_v2/dataset_summary.csv`, 16 rows.
- Manifest: `experiments/datasets/manifest.json`, 16 top-level dataset entries.

**Why Protocol A has 15 datasets:** Protocol A excludes soybean by its final rerun status. Every other registry entry is marked `completed` in `dataset_summary.csv`, column `protocol_a_status`.

**Soybean:** It is the only registry dataset excluded from Protocol A by `protocol_a_status=skipped`.

- Evidence row: `dataset_summary.csv`, `name=soybean`.
- Evidence columns: `n_numeric=0`, `nfcp_supported_columns=[]`, `protocol_a_status=skipped`, `protocol_a_skip_reason=Protocol A skipped: only 1 naturally complete feature columns.`, `protocol_a_nfcp_status=skipped`.
- Exact cause: soybean has 0 supported/complete numeric features in the Protocol A feature classification; therefore it does not satisfy the Protocol A numeric evaluation scope.

**House prices provenance:** `registry.py` defines:

- Name: `house_prices`
- Source: `OpenML:house_prices`
- OpenML ID: `42165`
- Version: `1`
- Target: `SalePrice`
- Task: `regression`
- Rows: `1460`
- Numeric features declared by the registry: `37`
- Categorical features declared by the registry: `43`
- Provenance: Ames Housing; OpenML copy of the Kaggle training dataset (De Cock, 2011).

Evidence:

- `experiments/datasets/registry.py`, `DatasetSpec("house_prices", ...)`.
- `experiments/datasets/manifest.json`, top-level `house_prices` record:
  - `shape=[1460,81]`
  - `data_id=42165`
  - `version=1`
  - `sha256=b214efc1b289b5675b9f84316549c2a3f44cfaaa1f51ea2f4d0bcdd34fe33882`
- `dataset_summary.csv` row `house_prices`: `protocol_a_status=completed`, `protocol_a_nfcp_status=evaluated_numeric_subset`, and cache SHA-256 `b214efc1b289b5675b9f84316549c2a3f44cfaaa1f51ea2f4d0bcdd34fe33882`.

**Run config cross-check:**

- `run_config.json` requests all 16 registry names.
- `dataset_summary.csv` contains all 16 names.
- `protocol_a_ground_truth.csv` contains 15 names because soybean is absent.
- The 15 names in Protocol A are adult, breast-w, credit-approval, credit-g, cylinder-bands, dermatology, diabetes, heart-statlog, hepatitis, house_prices, mushroom, pc1, telco-customer-churn, wine-quality-red, and bank-marketing.

## 2. MICE-supported dataset verification

**Status: PASS**

The final MICE list was derived directly from `experiments/results/phase4_rerun_20261127_fixed_v2/protocol_a_ground_truth.csv`, filtering `method=mice_multiple_NEW`.

| Dataset | MICE rows |
|---|---:|
| adult | 108 |
| bank-marketing | 108 |
| breast-w | 108 |
| credit-approval | 108 |
| credit-g | 108 |
| cylinder-bands | 108 |
| diabetes | 108 |
| heart-statlog | 108 |
| house_prices | 108 |
| pc1 | 108 |
| telco-customer-churn | 108 |
| wine-quality-red | 108 |

**Total MICE rows:** 1,296.

Evidence columns:

- Dataset: `dataset`
- Method: `method=mice_multiple_NEW`
- Each dataset must have exactly 108 rows for 3 mechanisms × 3 mask rates × 12 trials.
- Dataset summary cross-check: `nfcp_supported_columns`, `protocol_a_nfcp_status`.

**Hepatitis exclusion:** no MICE rows.

- Direct ground-truth rows show `nfcp_supported_columns=["AGE"]` for the 108 conventional Hepatitis rows.
- Direct CSV result: filtering `dataset=hepatitis AND method=mice_multiple_NEW` gives 0 rows.
- This is consistent with the implemented ≥2-supported-numeric-feature rule: Hepatitis has only 1 MICE-eligible supported numeric feature in the Protocol A records.

**Dermatology exclusion:** no MICE rows.

- Direct ground-truth and dataset-summary records show 1 NFCP-supported numeric feature; the ground-truth rows show `nfcp_supported_columns=[]` after Protocol A masking/classification.
- Direct CSV result: 0 MICE rows.
- It fails the ≥2 NFCP-supported numeric-feature rule.

**Mushroom exclusion:** no MICE rows.

- `dataset_summary.csv`: `n_numeric=0`, `nfcp_supported_columns=[]`, `protocol_a_nfcp_status=no_supported_numeric_features`.
- Direct CSV result: 0 MICE rows.
- It fails the ≥2 NFCP-supported numeric-feature rule.

**Soybean:** excluded before MICE evaluation and not present in the Protocol A ground-truth CSV.

- `dataset_summary.csv`: `protocol_a_status=skipped`, `protocol_a_nfcp_status=skipped`, `nfcp_supported_columns=[]`.
- Soybean also fails the Protocol A feature prerequisite independently of MICE.

## 3. Protocol A verification

**Status: PASS**

Derived from `protocol_a_ground_truth.csv`:

- 15 Protocol A datasets.
- 7,776 total rows.
- 6,480 conventional-method rows.
- 1,296 MICE rows.
- Method counts:
  - mean: 1,620
  - median: 1,620
  - knn5: 1,620
  - iterative_single: 1,620
  - mice_multiple_NEW: 1,296

Calculation:

- Four conventional methods × 15 datasets × 108 masks = 6,480.
- Twelve MICE datasets × 108 masks = 1,296.
- 6,480 + 1,296 = 7,776.

**Exact win/tie/loss counts against MICE, directly paired by `dataset`, `mechanism`, `mask_rate`, and `trial`:**

| Baseline | MICE wins | Exact ties | MICE losses | Total |
|---|---:|---:|---:|---:|
| median | 1,118 | 0 | 178 | 1,296 |
| KNN-5 | 1,103 | 0 | 193 | 1,296 |
| mean | 986 | 0 | 310 | 1,296 |
| single iterative | 521 | 0 | 775 | 1,296 |

Relevant CSV columns: `dataset`, `mechanism`, `mask_rate`, `trial`, `method`, `numeric_rmse`.

**1% relative-tolerance counts:**

| Baseline | Win | Tie | Loss | Total |
|---|---:|---:|---:|---:|
| median | 1,041 | 92 | 163 | 1,296 |
| KNN-5 | 985 | 169 | 142 | 1,296 |
| mean | 872 | 166 | 258 | 1,296 |
| single iterative | 423 | 169 | 704 | 1,296 |

## 4. Protocol B verification

**Status: PASS**

Direct evidence: `experiments/results/phase4_rerun_20261127_fixed_v2/protocol_b_natural_missingness.csv`.

- Exact total: 3,180 rows.
- 11 included datasets.
- Per-method counts:
  - mean: 660
  - median: 660
  - knn5: 660
  - iterative_single: 660
  - mice_multiple_NEW: 540

Included datasets:

adult, breast-w, credit-approval, cylinder-bands, dermatology, diabetes, hepatitis, house_prices, mushroom, soybean, telco-customer-churn.

**Five excluded datasets and exact reasons:**

| Dataset | Summary status | Exact summary reason |
|---|---|---|
| heart-statlog | `skipped_no_natural_missingness` | `Protocol B skipped: no naturally missing predictor entries.` |
| credit-g | `skipped_no_natural_missingness` | `Protocol B skipped: no naturally missing predictor entries.` |
| bank-marketing | `skipped_no_natural_missingness` | `Protocol B skipped: no naturally missing predictor entries.` |
| wine-quality-red | `skipped_no_natural_missingness` | `Protocol B skipped: no naturally missing predictor entries.` |
| pc1 | `skipped_no_natural_missingness` | `Protocol B skipped: no naturally missing predictor entries.` |

Evidence: `dataset_summary.csv`, columns `name`, `protocol_b_status`, `protocol_b_skip_reason`, `protocol_b_nfcp_status`.

Per-dataset Protocol B row counts:

- 300: adult, breast-w, credit-approval, cylinder-bands, dermatology, diabetes, hepatitis, house_prices, telco-customer-churn.
- 240: mushroom.
- 240: soybean.

Calculation: 9 × 300 + 240 + 240 = 3,180.

## 5. Environment verification

| Purpose | Status | Evidence |
|---|---|---|
| Protocol A rerun | PASS | `phase4_rerun_20261127_fixed_v2/environment.json`: Python 3.13.6, scikit-learn 1.7.2. |
| Bug investigation | PASS | `phase4_complete_20261103T1345/final_results/run_config.json`: Python 3.11.9, scikit-learn 1.5.1. The focused pilot environment `phase5_part1_pilot_20261105T2245Z/environment.json` is also 3.11.9 / 1.5.1. |
| Coverage | PASS | `rubin_coverage_full_v4/environment.json`: Python 3.14.5, scikit-learn 1.9.1. |
| Table III environment | UNVERIFIED | The available repository artifacts do not establish a unique environment for the earlier 10-trial Table III artifact; an adjacent 12-trial imputation package is recorded under Python 3.14.5 / scikit-learn 1.9.1, but that is not evidence that it generated Table III. No uniquely identified Table III run configuration/environment pairing was found. |

## 6. Artifact discrepancies

**Status: FAIL**

Previously reported or otherwise stale figures are:

1. 14-dataset Protocol A scope is not the final rerun scope. The authoritative rerun scope is 16 registry entries, 15 Protocol A entries, and 12 MICE entries.
2. 7,344 historical Protocol A rows do not match the final rerun: final rerun rows are 7,776.
3. 1,260 paired Protocol A observations are stale: final rerun observations are 1,296.
4. Median MICE comparison is stale: 1,228 wins/17 ties/15 losses becomes 1,118 wins/0 ties/178 losses.
5. KNN-5 comparison becomes 1,103 wins/0 ties/193 losses, not 565 wins/72 ties/623 losses.
6. Mean and iterative exact tie claims are stale: both have 0 exact ties in the rerun.
7. Protocol B is 3,180 rerun rows, not 2,880.
8. The exact Table III source environment is UNVERIFIED; only the general 12-trial/coverage environment is known.

## Final verdict

**PASS** for dataset registry, MICE dataset derivation, Protocol A and B counts, exact win/tie/loss counts, and exact environment claims that have authoritative files.

**UNVERIFIED** only for the unique environment of the earlier 10-trial Table III source.
