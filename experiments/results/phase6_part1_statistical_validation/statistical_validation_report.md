# Phase 6 Part 1 statistical validation report

## Scope and audit status

This analysis uses the preserved Phase 5 benchmark outputs in `experiments/results/phase5_part2/downstream_evaluation_20261112T100259.626626Z/` and does not modify any historical Phase 5 file. The benchmark contains 12 classification datasets and one regression dataset, with all conditions saved under MCAR/MAR/MNAR and missingness rates 10%-50%. The retained benchmark used only two seeds (11 and 12), so the statistical work below is expressly exploratory and not confirmatory.

## Experimental design

- Datasets: adult, bank-marketing, breast-w, credit-approval, credit-g, cylinder-bands, diabetes, heart-statlog, hepatitis, house_prices, pc1, telco-customer-churn, and wine-quality-red.

- Seeds: [11, 12].

- Mechanisms: MCAR, MAR, MNAR.

- Missingness rates: 0.1, 0.2, 0.3, 0.4, 0.5.

- Paired design: every method is evaluated on the same train/test split and synthetic missingness mask within a dataset/mechanism/rate/seed.

- Analysis unit: independent dataset-seed units are treated as the experimental replication units for aggregate summaries within each mechanism-rate. Repeated draw variation from the same experimental unit is not treated as independent evidence.

- Missing data: target variables remain excluded from predictor imputation, and train-only preprocessing is preserved exactly as in the historical Phase 5 benchmark.

## Descriptive statistics

The following summary is computed over replicated dataset-seed units, not over individual rows or method draws. For classification metrics, higher values are better; for RMSE and MAE, lower values are better; and for R^2, higher values are better.

### Classification

| mechanism | rate | model | method | n | mean | sd | median | min | max |
|---|---:|---|---|---:|---:|---:|---:|---:|---:|
| MAR | 0.1 | logistic_regression | complete_data | 24 | 0.7960 | 0.10653005813842684 | 0.7983 | 0.5650 | 0.9600 |
| MAR | 0.1 | logistic_regression | iterative_single | 24 | 0.7860 | 0.10718067809483815 | 0.7807 | 0.5500 | 0.9543 |
| MAR | 0.1 | logistic_regression | knn5 | 24 | 0.7857 | 0.10377294178225797 | 0.7779 | 0.5725 | 0.9543 |
| MAR | 0.1 | logistic_regression | mean | 24 | 0.7846 | 0.10841141337883423 | 0.7903 | 0.5575 | 0.9543 |
| MAR | 0.1 | logistic_regression | median | 24 | 0.7871 | 0.10947801743499538 | 0.7895 | 0.5625 | 0.9600 |

| mechanism | rate | model | method | n | mean | sd | median | min | max |
|---|---:|---|---|---:|---:|---:|---:|---:|---:|
| MAR | 0.1 | logistic_regression | complete_data | 24 | 0.6845 | 0.19147228788132264 | 0.7172 | 0.2000 | 0.9206 |
| MAR | 0.1 | logistic_regression | iterative_single | 24 | 0.6671 | 0.18538863454252827 | 0.6968 | 0.2544 | 0.9194 |
| MAR | 0.1 | logistic_regression | knn5 | 24 | 0.6567 | 0.2014396372239181 | 0.6786 | 0.2000 | 0.9200 |
| MAR | 0.1 | logistic_regression | mean | 24 | 0.6599 | 0.200103806373811 | 0.7100 | 0.2500 | 0.9194 |
| MAR | 0.1 | logistic_regression | median | 24 | 0.6657 | 0.20580262366596355 | 0.7109 | 0.2500 | 0.9583 |

