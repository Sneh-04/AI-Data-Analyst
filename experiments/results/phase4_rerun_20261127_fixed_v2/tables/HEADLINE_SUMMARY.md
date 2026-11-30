# Real-Dataset Benchmark Headline Summary


## Rules Summary


Source CSV: `rules_summary.csv`




| protocol            | dataset              | placement                             | exclusion_reason                                               | study_labels                                                          |
|---------------------|----------------------|---------------------------------------|----------------------------------------------------------------|-----------------------------------------------------------------------|
| A                   | adult                | headline                              | nan                                                            | nan                                                                   |
| A                   | bank-marketing       | headline                              | nan                                                            | nan                                                                   |
| A                   | breast-w             | headline                              | nan                                                            | nan                                                                   |
| A                   | credit-approval      | headline                              | nan                                                            | nan                                                                   |
| A                   | credit-g             | headline                              | nan                                                            | nan                                                                   |
| A                   | cylinder-bands       | headline                              | nan                                                            | marginal: 7 retained columns, 2 numeric                               |
| A                   | dermatology          | supplementary                         | only 0 retained numeric columns (<2)                           | nan                                                                   |
| A                   | diabetes             | supplementary                         | only 3 complete retained columns (<5)                          | sentinel-coded missingness (zeros treated as missing), not native NaN |
| A                   | heart-statlog        | headline                              | nan                                                            | nan                                                                   |
| A                   | hepatitis            | supplementary                         | only 4 complete retained columns (<5)                          | nan                                                                   |
| A                   | house_prices         | headline                              | nan                                                            | nan                                                                   |
| A                   | mushroom             | supplementary                         | only 0 retained numeric columns (<2)                           | nan                                                                   |
| A                   | pc1                  | headline                              | nan                                                            | nan                                                                   |
| A                   | soybean              | supplementary                         | Protocol A skipped: only 1 naturally complete feature columns. | nan                                                                   |
| A                   | telco-customer-churn | headline                              | nan                                                            | nan                                                                   |
| A                   | wine-quality-red     | headline                              | nan                                                            | nan                                                                   |
| B downstream        | adult                | headline                              | nan                                                            | negligible natural missingness                                        |
| B downstream        | heart-statlog        | supplementary                         | no saved Protocol B result available                           | negligible natural missingness                                        |
| B downstream        | breast-w             | headline                              | nan                                                            | negligible natural missingness                                        |
| B downstream        | hepatitis            | headline                              | nan                                                            | nan                                                                   |
| B downstream        | cylinder-bands       | headline                              | nan                                                            | nan                                                                   |
| B downstream        | soybean              | headline                              | nan                                                            | nan                                                                   |
| B downstream        | credit-approval      | headline                              | nan                                                            | negligible natural missingness                                        |
| B downstream        | dermatology          | headline                              | nan                                                            | negligible natural missingness                                        |
| B downstream        | mushroom             | supplementary                         | mean-imputer accuracy 1 >= 0.999 ceiling                       | nan                                                                   |
| B downstream        | credit-g             | supplementary                         | no saved Protocol B result available                           | negligible natural missingness                                        |
| B downstream        | bank-marketing       | supplementary                         | no saved Protocol B result available                           | negligible natural missingness                                        |
| B downstream        | wine-quality-red     | supplementary                         | no saved Protocol B result available                           | negligible natural missingness                                        |
| B downstream        | diabetes             | headline                              | nan                                                            | sentinel-coded missingness (zeros treated as missing), not native NaN |
| B downstream        | house_prices         | supplementary                         | mean-imputer accuracy unavailable                              | nan                                                                   |
| B downstream        | telco-customer-churn | headline                              | nan                                                            | negligible natural missingness                                        |
| B downstream        | pc1                  | supplementary                         | no saved Protocol B result available                           | negligible natural missingness                                        |
| B held-out recovery | nan                  | include all saved Protocol B datasets | nan                                                            | nan                                                                   |



## Dataset Summary


Source CSV: `dataset_summary.csv`




| name                 |   n_rows |   n_numeric |   n_categorical |   natural_missing_fraction | load_status   | protocol_a_status   | protocol_b_status              | source_dir   | study_labels                                                          |
|----------------------|----------|-------------|-----------------|----------------------------|---------------|---------------------|--------------------------------|--------------|-----------------------------------------------------------------------|
| adult                |    48842 |           6 |               8 |                     0.0095 | loaded        | completed           | completed                      | .            | negligible natural missingness                                        |
| bank-marketing       |    45211 |           7 |               9 |                     0      | loaded        | completed           | skipped_no_natural_missingness | .            | negligible natural missingness                                        |
| breast-w             |      699 |           9 |               0 |                     0.0025 | loaded        | completed           | completed                      | .            | negligible natural missingness                                        |
| credit-approval      |      690 |           6 |               9 |                     0.0065 | loaded        | completed           | completed                      | .            | negligible natural missingness                                        |
| credit-g             |     1000 |           7 |              13 |                     0      | loaded        | completed           | skipped_no_natural_missingness | .            | negligible natural missingness                                        |
| cylinder-bands       |      540 |          18 |              19 |                     0.05   | loaded        | completed           | completed                      | .            | nan                                                                   |
| dermatology          |      366 |           1 |              33 |                     0.0006 | loaded        | completed           | completed                      | .            | negligible natural missingness                                        |
| diabetes             |      768 |           8 |               0 |                     0.1061 | loaded        | completed           | completed                      | .            | sentinel-coded missingness (zeros treated as missing), not native NaN |
| heart-statlog        |      270 |          13 |               0 |                     0      | loaded        | completed           | skipped_no_natural_missingness | .            | negligible natural missingness                                        |
| hepatitis            |      155 |           6 |              13 |                     0.0567 | loaded        | completed           | completed                      | .            | nan                                                                   |
| house_prices         |     1460 |          37 |              43 |                     0.0596 | loaded        | completed           | completed                      | .            | nan                                                                   |
| mushroom             |     8124 |           0 |              22 |                     0.0139 | loaded        | completed           | completed                      | .            | nan                                                                   |
| pc1                  |     1109 |          21 |               0 |                     0      | loaded        | completed           | skipped_no_natural_missingness | .            | negligible natural missingness                                        |
| soybean              |      683 |           0 |              35 |                     0.0978 | loaded        | skipped             | completed                      | .            | nan                                                                   |
| telco-customer-churn |     7043 |           4 |              15 |                     0.0008 | loaded        | completed           | completed                      | .            | negligible natural missingness                                        |
| wine-quality-red     |     1599 |          11 |               0 |                     0      | loaded        | completed           | skipped_no_natural_missingness | .            | negligible natural missingness                                        |



