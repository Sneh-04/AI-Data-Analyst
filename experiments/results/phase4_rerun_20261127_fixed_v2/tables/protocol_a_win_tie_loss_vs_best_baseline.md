# Protocol A Win Tie Loss Vs Best Baseline

Primary headline-dataset outcomes. For each dataset × mechanism × mask-rate cell, the best conventional baseline is the lowest mean-imputer-relative numeric RMSE among mean, median, KNN5, and single IterativeImputer. Each listed method is compared with that best baseline: win means >1% lower RMSE, tie means within 1%, and loss means >1% higher RMSE.

| method            |   win |   tie |   loss |
|-------------------|-------|-------|--------|
| iterative_single  |     0 |    83 |     16 |
| knn5              |     0 |    19 |     80 |
| mean              |     0 |    29 |     70 |
| median            |     0 |     6 |     93 |
| mice_multiple_NEW |    28 |    12 |     59 |