| mechanism | rate | model | method | n | mean | sd | median | min | max |
|---|---:|---|---|---:|---:|---:|---:|---:|---:|
| MAR | 0.1 | logistic_regression | complete_data | 24 | 0.6104 | 0.3054708874089795 | 0.6468 | 0.0526 | 0.9677 |
| MAR | 0.1 | logistic_regression | iterative_single | 24 | 0.5867 | 0.31692603820916815 | 0.6670 | 0.1053 | 0.9714 |
| MAR | 0.1 | logistic_regression | knn5 | 24 | 0.5800 | 0.32474636625952247 | 0.6301 | 0.0526 | 0.9677 |
| MAR | 0.1 | logistic_regression | mean | 24 | 0.5786 | 0.32001351396478633 | 0.6542 | 0.0526 | 0.9677 |
| MAR | 0.1 | logistic_regression | median | 24 | 0.5795 | 0.32255981105516485 | 0.6468 | 0.0526 | 0.9677 |

| mechanism | rate | model | method | n | mean | sd | median | min | max |
|---|---:|---|---|---:|---:|---:|---:|---:|---:|
| MAR | 0.1 | logistic_regression | complete_data | 24 | 0.6232 | 0.25071951211321786 | 0.6985 | 0.0833 | 0.9431 |
| MAR | 0.1 | logistic_regression | iterative_single | 24 | 0.5988 | 0.26238136640286586 | 0.6730 | 0.1667 | 0.9344 |
| MAR | 0.1 | logistic_regression | knn5 | 24 | 0.5899 | 0.27351482337822547 | 0.6693 | 0.0909 | 0.9344 |
| MAR | 0.1 | logistic_regression | mean | 24 | 0.5916 | 0.27016708987959404 | 0.6719 | 0.0870 | 0.9344 |
| MAR | 0.1 | logistic_regression | median | 24 | 0.5937 | 0.2726374563815125 | 0.6688 | 0.0870 | 0.9431 |

| mechanism | rate | model | method | n | mean | sd | median | min | max |
|---|---:|---|---|---:|---:|---:|---:|---:|---:|
| MAR | 0.1 | logistic_regression | complete_data | 24 | 0.8211 | 0.0916238910302785 | 0.8296 | 0.6290 | 0.9920 |
| MAR | 0.1 | logistic_regression | iterative_single | 24 | 0.8117 | 0.09050811125599885 | 0.8099 | 0.6257 | 0.9916 |
| MAR | 0.1 | logistic_regression | knn5 | 24 | 0.8073 | 0.08953213863727658 | 0.8109 | 0.6270 | 0.9919 |
| MAR | 0.1 | logistic_regression | mean | 24 | 0.8082 | 0.09066057003399922 | 0.8035 | 0.6265 | 0.9874 |
| MAR | 0.1 | logistic_regression | median | 24 | 0.8047 | 0.08978899642058481 | 0.8007 | 0.6261 | 0.9843 |

| mechanism | rate | model | method | n | mean | sd | median | min | max |
|---|---:|---|---|---:|---:|---:|---:|---:|---:|
| MAR | 0.1 | logistic_regression | complete_data | 24 | 0.6873 | 0.21186939550834166 | 0.7415 | 0.2617 | 0.9841 |
| MAR | 0.1 | logistic_regression | iterative_single | 24 | 0.6718 | 0.23271018361796372 | 0.7470 | 0.2785 | 0.9831 |
| MAR | 0.1 | logistic_regression | knn5 | 24 | 0.6671 | 0.23451283568694192 | 0.7345 | 0.1909 | 0.9841 |
| MAR | 0.1 | logistic_regression | mean | 24 | 0.6701 | 0.22671544844628935 | 0.7433 | 0.2469 | 0.9714 |
| MAR | 0.1 | logistic_regression | median | 24 | 0.6677 | 0.22697328708464445 | 0.7417 | 0.2305 | 0.9641 |

### Regression

