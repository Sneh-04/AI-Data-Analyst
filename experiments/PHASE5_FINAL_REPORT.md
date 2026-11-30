# Phase 5 Final Research Report

**Report date:** 2026-11-13
**Status:** Phase 5 computational and documentation closure completed;
scientific conclusions remain exploratory, not confirmatory.

## 1. Phase 5 objectives

Phase 5 examined (1) predictive and reconstruction behavior of numeric
imputation methods under controlled missingness, (2) downstream classification
and regression after imputation, and (3) instability associated with limited
observed feature support. The purpose was descriptive evaluation and
diagnosis. It was not to establish a new imputation algorithm, prove
cell-recovery accuracy from predictive scores, or make confirmatory
superiority/non-inferiority claims.

## 2. Part 1 and Part 2 work completed

### Part 1: masked-cell imputation pilot

The saved Part 1 pilot at
[phase5_part1_pilot_20261105T2245Z](./results/phase5_part1_pilot_20261105T2245Z/)
contains 270 method-level rows: three bundled datasets (`diabetes`, `wine`,
and `breast_cancer`), MCAR/MAR/MNAR, configured rates 10%/20%/30%, two trials,
and five methods (mean, median, KNN-5, deterministic Bayesian Ridge iterative,
and a 20-draw posterior-sampling iterative method). Error metrics are computed
at synthetically hidden, originally observed cells. The pilot has raw,
summary, paired-comparison, environment, and report files. Its scope is
exploratory and small; it does not satisfy the later draft protocol's
confirmatory scope.

A separate five-row one-condition metric patch is preserved at
[phase5_part1_metric_patch_20261105T172333Z](./results/phase5_part1_metric_patch_20261105T172333Z/).
It is a single diabetes/MCAR/10% trial, not an independent replication or
replacement for the pilot.

### Part 2: downstream predictive evaluation

The completed run at
[downstream_evaluation_20261112T100259.626626Z](./results/phase5_part2/downstream_evaluation_20261112T100259.626626Z/)
contains the full configured 390-condition grid, 5,760 classification rows,
and 480 regression rows. It includes method summaries, paired comparisons,
graphs, raw draw metrics, the original
[interpretation.md](./results/phase5_part2/downstream_evaluation_20261112T100259.626626Z/interpretation.md),
and the extended
[research_audit.md](./results/phase5_part2/downstream_evaluation_20261112T100259.626626Z/research_audit.md).

## 3. Experimental design and methodology

Part 2 used OpenML predictors restricted to numeric columns, excluding the
target and excluding `Id` for House Prices. Natural predictor missingness was
filled using medians from the training partition before synthetic masking.
Each dataset/seed had a 75/25 split; classification was stratified. Each
dataset, mechanism, rate, and seed received separate train/test masks shared
across every method and downstream model. Imputers and their preprocessing
were fit using training data only; test predictors were transformed with the
training-fitted transformation.

The simulated mechanisms were MCAR cellwise masking; MAR masking driven by
the first eligible numeric feature, which is kept observed; and feature-wise
self-masking MNAR. These are the evaluator's specific implementations, not
universal versions of those mechanisms. Configured rates were 10%, 20%, 30%,
40%, and 50%; realized rates are recorded in the raw rows and differ slightly
from their targets.

Multiple-imputation predictions were evaluated separately on each of two
completed datasets. Saved row metrics are means and sample standard
deviations over those draws, not Rubin pooling and not confidence intervals.

## 4. Dataset and condition coverage

| Task | Datasets | Mechanisms | Rates | Seeds | Conditions | Result rows |
|---|---:|---|---|---|---:|---:|
| Classification | 12 | MCAR, MAR, MNAR | 10%–50%, five rates | 11, 12 | 360 | 5,760 |
| Regression | 1 (House Prices) | MCAR, MAR, MNAR | 10%–50%, five rates | 11, 12 | 30 | 480 |
| Total | 13 | | | | 390 | 6,240 |

The classification datasets are Adult, Bank Marketing, Breast-W, Credit
Approval, Credit-G, Cylinder Bands, Diabetes, Heart-Statlog, Hepatitis, PC1,
Telco Customer Churn, and Wine Quality Red. House Prices is the only
regression dataset. The complete grid has 16 method/model result rows per
condition.

