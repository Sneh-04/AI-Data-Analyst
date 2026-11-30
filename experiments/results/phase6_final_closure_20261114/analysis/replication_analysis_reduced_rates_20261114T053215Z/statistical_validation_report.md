# Phase 6 independent replication: statistical and mechanism analysis

## Evidence scope and status
- Source run: `/Users/pawankumar/Downloads/ai-data-analyst-platform/experiments/results/phase6_final_closure_20261114/independent_replication/independent_replication_reduced_rates_20261114T053215Z`.
- Experimental conditions: 936; expected result keys: 14,976; completed rows: 14,976; explicit failed rows: 0.
- New outer seeds: 13, 14, 15, 16, 17, 18, 19, 20; each fixed dataset/mechanism/rate/method/model/metric observation is one seed-level result. MI draws are nested and are not independent replications.
- This is an exploratory operational-protocol replication, not a prospective confirmatory study. Historical Phase 5 and historical Phase 6 results are not pooled into these analyses.
- Dataset-specific results are reported separately; datasets are not treated as independent seed replications. Regression inference is conditional on House Prices alone.
- `complete_data` is a no-synthetic-mask reference, not an imputation method, and is excluded from method-versus-NFCP inferential families.

## Descriptive performance and intervals
- `statistical_summary.csv` reports valid seed count, mean, sample SD, median, minimum, and maximum for each dataset, mechanism, rate, method, model, and metric.
- `confidence_intervals.csv` reports Student-t intervals for mean performance when n >= 3 and for paired mean differences when n >= 3. These assume independent outer seeds and approximate normality; n is at most eight, so intervals are exploratory and may be unstable.
- Paired-difference percentile bootstrap intervals resample complete seed-level paired differences, not rows, datasets, or MI draws; they are emitted only for n >= 4 and are small-sample-sensitive.
- Performance metrics remain on their native scales. Higher-is-better metrics are accuracy, precision, recall, F1, ROC-AUC, average precision, and R2; lower-is-better metrics are MAE and RMSE.

## Paired tests and multiplicity
- Eligible exact paired sign-flip tests: 8,100 (7,776 classification, 324 regression); Holm-adjusted values populated: 8,100.
- Comparisons excluded from inference because fewer than 8 finite matched seed pairs were available: 0; see `inference_exclusions.csv`. Descriptive results remain reported where values exist.
- For each fixed dataset/mechanism/rate/model/metric and imputation method, the tested data are the eight within-seed raw metric differences versus NFCP-MI. The two-sided sign-flip test has the null that paired differences are symmetric about zero and the alternative that they are not; it avoids a normal-theory paired t-test but still relies on independent seed units and symmetry under the null.
- Holm correction is applied within each predeclared task x metric x model family across all dataset, mechanism, rate, and imputation-method contrasts. Corrected significance is not practical importance or proof of superiority.
- Cohen's dz is mean paired raw difference divided by the sample SD of those paired differences. Direction-adjusted differences are separately included so positive values consistently favor the compared method.
- No confidence interval for Cohen's dz is reported; with eight repetitions its uncertainty would be highly sensitive to the small sample and distributional assumptions.

## Mechanisms and rate sensitivity
- `mechanism_summary.csv` keeps MCAR, MAR, and MNAR separate and reports seed means/SDs at each configured rate plus descriptive change from the lowest configured rate. The same outer seed labels do not imply identical masks across rates.
- `method_rankings.csv` ranks native metrics by their correct direction, with complete-data shown as a reference and also excluded from the imputer-only rank. `performance_extremes.csv` lists descriptive accuracy/RMSE tails; `highest_seed_variability.csv` highlights within-dataset seed spread.
- `failure_records.csv` retains explicit run failures and any numerical-instability flags. Performance-tail rows are not labeled execution failures without a recorded failure or instability flag.
- These synthetic mechanisms are the benchmark's specific implementations, not exhaustive representations of real-world MCAR, MAR, or MNAR.
- No causal claim about imputation accuracy follows from downstream predictive performance.

