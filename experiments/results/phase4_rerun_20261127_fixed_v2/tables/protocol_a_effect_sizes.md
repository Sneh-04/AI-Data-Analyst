# Protocol A Effect Sizes

Primary headline-set effect sizes from saved CSVs. Held-out recovery includes all Protocol B datasets. Percentile bootstrap intervals use 10,000 dataset-level resamples with seed 42. Categorical metrics use the harness ordinal-encoding adapter; not production behavior (production uses mode fallback); not for headline claims.

| mechanism   | vs               |   n_datasets |   median_project_minus_baseline_ratio |   bootstrap_95_ci_low |   bootstrap_95_ci_high |   datasets_project_better |   datasets_project_worse |   datasets_tied_within_1_percent |
|-------------|------------------|--------------|---------------------------------------|-----------------------|------------------------|---------------------------|--------------------------|----------------------------------|
| MAR         | mean             |           11 |                           -0.0201692  |            -0.149643  |             0.0276678  |                         6 |                        3 |                                2 |
| MAR         | median           |           11 |                           -0.130101   |            -0.206924  |            -0.0104125  |                         9 |                        2 |                                0 |
| MAR         | knn5             |           11 |                           -0.0244501  |            -0.0661128 |            -0.015835   |                         9 |                        2 |                                0 |
| MAR         | iterative_single |           11 |                            0.0276683  |             0.017625  |             0.0624976  |                         0 |                       10 |                                1 |
| MCAR        | mean             |           11 |                           -0.00579443 |            -0.248101  |             0.0745908  |                         5 |                        4 |                                2 |
| MCAR        | median           |           11 |                           -0.157745   |            -0.266031  |             0.033406   |                         8 |                        3 |                                0 |
| MCAR        | knn5             |           11 |                           -0.0297373  |            -0.0619914 |            -0.0102498  |                         9 |                        2 |                                0 |
| MCAR        | iterative_single |           11 |                            0.0330923  |             0.017463  |             0.0811254  |                         1 |                       10 |                                0 |
| MNAR        | mean             |           11 |                           -0.0481077  |            -0.104613  |            -0.0163059  |                         9 |                        0 |                                2 |
| MNAR        | median           |           11 |                           -0.0679633  |            -0.180146  |            -0.0519311  |                        10 |                        0 |                                1 |
| MNAR        | knn5             |           11 |                           -0.0292106  |            -0.0751804 |            -0.00988568 |                         8 |                        0 |                                3 |
| MNAR        | iterative_single |           11 |                           -0.015935   |            -0.0240528 |            -0.00677428 |                         7 |                        1 |                                3 |
