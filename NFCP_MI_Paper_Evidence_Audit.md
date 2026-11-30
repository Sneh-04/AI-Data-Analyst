# NFCP-MI Paper Evidence Audit

Audit date: 2026-11-27

Scope: evidence collection and repository verification only. No paper, source code, configuration, result, figure, or table was modified. The only artifact created by this audit is this report.

Repository: `Sneh-04/AI-Data-Analyst`
Verified Git remote: `https://github.com/Sneh-04/AI-Data-Analyst.git`

## A. Executive summary

The repository contains extensive but non-uniform experiment evidence.

- The full form of **NFCP-MI** is **NOT FOUND** in repository documentation or implementation names. The repository calls it an operational name for a configured Bayesian chained-equations imputer and does not state or derive an expansion.
- The 1,228 figure is verified as 1,228 exact lower-RMSE trial pairs out of 1,260 MICE-versus-median numeric-RMSE pairs across 12 datasets.
- A separate 1% win/tie/loss rule exists in table generation; it is not the same definition used for the 1,228 exact-comparison count.
- The 7,344 result count is exact. It is not an arithmetic shortage of 216 only: the 14 retained datasets contribute 7,344 rows, and the 216-row difference from the 14-dataset five-method design is caused by two of those datasets having no NFCP-MI rows.
- The exact 6.867% and 20.833% literals are **NOT FOUND** in the repository. No dataset or missingness level `d` can be verified for these numbers.
- The pilot is confirmed to use 10%, 20%, and 30% missingness. There is no repository evidence that its main synthetic-mask pilot uses 10-40%.
- Synthetic target RMSE in the imputation benchmark is raw target-unit RMSE, even though predictors and target are standardized internally for modeling. Real-dataset Protocol A numeric RMSE is standardized separately by observed-data standard deviation.
- The exact 1.1276 value is identified as a raw-unit RMSE from the diabetes/MAR/30%/trial 11/median run.
- No exact standalone “4.05” result is present. The only close breast-cancer pilot mean-RMSE value is 4.04811 at MAR, 10%, mean imputation.
- The repository has verified OpenML registry IDs and direct OpenML URLs for 15 datasets. The GitHub code repository is verified.
- MAE and Wasserstein are available in the Phase 5 pilot, but absent from the paper-run imputation raw/summary and from the final real-dataset Protocol A/B result schemas.
- The pinned environment is Python 3.13.9/scikit-learn 1.7.2. It is not the environment used by the paper-run or final real-dataset result sets. The current shell and virtual environment are 3.11.9/1.5.1 and 3.14.5/1.9.1 respectively.

## B. Findings for all 12 review notes

### 1. NFCP-MI acronym expansion

**Exact verified value:** NOT FOUND.

The repository never defines a full expansion. It consistently describes NFCP-MI as:

- “the project's operational name for its configured Bayesian chained-equations imputer”;
- an implementation of `BayesianRidge` chained equations with posterior sampling;
- not a claim of a newly invented algorithm.

Relevant evidence:

- `experiments/PHASE5_FINAL_REPORT.md`, section 5, “Imputation methods and downstream models”
- `ml-service/app/services/imputation_config.py`: `make_nfcp_imputer`
- `ml-service/app/services/imputation_config.py`: `NFCP_MAX_ITER = 20`, `NFCP_IMPUTATION_ORDER = "random"`, `NFCP_DEFAULT_IMPUTATIONS = 20`
- `experiments/downstream_evaluation.py`: text explicitly identifies NFCP-MI as a configured Bayesian chained-equations implementation
- `experiments/README.md`, missing-data imputation section

**Conclusion:** an expansion must remain unspecified unless it is supplied outside this repository.

### 2. Total pairs behind 1,228 comparisons; ties and tie definition

**Verified pair count:**