## Protocol A Win Tie Loss Vs Best Baseline


Source CSV: `protocol_a_win_tie_loss_vs_best_baseline.csv`




| method            |   win |   tie |   loss |
|-------------------|-------|-------|--------|
| iterative_single  |     0 |    83 |     16 |
| knn5              |     0 |    19 |     80 |
| mean              |     0 |    29 |     70 |
| median            |     0 |     6 |     93 |
| mice_multiple_NEW |    28 |    12 |     59 |



## Protocol A Effect Sizes


Source CSV: `protocol_a_effect_sizes.csv`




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



## Protocol A Dataset Level Significance


Source CSV: `protocol_a_dataset_level_significance.csv`


Categorical metrics: harness ordinal-encoding adapter; not production behavior (production uses mode fallback); not for headline claims.


| metric                 | mechanism   | vs               |   n_datasets | low_power_n_lt_10   |   mean_loss_diff |     p_value |    p_holm |   n_comparisons_in_holm_family |   min_attainable_two_sided_exact_p | can_reach_0_05_after_holm   | power_note                                                         |
|------------------------|-------------|------------------|--------------|---------------------|------------------|-------------|-----------|--------------------------------|------------------------------------|-----------------------------|--------------------------------------------------------------------|
| numeric_rmse           | MAR         | mean             |           11 | False               |       -0.172292  | 0.174805    | 1         |                             24 |                        0.000976562 | True                        | n=11; p_min=0.000976562; Holm m=24; p_min*m=0.0234375; attainable. |
| numeric_rmse           | MAR         | median           |           11 | False               |       -0.263235  | 0.0185547   | 0.31543   |                             24 |                        0.000976562 | True                        | n=11; p_min=0.000976562; Holm m=24; p_min*m=0.0234375; attainable. |
| numeric_rmse           | MAR         | knn5             |           11 | False               |       -0.0523083 | 0.00976562  | 0.175781  |                             24 |                        0.000976562 | True                        | n=11; p_min=0.000976562; Holm m=24; p_min*m=0.0234375; attainable. |
| numeric_rmse           | MAR         | iterative_single |           11 | False               |        0.0787616 | 0.00195312  | 0.0429688 |                             24 |                        0.000976562 | True                        | n=11; p_min=0.000976562; Holm m=24; p_min*m=0.0234375; attainable. |
| numeric_rmse           | MCAR        | mean             |           11 | False               |       -0.091871  | 0.320312    | 1         |                             24 |                        0.000976562 | True                        | n=11; p_min=0.000976562; Holm m=24; p_min*m=0.0234375; attainable. |
| numeric_rmse           | MCAR        | median           |           11 | False               |       -0.1478    | 0.0673828   | 1         |                             24 |                        0.000976562 | True                        | n=11; p_min=0.000976562; Holm m=24; p_min*m=0.0234375; attainable. |
| numeric_rmse           | MCAR        | knn5             |           11 | False               |       -0.0401952 | 0.00488281  | 0.0976562 |                             24 |                        0.000976562 | True                        | n=11; p_min=0.000976562; Holm m=24; p_min*m=0.0234375; attainable. |
| numeric_rmse           | MCAR        | iterative_single |           11 | False               |        0.0285862 | 0.0244141   | 0.390625  |                             24 |                        0.000976562 | True                        | n=11; p_min=0.000976562; Holm m=24; p_min*m=0.0234375; attainable. |
| numeric_rmse           | MNAR        | mean             |           11 | False               |       -0.314176  | 0.000976562 | 0.0234375 |                             24 |                        0.000976562 | True                        | n=11; p_min=0.000976562; Holm m=24; p_min*m=0.0234375; attainable. |
| numeric_rmse           | MNAR        | median           |           11 | False               |       -0.434307  | 0.000976562 | 0.0234375 |                             24 |                        0.000976562 | True                        | n=11; p_min=0.000976562; Holm m=24; p_min*m=0.0234375; attainable. |
| numeric_rmse           | MNAR        | knn5             |           11 | False               |       -0.143653  | 0.00195312  | 0.0429688 |                             24 |                        0.000976562 | True                        | n=11; p_min=0.000976562; Holm m=24; p_min*m=0.0234375; attainable. |
| numeric_rmse           | MNAR        | iterative_single |           11 | False               |       -0.117893  | 0.00488281  | 0.0976562 |                             24 |                        0.000976562 | True                        | n=11; p_min=0.000976562; Holm m=24; p_min*m=0.0234375; attainable. |
| categorical_error_rate | MAR         | mean             |            7 | True                |        0         | 1           | 1         |                             24 |                        0.015625    | False                       | n=7; p_min=0.015625; Holm m=24; p_min*m=0.375; cannot reach 0.05.  |
| categorical_error_rate | MAR         | median           |            7 | True                |        0         | 1           | 1         |                             24 |                        0.015625    | False                       | n=7; p_min=0.015625; Holm m=24; p_min*m=0.375; cannot reach 0.05.  |
| categorical_error_rate | MAR         | knn5             |            7 | True                |        0         | 1           | 1         |                             24 |                        0.015625    | False                       | n=7; p_min=0.015625; Holm m=24; p_min*m=0.375; cannot reach 0.05.  |
| categorical_error_rate | MAR         | iterative_single |            7 | True                |        0         | 1           | 1         |                             24 |                        0.015625    | False                       | n=7; p_min=0.015625; Holm m=24; p_min*m=0.375; cannot reach 0.05.  |
| categorical_error_rate | MCAR        | mean             |            7 | True                |        0         | 1           | 1         |                             24 |                        0.015625    | False                       | n=7; p_min=0.015625; Holm m=24; p_min*m=0.375; cannot reach 0.05.  |
| categorical_error_rate | MCAR        | median           |            7 | True                |        0         | 1           | 1         |                             24 |                        0.015625    | False                       | n=7; p_min=0.015625; Holm m=24; p_min*m=0.375; cannot reach 0.05.  |
| categorical_error_rate | MCAR        | knn5             |            7 | True                |        0         | 1           | 1         |                             24 |                        0.015625    | False                       | n=7; p_min=0.015625; Holm m=24; p_min*m=0.375; cannot reach 0.05.  |
| categorical_error_rate | MCAR        | iterative_single |            7 | True                |        0         | 1           | 1         |                             24 |                        0.015625    | False                       | n=7; p_min=0.015625; Holm m=24; p_min*m=0.375; cannot reach 0.05.  |
| categorical_error_rate | MNAR        | mean             |            7 | True                |        0         | 1           | 1         |                             24 |                        0.015625    | False                       | n=7; p_min=0.015625; Holm m=24; p_min*m=0.375; cannot reach 0.05.  |
| categorical_error_rate | MNAR        | median           |            7 | True                |        0         | 1           | 1         |                             24 |                        0.015625    | False                       | n=7; p_min=0.015625; Holm m=24; p_min*m=0.375; cannot reach 0.05.  |
| categorical_error_rate | MNAR        | knn5             |            7 | True                |        0         | 1           | 1         |                             24 |                        0.015625    | False                       | n=7; p_min=0.015625; Holm m=24; p_min*m=0.375; cannot reach 0.05.  |
| categorical_error_rate | MNAR        | iterative_single |            7 | True                |        0         | 1           | 1         |                             24 |                        0.015625    | False                       | n=7; p_min=0.015625; Holm m=24; p_min*m=0.375; cannot reach 0.05.  |



