# Phase 4 real-dataset benchmark: verified analysis

Final results directory: `experiments/results/phase4_complete_20261103T1345/final_results`.

## Coverage
- Registered datasets: **15**; all 15 were loaded from locally cached registry entries.
- Protocol A: **14 datasets completed**, 1 skipped; **7344 method-by-mask rows** (7344 completed, 0 failed).
- Protocol B: **10 datasets completed**, 5 skipped by eligibility; **2880 method-by-fold rows**.
- Protocol A ran MCAR/MAR/MNAR at 10%, 20%, and 30%, with 12 repeats, seed 42, and default m=20. Each dataset/mechanism/rate/repeat mask is shared by all methods.
- Protocol B uses natural-missingness datasets and scores recovery only on artificially held-out cells that were observed in the test fold. The holdout seed and selected cells are method-independent. Naturally missing cells are not treated as ground truth.

## Dataset status

| Dataset | Protocol A | NFCP A | Protocol B | NFCP B | Rows | Numeric/Cat/Binary |
|---|---|---|---|---|---|---|
| adult | completed | evaluated_numeric_subset | completed | evaluated_numeric_subset | 5000 | 6/8/0 |
| heart-statlog | completed | evaluated_numeric_subset | skipped_no_natural_missingness | skipped | 270 | 10/0/3 |
| breast-w | completed | evaluated_numeric_subset | completed | evaluated_numeric_subset | 699 | 9/0/0 |
| hepatitis | completed | evaluated_numeric_subset | completed | evaluated_numeric_subset | 155 | 6/13/0 |
| cylinder-bands | completed | evaluated_numeric_subset | completed | evaluated_numeric_subset | 540 | 18/19/0 |
| soybean | skipped | skipped | completed | no_supported_numeric_features | 683 | 0/35/0 |
| credit-approval | completed | evaluated_numeric_subset | completed | evaluated_numeric_subset | 690 | 6/9/0 |
| dermatology | completed | no_supported_numeric_features | completed | evaluated_numeric_subset | 366 | 1/33/0 |
| mushroom | completed | no_supported_numeric_features | completed | no_supported_numeric_features | 5000 | 0/22/0 |
| credit-g | completed | evaluated_numeric_subset | skipped_no_natural_missingness | skipped | 1000 | 7/13/0 |
| bank-marketing | completed | evaluated_numeric_subset | skipped_no_natural_missingness | skipped | 5000 | 7/9/0 |
| wine-quality-red | completed | evaluated_numeric_subset | skipped_no_natural_missingness | skipped | 1599 | 11/0/0 |
| diabetes | completed | evaluated_numeric_subset | completed | evaluated_numeric_subset | 768 | 8/0/0 |
| telco-customer-churn | completed | evaluated_numeric_subset | completed | evaluated_numeric_subset | 5000 | 3/15/1 |
| pc1 | completed | evaluated_numeric_subset | skipped_no_natural_missingness | skipped | 1109 | 21/0/0 |

## Methods and metric scope

Methods are mean, median, KNN-5, single iterative imputation, and NFCP-MI (`mice_multiple_NEW`) wherever supported numeric features exist. NFCP-MI receives only supported continuous/integer numeric columns; categorical and binary columns remain outside its input. Categorical-only Soybean and Mushroom have baseline-only Protocol B results; no NFCP-MI categorical capability is claimed. Dermatology also has no Protocol A NFCP-MI row under its complete-column eligibility subset.
Protocol A reports standardized numeric RMSE, categorical/binary accuracy/error, and numeric NFCP uncertainty summaries. Protocol B reports fixed Random Forest task metrics and held-out recovery metrics. The runner does not emit MAE or Wasserstein distance. Runtime is per dataset for the combined run; per-method runtime and peak memory were not instrumented.
Masked categorical levels absent from the visible training map are counted as incorrect rather than omitted: 18116 unique Protocol A evaluation cells and 48 unique Protocol B held-out cells. Their counts are recorded per experiment, and hidden values are never used to fit the imputer.

## Descriptive paired findings

Positive paired improvement favors NFCP-MI. Protocol A differences are paired on the same dataset/mechanism/rate/trial; Protocol B differences are paired on dataset/repeat/fold. Tables are descriptive only; no superiority or population-level significance claim is made.

### Protocol A numeric RMSE
| Baseline | Mean improvement | Median | Wins/ties/losses | Pairs | Datasets |
|---|---|---|---|---|---|
| iterative_single | 0.0000 | 0.0000 | 0/1260/0 | 1260 | 12 |
| knn5 | -0.1073 | 0.0000 | 565/72/623 | 1260 | 12 |
| mean | 0.0000 | 0.0000 | 0/1260/0 | 1260 | 12 |
| median | 0.0969 | 0.0788 | 1228/17/15 | 1260 | 12 |

