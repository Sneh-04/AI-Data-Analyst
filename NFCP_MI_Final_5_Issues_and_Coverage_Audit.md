# NFCP-MI Final 5 Issues and Coverage Audit

Audit date: 2026-11-27

Scope: repository evidence collection and verification only. No research paper, source code, experiment configuration, result, figure, or table was modified or regenerated. Historical experiment records were preserved.

Repository: `Sneh-04/AI-Data-Analyst`
Verified remote: `https://github.com/Sneh-04/AI-Data-Analyst.git`

## A. Executive summary

1. **Pinned rerun environment:** Python 3.13.9/scikit-learn 1.7.2 is prescribed in `experiments/requirements.txt` and `experiments/README.md`, but is not the environment of the saved runs. Python 3.13.9 is not installed in the active pyenv. The repository has not tested a pinned rerun in this environment. A rerun plan is possible, but no compatibility verdict can be assigned without executing it.

2. **Table III discrepancy:** the 4.080 mean-RMSE value comes from the 10-trial, four-rate `imputation_benchmark.py` target-only run. The approximately 1.49 value comes from the 12-trial paper-run `imputation_research_benchmark.py`/canonical paper-run table and is a standardized-unit result. They are not directly interchangeable.

3. **Table IV counts:** the 1,228/1,260 statement has an exact-equality calculation. Median: 1,228 wins, 17 ties, 15 losses. Mean: 0 wins, 1,260 ties, 0 losses. Single iterative: 0 wins, 1,260 ties, 0 losses. The repository has a separate 1% threshold for win/tie/loss table generation.

4. **Missing 36 observations:** the 36 numeric-pair gap is entirely attributable to Hepatitis under the MAR mechanism. Hepatitis/MAR/10%, 20%, and 30%, trials 0–11, each have `numeric_rmse` blank and `n_numeric_evaluated=0`. These are intentionally unusable numeric comparisons, not failed imputation runs or silently omitted random trials.

5. **Coverage:** the full v4 raw archive contains 254,000 successful rows and 254,000 finite intervals. It reports 101,692 covering and 152,308 non-covering intervals; overall raw coverage is 40.0362%. The exploratory 36,000-row primary subset (`m=20`, delta 0, both MICE methods) contains 36,000 finite intervals and overall coverage 68.8139%; interval-width mean 1,126.2206 in the estimand natural-unit mixture. The raw v4 output has no failures, but the exploratory output is explicitly post-hoc and MNAR coverage is very low.

## B. Pinned-environment reproducibility plan

### Status

**PARTIALLY VERIFIED**

Confirmed:

- `experiments/requirements.txt` pins NumPy 2.3.5, pandas 2.3.3, scikit-learn 1.7.2, SciPy 1.16.3, statsmodels 0.14.5, tabulate 0.9.0, and matplotlib 3.11.2.
- `experiments/README.md`, lines 341–353, states Python 3.13.9 and the same package versions.
- `experiments/environment_pins.txt` adds no newer pins and says dependencies remain maintained in `requirements.txt`.
- The active system environment is Python 3.11.9/scikit-learn 1.5.1.
- The repository `.venv` is Python 3.14.5/scikit-learn 1.9.1.
- Python 3.13.9 is not available in local pyenv.
- Saved paper-run evidence records Python 3.14.5/scikit-learn 1.9.1.
- Saved final real-dataset evidence records Python 3.11.9/scikit-learn 1.5.1.
- No existing result metadata identifies Python 3.13.9/scikit-learn 1.7.2.

Relevant evidence:

- `experiments/requirements.txt`
- `experiments/README.md`, lines 341–353
- `experiments/environment_pins.txt`
- `experiments/results/paper_run_2026-10-11/imputation/environment_imputation.json`
- `experiments/results/paper_run_2026-10-11/forecasting/environment_forecasting.json`
- `experiments/results/phase4_complete_20261103T1345/final_results/run_config.json`
- `.venv/pyvenv.cfg`

### Compatibility assessment

**NOT YET VERIFIED**

There is no pinned-environment rerun in the repository. In particular:

- No Python 3.13.9 interpreter is currently installed.
- scikit-learn 1.7.2 has not been matched to the existing frozen results.
- A small Bayesian-Ridge compatibility fixture has been run for scikit-learn 1.5.1 and 1.9.1, but not 1.7.2.
- The repository's feature-support stability pre-registration acknowledges the 1.5.1/1.7.2/1.9.1 mismatch and calls 1.7.2 a freeze gate.