## 5. Imputation methods and downstream models

The eight recorded arms are the complete-data/no-synthetic-mask reference,
mean, median, KNN-5, single iterative Bayesian Ridge, proper posterior-sampling
MICE with bootstrap-resampled training rows, missForest, and NFCP-MI (the
project's operational name for its configured Bayesian chained-equations
imputer; not a claim of a newly invented algorithm).

Classification used Logistic Regression and class-balanced Random Forest;
the saved metrics are accuracy, precision, recall, F1, ROC-AUC, and average
precision (`pr_auc`) where supported. Binary positive-class metrics use the
lexicographically higher label; multiclass metrics use macro averaging.
Regression used centered train-only truncated-SVD OLS with relative singular
value cutoff `1e-6`, and Random Forest; metrics are MAE, RMSE, and R2.
Downstream Random Forests used 30 trees; missForest used 15 trees and two
iterations. Other estimator defaults are documented in the run configuration
and source.

## 6. Benchmark completion and verification

The preserved [run_status.json](./results/phase5_part2/downstream_evaluation_20261112T100259.626626Z/run_status.json)
is `completed` with no dataset failures. Independent checks verified:

- 390/390 conditions and all 6,240 expected rows.
- All eight method arms and both relevant models in every condition.
- No duplicate dataset/mechanism/rate/seed/method/model keys.
- No failed or missing result rows; required metrics are finite.
- Draw-record counts of two for MICE/NFCP-MI and one for other methods;
  per-draw metric means and sample standard deviations reproduce each raw row.
- Both summary CSVs and both paired-comparison CSVs independently recompute
  from raw rows to a numerical tolerance of `1e-12`.
- Both comparison graphs and the interpretation/audit reports are present.
  Graph title/legend overlap and the regression plot's outlier-dominated axes
  are documented limitations.

The verification did not regenerate any benchmark output or rerun the grid.
The [config.json](./results/phase5_part2/downstream_evaluation_20261112T100259.626626Z/config.json),
[environment.json](./results/phase5_part2/downstream_evaluation_20261112T100259.626626Z/environment.json),
raw CSVs, summaries, paired tables, graphs, and original interpretation remain
unchanged. The requested research audit is the only run-directory file
intentionally updated for this task.

## 7. Classification findings

Unweighted averages are descriptive over the dataset/mechanism/rate/seed
result rows. The complete-data Random Forest has the highest average
classification accuracy (0.8037), precision (0.7002), recall (0.6168), F1
(0.6391), ROC-AUC (0.8254), and average precision (0.7054). The complete-data
arm is a no-synthetic-mask reference, not a fully observed oracle: natural
missing predictors still receive training-median fill.

Across 720 paired condition/model comparisons, NFCP-MI's mean accuracy
difference from the complete-data reference is -0.04049. The descriptive
paired differences are -0.03345 for mean, -0.04141 for median, -0.03729 for
KNN-5, -0.03253 for single iterative, -0.04019 for proper MICE, and -0.03579
for missForest. The differences are heterogeneous; this does not establish a
reliable ranking. NFCP-MI's paired accuracy difference worsens from -0.01407
at 10% missingness to -0.06597 at 50%. Dataset-level effects range from
near-zero for PC1 (+0.00024) to -0.08810 for Credit Approval.

## 8. Regression findings

House Prices is the only regression dataset. The complete-data Random Forest
descriptively averages MAE 19,172, RMSE 37,424, and R2 0.795. Imputed-data
Random Forest averages have higher errors and lower R2 in this run, but do
not show the extreme Linear Regression failures.

Proper MICE and NFCP-MI each have six catastrophic Linear Regression
condition rows (RMSE above 1,000,000 with negative R2), all under MNAR at
10%–40%. Single iterative has one such row under MAR at 50%, seed 12. The
remaining ordinary-scale rows at those rates show the failures are
condition-specific, not a monotone rate response. MICE and NFCP-MI arithmetic
mean errors are dominated by those outliers; their median Linear Regression
RMSEs are about 54,000. The per-condition and per-draw values are detailed in
the research audit and the raw `regression_results.csv`.