## Protocol A Project Mice Uncertainty Summary


Source CSV: `protocol_a_project_mice_uncertainty_summary.csv`


Coverage target: nominal 0.90.


| mechanism   | metric                         |   n_headline_datasets |     minimum |   median |   maximum | coverage_target   |
|-------------|--------------------------------|-----------------------|-------------|----------|-----------|-------------------|
| MAR         | uncertainty_spearman_numeric   |                    11 |  0.101173   | 0.811117 |  0.945281 | nan               |
| MAR         | uncertainty_coverage90_numeric |                    11 |  0.660787   | 0.799614 |  0.904408 | nominal 0.90      |
| MCAR        | uncertainty_spearman_numeric   |                    11 |  0.106613   | 0.831041 |  0.916818 | nan               |
| MCAR        | uncertainty_coverage90_numeric |                    11 |  0.722844   | 0.872107 |  0.932442 | nominal 0.90      |
| MNAR        | uncertainty_spearman_numeric   |                    11 | -0.00491464 | 0.828063 |  0.904778 | nan               |
| MNAR        | uncertainty_coverage90_numeric |                    11 |  0.376052   | 0.488733 |  0.65457  | nominal 0.90      |



## Protocol A Project Mice Uncertainty


Source CSV: `protocol_a_project_mice_uncertainty.csv`


Coverage target: nominal 0.90.


| dataset              | mechanism   |   uncertainty_spearman_numeric |   uncertainty_coverage90_numeric | coverage_nominal_target   |
|----------------------|-------------|--------------------------------|----------------------------------|---------------------------|
| adult                | MAR         |                     0.945281   |                         0.8533   | nominal 0.90              |
| adult                | MCAR        |                     0.91591    |                         0.891694 | nominal 0.90              |
| adult                | MNAR        |                     0.844346   |                         0.562833 | nominal 0.90              |
| bank-marketing       | MAR         |                     0.913229   |                         0.884432 | nominal 0.90              |
| bank-marketing       | MCAR        |                     0.906498   |                         0.888977 | nominal 0.90              |
| bank-marketing       | MNAR        |                     0.904778   |                         0.434637 | nominal 0.90              |
| breast-w             | MAR         |                     0.380298   |                         0.660787 | nominal 0.90              |
| breast-w             | MCAR        |                     0.483923   |                         0.807642 | nominal 0.90              |
| breast-w             | MNAR        |                     0.288716   |                         0.376052 | nominal 0.90              |
| credit-approval      | MAR         |                     0.780078   |                         0.774601 | nominal 0.90              |
| credit-approval      | MCAR        |                     0.723048   |                         0.872107 | nominal 0.90              |
| credit-approval      | MNAR        |                     0.660648   |                         0.400702 | nominal 0.90              |
| credit-g             | MAR         |                     0.852475   |                         0.799614 | nominal 0.90              |
| credit-g             | MCAR        |                     0.852735   |                         0.785854 | nominal 0.90              |
| credit-g             | MNAR        |                     0.84303    |                         0.424502 | nominal 0.90              |
| cylinder-bands       | MAR         |                     0.75983    |                         0.839626 | nominal 0.90              |
| cylinder-bands       | MCAR        |                     0.764254   |                         0.848383 | nominal 0.90              |
| cylinder-bands       | MNAR        |                     0.736121   |                         0.462324 | nominal 0.90              |
| heart-statlog        | MAR         |                     0.786822   |                         0.677136 | nominal 0.90              |
| heart-statlog        | MCAR        |                     0.8066     |                         0.722844 | nominal 0.90              |
| heart-statlog        | MNAR        |                     0.827474   |                         0.488733 | nominal 0.90              |
| house_prices         | MAR         |                     0.929302   |                         0.843588 | nominal 0.90              |
| house_prices         | MCAR        |                     0.916818   |                         0.874924 | nominal 0.90              |
| house_prices         | MNAR        |                     0.872326   |                         0.602102 | nominal 0.90              |
| pc1                  | MAR         |                     0.811117   |                         0.796072 | nominal 0.90              |
| pc1                  | MCAR        |                     0.831041   |                         0.932442 | nominal 0.90              |
| pc1                  | MNAR        |                     0.828063   |                         0.65457  | nominal 0.90              |
| telco-customer-churn | MAR         |                     0.101173   |                         0.773205 | nominal 0.90              |
| telco-customer-churn | MCAR        |                     0.106613   |                         0.77769  | nominal 0.90              |
| telco-customer-churn | MNAR        |                    -0.00491464 |                         0.531668 | nominal 0.90              |
| wine-quality-red     | MAR         |                     0.874664   |                         0.904408 | nominal 0.90              |
| wine-quality-red     | MCAR        |                     0.879128   |                         0.906118 | nominal 0.90              |
| wine-quality-red     | MNAR        |                     0.866232   |                         0.54721  | nominal 0.90              |