| mechanism | rate | model | method | n | mean | sd | median | min | max |
|---|---:|---|---|---:|---:|---:|---:|---:|---:|
| MAR | 0.1 | linear_regression | complete_data | 2 | 22597.1434 | 531.1518522885848 | 22597.1434 | 22221.5623 | 22972.7245 |
| MAR | 0.1 | linear_regression | iterative_single | 2 | 23540.5110 | 1930.8550620371907 | 23540.5110 | 22175.1903 | 24905.8317 |
| MAR | 0.1 | linear_regression | knn5 | 2 | 23590.7585 | 1416.604780580418 | 23590.7585 | 22589.0677 | 24592.4493 |
| MAR | 0.1 | linear_regression | mean | 2 | 24514.5434 | 817.2396084119323 | 24514.5434 | 23936.6677 | 25092.4190 |
| MAR | 0.1 | linear_regression | median | 2 | 24367.1277 | 559.153043015581 | 24367.1277 | 23971.7468 | 24762.5086 |

| mechanism | rate | model | method | n | mean | sd | median | min | max |
|---|---:|---|---|---:|---:|---:|---:|---:|---:|
| MAR | 0.1 | linear_regression | complete_data | 2 | 46089.2308 | 9107.967615697136 | 46089.2308 | 39648.9252 | 52529.5365 |
| MAR | 0.1 | linear_regression | iterative_single | 2 | 46511.0111 | 7337.416806751981 | 46511.0111 | 41322.6740 | 51699.3483 |
| MAR | 0.1 | linear_regression | knn5 | 2 | 46616.8753 | 8289.106030815825 | 46616.8753 | 40755.5923 | 52478.1584 |
| MAR | 0.1 | linear_regression | mean | 2 | 46784.5926 | 7514.72851413676 | 46784.5926 | 41470.8771 | 52098.3081 |
| MAR | 0.1 | linear_regression | median | 2 | 46820.6697 | 8069.825563437356 | 46820.6697 | 41114.4413 | 52526.8981 |

| mechanism | rate | model | method | n | mean | sd | median | min | max |
|---|---:|---|---|---:|---:|---:|---:|---:|---:|
| MAR | 0.1 | linear_regression | complete_data | 2 | 0.6860 | 0.13171668642648324 | 0.6860 | 0.5928 | 0.7791 |
| MAR | 0.1 | linear_regression | iterative_single | 2 | 0.6828 | 0.10922255986598282 | 0.6828 | 0.6056 | 0.7601 |
| MAR | 0.1 | linear_regression | knn5 | 2 | 0.6801 | 0.12231277714190733 | 0.6801 | 0.5936 | 0.7666 |
| MAR | 0.1 | linear_regression | mean | 2 | 0.6789 | 0.11232425012947912 | 0.6789 | 0.5995 | 0.7583 |
| MAR | 0.1 | linear_regression | median | 2 | 0.6777 | 0.11992774124797594 | 0.6777 | 0.5929 | 0.7625 |

## Confidence intervals

| comparison_type | task | metric | mechanism | rate | model | method | estimate | ci_low | ci_high | notes |

|---|---|---|---|---:|---|---|---:|---:|---:|---|

| mean_performance | classification | accuracy | MAR | 0.1 | logistic_regression | complete_data | 0.7960 | 0.7511 | 0.8410 | student_t_95pct_mean_ci |

| paired_difference_vs_complete_data | classification | accuracy | MAR | 0.1 | logistic_regression | iterative_single | -0.0100 | -0.0183 | -0.0025 | paired_bootstrap_95pct_ci |

| mean_performance | classification | accuracy | MAR | 0.1 | logistic_regression | iterative_single | 0.7860 | 0.7408 | 0.8313 | student_t_95pct_mean_ci |

| paired_difference_vs_complete_data | classification | accuracy | MAR | 0.1 | logistic_regression | knn5 | -0.0104 | -0.0189 | -0.0023 | paired_bootstrap_95pct_ci |

| mean_performance | classification | accuracy | MAR | 0.1 | logistic_regression | knn5 | 0.7857 | 0.7418 | 0.8295 | student_t_95pct_mean_ci |

| paired_difference_vs_complete_data | classification | accuracy | MAR | 0.1 | logistic_regression | mean | -0.0115 | -0.0202 | -0.0043 | paired_bootstrap_95pct_ci |