Relevant:

- `experiments/research_protocols/feature_support_stability_preregistration.md`, lines 558–577
- `experiments/proposals/RUBIN_STUDY2_METHODOLOGY_AUDIT.md`
- `experiments/proposals/RUBIN_STUDY2_REVIEW_DRAFT.md`

### Required rerun plan

No experiment is to be run from this audit. The following is the exact proposed execution plan.

#### 1. Install and freeze the interpreter

```sh
pyenv install 3.13.9
pyenv local 3.13.9
python3.13 -m venv /tmp/ai-data-analyst-nfcp-pinned
source /tmp/ai-data-analyst-nfcp-pinned/bin/activate
python -m pip install --upgrade pip
python -m pip install -r experiments/requirements.txt
python - <<'PY'
import sys, numpy, pandas, sklearn, scipy, statsmodels
print(sys.version)
print("numpy", numpy.__version__)
print("pandas", pandas.__version__)
print("scikit-learn", sklearn.__version__)
print("scipy", scipy.__version__)
print("statsmodels", statsmodels.__version__)
PY
```

The environment check must require exact versions:

- Python 3.13.9
- NumPy 2.3.5
- pandas 2.3.3
- scikit-learn 1.7.2
- SciPy 1.16.3
- statsmodels 0.14.5
- tabulate 0.9.0
- matplotlib 3.11.2

The proposed rerun should save new, unique output directories. Do not overwrite:

- `experiments/results/paper_run_2026-10-11/`
- `experiments/results/phase4_complete_20261103T1345/`
- `experiments/results/rubin_coverage_full_v4/`

#### 2. Canonical synthetic target benchmark

The 12-trial canonical benchmark entry point is `experiments/imputation_research_benchmark.py`.

Configuration:

- Seed: 42
- Trials: 12
- Datasets: diabetes, wine, breast_cancer, iris
- Mechanisms: MCAR, MAR, MNAR
- Missingness rates: 10%, 20%, 30%
- MICE/default imputation draws: 20
- Storage: a fresh output directory because `imputation_research_benchmark.py` writes outside or through the common run-directory helper

Relevant source:

- `experiments/imputation_research_benchmark.py`
- `experiments/benchmark_config.py`
- `ml-service/app/services/imputation_config.py`
- `experiments/README.md`

Proposed command from repository root:

```sh
PYTHONPATH=ml-service python experiments/imputation_research_benchmark.py
```

The script internally defines `SEED=42`, `N_TRIALS=12`, `RATES=(0.10, 0.20, 0.30)`, `MECHANISMS=(MCAR,MAR,MNAR)`, and `N_IMPUTATIONS=20`.

#### 3. Target-only 10-trial diagnostic benchmark

The separate target-only benchmark is `experiments/imputation_benchmark.py`. It is not identical to the canonical 12-trial research benchmark.

Configuration:

- Seed: 42
- Trials: 10
- Datasets: diabetes, wine, breast_cancer
- Mechanisms: MCAR, MAR, MNAR
- Missingness rates: 10%, 20%, 30%
- Multiple NFCP draws: 5 in this implementation

Relevant source:

- `experiments/imputation_benchmark.py`
- `experiments/benchmark_config.py`
- `experiments/README.md`, lines 438–455

Proposed command:

```sh
PYTHONPATH=ml-service python experiments/imputation_benchmark.py \
  --seed 42 \
  --trials 10 \
  --mask-rates 0.1 0.2 0.3 \
  --mechanisms mcar mar mnar \
  --datasets diabetes wine breast_cancer \
  --output-dir /tmp/nfcp-pinned-target-only
```

This command should use a fresh explicit output directory. The historical 10-trial record in `experiments/results/imputation_benchmark_*` additionally used 40% and MAR/MNAR only in one run; that is not the canonical proposed rerun above.

#### 4. Final real-dataset Protocol A/B rerun

Relevant command:

```sh
PYTHONPATH=ml-service python experiments/run_real_datasets.py \
  --protocol both \
  --repeats 12 \
  --seed 42 \
  --max-rows 5000 \
  --out /tmp/nfcp-pinned-real-datasets
```

Configuration from `experiments/run_real_datasets.py` and `experiments/results/phase4_complete_20261103T1345/final_results/run_config.json`:

- Protocol A: MCAR/MAR/MNAR at 10%, 20%, 30%
- 12 repeats/trials
- Seed 42
- Maximum rows 5,000
- 15 registry datasets requested
- NFCP multiple imputations: 20
- Methods: mean, median, KNN-5, deterministic single iterative, MICE multiple
- Protocol B: five folds and two repeats per eligible natural-missing dataset

The run creates a new directory and refuses a non-empty explicit output directory.

#### 5. Coverage rerun

The coverage rerun is a distinct, pre-registration-mandated experiment.

Relevant command pattern:

```sh
PYTHONPATH=ml-service python experiments/rubin_coverage_benchmark.py \
  --tag pinned_3139_sklearn172 \
  --seeds 100 \
  --n-jobs 4
```

Configuration:

- 10 eligible datasets
- Trials 0–99, master seed 42
- Missing rates 10%, 30%, 50%
- MCAR, MAR, MNAR
- Mean and OLS-slope estimands
- m=5 and m=20
- Median, KNN, improper MICE, proper MICE
- MNAR delta grid -1.0, -0.5, 0.0, 0.5, 1.0

This is a proposed rerun only. It was not executed by this audit.

## C. Table III discrepancy investigation

### 4.080 source

**VERIFIED**

Exact value: `4.080412373437836`

Source:

- `experiments/results/imputation_benchmark_summary.csv`
- Dataset `breast_cancer`
- Mechanism `mar`
- Mask rate `0.3`
- Method `mean`
- `n_trials=10`
- Mean realized missing rate `0.3072056239015817`
- Standard deviation `0.13307792835504714`

The exact raw-trial source is:

- `experiments/results/imputation_benchmark_raw.csv`
- all `breast_cancer/mar/mask_rate=0.3/trial=0..9/mean` rows

Generating implementation:

- `experiments/imputation_benchmark.py`
- `_standardize_numeric_input()`
- `reconstruction_metrics()`
- CLI default `DEFAULT_TRIALS=10`
- CLI default `DEFAULT_MASK_RATES=(0.10,0.20,0.30)`
- Historical report/run also documents a 40% rate in one old configuration

In this implementation, target truth is retained in raw units, model input is standardized, predictions are converted back by:

`estimate_raw = estimate_standardized * target_scale + target_mean`

Then RMSE is calculated in raw target units:

`rmse = sqrt(mean((predicted_raw - truth_raw)^2))`

This exact repository value is 4.080412373437836.

### 1.49 source

**VERIFIED**

Exact value: `1.4946260267410325`

Source:

- `experiments/results/paper_run_2026-10-11/imputation/imputation_summary.csv`
- Dataset `breast_cancer`
- Mechanism `MAR`
- Method `mean`
- 12-run paper configuration
- RMSE standard deviation `0.12612894147497236`

Raw trial source:

- `experiments/results/paper_run_2026-10-11/imputation/imputation_raw.csv`
- Breast-cancer/MAR rows across trials and rates

Generating implementation:

- `experiments/imputation_research_benchmark.py`
- `N_TRIALS=12`
- `_fit_masked_scaler()`
- `record()` standardizes errors per complete-data feature standard deviation
- `truth_standardized = truth / metric_scale[column_positions]`
- `prediction_standardized = filled_raw[mask] / metric_scale[column_positions]`
- `rmse = sqrt(mean((prediction_standardized - truth_standardized)^2))`

The implementation therefore labels 1.494626 a standardized-unit RMSE.

### Dataset and preprocessing differences

**VERIFIED**

Both values use the scikit-learn bundled breast-cancer numeric table, but they use distinct implementations and protocols:

| Property | 4.080 run | 1.4946 run |
|---|---|---|
| Entry point | `experiments/imputation_benchmark.py` | `experiments/imputation_research_benchmark.py` |
| Trials | 10 | 12 |
| Rates | 10/20/30/40 in historical record | 10/20/30 in canonical paper run |
| Mechanisms | Historical local report records MAR/MNAR only for that old run | MCAR/MAR/MNAR |
| Dataset | `breast_cancer`, first 10 mean features | `breast_cancer`, first 10 mean features |
| Target | `mean radius` | Masked across feature matrix under v2, with target-specific historical records |
| MAR target/predictor | `mean texture` is MAR source in target-only benchmark | MAR base uses the first feature column in v2 |
| Scaling | Standardize model input, then return raw-target RMSE | Standardize hidden truth and prediction per full-feature metric scale |
| Aggregation | Mean of 10 trial-level RMSE values | Mean of 12 trial-level standardized RMSE values |
| Result unit | Raw target units | Standardized units |