## Protocol B Downstream Headline


Source CSV: `protocol_b_downstream_headline.csv`


Note: Datasets with <1% natural missingness (negligible natural missingness): adult, bank-marketing, breast-w, credit-approval, credit-g, dermatology, heart-statlog, pc1, telco-customer-churn, wine-quality-red.
Categorical metrics: harness ordinal-encoding adapter; not production behavior (production uses mode fallback); not for headline claims.


| dataset              | task_type      | method            |   accuracy |        auc |   rmse |   heldout_numeric_rmse |   heldout_categorical_accuracy |   heldout_categorical_error_rate | study_labels                                                          |   exclusion_reason |
|----------------------|----------------|-------------------|------------|------------|--------|------------------------|--------------------------------|----------------------------------|-----------------------------------------------------------------------|--------------------|
| adult                | classification | iterative_single  |   0.850417 |   0.902613 |    nan |               1.0217   |                       0.561678 |                         0.438322 | negligible natural missingness                                        |                nan |
| adult                | classification | knn5              |   0.850417 |   0.902613 |    nan |               1.07419  |                       0.561678 |                         0.438322 | negligible natural missingness                                        |                nan |
| adult                | classification | mean              |   0.850417 |   0.902613 |    nan |               1.0217   |                       0.561678 |                         0.438322 | negligible natural missingness                                        |                nan |
| adult                | classification | median            |   0.850417 |   0.902613 |    nan |               1.02991  |                       0.561678 |                         0.438322 | negligible natural missingness                                        |                nan |
| adult                | classification | mice_multiple_NEW |   0.850417 |   0.902613 |    nan |               1.0217   |                       0.561678 |                         0.438322 | negligible natural missingness                                        |                nan |
| breast-w             | classification | iterative_single  |   0.966985 |   0.990848 |    nan |               0.979313 |                     nan        |                       nan        | negligible natural missingness                                        |                nan |
| breast-w             | classification | knn5              |   0.966749 |   0.990662 |    nan |               0.670687 |                     nan        |                       nan        | negligible natural missingness                                        |                nan |
| breast-w             | classification | mean              |   0.964483 |   0.99118  |    nan |               1.01392  |                     nan        |                       nan        | negligible natural missingness                                        |                nan |
| breast-w             | classification | median            |   0.964242 |   0.990942 |    nan |               1.15183  |                     nan        |                       nan        | negligible natural missingness                                        |                nan |
| breast-w             | classification | mice_multiple_NEW |   0.965199 |   0.991222 |    nan |               0.98718  |                     nan        |                       nan        | negligible natural missingness                                        |                nan |
| credit-approval      | classification | iterative_single  |   0.873913 |   0.933393 |    nan |               0.920887 |                       0.616479 |                         0.383521 | negligible natural missingness                                        |                nan |
| credit-approval      | classification | knn5              |   0.873792 |   0.9353   |    nan |               0.931564 |                       0.616479 |                         0.383521 | negligible natural missingness                                        |                nan |
| credit-approval      | classification | mean              |   0.874638 |   0.934267 |    nan |               0.938308 |                       0.616479 |                         0.383521 | negligible natural missingness                                        |                nan |
| credit-approval      | classification | median            |   0.874396 |   0.93357  |    nan |               0.983962 |                       0.616479 |                         0.383521 | negligible natural missingness                                        |                nan |
| credit-approval      | classification | mice_multiple_NEW |   0.877295 |   0.934988 |    nan |               0.937456 |                       0.616479 |                         0.383521 | negligible natural missingness                                        |                nan |
| cylinder-bands       | classification | iterative_single  |   0.805247 |   0.893073 |    nan |               0.891771 |                       0.66731  |                         0.33269  | nan                                                                   |                nan |
| cylinder-bands       | classification | knn5              |   0.800926 |   0.882198 |    nan |               0.970654 |                       0.66731  |                         0.33269  | nan                                                                   |                nan |
| cylinder-bands       | classification | mean              |   0.807253 |   0.892885 |    nan |               0.997852 |                       0.66731  |                         0.33269  | nan                                                                   |                nan |
| cylinder-bands       | classification | median            |   0.800154 |   0.890871 |    nan |               1.03328  |                       0.66731  |                         0.33269  | nan                                                                   |                nan |
| cylinder-bands       | classification | mice_multiple_NEW |   0.807253 |   0.891057 |    nan |               0.930841 |                       0.66731  |                         0.33269  | nan                                                                   |                nan |
| dermatology          | classification | iterative_single  |   0.974022 | nan        |    nan |               1.02083  |                       0.687001 |                         0.312999 | negligible natural missingness                                        |                nan |
| dermatology          | classification | knn5              |   0.974022 | nan        |    nan |               1.02083  |                       0.687001 |                         0.312999 | negligible natural missingness                                        |                nan |
| dermatology          | classification | mean              |   0.974022 | nan        |    nan |               1.02083  |                       0.687001 |                         0.312999 | negligible natural missingness                                        |                nan |
| dermatology          | classification | median            |   0.974479 | nan        |    nan |               1.02554  |                       0.687001 |                         0.312999 | negligible natural missingness                                        |                nan |
| dermatology          | classification | mice_multiple_NEW |   0.974022 | nan        |    nan |               1.02083  |                       0.687001 |                         0.312999 | negligible natural missingness                                        |                nan |
| diabetes             | classification | iterative_single  |   0.754006 |   0.825462 |    nan |               0.921888 |                     nan        |                       nan        | sentinel-coded missingness (zeros treated as missing), not native NaN |                nan |
| diabetes             | classification | knn5              |   0.75586  |   0.825644 |    nan |               0.94891  |                     nan        |                       nan        | sentinel-coded missingness (zeros treated as missing), not native NaN |                nan |
| diabetes             | classification | mean              |   0.758452 |   0.826299 |    nan |               0.998897 |                     nan        |                       nan        | sentinel-coded missingness (zeros treated as missing), not native NaN |                nan |
| diabetes             | classification | median            |   0.762153 |   0.827482 |    nan |               1.02169  |                     nan        |                       nan        | sentinel-coded missingness (zeros treated as missing), not native NaN |                nan |
| diabetes             | classification | mice_multiple_NEW |   0.75933  |   0.829216 |    nan |               0.931973 |                     nan        |                       nan        | sentinel-coded missingness (zeros treated as missing), not native NaN |                nan |
| hepatitis            | classification | iterative_single  |   0.845161 |   0.872135 |    nan |               0.941647 |                       0.718156 |                         0.281844 | nan                                                                   |                nan |
| hepatitis            | classification | knn5              |   0.871505 |   0.882536 |    nan |               1.027    |                       0.718156 |                         0.281844 | nan                                                                   |                nan |
| hepatitis            | classification | mean              |   0.836022 |   0.877462 |    nan |               1.00266  |                       0.718156 |                         0.281844 | nan                                                                   |                nan |
| hepatitis            | classification | median            |   0.840323 |   0.871724 |    nan |               1.03284  |                       0.718156 |                         0.281844 | nan                                                                   |                nan |
| hepatitis            | classification | mice_multiple_NEW |   0.847312 |   0.877286 |    nan |               0.984297 |                       0.718156 |                         0.281844 | nan                                                                   |                nan |
| soybean              | classification | iterative_single  |   0.933135 | nan        |    nan |             nan        |                       0.696827 |                         0.303173 | nan                                                                   |                nan |
| soybean              | classification | knn5              |   0.933135 | nan        |    nan |             nan        |                       0.696827 |                         0.303173 | nan                                                                   |                nan |
| soybean              | classification | mean              |   0.933135 | nan        |    nan |             nan        |                       0.696827 |                         0.303173 | nan                                                                   |                nan |
| soybean              | classification | median            |   0.933135 | nan        |    nan |             nan        |                       0.696827 |                         0.303173 | nan                                                                   |                nan |
| telco-customer-churn | classification | iterative_single  |   0.793133 |   0.828404 |    nan |               0.855463 |                       0.506058 |                         0.493942 | negligible natural missingness                                        |                nan |
| telco-customer-churn | classification | knn5              |   0.793833 |   0.828444 |    nan |               0.363286 |                       0.506058 |                         0.493942 | negligible natural missingness                                        |                nan |
| telco-customer-churn | classification | mean              |   0.7931   |   0.82819  |    nan |               1.00446  |                       0.506058 |                         0.493942 | negligible natural missingness                                        |                nan |
| telco-customer-churn | classification | median            |   0.793583 |   0.828249 |    nan |               1.04145  |                       0.506058 |                         0.493942 | negligible natural missingness                                        |                nan |
| telco-customer-churn | classification | mice_multiple_NEW |   0.79325  |   0.828018 |    nan |               0.853032 |                       0.506058 |                         0.493942 | negligible natural missingness                                        |                nan |