| mean_performance | classification | accuracy | MAR | 0.1 | logistic_regression | mean | 0.7846 | 0.7388 | 0.8303 | student_t_95pct_mean_ci |

| paired_difference_vs_complete_data | classification | accuracy | MAR | 0.1 | logistic_regression | median | -0.0090 | -0.0176 | -0.0018 | paired_bootstrap_95pct_ci |

| mean_performance | classification | accuracy | MAR | 0.1 | logistic_regression | median | 0.7871 | 0.7408 | 0.8333 | student_t_95pct_mean_ci |

| paired_difference_vs_complete_data | classification | accuracy | MAR | 0.1 | logistic_regression | mice_proper | -0.0121 | -0.0196 | -0.0039 | paired_bootstrap_95pct_ci |

| mean_performance | classification | accuracy | MAR | 0.1 | logistic_regression | mice_proper | 0.7839 | 0.7382 | 0.8296 | student_t_95pct_mean_ci |

| paired_difference_vs_complete_data | classification | accuracy | MAR | 0.1 | logistic_regression | missforest | -0.0097 | -0.0191 | -0.0003 | paired_bootstrap_95pct_ci |

| mean_performance | classification | accuracy | MAR | 0.1 | logistic_regression | missforest | 0.7863 | 0.7417 | 0.8309 | student_t_95pct_mean_ci |

| paired_difference_vs_complete_data | classification | accuracy | MAR | 0.1 | logistic_regression | nfcp_mi | -0.0148 | -0.0232 | -0.0062 | paired_bootstrap_95pct_ci |

| mean_performance | classification | accuracy | MAR | 0.1 | logistic_regression | nfcp_mi | 0.7812 | 0.7353 | 0.8272 | student_t_95pct_mean_ci |

| mean_performance | classification | accuracy | MAR | 0.1 | random_forest | complete_data | 0.7986 | 0.7609 | 0.8362 | student_t_95pct_mean_ci |

| paired_difference_vs_complete_data | classification | accuracy | MAR | 0.1 | random_forest | iterative_single | -0.0068 | -0.0167 | 0.0040 | paired_bootstrap_95pct_ci |

| mean_performance | classification | accuracy | MAR | 0.1 | random_forest | iterative_single | 0.7917 | 0.7520 | 0.8315 | student_t_95pct_mean_ci |

| paired_difference_vs_complete_data | classification | accuracy | MAR | 0.1 | random_forest | knn5 | -0.0108 | -0.0190 | -0.0024 | paired_bootstrap_95pct_ci |

| mean_performance | classification | accuracy | MAR | 0.1 | random_forest | knn5 | 0.7878 | 0.7479 | 0.8277 | student_t_95pct_mean_ci |

## Statistical significance tests

Inferential tests are only reported for paired comparisons with n >= 3; the preserved historical benchmark has only two seeds for regression, so all regression comparisons with n<3 are excluded from the inferential output. Descriptive regression summaries remain available in the descriptive summary tables.

| task | metric | mechanism | rate | model | method | baseline | n | test | statistic | p_value | adjusted_p_value | reject_h0 |

|---|---|---|---|---|---|---|---:|---|---:|---:|---:|---|

| classification | accuracy | MAR | 0.1 | logistic_regression | nfcp_mi | complete_data | 24 | paired_t_test | -3.3223 | 0.002966 | 0.02076 | True |

| classification | accuracy | MAR | 0.1 | logistic_regression | mean | complete_data | 24 | paired_t_test | -2.7692 | 0.01091 | 0.05457 | False |

| classification | accuracy | MAR | 0.1 | logistic_regression | median | complete_data | 24 | paired_t_test | -2.1680 | 0.04075 | 0.1006 | False |

| classification | accuracy | MAR | 0.1 | logistic_regression | knn5 | complete_data | 24 | paired_t_test | -2.3951 | 0.02515 | 0.1006 | False |

| classification | accuracy | MAR | 0.1 | logistic_regression | iterative_single | complete_data | 24 | paired_t_test | -2.3834 | 0.0258 | 0.1006 | False |