- 12 datasets with MICE-versus-median numeric-RMSE rows
- 108 pairs per dataset: 3 mechanisms × 3 rates × 12 trials
- 12 × 108 = **1,296 cells**, but the final paired CSV contains only 1,260 median-comparison rows
- Dermatology and mushroom have no MICE-MI rows, and are absent from the 12 MICE-supported datasets
- MICE lower than median: **1,228**
- Exact equal values: **17**
- MICE higher than median: **15**
- Total: 1,228 + 17 + 15 = **1,260**

Source:

- `experiments/results/phase4_complete_20261103T1345/final_results/protocol_a_paired_comparisons.csv`
- Column `mice_improvement = mice_value - baseline_value` is likely used from the paired-comparison artifact:
  - positive improvement = MICE lower RMSE;
  - zero = exact tie;
  - negative = MICE higher RMSE.
- `experiments/README.md`, line 165: “NFCP-MI had lower error than the median baseline in 1,228 pairs”

The repository also defines a second, 1% tie rule in table generation:

- win: MICE RMSE >1% lower;
- tie: absolute difference within 1%;
- loss: MICE RMSE >1% higher.

Relevant source:

- `experiments/README.md`, Protocol A win/tie/loss rule
- `experiments/make_real_dataset_tables.py`
- `experiments/results/real_datasets_2026-10-12_full/tables/protocol_a_win_tie_loss_vs_best_baseline_all_datasets_supplementary.csv`

Under the 1% headline rule, the all-dataset MICE-versus-selected-baseline table reports **21 wins / 12 ties / 72 losses**. This is a comparison with the best conventional baseline at each dataset/mechanism/rate cell, not with median alone and not the 1,228 pair count.

**Confirmed fact:** the 1,228 statement uses exact paired lower-RMSE comparisons. The 17 exact equal values are the tie count for that statement.

### 3. Table IV “tied with mean” versus Table III breast-cancer mean RMSE

**Exact repo-level mismatch:**

- No manuscript Table III or Table IV text is stored in the repository.
- The repository contains at least two different breast datasets and experiments:
  - `breast_cancer`: 569-row scikit-learn numeric dataset, target `mean radius`
  - `breast-w`: 699-row OpenML Wisconsin Breast Cancer dataset, classification target `Class`
- Therefore, a number in a breast-cancer table cannot be assumed to refer to `breast-w`, and vice versa.

Verified synthetic `breast_cancer` aggregate evidence:

- `experiments/results/paper_run_2026-10-11/imputation/imputation_summary.csv`
- Breast cancer/MCAR mean RMSE: 0.999496
- Breast cancer/MAR mean RMSE: 1.494626
- Breast cancer/MNAR mean RMSE: 1.915173
- Breast cancer MICE RMSE:
  - MCAR: 0.540784
  - MAR: 0.899104
  - MNAR: 1.341148

Relevant code:

- `experiments/imputation_benchmark.py`, `load_benchmark_datasets`
- `_standardize_numeric_input`
- `reconstruction_metrics`
- `DEFAULT_MASK_RATES = MAIN_MISSINGNESS_RATES`

Verified real-dataset `breast-w` Protocol A evidence:

- `experiments/results/phase4_complete_20261103T1345/final_results/protocol_a_ground_truth.csv`
- `experiments/results/phase4_complete_20261103T1345/final_results/protocol_a_paired_comparisons.csv`
- `mice_multiple_NEW` equals iterative/mean/median/KNN in many naturally numeric-complete cells, but this is dependent on feature support and uses different RMSE units.

**Conclusion:** Table IV's “tied with mean” can only be verified as a 1% win/tie/loss classification if the underlying table source is identified. The repository also does not contain enough manuscript provenance to determine whether Table III is using the scikit-learn `breast_cancer` benchmark or OpenML `breast-w`; the two are not interchangeable.

### 4. Reconciliation of 7,344 and 7,560 rows

**Exact verified values:**