## Protocol B Heldout Recovery All


Source CSV: `protocol_b_heldout_recovery_all.csv`


Note: Datasets with <1% natural missingness (negligible natural missingness): adult, bank-marketing, breast-w, credit-approval, credit-g, dermatology, heart-statlog, pc1, telco-customer-churn, wine-quality-red.
Categorical metrics: harness ordinal-encoding adapter; not production behavior (production uses mode fallback); not for headline claims.


| dataset              | task_type      | method            |   accuracy |        auc |    rmse |   heldout_numeric_rmse |   heldout_categorical_accuracy |   heldout_categorical_error_rate | study_labels                                                          |   exclusion_reason |
|----------------------|----------------|-------------------|------------|------------|---------|------------------------|--------------------------------|----------------------------------|-----------------------------------------------------------------------|--------------------|
| adult                | classification | iterative_single  |   0.850417 |   0.902613 |   nan   |               1.0217   |                       0.561678 |                         0.438322 | negligible natural missingness                                        |                nan |
| adult                | classification | knn5              |   0.850417 |   0.902613 |   nan   |               1.07419  |                       0.561678 |                         0.438322 | negligible natural missingness                                        |                nan |
| adult                | classification | mean              |   0.850417 |   0.902613 |   nan   |               1.0217   |                       0.561678 |                         0.438322 | negligible natural missingness                                        |                nan |
| adult                | classification | median            |   0.850417 |   0.902613 |   nan   |               1.02991  |                       0.561678 |                         0.438322 | negligible natural missingness                                        |                nan |
| adult                | classification | mice_multiple_NEW |   0.850417 |   0.902613 |   nan   |               1.0217   |                       0.561678 |                         0.438322 | negligible natural missingness                                        |                nan |
| breast-w             | classification | iterative_single  |   0.966985 |   0.990848 |   nan   |               0.979313 |                     nan        |                       nan        | negligible natural missingness                                        |                nan |
| breast-w             | classification | knn5              |   0.966749 |   0.990662 |   nan   |               0.670687 |                     nan        |                       nan        | negligible natural missingness                                        |                nan |
| breast-w             | classification | mean              |   0.964483 |   0.99118  |   nan   |               1.01392  |                     nan        |                       nan        | negligible natural missingness                                        |                nan |
| breast-w             | classification | median            |   0.964242 |   0.990942 |   nan   |               1.15183  |                     nan        |                       nan        | negligible natural missingness                                        |                nan |
| breast-w             | classification | mice_multiple_NEW |   0.965199 |   0.991222 |   nan   |               0.98718  |                     nan        |                       nan        | negligible natural missingness                                        |                nan |
| credit-approval      | classification | iterative_single  |   0.873913 |   0.933393 |   nan   |               0.920887 |                       0.616479 |                         0.383521 | negligible natural missingness                                        |                nan |
| credit-approval      | classification | knn5              |   0.873792 |   0.9353   |   nan   |               0.931564 |                       0.616479 |                         0.383521 | negligible natural missingness                                        |                nan |
| credit-approval      | classification | mean              |   0.874638 |   0.934267 |   nan   |               0.938308 |                       0.616479 |                         0.383521 | negligible natural missingness                                        |                nan |
| credit-approval      | classification | median            |   0.874396 |   0.93357  |   nan   |               0.983962 |                       0.616479 |                         0.383521 | negligible natural missingness                                        |                nan |
| credit-approval      | classification | mice_multiple_NEW |   0.877295 |   0.934988 |   nan   |               0.937456 |                       0.616479 |                         0.383521 | negligible natural missingness                                        |                nan |
| cylinder-bands       | classification | iterative_single  |   0.805247 |   0.893073 |   nan   |               0.891771 |                       0.66731  |                         0.33269  | nan                                                                   |                nan |
| cylinder-bands       | classification | knn5              |   0.800926 |   0.882198 |   nan   |               0.970654 |                       0.66731  |                         0.33269  | nan                                                                   |                nan |
| cylinder-bands       | classification | mean              |   0.807253 |   0.892885 |   nan   |               0.997852 |                       0.66731  |                         0.33269  | nan                                                                   |                nan |
| cylinder-bands       | classification | median            |   0.800154 |   0.890871 |   nan   |               1.03328  |                       0.66731  |                         0.33269  | nan                                                                   |                nan |
| cylinder-bands       | classification | mice_multiple_NEW |   0.807253 |   0.891057 |   nan   |               0.930841 |                       0.66731  |                         0.33269  | nan                                                                   |                nan |
| dermatology          | classification | iterative_single  |   0.974022 | nan        |   nan   |               1.02083  |                       0.687001 |                         0.312999 | negligible natural missingness                                        |                nan |
| dermatology          | classification | knn5              |   0.974022 | nan        |   nan   |               1.02083  |                       0.687001 |                         0.312999 | negligible natural missingness                                        |                nan |
| dermatology          | classification | mean              |   0.974022 | nan        |   nan   |               1.02083  |                       0.687001 |                         0.312999 | negligible natural missingness                                        |                nan |
| dermatology          | classification | median            |   0.974479 | nan        |   nan   |               1.02554  |                       0.687001 |                         0.312999 | negligible natural missingness                                        |                nan |
| dermatology          | classification | mice_multiple_NEW |   0.974022 | nan        |   nan   |               1.02083  |                       0.687001 |                         0.312999 | negligible natural missingness                                        |                nan |
| diabetes             | classification | iterative_single  |   0.754006 |   0.825462 |   nan   |               0.921888 |                     nan        |                       nan        | sentinel-coded missingness (zeros treated as missing), not native NaN |                nan |
| diabetes             | classification | knn5              |   0.75586  |   0.825644 |   nan   |               0.94891  |                     nan        |                       nan        | sentinel-coded missingness (zeros treated as missing), not native NaN |                nan |
| diabetes             | classification | mean              |   0.758452 |   0.826299 |   nan   |               0.998897 |                     nan        |                       nan        | sentinel-coded missingness (zeros treated as missing), not native NaN |                nan |
| diabetes             | classification | median            |   0.762153 |   0.827482 |   nan   |               1.02169  |                     nan        |                       nan        | sentinel-coded missingness (zeros treated as missing), not native NaN |                nan |
| diabetes             | classification | mice_multiple_NEW |   0.75933  |   0.829216 |   nan   |               0.931973 |                     nan        |                       nan        | sentinel-coded missingness (zeros treated as missing), not native NaN |                nan |
| hepatitis            | classification | iterative_single  |   0.845161 |   0.872135 |   nan   |               0.941647 |                       0.718156 |                         0.281844 | nan                                                                   |                nan |
| hepatitis            | classification | knn5              |   0.871505 |   0.882536 |   nan   |               1.027    |                       0.718156 |                         0.281844 | nan                                                                   |                nan |
| hepatitis            | classification | mean              |   0.836022 |   0.877462 |   nan   |               1.00266  |                       0.718156 |                         0.281844 | nan                                                                   |                nan |
| hepatitis            | classification | median            |   0.840323 |   0.871724 |   nan   |               1.03284  |                       0.718156 |                         0.281844 | nan                                                                   |                nan |
| hepatitis            | classification | mice_multiple_NEW |   0.847312 |   0.877286 |   nan   |               0.984297 |                       0.718156 |                         0.281844 | nan                                                                   |                nan |
| house_prices         | regression     | iterative_single  | nan        | nan        | 29726.5 |               1.04162  |                       0.728284 |                         0.271716 | nan                                                                   |                nan |
| house_prices         | regression     | knn5              | nan        | nan        | 29675.9 |               0.886613 |                       0.728284 |                         0.271716 | nan                                                                   |                nan |
| house_prices         | regression     | mean              | nan        | nan        | 29743.3 |               1.05715  |                       0.728284 |                         0.271716 | nan                                                                   |                nan |
| house_prices         | regression     | median            | nan        | nan        | 29834.2 |               1.08783  |                       0.728284 |                         0.271716 | nan                                                                   |                nan |
| house_prices         | regression     | mice_multiple_NEW | nan        | nan        | 29719.8 |               1.04498  |                       0.728284 |                         0.271716 | nan                                                                   |                nan |
| mushroom             | classification | iterative_single  |   1        |   1        |   nan   |             nan        |                       0.590371 |                         0.409629 | nan                                                                   |                nan |
| mushroom             | classification | knn5              |   1        |   1        |   nan   |             nan        |                       0.590371 |                         0.409629 | nan                                                                   |                nan |
| mushroom             | classification | mean              |   1        |   1        |   nan   |             nan        |                       0.590371 |                         0.409629 | nan                                                                   |                nan |
| mushroom             | classification | median            |   1        |   1        |   nan   |             nan        |                       0.590371 |                         0.409629 | nan                                                                   |                nan |
| soybean              | classification | iterative_single  |   0.933135 | nan        |   nan   |             nan        |                       0.696827 |                         0.303173 | nan                                                                   |                nan |
| soybean              | classification | knn5              |   0.933135 | nan        |   nan   |             nan        |                       0.696827 |                         0.303173 | nan                                                                   |                nan |
| soybean              | classification | mean              |   0.933135 | nan        |   nan   |             nan        |                       0.696827 |                         0.303173 | nan                                                                   |                nan |
| soybean              | classification | median            |   0.933135 | nan        |   nan   |             nan        |                       0.696827 |                         0.303173 | nan                                                                   |                nan |
| telco-customer-churn | classification | iterative_single  |   0.793133 |   0.828404 |   nan   |               0.855463 |                       0.506058 |                         0.493942 | negligible natural missingness                                        |                nan |
| telco-customer-churn | classification | knn5              |   0.793833 |   0.828444 |   nan   |               0.363286 |                       0.506058 |                         0.493942 | negligible natural missingness                                        |                nan |
| telco-customer-churn | classification | mean              |   0.7931   |   0.82819  |   nan   |               1.00446  |                       0.506058 |                         0.493942 | negligible natural missingness                                        |                nan |
| telco-customer-churn | classification | median            |   0.793583 |   0.828249 |   nan   |               1.04145  |                       0.506058 |                         0.493942 | negligible natural missingness                                        |                nan |
| telco-customer-churn | classification | mice_multiple_NEW |   0.79325  |   0.828018 |   nan   |               0.853032 |                       0.506058 |                         0.493942 | negligible natural missingness                                        |                nan |