## Observed patterns (descriptive)
- Direction counts below summarize fixed dataset/condition strata; they are not pooled inferential samples and do not imply superiority.
- classification/accuracy, MAR, iterative_single vs NFCP-MI: favorable in 52/72 strata, unfavorable in 20, tied in 0; median direction-adjusted paired mean difference 0.00677083.
- classification/accuracy, MAR, knn5 vs NFCP-MI: favorable in 49/72 strata, unfavorable in 23, tied in 0; median direction-adjusted paired mean difference 0.00774276.
- classification/accuracy, MAR, mean vs NFCP-MI: favorable in 51/72 strata, unfavorable in 20, tied in 1; median direction-adjusted paired mean difference 0.00425874.
- classification/accuracy, MAR, median vs NFCP-MI: favorable in 45/72 strata, unfavorable in 26, tied in 1; median direction-adjusted paired mean difference 0.00164625.
- classification/accuracy, MAR, mice_proper vs NFCP-MI: favorable in 37/72 strata, unfavorable in 34, tied in 1; median direction-adjusted paired mean difference 1.38778e-17.
- classification/accuracy, MAR, missforest vs NFCP-MI: favorable in 51/72 strata, unfavorable in 21, tied in 0; median direction-adjusted paired mean difference 0.00442708.
- classification/accuracy, MCAR, iterative_single vs NFCP-MI: favorable in 52/72 strata, unfavorable in 20, tied in 0; median direction-adjusted paired mean difference 0.00457644.
- classification/accuracy, MCAR, knn5 vs NFCP-MI: favorable in 46/72 strata, unfavorable in 26, tied in 0; median direction-adjusted paired mean difference 0.0023741.
- classification/accuracy, MCAR, mean vs NFCP-MI: favorable in 54/72 strata, unfavorable in 18, tied in 0; median direction-adjusted paired mean difference 0.00286305.
- classification/accuracy, MCAR, median vs NFCP-MI: favorable in 37/72 strata, unfavorable in 35, tied in 0; median direction-adjusted paired mean difference 0.000604343.
- classification/accuracy, MCAR, mice_proper vs NFCP-MI: favorable in 38/72 strata, unfavorable in 34, tied in 0; median direction-adjusted paired mean difference 2.76475e-06.
- classification/accuracy, MCAR, missforest vs NFCP-MI: favorable in 54/72 strata, unfavorable in 18, tied in 0; median direction-adjusted paired mean difference 0.00335714.
- classification/accuracy, MNAR, iterative_single vs NFCP-MI: favorable in 48/72 strata, unfavorable in 24, tied in 0; median direction-adjusted paired mean difference 0.00432813.
- classification/accuracy, MNAR, knn5 vs NFCP-MI: favorable in 42/72 strata, unfavorable in 29, tied in 1; median direction-adjusted paired mean difference 0.000705622.
- classification/accuracy, MNAR, mean vs NFCP-MI: favorable in 37/72 strata, unfavorable in 35, tied in 0; median direction-adjusted paired mean difference 0.000415508.
- classification/accuracy, MNAR, median vs NFCP-MI: favorable in 26/72 strata, unfavorable in 45, tied in 1; median direction-adjusted paired mean difference -0.00331653.
- classification/accuracy, MNAR, mice_proper vs NFCP-MI: favorable in 36/72 strata, unfavorable in 35, tied in 1; median direction-adjusted paired mean difference 1.38778e-17.
- classification/accuracy, MNAR, missforest vs NFCP-MI: favorable in 43/72 strata, unfavorable in 29, tied in 0; median direction-adjusted paired mean difference 0.000972113.
- regression/rmse, MAR, iterative_single vs NFCP-MI: favorable in 5/6 strata, unfavorable in 1, tied in 0; median direction-adjusted paired mean difference 2104.01.
- regression/rmse, MAR, knn5 vs NFCP-MI: favorable in 6/6 strata, unfavorable in 0, tied in 0; median direction-adjusted paired mean difference 2144.36.
- regression/rmse, MAR, mean vs NFCP-MI: favorable in 5/6 strata, unfavorable in 1, tied in 0; median direction-adjusted paired mean difference 1416.39.
- regression/rmse, MAR, median vs NFCP-MI: favorable in 5/6 strata, unfavorable in 1, tied in 0; median direction-adjusted paired mean difference 1286.48.
- regression/rmse, MAR, mice_proper vs NFCP-MI: favorable in 4/6 strata, unfavorable in 2, tied in 0; median direction-adjusted paired mean difference 57.7851.
- regression/rmse, MAR, missforest vs NFCP-MI: favorable in 5/6 strata, unfavorable in 1, tied in 0; median direction-adjusted paired mean difference 808.614.
- regression/rmse, MCAR, iterative_single vs NFCP-MI: favorable in 4/6 strata, unfavorable in 2, tied in 0; median direction-adjusted paired mean difference 332.388.
- regression/rmse, MCAR, knn5 vs NFCP-MI: favorable in 3/6 strata, unfavorable in 3, tied in 0; median direction-adjusted paired mean difference 598.065.
- regression/rmse, MCAR, mean vs NFCP-MI: favorable in 0/6 strata, unfavorable in 6, tied in 0; median direction-adjusted paired mean difference -1303.33.
- regression/rmse, MCAR, median vs NFCP-MI: favorable in 0/6 strata, unfavorable in 6, tied in 0; median direction-adjusted paired mean difference -1865.88.
- regression/rmse, MCAR, mice_proper vs NFCP-MI: favorable in 3/6 strata, unfavorable in 3, tied in 0; median direction-adjusted paired mean difference 54.3771.
- regression/rmse, MCAR, missforest vs NFCP-MI: favorable in 4/6 strata, unfavorable in 2, tied in 0; median direction-adjusted paired mean difference 150.55.
- regression/rmse, MNAR, iterative_single vs NFCP-MI: favorable in 6/6 strata, unfavorable in 0, tied in 0; median direction-adjusted paired mean difference 6.26988e+06.
- regression/rmse, MNAR, knn5 vs NFCP-MI: favorable in 6/6 strata, unfavorable in 0, tied in 0; median direction-adjusted paired mean difference 6.26597e+06.
- regression/rmse, MNAR, mean vs NFCP-MI: favorable in 5/6 strata, unfavorable in 1, tied in 0; median direction-adjusted paired mean difference 6.27064e+06.
- regression/rmse, MNAR, median vs NFCP-MI: favorable in 5/6 strata, unfavorable in 1, tied in 0; median direction-adjusted paired mean difference 6.26748e+06.
- regression/rmse, MNAR, mice_proper vs NFCP-MI: favorable in 2/6 strata, unfavorable in 4, tied in 0; median direction-adjusted paired mean difference -388.831.
- regression/rmse, MNAR, missforest vs NFCP-MI: favorable in 3/6 strata, unfavorable in 3, tied in 0; median direction-adjusted paired mean difference 6.25837e+06.