- Final Protocol A ground-truth CSV rows: **7,344**
- Final method row groups:
  - mean: 1,512
  - median: 1,512
  - KNN-5: 1,512
  - iterative single: 1,512
  - MICE multiple: 1,296
- Sum: 1,512 × 4 + 1,296 = **7,344**

The 14 retained/dataset-listed final CSV datasets are:

`adult`, `bank-marketing`, `breast-w`, `credit-approval`, `credit-g`,
`cylinder-bands`, `dermatology`, `diabetes`, `heart-statlog`, `hepatitis`,
`mushroom`, `pc1`, `telco-customer-churn`, `wine-quality-red`

Each of these 14 datasets has 108 conventional method rows (3 mechanisms × 3 rates × 12 trials × 4 conventional methods) = 6048.

Twelve datasets have 108 MICE-MI rows each = 1296.

The two without MICE-MI rows are:

- `dermatology`
- `mushroom`

**7,560 calculation for the same 14-dataset design:**

14 × 3 mechanisms × 3 rates × 12 trials × 5 methods
= 14 × 540
= **7,560**

Source:

- `experiments/results/phase4_complete_20261103T1345/final_results/protocol_a_ground_truth.csv`
- `experiments/results/phase4_complete_20261103T1345/run_config.json`
- `experiments/run_real_datasets.py`, Protocol A loop and output assembly
- `experiments/README.md`: “14 datasets completed (7,344 completed method-by-mask rows)”

**Exact discrepancy:**

7,560 − 7,344 = **216 rows**

216 = 2 unsupported datasets × 108 NFCP-MI rows/dataset. These are dermatology and mushroom. They omit MICE rows because they have no supported numerical feature subset. The final CSV also does not contain Soybean because the protocol skipped it for eligibility; however, Soybean is not the source of the 216-row calculation within the 14-dataset final CSV.

### 5. 6.867% and 20.833%

**Exact verified value:** NOT FOUND.

- The repository contains no literal `6.867%` or `20.833%`.
- It contains no associated dataset and no missingness-level variable `d` with either value.
- The direct dataset natural-missingness fractions in `experiments/datasets/registry.py` are 0.0095, 0.0025, 0.0567, 0.05, 0.0978, 0.0065, 0.0006, 0.0139, 0, 0.1061, 0.0596, 0.0008, and 0.

NOT FOUND is the confirmed result. It is not safe to associate these percentages with hepatitis, Pima Diabetes, or any other dataset.

### 6. Pilot missingness range

**Confirmed:** the main masked-reconstruction pilot used exactly **10%, 20%, and 30%**.

Evidence:

- `experiments/benchmark_config.py`: `MAIN_MISSINGNESS_RATES = (0.10, 0.20, 0.30)`
- `experiments/imputation_benchmark.py`: imports `MAIN_MISSINGNESS_RATES`
- `experiments/README.md`: “10%, 20%, and 30%”
- `FINAL_RESEARCH_PAPER_EVIDENCE.md`, Phase 5 pilot section: scope is 10%/20%/30%
- `experiments/PHASE5_FINAL_REPORT.md`
- `experiments/results/phase5_part1_pilot_20261105T2245Z/`

There is no separate 10-40% configuration in the Phase 5 pilot. A later/other run may use 10/20/30/40/50%, but it is not the synthetic pilot described by this item.

### 7. RMSE standardized or raw; complete calculation

**Two different answers by experiment, both verified:**

1. **Synthetic target-only and Phase 5 pilot:** RMSE is returned in **raw target units**.
2. **Real-dataset Protocol A:** numeric RMSE is **standardized** by the observed-data standard deviation for that trial.

Synthetic benchmark calculation:

1. `load_benchmark_datasets()` loads full numeric tables and names a target.
2. `_standardize_numeric_input(masked_data, target_column)`:
   - fits means and population standard deviations (`ddof=0`) to the observed numeric cells;
   - returns standardized model input.
