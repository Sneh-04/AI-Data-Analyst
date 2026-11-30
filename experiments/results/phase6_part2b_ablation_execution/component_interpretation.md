# Phase 6 Part 2B — component interpretation

## Evidence and comparison rules
This interpretation is generated from the full Phase 6 Part 2B raw ablation results and their matched paired comparisons. It uses the two historical Phase 5 outer seeds (11, 12); it is exploratory, not independent replication. Positive paired differences favor the variant for accuracy; negative differences favor the variant for RMSE. Across-grid means pool heterogeneous observed conditions only descriptively and are not estimates for a broader population.

- Raw model/config rows: 9360; configurations: 12; conditions: 390.
- Completed paired rows: 7800; all generated comparisons carry the original matched split and masks.
- MI draws are nested outputs within each dataset/seed condition. They are never counted as independent experimental replicates.

## Component findings

### BayesianRidge posterior sampling
The posterior-off configuration uses the same two-fit downstream draw protocol as the original reference, but the deterministic fits can be identical. Its paired difference therefore reflects the configured posterior-sampling change, not independent replication. The recorded draw spread is not a calibrated uncertainty interval.

| configuration | model | n matched | mean paired difference | sample SD | median | range |
|---|---|---:|---:|---:|---:|---:|
| posterior_sampling_off | logistic_regression | 360 | 0.0115947 | 0.0220968 | 0.00735294 | [-0.0769231, 0.0955882] |
| posterior_sampling_off | random_forest | 360 | 0.00317715 | 0.0304432 | 0 | [-0.0973712, 0.102564] |

### Conditional estimator
ExtraTreesRegressor was evaluated against a deterministic BayesianRidge control because ExtraTrees does not expose predictive standard deviations for posterior sampling. This is a matched estimator comparison conditional on posterior sampling being off; it is not a comparison against posterior-sampling NFCP-MI.

| task | metric | model | n | mean paired difference | sample SD | median | range |
|---|---|---|---:|---:|---:|---:|---:|
| classification | accuracy | logistic_regression | 360 | 0.000978756 | 0.0223986 | 0 | [-0.102941, 0.0740741] |
| classification | accuracy | random_forest | 360 | -0.000351329 | 0.0285637 | 0 | [-0.132353, 0.09375] |
| regression | rmse | linear_regression | 30 | -21488 | 99072.2 | -2945.51 | [-545822, 587.152] |
| regression | rmse | random_forest | 30 | -895.816 | 2261.32 | -1192.01 | [-4908.71, 3963.2] |

### Number of imputations
The 1-, 5-, and 20-draw configurations were compared with the Phase 5 two-draw reference using common condition seeds and masks. Classification accuracy shifts are small on the full observed grid relative to the across-condition spread; regression differences are dominated by a small number of extreme House Prices OLS outcomes. The draw count changes Monte Carlo averaging behavior; it does not create additional independent experimental units.

| configuration | model | n matched | mean paired difference | sample SD | median | range |
|---|---|---:|---:|---:|---:|---:|
| draw_count_1 | logistic_regression | 360 | -0.000526949 | 0.0142258 | 0 | [-0.0635838, 0.0661765] |
| draw_count_1 | random_forest | 360 | 0.000360458 | 0.0143067 | 0 | [-0.0514706, 0.0641026] |
| draw_count_20 | logistic_regression | 360 | 9.27275e-05 | 0.0125313 | -0.000165885 | [-0.0536765, 0.0641026] |
| draw_count_20 | random_forest | 360 | 0.00130293 | 0.0145511 | 0.00035965 | [-0.0525641, 0.0576923] |
| draw_count_5 | logistic_regression | 360 | 0.000154396 | 0.0105553 | 1.11022e-16 | [-0.0435897, 0.0441176] |
| draw_count_5 | random_forest | 360 | 0.00117734 | 0.0117381 | 0.000367159 | [-0.0589744, 0.0461538] |

| configuration | model | n matched | mean paired difference | sample SD | median | range |
|---|---|---:|---:|---:|---:|---:|
| draw_count_1 | linear_regression | 30 | 3.89993e+06 | 1.85691e+07 | 20.5454 | [-2.32031e+07, 7.47046e+07] |
| draw_count_1 | random_forest | 30 | -281.146 | 1312.99 | -300.215 | [-2584.77, 2664.14] |
| draw_count_20 | linear_regression | 30 | 5.33699e+06 | 2.85112e+07 | 379.938 | [-5.49644e+07, 1.08007e+08] |
| draw_count_20 | random_forest | 30 | -129.047 | 1349.53 | 124.234 | [-2408, 2440.2] |
| draw_count_5 | linear_regression | 30 | 2.89247e+06 | 2.1675e+07 | 369.56 | [-4.93459e+07, 7.88591e+07] |
| draw_count_5 | random_forest | 30 | -57.5838 | 988.752 | -263.736 | [-1573.96, 1723.1] |

### Iteration budget and update order
The single-cycle, five-iteration, and forty-iteration configurations compare the same iterative imputer family against the 20-iteration reference. Their classification accuracy differences are small and condition-dependent, not a consistent monotonic gain with more iterations. The ascending-order arm differs from randomized order only in update ordering and also has heterogeneous effects. The separate mean-imputation arm is a broad non-iterative method reference; it does not isolate a single NFCP-MI component.

