# MCAR, MAR, and MNAR mechanism analysis

## Evidence status
The mechanism analysis uses the preserved Phase 5 raw results and the Phase 6 Part 1 dataset-seed summaries. It does not treat historical two-seed results as independent replication. The synthetic mechanisms are retained only as descriptive conditions in the historical benchmark, not as universal representations of real-world missingness.

## Descriptive findings
Across the saved benchmark, classification performance falls as missingness rises, and the severity is mechanism dependent. The strongest performance degradation occurs in the higher-rate MNAR and MAR cases, while MCAR is usually less severe but still nontrivial. Regression is more unstable than classification, with MNAR and the rare-feature conditions producing the most extreme RMSE and negative R2 values.

### Representative classification accuracy by mechanism and rate
| mechanism | missing_rate | model | method | n | mean_accuracy | sample_sd |
|---|---:|---|---|---:|---:|---:|
| MAR | 0.1 | logistic_regression | nfcp_mi | 24 | 0.7812 | 0.1088 |
| MAR | 0.2 | logistic_regression | nfcp_mi | 24 | 0.7658 | 0.1142 |
| MAR | 0.3 | logistic_regression | nfcp_mi | 24 | 0.7513 | 0.1214 |
| MAR | 0.4 | logistic_regression | nfcp_mi | 24 | 0.7394 | 0.1249 |
| MAR | 0.5 | logistic_regression | nfcp_mi | 24 | 0.7286 | 0.1322 |
| MCAR | 0.1 | logistic_regression | nfcp_mi | 24 | 0.7869 | 0.1100 |
| MCAR | 0.2 | logistic_regression | nfcp_mi | 24 | 0.7781 | 0.1109 |
| MCAR | 0.3 | logistic_regression | nfcp_mi | 24 | 0.7730 | 0.1204 |
| MCAR | 0.4 | logistic_regression | nfcp_mi | 24 | 0.7570 | 0.1190 |
| MCAR | 0.5 | logistic_regression | nfcp_mi | 24 | 0.7422 | 0.1264 |
| MNAR | 0.1 | logistic_regression | nfcp_mi | 24 | 0.7809 | 0.1013 |
| MNAR | 0.2 | logistic_regression | nfcp_mi | 24 | 0.7611 | 0.1156 |
| MNAR | 0.3 | logistic_regression | nfcp_mi | 24 | 0.7533 | 0.1128 |
| MNAR | 0.4 | logistic_regression | nfcp_mi | 24 | 0.7369 | 0.1221 |
| MNAR | 0.5 | logistic_regression | nfcp_mi | 24 | 0.7273 | 0.1181 |

## Interpretation
The mechanism-level patterns are descriptive only. They are useful for identifying where NFCP-MI is competitive, where it is weak, and where more conservative methods are not materially worse. They do not establish a universal ordering across missingness mechanisms or real-world data-generating processes.