3. `simulate_missingness()` retains complete ground truth separately and sets only the target mask.
4. The imputer method estimates values in standardized target scale.
5. `_measure_methods()` descales predictions:
   `estimate_raw = estimate_standardized * target_scale + target_mean`
6. `reconstruction_metrics()` computes:
   - `errors = predicted_raw - truth_raw`
   - `rmse = sqrt(mean(errors**2))`
   - `mae = mean(abs(errors))`
   - `wasserstein_distance(truth_raw, predicted_raw)`

Relevant code:

- `experiments/imputation_benchmark.py`: `_standardize_numeric_input`, `_measure_methods`, `reconstruction_metrics`
- `ml-service/app/services/imputation_config.py`: `make_nfcp_imputer`
- `experiments/benchmark_config.py`

Real-dataset Protocol A:

- `experiments/run_real_datasets.py`, `numeric_rmse`
- visible-value scaling is fit after masking;
- the README states numeric RMSE is standardized by observed-data standard deviation;
- shared across methods for each trial;
- numeric and categorical outcomes are never pooled.

Sources:

- `experiments/README.md`, Protocol A section
- `experiments/run_real_datasets.py`, run-config metadata

**Conclusion:** do not label every RMSE in the project as standardized. The synthetic benchmark reports raw target-unit RMSE; Protocol A reports standardized numeric-RMSE.

### 8. Dataset and setting for 1.1276 RMSE

**Exact match:** `diabetes`, `MAR`, configured missing rate `0.3`, trial `11`, method `median`.

Exact source value:

`1.1276214680843706`

Source:

- `experiments/results/paper_run_2026-10-11/imputation/imputation_raw.csv`, line 285
- Repeated in `experiments/results/paper_run_2026-10-11/reproducibility/run_1/imputation_raw.csv`
- Repeated in `experiments/results/paper_run_2026-10-11/reproducibility/run_2/imputation_raw.csv`

Benchmark setting:

- Dataset target is `bmi`
- MAR propensity source is `bp`
- Main paper-run configuration: 12 trials, seed 42
- Method: median baseline
- Synthetic masked reconstruction

Relevant code:

- `experiments/imputation_benchmark.py`, `load_benchmark_datasets`
- `experiments/benchmark_config.py`
- `experiments/results/paper_run_2026-10-11/imputation/imputation_raw.csv`

**Confirmed fact:** 1.1276 is the four-decimal rounding of the exact median RMSE above.

### 9. Pilot's “4.05” value

**Exact standalone 4.05:** NOT FOUND.

Nearest and exact repository value:

- **4.04811**: mean RMSE in the Phase 5 pilot for `breast_cancer`, `MAR`, 10%, mean imputation
- Exact pilot table value in `FINAL_RESEARCH_PAPER_EVIDENCE.md`: **4.04811**
- The pilot artifact has the underlying summary value in the Phase 5 result package.

Sources:

- `FINAL_RESEARCH_PAPER_EVIDENCE.md`, S1 Phase 5 masked-reconstruction pilot table
- `experiments/results/phase5_part1_pilot_20261105T2245Z/`
- `experiments/PHASE5_FINAL_REPORT.md`

The value is:

- raw target-unit reconstructed RMSE;
- for mean imputation;
- on scikit-learn breast-cancer target `mean radius`;
- MAR, 10%;
- averaged over two pilot trials.

It is not a missingness percentage, a row count, a coverage value, or a runtime value.

There is also a separate **4.0521** in the frozen M3 forecasting output, but that belongs to a forecasting series/result row and is not the Phase 5 imputation pilot.

Sources for 4.0521:

- `experiments/results/paper_run_2026-10-11/forecasting_terminal_output.txt`
- `experiments/results/paper_run_2026-10-11/forecasting/forecasting_summary.csv`

### 10. Dataset summary information and public URLs

Verified code repository:

- `https://github.com/Sneh-04/AI-Data-Analyst.git`