| configuration | model | n matched | mean paired difference | sample SD | median | range |
|---|---|---:|---:|---:|---:|---:|
| max_iter_40 | logistic_regression | 360 | -0.000591021 | 0.0182298 | 0 | [-0.0661765, 0.0897436] |
| max_iter_40 | random_forest | 360 | 0.00248513 | 0.0212558 | 0.000243298 | [-0.0888889, 0.0769231] |
| max_iter_5 | logistic_regression | 360 | 0.00089507 | 0.0186905 | 0 | [-0.0641026, 0.0661765] |
| max_iter_5 | random_forest | 360 | 0.00145617 | 0.0233108 | 0 | [-0.102564, 0.0897436] |
| mean_noniterative_reference | logistic_regression | 360 | 0.00918774 | 0.024326 | 0.004 | [-0.102564, 0.0897436] |
| mean_noniterative_reference | random_forest | 360 | 0.00490406 | 0.0351475 | 0 | [-0.102, 0.102564] |
| order_ascending | logistic_regression | 360 | 0.000342493 | 0.0183238 | 0 | [-0.0808824, 0.0882353] |
| order_ascending | random_forest | 360 | 0.00186124 | 0.0221724 | 8.51827e-05 | [-0.0666667, 0.0769231] |
| single_cycle | logistic_regression | 360 | -0.00175272 | 0.020414 | -4.4236e-05 | [-0.102564, 0.0897436] |
| single_cycle | random_forest | 360 | 0.00219343 | 0.0222252 | 0.000616752 | [-0.0897436, 0.0769231] |

| configuration | model | n matched | mean paired difference | sample SD | median | range |
|---|---|---:|---:|---:|---:|---:|
| max_iter_40 | linear_regression | 30 | 3.21859e+07 | 1.24763e+08 | 655.995 | [-3.64647e+07, 5.66823e+08] |
| max_iter_40 | random_forest | 30 | -87.8476 | 1809.46 | -396.048 | [-3576.75, 4002.29] |
| max_iter_5 | linear_regression | 30 | 2.76685e+06 | 5.94085e+07 | 38.5394 | [-2.24242e+08, 1.65275e+08] |
| max_iter_5 | random_forest | 30 | -98.6624 | 1585.83 | -145.7 | [-2276.9, 3285.94] |
| mean_noniterative_reference | linear_regression | 30 | -2.30571e+07 | 5.91252e+07 | -706.91 | [-2.6343e+08, 10815.2] |
| mean_noniterative_reference | random_forest | 30 | -737.663 | 4656.04 | -270.107 | [-14940.2, 5955.19] |
| order_ascending | linear_regression | 30 | -1.05755e+07 | 4.56307e+07 | 264.817 | [-2.43322e+08, 1.95919e+07] |
| order_ascending | random_forest | 30 | -55.5706 | 1845.94 | -273.329 | [-3508.8, 4348.51] |
| single_cycle | linear_regression | 30 | 2.6958e+06 | 3.61924e+07 | 466.513 | [-5.59668e+07, 1.68186e+08] |
| single_cycle | random_forest | 30 | 1385.99 | 2165.13 | 920.818 | [-3078.19, 5398.26] |

## Numerical-instability conditions
A completed House Prices regression row is flagged here when Linear Regression RMSE exceeds 1,000,000 target units. This is a descriptive diagnostic threshold, not a statistical test. All flagged rows occurred under MNAR and were present in eight iterative BayesianRidge configurations (six rows per configuration); no model/config row failed to execute.

| mechanism | rate | seed | flagged configurations | max flagged RMSE | minimum flagged R2 |
|---|---:|---:|---:|---:|---:|
| MNAR | 0.1 | 12 | 8 | 1.42208e+08 | -2.98409e+06 |
| MNAR | 0.2 | 11 | 8 | 4.53674e+08 | -3.02321e+07 |
| MNAR | 0.2 | 12 | 8 | 8.82654e+07 | -1.35752e+06 |
| MNAR | 0.3 | 11 | 8 | 3.38198e+08 | -1.60717e+07 |
| MNAR | 0.3 | 12 | 8 | 6.97222e+08 | -7.31347e+07 |
| MNAR | 0.4 | 12 | 8 | 1.64311e+08 | -3.98381e+06 |

These exact condition-level rows, including method/configuration, remain in `failure_records.csv` and `raw_ablation_results.csv`. The association of these results with posterior-sampling iterative variants does not establish a unique cause; the underlying regression instability is consistent with the previously documented sensitivity of the House Prices OLS pipeline.

## Inferential limits
- No significance tests or confidence intervals are reported: each dataset/mechanism/rate/model cell has only two outer seeds, and pooling heterogeneous datasets would not create independent replications.
- The observed paired effects do not establish superiority, practical importance, or universal component causality. Component interactions and seed sensitivity remain unresolved.
- All conclusions are conditional on numeric-only predictors, the exact Phase 5 datasets, the evaluator's synthetic masks, and its downstream models.

Reproducibility metadata: `reproducibility_metadata.json` (run time 30127.6 seconds; source hashes and full configuration are recorded there).