### Protocol B paired outcomes
| Baseline | Metric | Mean improvement | Median | Wins/ties/losses | Pairs | Datasets |
|---|---|---|---|---|---|---|
| iterative_single | accuracy | 0.0000 | 0.0000 | 0/480/0 | 480 | 8 |
| iterative_single | auc | 0.0000 | 0.0000 | 0/420/0 | 420 | 7 |
| iterative_single | heldout_binary_accuracy | 0.0000 | 0.0000 | 0/60/0 | 60 | 1 |
| iterative_single | heldout_categorical_error_rate | 0.0000 | 0.0000 | 0/360/0 | 360 | 6 |
| iterative_single | heldout_numeric_rmse | 0.0000 | 0.0000 | 0/480/0 | 480 | 8 |
| knn5 | accuracy | -0.0036 | 0.0000 | 128/190/162 | 480 | 8 |
| knn5 | auc | 0.0008 | 0.0000 | 180/65/175 | 420 | 7 |
| knn5 | heldout_binary_accuracy | 0.0000 | 0.0000 | 0/60/0 | 60 | 1 |
| knn5 | heldout_categorical_error_rate | 0.0000 | 0.0000 | 0/360/0 | 360 | 6 |
| knn5 | heldout_numeric_rmse | -0.1225 | -0.0222 | 147/60/273 | 480 | 8 |
| mean | accuracy | 0.0000 | 0.0000 | 0/480/0 | 480 | 8 |
| mean | auc | 0.0000 | 0.0000 | 0/420/0 | 420 | 7 |
| mean | heldout_binary_accuracy | 0.0000 | 0.0000 | 0/60/0 | 60 | 1 |
| mean | heldout_categorical_error_rate | 0.0000 | 0.0000 | 0/360/0 | 360 | 6 |
| mean | heldout_numeric_rmse | 0.0000 | 0.0000 | 0/480/0 | 480 | 8 |
| median | accuracy | -0.0002 | 0.0000 | 128/208/144 | 480 | 8 |
| median | auc | 0.0011 | 0.0000 | 193/64/163 | 420 | 7 |
| median | heldout_binary_accuracy | 0.0000 | 0.0000 | 0/60/0 | 60 | 1 |
| median | heldout_categorical_error_rate | 0.0000 | 0.0000 | 0/360/0 | 360 | 6 |
| median | heldout_numeric_rmse | 0.0399 | 0.0301 | 413/7/60 | 480 | 8 |

Among the observed Protocol A RMSE pairs, NFCP-MI was essentially tied with mean and single iterative imputation, had lower average error than the median baseline, and had higher average error than KNN-5. Its aggregate categorical error was slightly higher than the non-NFCP fallbacks, while binary results are produced by the same mode fallback and do not demonstrate NFCP-MI binary performance. In Protocol B, predictive and held-out results varied by baseline and dataset; see the paired CSVs instead of interpreting aggregate row means as universal ranking.

## Exclusions, failures, and limitations
- Protocol A skipped Soybean because only one predictor column met the existing naturally-complete feature eligibility rule.
- Protocol B skipped: heart-statlog, credit-g, bank-marketing, wine-quality-red, pc1; these datasets had no naturally missing predictor entries.
- Final experiment failures: **0**. The first-pass categorical encoding and comparison-reporting failures are preserved as `superseded_failures.csv` and in their original run directories; corrected final reruns succeeded.
- Binary and categorical results come from the separate existing mode fallback, not NFCP-MI. Categorical codes are only evaluation harness representations.
- A single fixed seed with 12 repeats describes repeat variability on these datasets, not population-level uncertainty. Datasets are heterogeneous and row-capped at 5,000.
- Protocol B assesses downstream Random Forest performance and recovery on observed held-out test-fold cells; it does not validate values that were naturally missing.
- No MAE/Wasserstein metrics were fabricated, and no existing pilot, failure, cache, manifest, or result directory was overwritten.

## Runtime and reproducibility
Combined wall time across per-dataset runs: **944.1 seconds (15.7 minutes)**. See `runtime_summary.csv`; peak memory was not measured.
PC1 Protocol A MCAR 10%, trial 0 was repeated with seed 42. Every method matched the saved mask and metrics within 1e-12: **True**. See `reproducibility_check.json`.

## Result artifacts

- `run_config.json`, `dataset_summary.csv`, `protocol_a_ground_truth.csv`, `protocol_b_natural_missingness.csv`
- `protocol_a_method_summary_by_*.csv`, `protocol_b_method_summary_by_dataset.csv`
- `protocol_a_paired_*.csv`, `protocol_b_paired_*.csv`
- `protocol_a_significance.csv`, `protocol_b_significance.csv` (existing per-dataset runner calculations; no added significance claim)
- `exclusions.csv`, `experiment_failures.csv`, `superseded_failures.csv`, `runtime_summary.csv`, `reproducibility_check.json`, `validation.json`