| classification | accuracy | MAR | 0.1 | logistic_regression | mice_proper | complete_data | 24 | paired_t_test | -2.9921 | 0.00651 | 0.03906 | True |

| classification | accuracy | MAR | 0.1 | logistic_regression | missforest | complete_data | 24 | paired_t_test | -1.9637 | 0.06177 | 0.1006 | False |

| classification | accuracy | MAR | 0.2 | logistic_regression | nfcp_mi | complete_data | 24 | paired_t_test | -4.5670 | 0.000137 | 0.0006043 | True |

| classification | accuracy | MAR | 0.2 | logistic_regression | mean | complete_data | 24 | paired_t_test | -3.9153 | 0.0006941 | 0.001388 | True |

| classification | accuracy | MAR | 0.2 | logistic_regression | median | complete_data | 24 | paired_t_test | -4.7148 | 9.476e-05 | 0.0005686 | True |

| classification | accuracy | MAR | 0.2 | logistic_regression | knn5 | complete_data | 24 | paired_t_test | -3.0499 | 0.005682 | 0.005682 | True |

| classification | accuracy | MAR | 0.2 | logistic_regression | iterative_single | complete_data | 24 | paired_t_test | -4.2553 | 0.000298 | 0.0008939 | True |

| classification | accuracy | MAR | 0.2 | logistic_regression | mice_proper | complete_data | 24 | paired_t_test | -4.6171 | 0.0001209 | 0.0006043 | True |

| classification | accuracy | MAR | 0.2 | logistic_regression | missforest | complete_data | 24 | paired_t_test | -4.7846 | 7.965e-05 | 0.0005576 | True |

| classification | accuracy | MAR | 0.3 | logistic_regression | nfcp_mi | complete_data | 24 | paired_t_test | -5.9670 | 4.391e-06 | 3.074e-05 | True |

| classification | accuracy | MAR | 0.3 | logistic_regression | mean | complete_data | 24 | paired_t_test | -4.3288 | 0.0002481 | 0.0002481 | True |

| classification | accuracy | MAR | 0.3 | logistic_regression | median | complete_data | 24 | paired_t_test | -4.9381 | 5.439e-05 | 0.0001632 | True |

| classification | accuracy | MAR | 0.3 | logistic_regression | knn5 | complete_data | 24 | paired_t_test | -5.6806 | 8.768e-06 | 4.384e-05 | True |

| classification | accuracy | MAR | 0.3 | logistic_regression | iterative_single | complete_data | 24 | paired_t_test | -5.2406 | 2.573e-05 | 0.0001029 | True |

| classification | accuracy | MAR | 0.3 | logistic_regression | mice_proper | complete_data | 24 | paired_t_test | -5.8487 | 5.837e-06 | 3.502e-05 | True |

## Effect sizes

Paired effect estimates are retained for descriptive reporting, but rows with n < 3 are explicitly labeled as descriptive_only and do not support inferential conclusions.

| task | metric | mechanism | rate | model | method | baseline | n | support | mean_difference | cohens_dz |

|---|---|---|---|---|---|---|---:|---|---:|---:|

| classification | accuracy | MAR | 0.1 | logistic_regression | nfcp_mi | complete_data | 24 | inferential | -0.0148 | -0.6782 |

| classification | accuracy | MAR | 0.1 | random_forest | nfcp_mi | complete_data | 24 | inferential | -0.0138 | -0.6544 |

| classification | accuracy | MAR | 0.2 | logistic_regression | nfcp_mi | complete_data | 24 | inferential | -0.0303 | -0.9322 |

| classification | accuracy | MAR | 0.2 | random_forest | nfcp_mi | complete_data | 24 | inferential | -0.0287 | -0.9311 |

| classification | accuracy | MAR | 0.3 | logistic_regression | nfcp_mi | complete_data | 24 | inferential | -0.0446 | -1.2180 |

| classification | accuracy | MAR | 0.3 | random_forest | nfcp_mi | complete_data | 24 | inferential | -0.0538 | -1.1435 |