Verified public OpenML dataset URLs explicitly listed in `experiments/README.md`:

| Dataset | OpenML ID | Verified data page |
|---|---:|---|
| Adult | 1590 | https://www.openml.org/d/1590 |
| Heart Statlog | 53 | https://www.openml.org/d/53 |
| Breast Wisconsin | 15 | https://www.openml.org/d/15 |
| Hepatitis | 55 | https://www.openml.org/d/55 |
| Cylinder Bands | 6332 | https://www.openml.org/d/6332 |
| Soybean | 42 | https://www.openml.org/d/42 |
| Credit Approval | 29 | https://www.openml.org/d/29 |
| Dermatology | 35 | https://www.openml.org/d/35 |
| Mushroom | 24 | https://www.openml.org/d/24 |
| German Credit | 31 | https://www.openml.org/d/31 |
| Bank Marketing | 1461 | https://www.openml.org/d/1461 |
| Red Wine Quality | 40691 | https://www.openml.org/d/40691 |
| Pima Diabetes | 37 | https://www.openml.org/d/37 |
| Telco Customer Churn | 42178 | https://www.openml.org/d/42178 |
| PC1 | 1068 | https://www.openml.org/d/1068 |

House Prices is also in the registry:

- Name: `house_prices`
- OpenML ID: `42165`
- Source: Ames Housing
- Registry target: `SalePrice`
- Rows: `1460`
- 37 numeric and 43 categorical features
- License/citation note: Ames Housing/Kaggle training dataset attribution; source-license terms require verification

Source: `experiments/datasets/registry.py`

For bundled scikit-learn datasets:

- `diabetes`
- `wine`
- `breast_cancer`

These are available through `sklearn.datasets.load_diabetes`, `load_wine`, and `load_breast_cancer`. The repository does not state a separate public data license for them; `experiments/README.md` says to verify upstream terms.

For the real-dataset summary table, source metadata includes:

- name;
- registry source;
- OpenML data ID and version;
- target;
- task type;
- full row count;
- evaluated row count;
- numeric/categorical feature counts;
- natural-missing fraction;
- license/citation note;
- sentinel-missing columns;
- cache SHA-256;
- load status.

Relevant source:

- `experiments/datasets/registry.py`
- `experiments/datasets/manifest.json`
- `experiments/results/real_datasets_2026-10-12_full/tables/dataset_summary.md`
- `experiments/results/real_datasets_2026-10-12_full/tables/dataset_summary.csv`
- `experiments/README.md`, lines 121-135

### 11. Runs lacking MAE and Wasserstein metrics

**Confirmed runs without MAE/Wasserstein:**

1. **Frozen paper-run target-only imputation benchmark**
   - `experiments/results/paper_run_2026-10-11/imputation/imputation_raw.csv`
   - `experiments/results/paper_run_2026-10-11/imputation/imputation_summary.csv`
   - These schemas contain RMSE and, for uncertainty methods, coverage/interval/Spearman fields, but no MAE or Wasserstein columns.

2. **Final real-dataset Protocol A**
   - `experiments/results/phase4_complete_20261103T1345/final_results/protocol_a_ground_truth.csv`
   - Metrics are numeric RMSE, categorical accuracy/error, binary accuracy, coverage and Spearman only; no MAE or Wasserstein.

3. **Final real-dataset Protocol B**
   - `experiments/results/phase4_complete_20261103T1345/final_results/protocol_b_natural_missingness.csv`
   - Contains downstream accuracy/AUC/RMSE and held-out recovery metrics, not MAE or Wasserstein.

4. **Later downstream regression runs can contain MAE** for regression, but it is downstream predictive MAE rather than synthetic reconstruction MAE. It must not be pooled with the target-only benchmark.

**Available MAE/Wasserstein:**