### NFCP-MI rate sensitivity
Change values compare the highest configured rate with 10% within dataset/model strata; negative direction-adjusted change indicates worse performance at the higher rate.
- classification/accuracy, MAR: median direction-adjusted change -0.0451172 across 24 fixed strata.
- classification/accuracy, MCAR: median direction-adjusted change -0.0358425 across 24 fixed strata.
- classification/accuracy, MNAR: median direction-adjusted change -0.0505176 across 24 fixed strata.
- regression/rmse, MAR: median direction-adjusted change -13117.2 across 2 fixed strata.
- regression/rmse, MCAR: median direction-adjusted change -7895.03 across 2 fixed strata.
- regression/rmse, MNAR: median direction-adjusted change 3.43073e+07 across 2 fixed strata.

### Multiplicity-adjusted findings
- No comparison had Holm-adjusted p < 0.05.

### Performance-tail diagnostics
These are the lowest-mean accuracy and highest-mean RMSE rows across seed repetitions, not predefined catastrophic-failure thresholds.
- accuracy: wine-quality-red, MNAR, 50%, mice_proper, random_forest: mean=0.483125, seed SD=0.0135785, n=8.
- accuracy: wine-quality-red, MAR, 50%, nfcp_mi, logistic_regression: mean=0.485781, seed SD=0.0170861, n=8.
- accuracy: wine-quality-red, MNAR, 50%, nfcp_mi, random_forest: mean=0.489531, seed SD=0.00863283, n=8.
- accuracy: wine-quality-red, MAR, 50%, mice_proper, logistic_regression: mean=0.494062, seed SD=0.0261243, n=8.
- accuracy: wine-quality-red, MCAR, 50%, mice_proper, random_forest: mean=0.498281, seed SD=0.0214324, n=8.
- rmse: house_prices, MNAR, 10%, mice_proper, linear_regression: mean=1.3258e+08, seed SD=1.99659e+08, n=8.
- rmse: house_prices, MNAR, 10%, nfcp_mi, linear_regression: mean=8.12287e+07, seed SD=1.16232e+08, n=8.
- rmse: house_prices, MNAR, 30%, nfcp_mi, linear_regression: mean=6.24962e+07, seed SD=1.256e+08, n=8.
- rmse: house_prices, MNAR, 30%, mice_proper, linear_regression: mean=5.26338e+07, seed SD=1.32176e+08, n=8.
- rmse: house_prices, MNAR, 50%, mice_proper, linear_regression: mean=2.6131e+07, seed SD=7.09809e+07, n=8.

## Limitations
- The design has eight new seeds, one regression dataset, a numeric-predictor scope, two MI draws for applicable methods, and only three configured rates after the approved runtime reduction.
- The reduced grid cannot resolve a five-point missingness degradation curve; conditions at 20% and 40% are intentionally absent.
- Failed experiment rows are retained and not silently omitted. Any inferential comparison short of all eight finite paired seed results is excluded under the predeclared rule.
- Historical Phase 5 provenance limitations remain; this analysis does not repair or overwrite those historical artifacts.
- Downstream prediction is not imputation accuracy, and two draws do not establish calibrated uncertainty.

## Reproducibility
- Raw results, replication configuration, and metadata checksums are recorded by the source run. This analysis directory contains the generated tables, analysis script hash, software versions, and input/output checksums in `analysis_metadata.json`.

### Significance counts (descriptive only)
- Raw p < 0.05: 2727; Holm-adjusted p < 0.05: 0.
- These counts do not summarize practical magnitude; consult paired differences and dataset-specific estimates.