The two should not be treated as two estimates of the same quantity.

### Which value is scientifically appropriate for Table III?

**PARTIALLY VERIFIED**

- If Table III is intended to report standardized RMSE across the feature matrix, the 12-trial standardized result `1.494626` is internally supported and should be retained if the table caption and aggregation are also rewritten to say standardized units.
- If Table III is intended to report raw target-only `mean radius` reconstruction RMSE, the `4.080412` run is not supported by the canonical 12-trial paper run and should not be paired with 12-trial text.
- The repository has no evidence that 4.080 and 1.494626 are comparable mean-RMSE results.

The exact caption correction is therefore:

- State 12 trials and
- State standardized units if using 1.4946, or
- Rebuild a raw-unit target-only table from the 12-trial target-only configuration if raw units are required.

Do not describe Table III as both raw and standardized.

### Trial-count support

**VERIFIED**

Actual records:

- Canonical paper-run environment: 12 trials.
- `experiments/results/paper_run_2026-10-11/imputation/environment_imputation.json`: `n_trials=12`.
- `experiments/imputation_research_benchmark.py`: `N_TRIALS=12`.
- Old target-only result: 10 trials.
- `experiments/imputation_benchmark.py`: `DEFAULT_TRIALS=10`.

The 10-trial caption is supported only for the separate old target-only benchmark, not by the canonical 12-trial paper-run files.

## D. Table IV exact tie/win/loss counts

### Exact numerical-equality implementation

**VERIFIED**

Pair source:

- `experiments/results/phase4_complete_20261103T1345/final_results/protocol_a_paired_comparisons.csv`

The file stores:

- `mice_value`
- `baseline_value`
- `mice_improvement`

The actual sign is positive when MICE RMSE is lower:

`mice_improvement = mice_value compared to baseline; positive in this file means MICE RMSE is lower`

Exact outcomes from the numeric-RMSE paired file:

| Baseline | Wins for MICE | Exact ties | Losses for MICE | Sum |
|---|---:|---:|---:|---:|
| Median | 1,228 | 17 | 15 | 1,260 |
| Mean | 0 | 1,260 | 0 | 1,260 |
| Single iterative | 0 | 1,260 | 0 | 1,260 |

Calculation:

```python
win  = mice_value < baseline_value
tie  = mice_value == baseline_value
loss = mice_value > baseline_value
```

Median exact counts:

- 1,228 `mice_value < baseline_value`
- 17 `mice_value == baseline_value`
- 15 `mice_value > baseline_value`
- 1,228 + 17 + 15 = 1,260

Mean exact:

- 1,260 exact ties
- No lower or higher numerical value

Single iterative exact:

- 1,260 exact ties
- No lower or higher numerical value

This exact equality behavior is consistent with the implementation's mode fallback and same imputation values for mean/iterative in these paired cells.

### 1% tolerance implementation

**VERIFIED**

The table-building code in `experiments/make_real_dataset_tables.py` uses a 1% relative threshold:

- Win: `ratio < best_ratio * 0.99`
- Tie: `ratio <= best_ratio * 1.01`
- Loss: otherwise

Relevant lines:

- `make_real_dataset_tables.py`, `_relative_rmse_tables`
- `make_real_dataset_tables.py`, effect-size tie classification
- `experiments/README.md`, Protocol A win/tie/loss rule

The 1% classification is applied to a best conventional baseline selected separately by dataset/mechanism/mask-rate cell.

Primary headline 1% counts:

| Method | Win | Tie | Loss | Sum |
|---|---:|---:|---:|---:|
| Mean | 0 | 14 | 76 | 90 |
| Single iterative | 0 | 72 | 18 | 90 |

All-dataset 1% counts:

| Method | Win | Tie | Loss | Sum |
|---|---:|---:|---:|---:|
| Mean | 0 | 19 | 86 | 105 |
| Single iterative | 0 | 85 | 20 | 105 |

Source:

- `experiments/results/real_datasets_2026-10-12_full/tables/protocol_a_win_tie_loss_vs_best_baseline.csv`
- `experiments/results/real_datasets_2026-10-12_full/tables/protocol_a_win_tie_loss_vs_best_baseline_all_datasets_supplementary.csv`

Thus, “tied with mean” in a 1% table is not an exact equality result. It means:

`project_ratio <= best_ratio * 1.01`

and also not lower than `best_ratio * 0.99`.

### Missing observations

**VERIFIED**

Pairwise comparison generation excludes rows with blank `numeric_rmse`. The denominator of 1,260 is valid for completed numeric MICE-versus-median comparisons, not 1,296.

Relevant source:

- `experiments/results/phase4_complete_20261103T1345/final_results/protocol_a_ground_truth.csv`
- `experiments/results/phase4_complete_20261103T1345/final_results/protocol_a_paired_comparisons.csv`

## E. Missing 36-observation investigation

### Exact missing conditions

**VERIFIED**

The 36 missing numeric observations are:

- Dataset: Hepatitis
- Mechanism: MAR
- Rates: 0.1, 0.2, 0.3
- Trials: 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11

Calculation:

`1 dataset × 1 mechanism × 3 rates × 12 trials = 36`

No trial in this block is valid for numeric RMSE comparison.

### Source evidence

In `protocol_a_ground_truth.csv`, Hepatitis/MAR rows report:

- `mice_multiple_NEW`
- `experiment_status=completed`
- `nfcp_applied=True`
- `numeric_rmse=blank`
- `n_numeric_evaluated=0`

Example source:

- `experiments/results/phase4_complete_20261103T1345/final_results/protocol_a_ground_truth.csv`
- Hepatitis/MAR/0.1/0 row
- Hepatitis/MAR/0.2/0 row
- Hepatitis/MAR/0.3/0 row

The same Hepatitis/MAR block retains categorical metrics:

- `categorical_accuracy`
- `categorical_error_rate`

### Why observations are absent

**VERIFIED**

Protocol A Hepatitis has only one supported numeric retained feature in this experimental run: `AGE`. Under MAR masking, the supported numeric feature is no longer available for numeric ground-truth scoring in the run as saved.

Evidence:

- `experiments/results/phase4_complete_20261103T1345/final_results/dataset_summary.csv`
- `experiments/results/phase4_complete_20261103T1345/final_results/protocol_a_ground_truth.csv`
- `experiments/run_real_datasets.py`

The paired comparison file is built only from rows with a completed numeric RMSE. Blank/zero-evaluated numeric observations are excluded. This is not a failed trial or an invalid random seed.

### Denominator justification

**VERIFIED**

The numeric median-pair denominator is justified as:

`12 completed MICE-supported datasets × 108 MICE numeric trials = 1,296 expected`

But Hepatitis/MAR contributes no valid numeric observations:

`3 rates × 12 trials = 36 absent`

Therefore:

`1,296 - 36 = 1,260`

This exactly explains the paired median denominator.

The denominator should be described as 1,260 completed numeric paired observations, not 1,296 universal observations.

The same mechanism also explains why mean and iterative paired files have 1,260 numeric observations rather than 1,296.

### Adjacent exclusions

There are two additional run-design exclusions outside this 36-numeric calculation:

- Soybean is excluded because it lacks sufficient naturally complete numeric eligibility.
- Dermatology and Mushroom have no MICE-MI Protocol A rows, because no supported numeric feature remains.

These do not replace or add the 36 Hepatitis/MAR observations.

Relevant:

- `experiments/README.md`
- `experiments/results/phase4_complete_20261103T1345/final_results/dataset_summary.csv`

## F. Coverage experiment statistical summary

### Exact files

**VERIFIED**

Primary raw archive:

- `experiments/results/rubin_coverage_full_v4/raw.csv.gz`

Other full-v4 outputs:

- `experiments/results/rubin_coverage_full_v4/raw.csv`
- `experiments/results/rubin_coverage_full_v4/coverage.csv`
- `experiments/results/rubin_coverage_full_v4/headline_coverage.csv`
- `experiments/results/rubin_coverage_full_v4/width.csv`
- `experiments/results/rubin_coverage_full_v4/bias.csv`
- `experiments/results/rubin_coverage_full_v4/failures.csv`
- `experiments/results/rubin_coverage_full_v4/sanity_summary.csv`
- `experiments/results/rubin_coverage_full_v4/no_missing_sanity.csv`
- `experiments/results/rubin_coverage_full_v4/rubin_coverage_tables.md`
- `experiments/results/rubin_coverage_full_v4/run_config.json`
- `experiments/results/rubin_coverage_full_v4/environment.json`

Exploratory post-hoc outputs:

- `experiments/results/rubin_coverage_full_v4_exploratory/coverage_summary.csv`
- `experiments/results/rubin_coverage_full_v4_exploratory/coverage_by_dataset.csv`
- `experiments/results/rubin_coverage_full_v4_exploratory/paired_method_comparison.csv`
- `experiments/results/rubin_coverage_full_v4_exploratory/undercoverage_decomposition_by_dataset.csv`
- `experiments/results/rubin_coverage_full_v4_exploratory/mnar_proper_coverage_by_delta.csv`
- `experiments/results/rubin_coverage_full_v4_exploratory/mnar_proper_union_envelopes_by_dataset.csv`
- `experiments/results/rubin_coverage_full_v4_exploratory/mnar_proper_union_coverage_by_rate_estimand.csv`
- `experiments/results/rubin_coverage_full_v4_exploratory/analysis_metadata.json`
- `experiments/results/rubin_coverage_full_v4_exploratory/README.txt`

### Raw row and interval counts

**VERIFIED**

Raw row count:

- `254,000`

Status:

- 254,000 success
- 0 failures

Finite interval count:

- 254,000 finite
- 0 invalid

Coverage:

- Covering intervals: 101,692
- Non-covering intervals: 152,308
- Overall finite-success coverage: 101,692 / 254,000 = 40.03622047244095%

Coverage in `coverage.csv` is based on the same interval endpoint truth comparison.

Nominal confidence level:

- 95%, as stored in run design and interval implementations
- MICE intervals use Barnard-Rubin pooling
- Median/KNN intervals are naive 95% single-completion intervals
- no-missing sanity intervals are complete-data 95% Student-t intervals

Relevant:

- `experiments/RUBIN_COVERAGE_PROTOCOL.md`
- `experiments/rubin_coverage_benchmark.py`
- `experiments/rubin_study/evaluation.py`
- `experiments/rubin_study/diagnostics.py`

### Breakdown by dimension

**VERIFIED**

Dataset coverage and mean width:

| Dataset | Rows | Coverage | Mean CI width |
|---|---:|---:|---:|
| adult | 25,400 | 50.5945% | 8690.8670 |
| bank-marketing | 25,400 | 22.4055% | 163.8264 |
| breast-w | 25,400 | 39.6024% | 0.300572 |
| credit-approval | 25,400 | 20.5551% | 0.251747 |
| credit-g | 25,400 | 22.5787% | 199.042714 |
| diabetes | 25,400 | 55.1142% | 0.030315 |
| heart-statlog | 25,400 | 38.2323% | 2.173055 |
| pc1 | 25,400 | 57.6260% | 0.772369 |
| telco-customer-churn | 25,400 | 45.3346% | 2.953537 |
| wine-quality-red | 25,400 | 48.3189% | 0.022422 |

The width values are not comparable across datasets when they have different natural estimand units.

Mechanism coverage:

| Mechanism | Rows | Coverage | Mean width |
|---|---:|---:|---:|
| MCAR | 36,000 | 85.5167% | 1146.6281 |
| MAR | 36,000 | 70.2333% | 1200.8049 |
| MNAR | 180,000 | 24.2944% | 797.3547 |
| no missing | 2,000 | 94.6000% | 1049.3307 |

Missing-rate coverage:

| Missing rate | Rows | Coverage | Mean width |
|---|---:|---:|---:|
| 0% sanity | 2,000 | 94.6000% | 1049.3307 |
| 10% | 84,000 | 51.1488% | 909.9034 |
| 30% | 84,000 | 36.9274% | 883.2253 |
| 50% | 84,000 | 30.7333% | 921.5315 |

Method coverage:

| Method | Rows | Coverage | Mean width |
|---|---:|---:|---:|
| Median | 42,000 | 19.9690% | 699.1010 |
| KNN | 42,000 | 30.9286% | 726.8000 |
| Improper MICE | 84,000 | 44.7786% | 952.1120 |
| Proper MICE | 84,000 | 48.5821% | 1049.5975 |
| No-missing sanity | 2,000 | 94.6000% | 1049.3307 |

Estimand coverage:

| Estimand | Rows | Coverage | Mean width |
|---|---:|---:|---:|
| mean | 127,000 | 32.5795% | 1691.3044 |
| OLS slope | 127,000 | 47.4929% | 120.7437 |

Draw count:

| m | Rows | Coverage | Mean width |
|---:|---:|---:|---:|
| 1 | 86,000 | 27.0570% | 720.7732 |
| 5 | 84,000 | 46.9345% | 1025.1248 |
| 20 | 84,000 | 46.4262% | 976.5848 |

MNAR delta coverage:

| Delta SD | Rows | Coverage | Mean width |
|---:|---:|---:|---:|
| -1.0 | 36,000 | 14.6806% | 823.6537 |
| -0.5 | 36,000 | 17.9611% | 783.6257 |
| 0.0 | 110,000 | 60.0800% | 1039.3015 |
| 0.5 | 36,000 | 28.5472% | 784.3803 |
| 1.0 | 36,000 | 37.7111% | 825.1966 |

### Exact 36,000 primary subset

**VERIFIED**

The exploratory script selects:

- method = mice_improper or mice_proper
- m = 20
- delta_sd = 0
- delta_raw = 0
- mechanism = MCAR, MAR, MNAR

Relevant source:

- `experiments/analysis_exploratory/analyze_rubin_coverage.py`
- `experiments/results/rubin_coverage_full_v4_exploratory/analysis_metadata.json`

Exact calculation:

`10 datasets × 100 trials × 3 mechanisms × 3 rates × 2 estimands × 2 MICE methods = 36,000`

Verified primary subset:

- Selected rows: 36,000
- Finite valid intervals: 36,000
- Invalid intervals: 0
- Covering: 24,773
- Non-covering: 11,227
- Coverage: 24,773 / 36,000 = 68.8138888888889%
- Mean CI width: 1,126.2206146877572 across mixed natural units

Primary method/mechanism/rate coverage:

| Method | Mechanism | 10% mean | 10% slope | 30% mean | 30% slope | 50% mean | 50% slope |
|---|---|---:|---:|---:|---:|---:|---:|
| improper | MAR | 92.2% | 89.1% | 83.4% | 77.2% | 72.1% | 65.1% |
| proper | MAR | 92.8% | 93.2% | 90.7% | 90.2% | 89.9% | 88.8% |
| improper | MCAR | 94.7% | 94.9% | 93.9% | 93.2% | 91.4% | 89.1% |
| proper | MCAR | 94.6% | 95.0% | 94.8% | 93.9% | 95.0% | 92.9% |
| improper | MNAR | 25.3% | 55.8% | 8.4% | 34.3% | 7.7% | 26.6% |
| proper | MNAR | 26.0% | 57.2% | 9.4% | 37.9% | 9.3% | 31.3% |

### Failures and exclusions

**VERIFIED**

- `failures.csv` has zero rows.
- `coverage.csv` reports zero failed runs for every 2520 summarized cell.
- `coverage.csv` reports all 2520 cells with 100 attempted and 100 successful runs.
- `sanity_summary.csv` reports 20 dataset/estimand sanity rows: 100 expected, 100 successful, zero failed.
- All 20 sanity outcomes passed the pre-specified 91–99% sanity band.

The raw run therefore has no seed replacement or excluded failed row.

### Independence and grouping

**VERIFIED**

These are not independent dataset/population observations:

- Each of 100 trials is a repeated Monte Carlo mask or resampled replicate.
- Repeated trials share the fixed dataset and mechanism/rate/method configuration.
- Each dataset contributes 100 trials.
- MICE draws are nested outputs within a completed dataset, not independent trials.
- The proper MICE method resamples rows and imputes each completed dataset.
- The improper MICE method uses repeated posterior draws.
- The headline table bootstraps whole datasets in clusters, as specified.

Therefore:

- Raw 254,000 coverage fractions overcount independent sample information if interpreted as 254,000 independent intervals.
- Per-dataset coverage with 100 trials is a valid repeated-sampling summary within that dataset.
- Cross-dataset headline coverage should use dataset-cluster bootstrap uncertainty, not ordinary replication-level binomial SE alone.

Relevant:

- `experiments/RUBIN_COVERAGE_PROTOCOL.md`
- `experiments/results/rubin_coverage_full_v4/headline_coverage.csv`
- `experiments/analysis_exploratory/analyze_rubin_coverage.py`

### Statistical interpretability and paper suitability

**PARTIALLY VERIFIED**

Statistically interpretable for repeated finite-population simulation:

