# Protocol A Project Mice Uncertainty Summary

Per-mechanism min/median/max across Protocol A headline datasets. Coverage assesses the nominal 0.90 interval target.

| mechanism   | metric                         |   n_headline_datasets |     minimum |   median |   maximum | coverage_target   |
|-------------|--------------------------------|-----------------------|-------------|----------|-----------|-------------------|
| MAR         | uncertainty_spearman_numeric   |                    11 |  0.101173   | 0.811117 |  0.945281 |                   |
| MAR         | uncertainty_coverage90_numeric |                    11 |  0.660787   | 0.799614 |  0.904408 | nominal 0.90      |
| MCAR        | uncertainty_spearman_numeric   |                    11 |  0.106613   | 0.831041 |  0.916818 |                   |
| MCAR        | uncertainty_coverage90_numeric |                    11 |  0.722844   | 0.872107 |  0.932442 | nominal 0.90      |
| MNAR        | uncertainty_spearman_numeric   |                    11 | -0.00491464 | 0.828063 |  0.904778 |                   |
| MNAR        | uncertainty_coverage90_numeric |                    11 |  0.376052   | 0.488733 |  0.65457  | nominal 0.90      |
