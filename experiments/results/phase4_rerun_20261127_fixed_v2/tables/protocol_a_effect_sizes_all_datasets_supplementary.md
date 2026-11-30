# Protocol A Effect Sizes All Datasets Supplementary

Supplementary all-dataset effect sizes from saved CSVs. Percentile bootstrap intervals use 10,000 dataset-level resamples with seed 42. Categorical metrics use the harness ordinal-encoding adapter; not production behavior (production uses mode fallback); not for headline claims.

| mechanism   | vs               |   n_datasets |   median_project_minus_baseline_ratio |   bootstrap_95_ci_low |   bootstrap_95_ci_high |   datasets_project_better |   datasets_project_worse |   datasets_tied_within_1_percent |
|-------------|------------------|--------------|---------------------------------------|-----------------------|------------------------|---------------------------|--------------------------|----------------------------------|
| MAR         | mean             |           12 |                            -0.026172  |            -0.161646  |             0.0142447  |                         7 |                        3 |                                2 |
| MAR         | median           |           12 |                            -0.14243   |            -0.25326   |            -0.0113875  |                        10 |                        2 |                                0 |
| MAR         | knn5             |           12 |                            -0.0245624 |            -0.0650848 |            -0.018626   |                        10 |                        2 |                                0 |
| MAR         | iterative_single |           12 |                             0.0253008 |             0.0157181 |             0.0516965  |                         0 |                       11 |                                1 |
| MCAR        | mean             |           12 |                            -0.0193952 |            -0.204686  |             0.0493253  |                         6 |                        4 |                                2 |
| MCAR        | median           |           12 |                            -0.118428  |            -0.227157  |             0.00723832 |                         9 |                        3 |                                0 |
| MCAR        | knn5             |           12 |                            -0.0332823 |            -0.0597672 |            -0.0114791  |                        10 |                        2 |                                0 |
| MCAR        | iterative_single |           12 |                             0.0373395 |             0.020755  |             0.0668377  |                         1 |                       11 |                                0 |
| MNAR        | mean             |           12 |                            -0.0638415 |            -0.104399  |            -0.0214341  |                        10 |                        0 |                                2 |
| MNAR        | median           |           12 |                            -0.0836304 |            -0.18988   |            -0.052133   |                        11 |                        0 |                                1 |
| MNAR        | knn5             |           12 |                            -0.0321974 |            -0.0723444 |            -0.014275   |                         9 |                        0 |                                3 |
| MNAR        | iterative_single |           12 |                            -0.01644   |            -0.0325757 |            -0.00821045 |                         8 |                        1 |                                3 |
