# Missing-data imputation benchmark

Datasets: diabetes.
Targets and MAR predictors: diabetes: target `bmi`, MAR predictor `bp`.
Mechanisms: mcar; seeds start at 42; trials per condition: 1.
Configured mask rates: 10%.

Metrics are computed only on artificially masked, originally observed target values. Per-method error CIs are t-based 95% intervals over repeated masks on each fixed dataset; they do not quantify uncertainty across datasets or populations. Paired comparisons are exploratory and unadjusted. These experimental intervals are distinct from multiple-imputation uncertainty.

Runtime uses 1 unrecorded warm-up per method and 5 timed calls per trial/mask, summarized by the median. Preprocessing and evaluation are excluded from method runtime; a separate preprocessing-plus-method figure adds the shared preprocessing time. Methods use the same masked input, and method order is shuffled for each timing repetition. Runtime is descriptive and has no confidence interval. The proposed method uses five iterative posterior draws versus one deterministic iterative fit for the iterative baseline; per-fit normalization is not an equal-compute-budget comparison.

## Proposed-method comparisons

Counts below compare condition-level mean RMSEs; they are descriptive, not significance tests.

| comparison                                             |   conditions_won |   conditions_total |
|:-------------------------------------------------------|-----------------:|-------------------:|
| proposed lower mean RMSE than mean                     |                1 |                  1 |
| proposed lower mean RMSE than median                   |                1 |                  1 |
| proposed lower mean RMSE than knn_k5                   |                1 |                  1 |
| proposed lower mean RMSE than iterative_bayesian_ridge |                0 |                  1 |

## Paired method differences

Differences are proposed minus baseline (negative favors proposed). These are exploratory, unadjusted paired t-based 95% intervals over identical trial masks; they are not confirmatory significance tests.

| metric               | baseline                 |   paired_95_ci_below_zero |   paired_95_ci_above_zero |   paired_95_ci_includes_zero |   conditions |
|:---------------------|:-------------------------|--------------------------:|--------------------------:|-----------------------------:|-------------:|
| mae                  | iterative_bayesian_ridge |                         0 |                         0 |                            0 |            1 |
| mae                  | knn_k5                   |                         0 |                         0 |                            0 |            1 |
| mae                  | mean                     |                         0 |                         0 |                            0 |            1 |
| mae                  | median                   |                         0 |                         0 |                            0 |            1 |
| rmse                 | iterative_bayesian_ridge |                         0 |                         0 |                            0 |            1 |
| rmse                 | knn_k5                   |                         0 |                         0 |                            0 |            1 |
| rmse                 | mean                     |                         0 |                         0 |                            0 |            1 |
| rmse                 | median                   |                         0 |                         0 |                            0 |            1 |
| wasserstein_distance | iterative_bayesian_ridge |                         0 |                         0 |                            0 |            1 |
| wasserstein_distance | knn_k5                   |                         0 |                         0 |                            0 |            1 |
| wasserstein_distance | mean                     |                         0 |                         0 |                            0 |            1 |
| wasserstein_distance | median                   |                         0 |                         0 |                            0 |            1 |

Per-condition paired intervals: `imputation_benchmark_comparisons.csv`.

## Results by condition and method

| dataset   | mechanism   |   mask_rate | method                      |   n_trials |   mean_realized_missing_rate |   mean_rmse |   std_rmse |   rmse_ci95_low |   rmse_ci95_high |   mean_mae |   std_mae |   mae_ci95_low |   mae_ci95_high |   mean_bias |   std_bias |   bias_ci95_low |   bias_ci95_high |   mean_wasserstein_distance |   std_wasserstein_distance |   wasserstein_distance_ci95_low |   wasserstein_distance_ci95_high |   mean_runtime_seconds |   std_runtime_seconds |   median_runtime_seconds |   mean_preprocessing_and_method_runtime_seconds |   std_preprocessing_and_method_runtime_seconds |   median_preprocessing_and_method_runtime_seconds |
|:----------|:------------|------------:|:----------------------------|-----------:|-----------------------------:|------------:|-----------:|----------------:|-----------------:|-----------:|----------:|---------------:|----------------:|------------:|-----------:|----------------:|-----------------:|----------------------------:|---------------------------:|--------------------------------:|---------------------------------:|-----------------------:|----------------------:|-------------------------:|------------------------------------------------:|-----------------------------------------------:|--------------------------------------------------:|
| diabetes  | mcar        |      0.1000 | iterative_bayesian_ridge    |          1 |                       0.1290 |      0.0394 |        nan |             nan |              nan |     0.0292 |       nan |            nan |             nan |     -0.0050 |        nan |             nan |              nan |                      0.0204 |                        nan |                             nan |                              nan |                 0.0107 |                   nan |                   0.0107 |                                          0.0132 |                                            nan |                                            0.0132 |
| diabetes  | mcar        |      0.1000 | knn_k5                      |          1 |                       0.1290 |      0.0412 |        nan |             nan |              nan |     0.0310 |       nan |            nan |             nan |     -0.0060 |        nan |             nan |              nan |                      0.0163 |                        nan |                             nan |                              nan |                 0.0019 |                   nan |                   0.0019 |                                          0.0044 |                                            nan |                                            0.0044 |
| diabetes  | mcar        |      0.1000 | mean                        |          1 |                       0.1290 |      0.0495 |        nan |             nan |              nan |     0.0394 |       nan |            nan |             nan |     -0.0022 |        nan |             nan |              nan |                      0.0394 |                        nan |                             nan |                              nan |                 0.0001 |                   nan |                   0.0001 |                                          0.0025 |                                            nan |                                            0.0025 |
| diabetes  | mcar        |      0.1000 | median                      |          1 |                       0.1290 |      0.0503 |        nan |             nan |              nan |     0.0385 |       nan |            nan |             nan |     -0.0092 |        nan |             nan |              nan |                      0.0385 |                        nan |                             nan |                              nan |                 0.0001 |                   nan |                   0.0001 |                                          0.0026 |                                            nan |                                            0.0026 |
| diabetes  | mcar        |      0.1000 | proposed_iterative_multiple |          1 |                       0.1290 |      0.0400 |        nan |             nan |              nan |     0.0298 |       nan |            nan |             nan |     -0.0037 |        nan |             nan |              nan |                      0.0183 |                        nan |                             nan |                              nan |                 0.5030 |                   nan |                   0.5030 |                                          0.5054 |                                            nan |                                            0.5054 |