- The output has 100 trials per coverage cell.
- No failures or invalid intervals remain.
- Nominal 95% coverage can be estimated per dataset/cell.
- MNAR coverage is not calibration evidence and mostly shows severe undercoverage.
- MCAR performance is close to nominal in the MICE methods.
- Proper MICE improves MAR and OLS-slope coverage at higher missing rates.
- Median/KNN are single-imputation naive intervals and must not be presented as calibrated MI intervals.

Suitability limitations:

- The exploratory folder is explicitly post-hoc and not pre-registered.
- The headline full-v4 raw run was generated under Python 3.14.5/scikit-learn 1.9.1, not Python 3.13.9/scikit-learn 1.7.2.
- The 36,000 primary subset uses m=20 and delta zero; it omits m=5 and MNAR sensitivity from that subset.
- The MNAR results reflect one implemented self-masking mechanism and five sensitivity scenarios; they do not identify MNAR validity.
- Coverage is finite-population simulation coverage, not external-population generalizability.
- All 254,000 interval rows are raw repeated observations, not independent external datasets.
- The unadjusted overall 40.0362% coverage is highly dominated by MNAR and therefore is not an appropriate headline.
- Mean widths combine different natural-unit estimands and datasets; paper tables should retain per-estimand and per-dataset summaries.
- Proper MICE implementation and Rubin pooling need the pinned 1.7.2 compatibility rerun before claiming exact reproducibility.

## G. Recommended exact paper corrections

### Priority 1

1. **Table III trial count**
   - Replace 10 trials with 12 trials for the canonical paper-run table.

2. **Table III breast-cancer value**
   - Use `1.4946260267410325` for MAR mean imputation only if the table is explicitly standardized-unit RMSE.
   - Remove or relabel the 4.080412373437836 10-trial raw-target result.

3. **Table III unit**
   - Add “standardized RMSE units” if 1.494626 is retained.
   - Do not mix raw target units and standardized units in the same table.

4. **Table IV 1,228 and tie wording**
   - Report median comparison: 1,228 wins, 17 exact ties, 15 losses.
   - Explain that exact ties are not the 1% table tie rule.
   - Define the 1% relative threshold separately.

5. **Table IV mean and iterative values**
   - State that mean and single iterative imputation have 1,260 exact ties in the saved numeric paired file.
   - Do not call these universal ties; they are the saved paired numeric observations.

### Priority 2

6. **Missing 36 observations**
   - State that the 1,260 numeric denominator excludes 36 Hepatitis/MAR numeric observations.
   - State the exact conditions: Hepatitis/MAR/10/20/30%, trials 0–11.
   - State that `n_numeric_evaluated=0` and `numeric_rmse` is blank, not a failed run.

7. **Coverage claim**
   - Do not report 254,000 as 254,000 independent intervals.
   - Report per-dataset/per-mechanism/per-rate coverage and 100 successful trials per cell.
   - If presenting the exploratory 36,000 interval subset, label it post-hoc and specify m=20/delta 0/both MICE methods.
   - Do not headline the 40.0362% mixed overall value; it is dominated by MNAR and deliberately includes median/KNN/MICE.

8. **Coverage environment**
   - State that existing v4 coverage was run under Python 3.14.5/scikit-learn 1.9.1.
   - Do not state that it was generated under Python 3.13.9/scikit-learn 1.7.2.

## H. Remaining limitations and unresolved items

1. **Pinned rerun**
   - Python 3.13.9 and scikit-learn 1.7.2 are unresolved pending a real environment installation and rerun.
   - Compatibility of exact imputation draws, RMSE values and coverage intervals remains unverified.

2. **Table III**
   - There are three layers of breast-cancer evidence:
     - 10-trial target-only raw benchmark
     - 12-trial standardized feature-matrix benchmark
     - 12-trial final real-dataset Protocol A breast-w benchmark
   - The manuscript's intended breast-cancer experiment must be identified explicitly.

3. **Table IV**
   - Exact equality and 1% tolerance are both present in repository outputs.
   - The final DOCX must state which definition is being used.

4. **36 observations**
   - The precise reason Hepatitis/MAR has no numeric RMSE is saved as `n_numeric_evaluated=0`, but no external inference should assume a specific missingness mechanism for the absent numeric feature beyond the protocol.

5. **Coverage**
   - Full-v4 raw rows contain no failures, but that does not establish implementation correctness or calibration validity.
   - The exploratory folder is post-hoc.
   - The protocol raw run and exploratory analysis have different levels of paper suitability and must remain labeled separately.
   - Exact pinned-environment coverage is not known.