- `experiments/results/phase5_part1_pilot_20261105T2245Z/imputation_benchmark_raw.csv`
- `experiments/results/phase5_part1_pilot_20261105T2245Z/imputation_benchmark_summary.csv`
- These have trial-level or aggregated MAE and Wasserstein values.

**Why missing:**

- `reconstruction_metrics()` in `experiments/imputation_benchmark.py` can calculate all three metrics.
- The later paper-run raw artifact schema did not retain MAE/Wasserstein fields.
- The real-dataset Protocol A runner is constructed around numeric RMSE and categorical/binary metrics, not the synthetic reconstruction MAE/Wasserstein metrics.
- `experiments/README.md` explicitly states that the runner does not emit MAE or Wasserstein.

### 12. Pinned environment and reproducibility

**Pinned requirement:** experiments requirements file:

- Python 3.13.9
- NumPy 2.3.5
- pandas 2.3.3
- scikit-learn 1.7.2
- SciPy 1.16.3
- statsmodels 0.14.5
- tabulate 0.9.0

Sources:

- `experiments/requirements.txt`
- `experiments/README.md`, Reproduce section

**Current environment:**

- System Python: 3.11.9
- System NumPy: 1.26.4
- System pandas: 2.2.2
- System scikit-learn: 1.5.1
- System SciPy: 1.15.3
- System statsmodels: 0.14.2

- Repository `.venv`:
  - Python 3.14.5
  - NumPy 2.5.3
  - pandas 3.0.6
  - scikit-learn 1.9.1
  - SciPy 1.18.1
  - statsmodels 0.15.0

Relevant: `.venv/pyvenv.cfg`

**Saved paper-run environment:**

- `experiments/results/paper_run_2026-10-11/imputation/environment_imputation.json`
- Python 3.14.5
- NumPy 2.5.3
- pandas 3.0.6
- scikit-learn 1.9.1
- SciPy 1.18.1
- statsmodels 0.15.0

**Saved final real-dataset environment:**

- `experiments/results/phase4_complete_20261103T1345/final_results/run_config.json`
- Python 3.11.9
- NumPy 1.26.4
- pandas 2.2.2
- scikit-learn 1.5.1
- SciPy 1.15.3
- statsmodels 0.14.2

**Pinned compatibility assessment:**

- Python 3.13.9 and scikit-learn 1.7.2 are compatible in the sense that scikit-learn 1.7.2 is intended for supported modern Python versions, but compatibility under Python 3.13 should be reproduced by installing and validating the pinned set.
- The pinned Python/scikit-learn pair is not the pair used by the saved paper-run or final real-dataset evidence.
- The service requirements use a materially different package set: `ml-service/requirements.txt` pins scikit-learn 1.5.1 and NumPy 1.26.4, while the experiment requirements pin scikit-learn 1.7.2 and NumPy 2.3.5.
- Therefore, the pinned environment is a prospective experiment environment, not proof that all existing results are reproducible in this environment.

**Confirmed:** no existing result run is recorded as using Python 3.13.9 and scikit-learn 1.7.2. The paper-run and real-dataset saved environments are 3.14.5/1.9.1 and 3.11.9/1.5.1 respectively.

## C. Evidence with file paths and relevant code references

Primary evidence sources:

- `experiments/imputation_benchmark.py`
- `experiments/benchmark_config.py`
- `experiments/run_real_datasets.py`
- `experiments/make_real_dataset_tables.py`
- `experiments/datasets/registry.py`
- `experiments/datasets/manifest.json`
- `ml-service/app/services/imputation_config.py`
- `experiments/README.md`
- `experiments/PHASE5_FINAL_REPORT.md`
- `experiments/RUBIN_COVERAGE_PROTOCOL.md`
- `experiments/rubin_coverage_benchmark.py`

Primary saved result sources:

- `experiments/results/paper_run_2026-10-11/imputation/imputation_raw.csv`
- `experiments/results/paper_run_2026-10-11/imputation/imputation_summary.csv`
- `experiments/results/paper_run_2026-10-11/imputation/environment_imputation.json`
- `experiments/results/phase5_part1_pilot_20261105T2245Z/`
- `experiments/results/phase4_complete_20261103T1345/final_results/protocol_a_ground_truth.csv`
- `experiments/results/phase4_complete_20261103T1345/final_results/protocol_a_paired_comparisons.csv`
- `experiments/results/phase4_complete_20261103T1345/final_results/protocol_a_significance.csv`
- `experiments/results/phase4_complete_20261103T1345/final_results/protocol_b_natural_missingness.csv`
- `experiments/results/phase4_complete_20261103T1345/final_results/run_config.json`
- `experiments/results/real_datasets_2026-10-12_full/tables/dataset_summary.csv`
- `experiments/results/real_datasets_2026-10-12_full/tables/protocol_a_win_tie_loss_vs_best_baseline_all_datasets_supplementary.csv`
- `experiments/results/rubin_coverage_full_v4/raw.csv.gz`
- `experiments/results/rubin_coverage_full_v4_exploratory/`

## D. Contradictions and unresolved questions

1. **Acronym expansion is absent.** No confirmed expansion exists in code or docs.

2. **Two ties are not defined consistently.**
   - 1,228/1,260 uses exact equality.
   - Win/tie/loss tables use a 1% threshold.

3. **Breast-cancer naming is ambiguous.**
   - scikit-learn `breast_cancer` is not OpenML `breast-w`.
   - Raw mean-RMSE values around 1.49-1.91 cannot be directly reconciled with real-dataset standardized numeric RMSE without knowing the manuscript table source.

4. **Table III/IV manuscript text is absent.** This audit can verify source datasets and methods, but cannot identify the original table numbers without the manuscript file.

5. **6.867% and 20.833% are unverifiable.** They do not appear as literals or numeric missing fractions in repository evidence.

6. **Pinned environment conflicts with saved evidence.**
   - Pinned: 3.13.9/1.7.2
   - Paper run: 3.14.5/1.9.1
   - Real-dataset run: 3.11.9/1.5.1

7. **Protocol coverage status may be stale.** `RUBIN_COVERAGE_PROTOCOL.md` states no masked-condition results, but `rubin_coverage_full_v4/raw.csv.gz` and exploratory analysis artifacts exist. This audit did not rerun or alter them.

## E. Coverage experiment gap

**Existing coverage simulation:** YES.

Confirmed existing artifacts:

- `experiments/rubin_coverage_benchmark.py`
- `experiments/RUBIN_COVERAGE_PROTOCOL.md`
- `experiments/results/rubin_coverage_full_v4/raw.csv.gz`
- `experiments/results/rubin_coverage_full_v4/environment.json`
- `experiments/results/rubin_coverage_full_v4/run_config.json`
- `experiments/results/rubin_coverage_full_v4_exploratory/`
- `experiments/results/rubin_coverage_full_v4_exploratory/analysis_metadata.json`

The exploratory metadata reports:

- 254,000 source rows read;
- 36,000 primary valid intervals;
- 2,000 bootstrap replicates;
- bootstrap seed 42;
- MNAR delta grid: -1.0, -0.5, 0.0, 0.5, 1.0.

**Missing/pending paper-grade confirmation:**

The exact missing item is not a missing implementation or a zero-coverage scenario: the full-v4 raw source exists. The remaining gap is a **pre-registered, frozen, acceptance-grade coverage result with paper-usable provenance**, rather than a post-hoc exploratory analysis.

Required inputs are explicitly specified in `experiments/RUBIN_COVERAGE_PROTOCOL.md`:

- 10 eligible datasets;
- 100 pre-specified trials per dataset-condition;
- full-population mean and OLS-slope estimands;
- MCAR, MAR, and MNAR;
- missing rates 10%, 30%, and 50%;
- median, KNN-5, improper MICE, and proper bootstrap-then-impute;
- draws m=5 and m=20;
- 95% nominal intervals;
- Barnard-Rubin pooling;
- MNAR delta grid;
- master seed 42;
- cache/manifest verification;
- run configuration and environment snapshot;
- raw, failure, and sanity summary outputs.

The existing full-v4 raw and exploratory folder should be labeled exploratory unless an independently frozen protocol/run package is verified.

No coverage experiment was executed by this audit.

## F. Pinned-environment reproducibility assessment

**Pin status:** pinned only in `experiments/requirements.txt`; the machine and `.venv` do not match.

**Evidence provenance:**

| Run family | Python | scikit-learn | NumPy | Status |
|---|---|---|---|---|
| Pinned experiment requirement | 3.13.9 | 1.7.2 | 2.3.5 | Prospective pin, no matching saved run |
| Current system shell | 3.11.9 | 1.5.1 | 1.26.4 | Different from pin |
| Current `.venv` | 3.14.5 | 1.9.1 | 2.5.3 | Different from pin |
| Paper-run imputation/forecasting | 3.14.5 | 1.9.1 | 2.5.3 | Saved environment, not pinned |
| Final real-dataset run | 3.11.9 | 1.5.1 | 1.26.4 | Saved environment, not pinned |

**Assessment:**

- The project has a reproducibility command, but the recorded package versions do not match it.
- Existing saved output should not be described as generated under Python 3.13.9/scikit-learn 1.7.2.
- A pinned rerun is needed to verify whether exactly the same point estimates and result files are obtained.
- No dependency or source change was made during this audit.

## G. Minimum necessary paper corrections, prioritized

### Priority 1: correctness-critical

1. **Expand or remove the NFCP-MI acronym.** Do not invent an expansion. State that it is the project's operational name for the configured Bayesian chained-equations imputer.

2. **Define pair and tie definitions separately.**
   - 1,228/1,260 exact comparison: explain 1,228 wins, 17 exact ties, 15 losses.
   - Win/tie/loss: explain the 1% threshold.

3. **Correct Table III/IV dataset scope.** Explicitly identify whether the breast-cancer dataset is scikit-learn `breast_cancer` or OpenML `breast-w`; do not compare standardized and raw RMSE values across tables.

4. **Correct the 7,344/7,560 text.**
   - State 7,344 final completed method-by-mask rows.
   - Explain 216 MICE-MI rows missing because two datasets have no supported numeric feature subset.
   - Explain Soybean is separately absent/skipped.

5. **Remove or verify 6.867% and 20.833%.** No repository evidence supports them.

### Priority 2: measurement clarity

6. **Label all RMSE values by experiment and unit.**
   - Synthetic benchmark: raw target-unit RMSE.
   - Real-dataset Protocol A: observed-standard-deviation-standardized numeric RMSE.

7. **Specify 1.1276 exactly.** If retained, identify diabetes/MAR/30%/trial 11/median and report 1.1276214680843706.

8. **Clarify the 4.05 value.** It should not be presented unless 4.04811 and its exact dataset, mechanism, rate, and method are intended. Do not confuse it with 4.0521 forecasting output.

9. **Clarify MAE and Wasserstein availability.** Report that only the Phase 5 pilot saved these metrics and that paper-run/Protocol A/B result schemas lack them.

### Priority 3: reproducibility and reporting

10. **Describe the actual environment used for each result package.** Do not state Python 3.13.9/scikit-learn 1.7.2 for evidence generated under 3.14.5/1.9.1 or 3.11.9/1.5.1.

11. **Label coverage evidence accurately.** Existing coverage output is exploratory or post-hoc unless the frozen run package is demonstrated and checked against the pre-registered protocol.

12. **Add public source links only from verified registry evidence.** The GitHub remote and OpenML pages are verified; no license or direct source URL should be invented for datasets whose license is marked unverified.