| classification | accuracy | MAR | 0.4 | logistic_regression | nfcp_mi | complete_data | 24 | inferential | -0.0565 | -1.2203 |

| classification | accuracy | MAR | 0.4 | random_forest | nfcp_mi | complete_data | 24 | inferential | -0.0576 | -1.0946 |

| classification | accuracy | MAR | 0.5 | logistic_regression | nfcp_mi | complete_data | 24 | inferential | -0.0676 | -1.2323 |

| classification | accuracy | MAR | 0.5 | random_forest | nfcp_mi | complete_data | 24 | inferential | -0.0757 | -1.2126 |

| classification | accuracy | MCAR | 0.1 | logistic_regression | nfcp_mi | complete_data | 24 | inferential | -0.0088 | -0.7930 |

| classification | accuracy | MCAR | 0.1 | random_forest | nfcp_mi | complete_data | 24 | inferential | -0.0183 | -0.7508 |

| classification | accuracy | MCAR | 0.2 | logistic_regression | nfcp_mi | complete_data | 24 | inferential | -0.0178 | -0.6547 |

| classification | accuracy | MCAR | 0.2 | random_forest | nfcp_mi | complete_data | 24 | inferential | -0.0226 | -0.8935 |

| classification | accuracy | MCAR | 0.3 | logistic_regression | nfcp_mi | complete_data | 24 | inferential | -0.0227 | -0.7581 |

| classification | accuracy | MCAR | 0.3 | random_forest | nfcp_mi | complete_data | 24 | inferential | -0.0398 | -0.7908 |

| classification | accuracy | MCAR | 0.4 | logistic_regression | nfcp_mi | complete_data | 24 | inferential | -0.0389 | -1.2655 |

| classification | accuracy | MCAR | 0.4 | random_forest | nfcp_mi | complete_data | 24 | inferential | -0.0428 | -0.8557 |

| classification | accuracy | MCAR | 0.5 | logistic_regression | nfcp_mi | complete_data | 24 | inferential | -0.0535 | -1.3353 |

| classification | accuracy | MCAR | 0.5 | random_forest | nfcp_mi | complete_data | 24 | inferential | -0.0628 | -1.0335 |

## MCAR, MAR, and MNAR analysis

The preserved historical benchmark includes MCAR, MAR, and MNAR conditions across the same dataset grid. In this analysis, all rates and mechanisms are examined separately rather than collapsed into a single pooled summary; this avoids attributing a single average to fundamentally different missingness scenarios. Trends are interpreted descriptively only. The cross-dataset aggregate estimates show that performance is sensitive to mechanism and rate, but the benchmark lacks the repeated-seed replication needed for high-confidence mechanism-level claims.

## Limitations and interpretation

- The benchmark contains only two independent seeds (11 and 12), which is insufficient to separate genuine signal from random seed-induced variation on its own.

- The Phase 5 results are a descriptive benchmark, not a confirmatory replication study; no inferential claim about NFCP-MI superiority is warranted.

- The project does not preserve a full set of per-draw independent replicates for a valid uncertainty analysis across all methods and datasets.

- The observed cross-dataset aggregate statistics are conditional on the exact Phase 5 dataset subset and predictive models in the saved benchmark.

- The analysis intentionally avoids pooling heterogeneous datasets or metrics into a single headline statistic.

## Reproducibility metadata

- Output directory: `/Users/pawankumar/Downloads/ai-data-analyst-platform/experiments/results/phase6_part1_statistical_validation`

- Analysis timestamp (UTC): 2026-11-13T13:25:11Z

- Phase 5 source: `/Users/pawankumar/Downloads/ai-data-analyst-platform/experiments/results/phase5_part2/downstream_evaluation_20261112T100259.626626Z`

- Software versions: python=3.11.9 (main, Dec 21 2025, 15:52:52) [Clang 17.0.0 (clang-1700.4.4.1)], numpy=1.26.4, pandas=2.2.2, scipy=scipy.stats

- Phase 5 seeds: 11, 12