## Protocol B Effect Sizes


Source CSV: `protocol_b_effect_sizes.csv`


Note: Datasets with <1% natural missingness (negligible natural missingness): adult, bank-marketing, breast-w, credit-approval, credit-g, dermatology, heart-statlog, pc1, telco-customer-churn, wine-quality-red.
Categorical metrics: harness ordinal-encoding adapter; not production behavior (production uses mode fallback); not for headline claims.


| metric                         | metric_direction   | vs               |   n_datasets |   median_project_minus_baseline_metric |   bootstrap_95_ci_low |   bootstrap_95_ci_high |   datasets_project_better |   datasets_project_worse |   datasets_tied_within_1_percent |
|--------------------------------|--------------------|------------------|--------------|----------------------------------------|-----------------------|------------------------|---------------------------|--------------------------|----------------------------------|
| accuracy                       | higher             | mean             |            8 |                            0.000432999 |           0           |             0.002657   |                         1 |                        0 |                                7 |
| accuracy                       | higher             | median           |            8 |                            0.000478332 |          -0.000456621 |             0.00698925 |                         0 |                        0 |                                8 |
| accuracy                       | higher             | knn5             |            8 |                            0           |          -0.00155019  |             0.00350242 |                         0 |                        1 |                                7 |
| accuracy                       | higher             | iterative_single |            8 |                            0.00106142  |           0           |             0.00338164 |                         0 |                        0 |                                8 |
| auc                            | higher             | mean             |            7 |                            0           |          -0.000176587 |             0.00072146 |                         0 |                        0 |                                7 |
| auc                            | higher             | median           |            7 |                            0.000280077 |           0           |             0.00173396 |                         0 |                        0 |                                7 |
| auc                            | higher             | knn5             |            7 |                            0           |          -0.000426465 |             0.00357201 |                         1 |                        0 |                                6 |
| auc                            | higher             | iterative_single |            7 |                            0.000373926 |          -0.000386592 |             0.00375381 |                         0 |                        0 |                                7 |
| rmse                           | lower              | mean             |            0 |                          nan           |         nan           |           nan          |                         0 |                        0 |                                0 |
| rmse                           | lower              | median           |            0 |                          nan           |         nan           |           nan          |                         0 |                        0 |                                0 |
| rmse                           | lower              | knn5             |            0 |                          nan           |         nan           |           nan          |                         0 |                        0 |                                0 |
| rmse                           | lower              | iterative_single |            0 |                          nan           |         nan           |           nan          |                         0 |                        0 |                                0 |
| heldout_numeric_rmse           | lower              | mean             |            9 |                           -0.018363    |          -0.0670111   |             0          |                         6 |                        0 |                                3 |
| heldout_numeric_rmse           | lower              | median           |            9 |                           -0.0485395   |          -0.164653    |            -0.00821127 |                         7 |                        0 |                                2 |
| heldout_numeric_rmse           | lower              | knn5             |            9 |                            0           |          -0.0427037   |             0.316494   |                         4 |                        3 |                                2 |
| heldout_numeric_rmse           | lower              | iterative_single |            9 |                            0.00786741  |           0           |             0.0390703  |                         0 |                        4 |                                5 |
| heldout_categorical_accuracy   | higher             | mean             |            7 |                            0           |           0           |             0          |                         0 |                        0 |                                7 |
| heldout_categorical_accuracy   | higher             | median           |            7 |                            0           |           0           |             0          |                         0 |                        0 |                                7 |
| heldout_categorical_accuracy   | higher             | knn5             |            7 |                            0           |           0           |             0          |                         0 |                        0 |                                7 |
| heldout_categorical_accuracy   | higher             | iterative_single |            7 |                            0           |           0           |             0          |                         0 |                        0 |                                7 |
| heldout_categorical_error_rate | lower              | mean             |            7 |                            0           |           0           |             0          |                         0 |                        0 |                                7 |
| heldout_categorical_error_rate | lower              | median           |            7 |                            0           |           0           |             0          |                         0 |                        0 |                                7 |
| heldout_categorical_error_rate | lower              | knn5             |            7 |                            0           |           0           |             0          |                         0 |                        0 |                                7 |
| heldout_categorical_error_rate | lower              | iterative_single |            7 |                            0           |           0           |             0          |                         0 |                        0 |                                7 |