## 9. NFCP-MI findings

In this grid, NFCP-MI is close to proper MICE and median in mean paired
classification accuracy, and below mean, KNN-5, single iterative, and
missForest on that aggregate. It has both favorable and unfavorable
individual conditions. Its two-draw regression outcomes are highly unstable
in the flagged MNAR conditions, while its regression Random Forest average
remains much less extreme than Linear Regression. Predictive utility and
between-draw variation do not establish cellwise recovery accuracy or
calibrated uncertainty.

## 10. Feature-support instability investigation

The investigation reconstructed the exact House Prices source-data digest,
all nine relevant train/test mask-hash pairs, and all 33 selected imputation
draw metrics. Under the current evaluator and saved software versions,
recomputed MAE/RMSE/R2 matched every stored per-draw metric exactly.

No investigated training condition had a zero-observation feature; all
imputer inputs therefore had observed support for each predictor. Under MNAR,
two to five predictors were nevertheless constant among observed training
values while varying in the complete training data. The recurring features
were sparse porch, pool, and basement variables. SVD retained all 36
directions and numerical rank was 36; retained-spectrum condition numbers
were large but overlapped between catastrophic and ordinary-scale draws.
Reconstructed coefficient norms were large, and one test prediction
contributed 94%–100% of squared error for catastrophic MICE draws, 62%–100%
for catastrophic NFCP-MI draws, and 99.8% for the single-iterative failure.

This confirms prediction concentration and observed-support loss in rare
features for the selected conditions. It does **not** prove a unique cause.
The historical matrices and prediction traces were not saved, and the
controlled reconstruction cannot establish bitwise identity with those
unretained arrays. Large coefficients and weak matrix directions are
consistent with an unstable OLS explanation, but are not a proven causal
attribution. No feature removal, clipping, regularization, or other
methodology change was made.

See the full condition table, per-draw metrics, support details, rank and
conditioning ranges, out-of-range counts, and evidence classification in
[research_audit.md](./results/phase5_part2/downstream_evaluation_20261112T100259.626626Z/research_audit.md).

## 11. Reproducibility and provenance

The run records Python 3.11.9, NumPy 1.26.4, pandas 2.2.2,
scikit-learn 1.5.1, SciPy 1.15.3, dataset ID/version and data hash,
effective grid, seeds, imputation count, model configuration, and Git/source
provenance. The run config records a dirty worktree. The evaluator hash in
the preserved configuration (`b3c1f0ce...`) differs from the evaluator file
hash at audit time (`1b60dd69...`); the config predates the resumed segment
and does not pin the exact source for every segment. Exact full-run source
provenance therefore remains incomplete. The controlled reconstruction
corroborates the selected cases but cannot repair that historical gap.

The draft
[feature-support stability protocol](./research_protocols/feature_support_stability_preregistration.md)
has been preserved with an explicitly retrospective execution-reconciliation
addendum. It remains a draft and was not prospectively frozen before the
completed benchmark.

## 12. Limitations and unresolved issues

- Part 1 is an exploratory pilot with three datasets, two trials, and rates
  up to 30%, plus a single-condition patch; it is not the full planned
  confirmatory study.
- Part 2 used two seeds rather than the protocol draft's ten and two MI draws
  rather than twenty. There was no inner CV or confirmatory inference.
- The draft's support-aware feature treatments, numerical-rank OLS,
  training-CV SVD OLS, and training-CV Ridge arms were not executed.
- Regression conclusions are conditional on one numeric-only dataset.
- Historical imputed arrays and predictions are absent; reconstruction covers
  only the selected conditions and does not provide complete original
  provenance.
- The mechanism implementations are particular simulation choices; numeric
  predictors omit categorical information; test sets can be small/imbalanced.
- No NRMSE endpoint or confirmatory threshold is present in the downstream
  run. The draft's NRMSE>10 sentinel is descriptive-only. The proposed 5%
  non-inferiority margin has no scientific justification and was not used.

## 13. Supported and unsupported scientific claims

### Supported, with scope restricted to these saved runs

- The Part 1 pilot measured recovery error at synthetically hidden values on
  its three datasets and saved the resulting per-method outputs.
