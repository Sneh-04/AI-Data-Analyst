# Phase 4 Part 2 — Experimental Analysis

## Execution and eligibility

- Registered datasets: 15; evaluated with at least one completed method: 14; excluded datasets: 1; failed datasets: 0.
- Scenario statuses: {'completed': 425, 'unsupported': 65, 'excluded': 35} (all 525 requested dataset × mechanism × rate × repeat keys have an explicit status).
- Method rows: 2975; completed 2955, unsupported 20, failed 0.
- Protocol A only. Protocol B was not rerun in Part 2; no natural missing value is treated as ground truth.
- The completed run used one repeat, seed 42, max_rows 5000, proper-MICE m=5, and missForest 20 trees with at most 3 iterations. NFCP-MI remains BayesianRidge, posterior sampling, max_iter=20, random order, m=20.

## Methods and feature scope

- Compared methods: mean, median, KNN-5, deterministic single iterative imputation, NFCP-MI, existing bootstrap proper MICE, and iterative mixed-type missForest.
- NFCP-MI and proper MICE operated only on continuous/integer numeric features. Binary and categorical features were separately scored with the benchmark’s fallback or missForest classifier; no category was sent to NFCP-MI.
- New MNAR self-masking variants used numeric values only. Categorical and binary columns received MCAR masks in non-MCAR scenarios. MAR used an observed numeric driver and kept that driver observed.
- Numeric RMSE is the existing benchmark’s scaled RMSE. MAE and Wasserstein distance are not implemented by this real-dataset protocol and were not reported.

## Numeric RMSE by method

| method                |   completed_rows |   unsupported_rows |   mean_numeric_rmse |   mean_runtime_seconds |
|:----------------------|-----------------:|-------------------:|--------------------:|-----------------------:|
| iterative_single      |              425 |                  0 |             3.2095  |             0.00412676 |
| knn5                  |              425 |                  0 |             3.16133 |             0.460948   |
| mean                  |              425 |                  0 |             3.2095  |             0.0015285  |
| median                |              425 |                  0 |             3.29123 |             0.00171521 |
| mice_proper_bootstrap |              415 |                 10 |             3.11547 |             2.46881    |
| missforest            |              425 |                  0 |             3.01634 |             3.15798    |
| nfcp_mi               |              415 |                 10 |             3.2095  |             0.0314955  |

## Paired NFCP-MI numeric comparisons

Pairs use the same dataset, mechanism, rate, repeat, and mask digest. Counts are descriptive only; there is one repeat per condition and no inferential or superiority claim.

| baseline              |   matched_pairs |   nfcp_lower_rmse |   ties_within_1e-12 |   nfcp_higher_rmse |   mean_delta_nfcp_minus_baseline |   median_delta_nfcp_minus_baseline |
|:----------------------|----------------:|------------------:|--------------------:|-------------------:|---------------------------------:|-----------------------------------:|
| iterative_single      |             395 |                 0 |                 395 |                  0 |                        0         |                          0         |
| knn5                  |             395 |               195 |                  14 |                186 |                        0.0481704 |                          0         |
| mean                  |             395 |                 0 |                 395 |                  0 |                        0         |                          0         |
| median                |             395 |               308 |                   0 |                 87 |                       -0.0817255 |                         -0.0934025 |
| mice_proper_bootstrap |             395 |               172 |                   0 |                223 |                        0.0940322 |                          0.0111846 |
| missforest            |             395 |               107 |                   0 |                288 |                        0.193168  |                          0.147225  |

## Dataset status and limitations

| name                 | status    |   n_rows |   n_supported_numeric_features |   n_categorical_features |   n_binary_features | reason                                                |
|:---------------------|:----------|---------:|-------------------------------:|-------------------------:|--------------------:|:------------------------------------------------------|
| heart-statlog        | completed |      270 |                             10 |                        0 |                   3 |                                                       |
| breast-w             | completed |      699 |                              8 |                        0 |                   0 |                                                       |
| hepatitis            | completed |      155 |                              1 |                        3 |                   0 |                                                       |
| cylinder-bands       | completed |      540 |                              2 |                        5 |                   0 |                                                       |
| credit-approval      | completed |      690 |                              4 |                        4 |                   0 |                                                       |
| credit-g             | completed |     1000 |                              7 |                       13 |                   0 |                                                       |
| adult                | completed |     5000 |                              6 |                        5 |                   0 |                                                       |
| bank-marketing       | completed |     5000 |                              7 |                        9 |                   0 |                                                       |
| wine-quality-red     | completed |     1599 |                             11 |                        0 |                   0 |                                                       |
| diabetes             | completed |      768 |                              3 |                        0 |                   0 |                                                       |
| telco-customer-churn | completed |     5000 |                              2 |                       15 |                   1 |                                                       |
| pc1                  | completed |     1109 |                             21 |                        0 |                   0 |                                                       |
| dermatology          | completed |      366 |                              0 |                       33 |                   0 |                                                       |
| mushroom             | completed |     5000 |                              0 |                       20 |                   0 |                                                       |
| soybean              | excluded  |      683 |                                |                          |                     | fewer than two complete nonconstant predictor columns |

- Soybean was excluded because only one predictor column met the existing naturally-complete, nonconstant feature requirement; all 35 requested scenarios are explicitly marked excluded.
- Some MAR or MNAR scenarios were unsupported where there were no supported numeric features or fewer than two numeric features for an observed MAR driver. These were not counted as imputation results.
- The run has one repeat per condition. The separate pilot replay reproduced all seven methods and mask digest within 1e-12, but does not estimate between-repeat variability.
- Natural feature missingness is handled by restricting Protocol A to naturally complete columns. This changes the feature set and limits generalizability.
- Dataset-level performance is descriptive across the selected OpenML caches. No p-values, confidence claims, or universal method ranking are asserted.
- Categorical accuracy for the NFCP-MI row reflects only its separate non-NFCP fallback, not categorical imputation by NFCP-MI.

Combined per-dataset runtime: 2589.4 seconds. Peak process memory was not instrumented; host physical memory reported by the environment is 8589934592 bytes.