## Protocol B Dataset Level Significance


Source CSV: `protocol_b_dataset_level_significance.csv`


Note: Datasets with <1% natural missingness (negligible natural missingness): adult, bank-marketing, breast-w, credit-approval, credit-g, dermatology, heart-statlog, pc1, telco-customer-churn, wine-quality-red.
Categorical metrics: harness ordinal-encoding adapter; not production behavior (production uses mode fallback); not for headline claims.


| metric                         | vs               |   n_datasets | low_power_n_lt_10   |   mean_loss_diff |    p_value |   p_holm |   n_comparisons_in_holm_family |   min_attainable_two_sided_exact_p | can_reach_0_05_after_holm   | power_note                                                           |
|--------------------------------|------------------|--------------|---------------------|------------------|------------|----------|--------------------------------|------------------------------------|-----------------------------|----------------------------------------------------------------------|
| accuracy                       | mean             |            8 | True                |      -0.00196139 | 0.0625     | 0.5625   |                             12 |                         0.0078125  | False                       | n=8; p_min=0.0078125; Holm m=12; p_min*m=0.09375; cannot reach 0.05. |
| accuracy                       | median           |            8 | True                |      -0.00179128 | 0.296875   | 1        |                             12 |                         0.0078125  | False                       | n=8; p_min=0.0078125; Holm m=12; p_min*m=0.09375; cannot reach 0.05. |
| accuracy                       | knn5             |            8 | True                |       0.0016284  | 0.84375    | 1        |                             12 |                         0.0078125  | False                       | n=8; p_min=0.0078125; Holm m=12; p_min*m=0.09375; cannot reach 0.05. |
| accuracy                       | iterative_single |            8 | True                |      -0.001399   | 0.09375    | 0.75     |                             12 |                         0.0078125  | False                       | n=8; p_min=0.0078125; Holm m=12; p_min*m=0.09375; cannot reach 0.05. |
| heldout_numeric_rmse           | mean             |            9 | True                |      -0.0381649  | 0.015625   | 0.171875 |                             12 |                         0.00390625 | True                        | n=9; p_min=0.00390625; Holm m=12; p_min*m=0.046875; attainable.      |
| heldout_numeric_rmse           | median           |            9 | True                |      -0.0773369  | 0.00390625 | 0.046875 |                             12 |                         0.00390625 | True                        | n=9; p_min=0.00390625; Holm m=12; p_min*m=0.046875; attainable.      |
| heldout_numeric_rmse           | knn5             |            9 | True                |       0.0909505  | 0.640625   | 1        |                             12 |                         0.00390625 | True                        | n=9; p_min=0.00390625; Holm m=12; p_min*m=0.046875; attainable.      |
| heldout_numeric_rmse           | iterative_single |            9 | True                |       0.0130191  | 0.03125    | 0.3125   |                             12 |                         0.00390625 | True                        | n=9; p_min=0.00390625; Holm m=12; p_min*m=0.046875; attainable.      |
| heldout_categorical_error_rate | mean             |            7 | True                |       0          | 1          | 1        |                             12 |                         0.015625   | False                       | n=7; p_min=0.015625; Holm m=12; p_min*m=0.1875; cannot reach 0.05.   |
| heldout_categorical_error_rate | median           |            7 | True                |       0          | 1          | 1        |                             12 |                         0.015625   | False                       | n=7; p_min=0.015625; Holm m=12; p_min*m=0.1875; cannot reach 0.05.   |
| heldout_categorical_error_rate | knn5             |            7 | True                |       0          | 1          | 1        |                             12 |                         0.015625   | False                       | n=7; p_min=0.015625; Holm m=12; p_min*m=0.1875; cannot reach 0.05.   |
| heldout_categorical_error_rate | iterative_single |            7 | True                |       0          | 1          | 1        |                             12 |                         0.015625   | False                       | n=7; p_min=0.015625; Holm m=12; p_min*m=0.1875; cannot reach 0.05.   |