- Under the exact Part 2 grid, classification metrics are descriptively
  lower under imputation than the complete-data/no-synthetic-mask reference
  on average, with substantial variation by dataset and condition.
- The selected House Prices conditions reproduce the saved data hash,
  masks, and per-draw predictive metrics; the identified catastrophic
  predictions are dominated by one to a few test residuals.
- Some MNAR masks remove observed training support for sparse features even
  though no predictor has zero observed training values in the investigated
  conditions.

### Claims that must not be made

- NFCP-MI is a newly invented algorithm, generally superior, equivalent, or
  statistically non-inferior to another method.
- Nonzero posterior samples or predictive variation proves recovery accuracy
  or calibrated uncertainty.
- The reconstructed diagnostics establish the unique cause of the OLS
  failures or prove bitwise reproduction of historical imputed arrays.
- The observed averages generalize to other datasets, categorical predictors,
  other masks, or real-world missingness mechanisms.
- Any method's differences are statistically significant or satisfy a
  confirmatory margin.

## 14. Final Phase 5 completion status

**Phase 5 is closed as an exploratory computational and research-documentation
effort.** Part 1 pilot outputs and the completed Part 2 benchmark are preserved;
the catastrophic regression investigation was completed to the extent
permitted by saved artifacts and controlled reconstruction; benchmark
integrity and tables were independently verified; and the planned-versus-
executed protocol differences and limitations are documented.

This closure does not resolve scientific uncertainty or convert either run
into a confirmatory study. Any future confirmatory work requires a dated,
prospective protocol, broader replication (especially regression datasets),
more seeds and draws, pre-specified support-aware policies, and complete
per-segment provenance. No Phase 6 work was started.

## Exact result and report locations

- Part 1 pilot raw results: [imputation_benchmark_raw.csv](./results/phase5_part1_pilot_20261105T2245Z/imputation_benchmark_raw.csv)
- Part 1 pilot report: [imputation_benchmark_report.md](./results/phase5_part1_pilot_20261105T2245Z/imputation_benchmark_report.md)
- Part 1 metric patch: [imputation_benchmark_raw.csv](./results/phase5_part1_metric_patch_20261105T172333Z/imputation_benchmark_raw.csv)
- Part 2 configuration/environment/status: [config.json](./results/phase5_part2/downstream_evaluation_20261112T100259.626626Z/config.json), [environment.json](./results/phase5_part2/downstream_evaluation_20261112T100259.626626Z/environment.json), [run_status.json](./results/phase5_part2/downstream_evaluation_20261112T100259.626626Z/run_status.json)
- Part 2 raw results: [classification_results.csv](./results/phase5_part2/downstream_evaluation_20261112T100259.626626Z/classification_results.csv), [regression_results.csv](./results/phase5_part2/downstream_evaluation_20261112T100259.626626Z/regression_results.csv)
- Part 2 summaries and paired comparisons: [classification_summary.csv](./results/phase5_part2/downstream_evaluation_20261112T100259.626626Z/classification_summary.csv), [regression_summary.csv](./results/phase5_part2/downstream_evaluation_20261112T100259.626626Z/regression_summary.csv), [classification_paired_accuracy_vs_complete.csv](./results/phase5_part2/downstream_evaluation_20261112T100259.626626Z/classification_paired_accuracy_vs_complete.csv), [regression_paired_rmse_vs_complete.csv](./results/phase5_part2/downstream_evaluation_20261112T100259.626626Z/regression_paired_rmse_vs_complete.csv)
- Part 2 graphs: [classification_comparison.png](./results/phase5_part2/downstream_evaluation_20261112T100259.626626Z/classification_comparison.png), [regression_comparison.png](./results/phase5_part2/downstream_evaluation_20261112T100259.626626Z/regression_comparison.png)
- Part 2 interpretation and research audit: [interpretation.md](./results/phase5_part2/downstream_evaluation_20261112T100259.626626Z/interpretation.md), [research_audit.md](./results/phase5_part2/downstream_evaluation_20261112T100259.626626Z/research_audit.md)
- Retrospectively reconciled draft protocol: [feature_support_stability_preregistration.md](./research_protocols/feature_support_stability_preregistration.md)
