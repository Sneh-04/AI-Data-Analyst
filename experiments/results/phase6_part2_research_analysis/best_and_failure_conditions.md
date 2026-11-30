# Best and failure conditions

## Best conditions
| task | dataset | mechanism | rate | model | metric | method | value |
|---|---|---|---:|---|---|---|---:|
| classification | adult | MAR | 0.1 | logistic_regression | accuracy | nfcp_mi | 0.7777 |
| classification | adult | MAR | 0.1 | random_forest | accuracy | median | 0.7798 |
| classification | adult | MAR | 0.2 | logistic_regression | accuracy | mice_proper | 0.7620 |
| classification | adult | MAR | 0.2 | random_forest | accuracy | median | 0.7465 |
| classification | adult | MAR | 0.3 | logistic_regression | accuracy | mice_proper | 0.7485 |
| classification | adult | MAR | 0.3 | random_forest | accuracy | median | 0.7076 |
| classification | adult | MAR | 0.4 | logistic_regression | accuracy | mice_proper | 0.7419 |
| classification | adult | MAR | 0.4 | random_forest | accuracy | median | 0.6724 |
| classification | adult | MAR | 0.5 | logistic_regression | accuracy | missforest | 0.7254 |
| classification | adult | MAR | 0.5 | random_forest | accuracy | median | 0.6423 |
| classification | adult | MCAR | 0.1 | logistic_regression | accuracy | nfcp_mi | 0.7944 |
| classification | adult | MCAR | 0.1 | random_forest | accuracy | median | 0.7918 |
| classification | adult | MCAR | 0.2 | logistic_regression | accuracy | nfcp_mi | 0.7830 |
| classification | adult | MCAR | 0.2 | random_forest | accuracy | median | 0.7809 |
| classification | adult | MCAR | 0.3 | logistic_regression | accuracy | nfcp_mi | 0.7755 |
| classification | adult | MCAR | 0.3 | random_forest | accuracy | median | 0.7628 |
| classification | adult | MCAR | 0.4 | logistic_regression | accuracy | nfcp_mi | 0.7701 |
| classification | adult | MCAR | 0.4 | random_forest | accuracy | median | 0.7513 |
| classification | adult | MCAR | 0.5 | logistic_regression | accuracy | nfcp_mi | 0.7647 |
| classification | adult | MCAR | 0.5 | random_forest | accuracy | median | 0.7302 |
| classification | adult | MNAR | 0.1 | logistic_regression | accuracy | median | 0.7846 |
| classification | adult | MNAR | 0.1 | random_forest | accuracy | median | 0.7519 |
| classification | adult | MNAR | 0.2 | logistic_regression | accuracy | median | 0.7693 |
| classification | adult | MNAR | 0.2 | random_forest | accuracy | median | 0.7260 |
| classification | adult | MNAR | 0.3 | logistic_regression | accuracy | knn5 | 0.7605 |

## Failure conditions
| task | metric | dataset | mechanism | rate | seed | model | method | value |
|---|---|---|---|---:|---:|---|---|---:|
| classification | accuracy | wine-quality-red | MNAR | 0.5 | 11 | random_forest | nfcp_mi | 0.4662 |
| classification | accuracy | wine-quality-red | MCAR | 0.5 | 11 | random_forest | nfcp_mi | 0.4713 |
| classification | accuracy | wine-quality-red | MAR | 0.5 | 12 | logistic_regression | nfcp_mi | 0.4750 |
| classification | accuracy | wine-quality-red | MAR | 0.5 | 11 | logistic_regression | mice_proper | 0.4775 |
| classification | accuracy | wine-quality-red | MNAR | 0.5 | 12 | random_forest | mice_proper | 0.4800 |
| classification | accuracy | wine-quality-red | MCAR | 0.5 | 12 | random_forest | nfcp_mi | 0.4825 |
| classification | accuracy | wine-quality-red | MNAR | 0.5 | 11 | random_forest | missforest | 0.4850 |
| classification | accuracy | wine-quality-red | MNAR | 0.5 | 12 | random_forest | knn5 | 0.4850 |
| classification | accuracy | wine-quality-red | MAR | 0.5 | 11 | logistic_regression | knn5 | 0.4875 |
| classification | accuracy | wine-quality-red | MCAR | 0.5 | 11 | random_forest | mice_proper | 0.4900 |
| classification | f1 | pc1 | MNAR | 0.5 | 12 | logistic_regression | mean | 0.0000 |
| classification | f1 | pc1 | MNAR | 0.5 | 11 | logistic_regression | median | 0.0000 |
| classification | f1 | pc1 | MNAR | 0.5 | 11 | random_forest | mean | 0.0000 |
| classification | f1 | pc1 | MNAR | 0.5 | 11 | logistic_regression | mean | 0.0000 |
| classification | f1 | pc1 | MNAR | 0.4 | 11 | logistic_regression | nfcp_mi | 0.0000 |
| classification | f1 | pc1 | MNAR | 0.4 | 11 | logistic_regression | missforest | 0.0000 |
| classification | f1 | pc1 | MNAR | 0.4 | 11 | logistic_regression | mice_proper | 0.0000 |
| classification | f1 | pc1 | MNAR | 0.4 | 11 | logistic_regression | iterative_single | 0.0000 |
| classification | f1 | pc1 | MNAR | 0.4 | 11 | logistic_regression | knn5 | 0.0000 |
| classification | f1 | pc1 | MNAR | 0.4 | 11 | logistic_regression | median | 0.0000 |