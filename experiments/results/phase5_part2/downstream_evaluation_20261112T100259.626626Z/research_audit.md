# Phase 5 Part 2: Final Research Audit

Initial audit: 2026-11-12; regression diagnosis added: 2026-11-13
Audited run: `downstream_evaluation_20261112T100259.626626Z`

## 1. Executive summary

The saved run is complete: all 390 configured conditions produced 6,240 result
rows. The classification CSV contains 5,760 rows across 360 conditions; the
regression CSV contains 480 rows across 30 conditions. The run status is
`completed`, with no dataset failures. Independent checks found no duplicate
result keys, no failed rows, no missing method/model combinations, and no
non-finite required metrics.

The summary tables and paired-comparison tables reproduce from the raw CSVs.
Stored draw-level metrics reproduce each row's reported mean and sample
standard deviation. The existing interpretation's headline row counts and
paired-mean comparisons also match the raw data.

The principal descriptive result is that the complete-data/no-synthetic-mask
baseline has the highest average classification metrics. NFCP-MI is close to
some imputation methods on average, but its mean paired accuracy difference
from the baseline is -0.04049 (about -4.05 percentage points). That difference
worsens from -0.01407 at a configured 10% missingness rate to -0.06597 at
50%.

The regression results expose a serious instability. On House Prices, proper
MICE and NFCP-MI each produce six catastrophic Linear Regression rows with
RMSE above 1,000,000 and negative R2. Their average errors are consequently
dominated by a small number of MNAR conditions, even though their median
Linear Regression RMSE is about 54,000. Random Forest does not show these
catastrophic rows in this run, but its imputed-data averages still trail the
complete-data baseline.

The selected regression conditions were reconstructed using the matching
OpenML data digest and saved mask hashes; all 33 reconstructed per-draw
regression metrics matched the raw records exactly. Reconstructed OLS
diagnostics show full retained rank but large condition numbers, high
coefficient norms, and one-to-few test residuals dominating catastrophic SSE.
These observations support a numerical-instability concern but do not prove a
unique causal mechanism; the original imputed matrices and predictions were
not retained.

These are exploratory, condition-specific predictive findings, not
confirmatory claims about imputation accuracy or general superiority. The
run has only two seeds and two draws, just one regression dataset, and a
provenance gap between the source hash stored in the original run config and
the evaluator source present at audit time. The completed data product is
auditable; the evidence is not sufficient for broad confirmatory conclusions.

## 2. Verified experimental design

The unchanged [config.json](./config.json) specifies 13 OpenML datasets:

- Classification: Adult, Bank Marketing, Breast-W, Credit Approval, Credit-G,
  Cylinder Bands, Diabetes, Heart-Statlog, Hepatitis, PC1, Telco Customer
  Churn, and Wine Quality Red.
- Regression: House Prices.

Each dataset has three mechanisms (MCAR, MAR, MNAR), five configured rates
(10%, 20%, 30%, 40%, 50%), and seeds 11 and 12. This yields 360 classification
conditions and 30 regression conditions. The split is 75/25; classification
is stratified. Each condition has the same eight methods and two downstream
models, hence 16 result rows.

Methods are the complete-data/no-synthetic-mask baseline, mean, median,
5-neighbor KNN, single iterative imputation, proper MICE, missForest, and
NFCP-MI. The classification models are Logistic Regression and Random Forest;
the regression models are Linear Regression and Random Forest. The saved
config records 30 trees for downstream Random Forest, class balancing for the
classification forest, 15 trees and two iterations for missForest, and
training-only truncated-SVD OLS with a relative singular-value cutoff of
1e-6 for Linear Regression.

Only numeric predictors are used; the target is excluded. Natural missing
predictor values are filled with training-fold medians before synthetic
masking. The configured mask policy creates separate train and test masks
from the same dataset/mechanism/rate/seed condition and reuses them across
methods and models. The fitted scaling transformations and imputers use
training data only; test data is transformed, not used to fit them. The
audited rows have identical train/test mask hashes and seed metadata within
each condition.

The mechanism implementation is specific, rather than a universal
representation of each missingness class:

- MCAR samples cells at the configured target probability.
- MAR uses the first eligible numeric feature as a fully observed driver for
  masking the other numeric features.
- MNAR makes each feature's missingness depend on that feature's own values.

The masks act on predictors, not the outcome. The configured rate is a target;
the realized rate can differ because of random draws, naturally missing cells,
and mask-repair rules. The realized train and test fractions are retained in
the raw rows.

Proper MICE uses posterior-sampling BayesianRidge chained equations with
bootstrap-resampled training rows. NFCP-MI uses the configured service
imputer. Each is evaluated on two completed datasets, with the downstream
metrics computed separately on each draw and then summarized by their mean
and sample standard deviation; there is no Rubin pooling. Single-draw methods
have one metric record.

The binary classification implementation reports precision, recall, and F1
for the lexicographically higher class; the six-class Wine Quality task uses
macro averages. ROC-AUC is computed from model probabilities, and the saved
`pr_auc` is average precision. Regression reports MAE, RMSE, and R2 in the
dataset's target units.

## 3. Completeness and audit validation

| Task | Expected conditions | Verified conditions | Expected and observed rows | Failed rows | Duplicate keys |
|---|---:|---:|---:|---:|---:|
| Classification | 360 | 360 | 5,760 | 0 | 0 |
| Regression | 30 | 30 | 480 | 0 | 0 |
| Total | 390 | 390 | 6,240 | 0 | 0 |

For every condition, the audit verified all eight methods and both task models,
the expected mechanism/rate/seed values, completed status, and a unique
`dataset, mechanism, missing_rate, seed, method, model` key. Every required
metric is finite. All 390 condition groups preserve common mask hashes and
derived seed metadata across methods and models.

For every raw result row, the audit parsed `draw_metrics_json` and
`draw_diagnostics_json`. Their lengths match `n_draws`; the stored draw
metrics reproduce the row-level metric means and sample standard deviations.
There are no null draw metrics, and diagnostics record no changes to observed
cells. Multiple-imputation rows have two draws; other methods have one.

Classification and regression summary tables were recomputed from the raw
rows using the saved grouping and mean, sample-standard-deviation, and count
statistics. Both tables matched. The paired accuracy and paired RMSE tables
were independently rebuilt by condition and model against `complete_data`;
both matched. The key counts and paired means in the existing
[interpretation.md](./interpretation.md) matched the raw data to its displayed
rounding.

Both existing graphs are present and use method-by-rate means and standard
deviations from completed rows. Their visible trends agree with the raw
aggregates, but their display limitations are recorded in section 9. No
historical CSV, graph, config, status, or interpretation file was regenerated
or changed for this audit.

## 4. Classification findings

The table gives unweighted means over dataset, mechanism, rate, and seed rows.
Each reported classification metric row is already the mean over that
condition's two imputations for MICE/NFCP-MI.

| Method | Logistic Regression accuracy | Random Forest accuracy | Logistic Regression ROC-AUC | Random Forest ROC-AUC |
|---|---:|---:|---:|---:|
| Complete-data baseline | 0.7954 | 0.8037 | 0.8208 | 0.8254 |
| Mean | 0.7667 | 0.7655 | 0.7621 | 0.7685 |
| Median | 0.7616 | 0.7547 | 0.7523 | 0.7555 |
| KNN-5 | 0.7650 | 0.7596 | 0.7619 | 0.7576 |
| Single iterative | 0.7692 | 0.7649 | 0.7716 | 0.7669 |
| Proper MICE | 0.7580 | 0.7608 | 0.7438 | 0.7506 |
| missForest | 0.7634 | 0.7642 | 0.7674 | 0.7593 |
| NFCP-MI | 0.7575 | 0.7606 | 0.7443 | 0.7513 |

The complete-data Random Forest has the highest descriptive average for
accuracy (0.8037), precision (0.7002), recall (0.6168), F1 (0.6391), ROC-AUC
(0.8254), and average precision (0.7054). This ranking is descriptive, not a
significance result.

Paired accuracy differences against the complete-data row, averaged over 720
condition/model pairs per method, are:

| Imputation method | Mean paired accuracy difference |
|---|---:|
| Mean | -0.03345 |
| Median | -0.04141 |
| KNN-5 | -0.03729 |
| Single iterative | -0.03253 |
| Proper MICE | -0.04019 |
| missForest | -0.03579 |
| NFCP-MI | -0.04049 |

NFCP-MI is not the best average imputation method on accuracy in this grid.
Its paired accuracy is lower than mean by 0.00705, KNN-5 by 0.00321, single
iterative by 0.00797, and missForest by 0.00471; it is essentially tied with
proper MICE (-0.00030) and slightly above median (+0.00092) in mean paired
difference. NFCP-MI exceeds these competitors in only 35.7% to 48.5% of
paired condition/model rows, depending on the comparator. These small,
heterogeneous differences do not establish a reliable ranking.

Random Forest has the highest complete-data mean accuracy (0.8037 versus
0.7954 for Logistic Regression). Under imputation, the two models' average
accuracy rankings vary by method and differences are generally smaller:
Logistic Regression is slightly higher for mean, median, KNN-5, and single
iterative; Random Forest is slightly higher for MICE, missForest, and NFCP-MI.
For NFCP-MI, mean accuracy is 0.7575 for Logistic Regression and 0.7606 for
Random Forest. Model effects are descriptive and depend on the dataset and
condition; they do not imply a general model advantage.

NFCP-MI's dataset-level paired accuracy differences versus the baseline
identify substantial heterogeneity:

| Dataset | Mean paired accuracy difference |
|---|---:|
| Credit Approval | -0.08810 |
| Wine Quality Red | -0.07348 |
| Diabetes | -0.06458 |
| Cylinder Bands | -0.05969 |
| Heart-Statlog | -0.05711 |
| Adult | -0.03846 |
| Telco Customer Churn | -0.02857 |
| Hepatitis | -0.02735 |
| Breast-W | -0.02424 |
| Credit-G | -0.01720 |
| Bank Marketing | -0.00739 |
| PC1 | +0.00024 |

PC1 is near parity on average, while Credit Approval has the largest average
drop. The best individual NFCP-MI difference is +0.05128 for Hepatitis,
MAR, 40%, seed 12, Random Forest; the worst is -0.21875 for Wine Quality
Red, MNAR, 50%, seed 11, Random Forest. A favorable individual condition does
not reverse the overall descriptive pattern.

## 5. Regression findings

House Prices is the only regression dataset. The following are unweighted
means across its 30 mechanism/rate/seed conditions. Errors are in the target
dataset's numeric units.

| Method | Linear Regression MAE | Linear Regression RMSE | Linear Regression R2 | Random Forest MAE | Random Forest RMSE | Random Forest R2 |
|---|---:|---:|---:|---:|---:|---:|
| Complete-data baseline | 22,597 | 46,089 | 0.686 | 19,172 | 37,424 | 0.795 |
| Mean | 31,198 | 53,775 | 0.574 | 25,196 | 45,874 | 0.694 |
| Median | 31,799 | 54,395 | 0.564 | 25,762 | 46,540 | 0.684 |
| KNN-5 | 28,507 | 50,514 | 0.624 | 24,911 | 45,419 | 0.693 |
| Single iterative | 29,766 | 84,308 | -4.937 | 24,276 | 44,232 | 0.711 |
| Proper MICE | 1,674,342 | 29,973,611 | -1,387,879 | 26,008 | 46,894 | 0.674 |
| missForest | 28,930 | 53,148 | 0.579 | 27,395 | 51,077 | 0.599 |
| NFCP-MI | 1,369,605 | 23,110,826 | -610,353 | 26,018 | 46,611 | 0.678 |

For Random Forest, the complete-data baseline has the lowest mean MAE and
RMSE and highest mean R2. Imputed-data Random Forest results remain finite
and do not have negative R2 in this run, but their average errors are higher
and R2 lower than the baseline. Single iterative is the closest imputed
Random Forest by average RMSE (44,232 versus 37,424).

Linear Regression is much more vulnerable to extreme outcomes. Proper MICE
and NFCP-MI each have six of 30 Linear Regression condition rows with RMSE
above 1,000,000 and negative R2. All six for each method occur under MNAR at
configured rates from 10% through 40%. Proper MICE's maximum is RMSE
483,275,100 and R2 -35,488,490 at MNAR 30%, seed 12. NFCP-MI's maximum is
RMSE 263,493,880 and R2 -10,539,891 at MNAR 30%, seed 11. Single iterative
has one catastrophic Linear Regression row at MAR 50%, seed 12 (RMSE
1,064,578; R2 -166.23). There are no such catastrophic Random Forest rows.

The outliers dominate arithmetic means. For Linear Regression, proper MICE's
mean RMSE is 29,973,611 but its median is 54,073; NFCP-MI's mean is
23,110,826 but its median is 53,984. In paired RMSE difference versus the
baseline across both models, MICE's mean is +14,968,500 while its median is
about +6,369; NFCP-MI's mean is +11,537,000 while its median is about +5,411.
The R2 mean differences are correspondingly extreme (-693,940 for MICE and
-305,177 for NFCP-MI), while the median differences are -0.0827 and -0.0653.
These means should not be read as typical performance without the distribution
and the catastrophic cases.

The observed association of extreme errors with MNAR and Linear Regression is
important but does not identify a cause. A plausible hypothesis is that
extreme imputed predictor values or instability in an unregularized linear
fit amplify extrapolation. The historical completed feature matrices and
prediction traces were not saved, so this cannot be tested directly on the
original fitted arrays. The controlled reconstruction in section 15 checks
related diagnostics but does not prove a historical causal explanation.

## 6. NFCP-MI findings

NFCP-MI has mixed classification results. Across the 720 paired
condition/model comparisons, it averages 0.04049 lower accuracy than the
complete-data baseline. Its mean paired accuracy is near proper MICE and
median, and below mean, KNN-5, single iterative, and missForest in this
particular grid. PC1 is near parity on average, and some isolated conditions
are favorable; Credit Approval, Wine Quality Red, and Diabetes show the
largest average accuracy losses.

NFCP-MI's average paired classification accuracy difference is more negative
for MAR and MNAR than for MCAR. It becomes more negative with increasing
configured missingness rate. This supports a descriptive statement about
these simulated masks, not a universal mechanism ranking.

For regression, NFCP-MI's Random Forest mean RMSE is 46,612 and mean R2 is
0.678, compared with 37,424 and 0.795 for the complete-data Random Forest.
Its Linear Regression outcomes are highly unstable: six catastrophic rows
under MNAR drive its mean RMSE and R2 far from their medians. Thus the results
do not support claiming that NFCP-MI is reliably better than competing
imputers or robust for this regression setting.

Between-draw variation is visible, but only two draws were used:

| Task / method | Metric | Mean row-level draw SD | Median row-level draw SD | Maximum | Rows with nonzero draw SD |
|---|---|---:|---:|---:|---:|
| Classification / NFCP-MI | Accuracy | 0.01260 | 0.00707 | 0.09359 | 639/720 |
| Classification / proper MICE | Accuracy | 0.01273 | 0.00588 | 0.10399 | 644/720 |
| Regression / NFCP-MI | RMSE | 4,602,000 | 1,063 | 105,648,191 | 60/60 |
| Regression / proper MICE | RMSE | 3,948,520 | 1,306 | 117,885,052 | 60/60 |

These are between-draw sample standard deviations for two completed datasets,
not confidence intervals or reliable estimates of the full imputation
distribution. Regression draw-SD means are also dominated by the same
catastrophic conditions. Predictive utility, including these draw metrics,
does not establish that missing predictor values were recovered accurately.

## 7. MCAR, MAR, and MNAR comparisons

Mean NFCP-MI paired accuracy differences versus complete data, averaged over
datasets, rates, seeds, and the indicated downstream model, are:

| Mechanism | Logistic Regression | Random Forest |
|---|---:|---:|
| MCAR | -0.02834 | -0.03726 |
| MAR | -0.04277 | -0.04594 |
| MNAR | -0.04242 | -0.04623 |

MCAR has the least negative average in this experiment; MAR/MNAR are more
negative. The exact ordering is not consistent enough to establish that one
mechanism is generally easier. The MAR implementation uses a single
feature-order-dependent driver; the MNAR implementation is self-masking on
each predictor. These are particular synthetic mechanisms, not exhaustive
representatives of MAR or MNAR.

For regression, the mean paired RMSE difference for NFCP-MI is about +2,697
under MCAR, +6,298 under MAR, and +34,601,892 under MNAR. Proper MICE is about
+2,748, +7,842, and +44,894,897, respectively. The very large MNAR means are
driven by the six outlying Linear Regression rows per method. They should not
be interpreted as stable average effects of MNAR across regression problems:
there is only one regression dataset.

## 8. Missingness-rate analysis

The mean paired NFCP-MI accuracy difference versus complete data and mean
accuracy by configured rate are:

| Configured rate | Complete-data mean accuracy | NFCP-MI mean accuracy | NFCP-MI paired accuracy difference |
|---:|---:|---:|---:|
| 10% | 0.7993 | 0.7853 | -0.01407 |
| 20% | 0.8004 | 0.7725 | -0.02785 |
| 30% | 0.7998 | 0.7586 | -0.04123 |
| 40% | 0.7990 | 0.7457 | -0.05335 |
| 50% | 0.7993 | 0.7333 | -0.06597 |

All imputation methods show a descriptive decline in mean classification
accuracy as the configured rate rises. For example, NFCP-MI falls from
0.7853 at 10% to 0.7333 at 50%; mean imputation falls from 0.7860 to 0.7436.
The paired baseline difference is preferable to interpreting the small
baseline fluctuations by rate, because each baseline row is paired within a
condition and the downstream seed is condition-derived.

Realized rates are not exactly the configured targets. Across unique
classification conditions, mean realized train/test missing fractions by
configured rate are:

| Configured rate | Mean train fraction | Mean test fraction |
|---:|---:|---:|
| 10% | 9.74% | 9.78% |
| 20% | 19.48% | 19.59% |
| 30% | 29.26% | 29.35% |
| 40% | 39.09% | 39.03% |
| 50% | 48.67% | 48.81% |

The observed fraction varies by dataset, split, and mechanism; these averages
are not exact realized rates for every condition. In regression, average
paired RMSE effects for MICE/NFCP-MI are not monotone in configured rate
because the MNAR catastrophic rows occur at 10%-40%, but not 50%.

## 9. Important anomalies and instability

1. **Catastrophic regression predictions.** The 13 million to 483 million
   RMSE values and extremely negative R2 values are real finite outputs in the
   raw results, not missing rows or plotting artifacts. They are concentrated
   in Linear Regression with MICE/NFCP-MI under MNAR and must remain visible.
2. **Outlier-sensitive averages.** For MICE/NFCP-MI, the Linear Regression
   RMSE mean is orders of magnitude above its median. The paired means and
   plot axes are therefore strongly influenced by a small number of cases.
3. **Classification imbalance and small test sets.** The smallest
   classification test set is Hepatitis with 39 rows. Wine Quality Red has
   six classes, including one representing only 0.5% of the test set. Across
   datasets, test class proportions range from 0.5% to 93.2%. Metrics on
   these small/rare classes can be highly variable even when finite.
4. **Graph legibility.** Both PNGs visibly place the figure title in the same
   top area as the shared legend, causing overlap. The regression Linear
   Regression MAE/RMSE/R2 panels use linear axes dominated by the extreme
   MICE/NFCP-MI values; ordinary-scale method differences become difficult
   to see. The graphs were not regenerated or edited.
5. **Aggregation scope.** Classification graph error bars aggregate across
   datasets, mechanisms, and seeds; regression graph error bars aggregate
   across mechanisms and seeds for one dataset. They are standard deviations,
   not confidence intervals, and the graphs do not separate mechanisms.
6. **Baseline interpretation.** `complete_data` means no synthetic cells are
   hidden; natural missing predictor values are still filled with training
   medians. The shared scaler is fit on the masked training fold and applied
   to each method, including this baseline. Thus baseline rows are
   condition-specific paired controls, not independent replications or a
   single universal "perfectly observed" score.
7. **Source provenance.** The saved config records commit
   `af695b46fa470d9bdb6326337cf22f0283ccb4dc`, `worktree_dirty: true`, and
   evaluator hash
   `b3c1f0ce2f382d42728fe21675f27846f180a3005b9e506e1b9a7b53101f1d7e`.
   The evaluator file at audit time hashes to
   `1b60dd69fb8b00b21310f462d775c700f46b34bc358b671840f2c8f5d0d72e18`.
   The config was preserved from the original partial run, so it does not
   provide a single hash for the resumed evaluator. The audit-start worktree
   had 42 modified tracked paths and 62 untracked paths across project
   documentation, experiments, frontend, and ml-service; all were preserved.
   The run status runtime (3,848.2 seconds) is the recorded successful
   invocation time, not a cumulative wall-clock duration across interruptions.

## 10. Limitations

- The evaluation uses two seeds and one 75/25 holdout split per seed. It has
  no repeated/nested cross-validation, bootstrap confidence intervals, or
  inferential tests. The paired tables are differences, not evidence of
  statistical significance.
- Multiple-imputation methods use only two draws. This is insufficient to
  characterize posterior variability or stabilize Monte Carlo estimates.
- There is one regression dataset, so regression conclusions do not generalize
  across datasets. Classification datasets range from 155 to 48,842 records
  and have markedly different class balances; the descriptive averages weight
  dataset-condition rows equally, not by test-set size.
- Predictors are numeric-only. House Prices uses 36 numeric predictors and
  excludes categorical columns and the `Id` field; other excluded categorical
  predictors are listed in the raw rows. The results describe this restricted
  representation.
- The MAR mask depends on the first eligible numeric predictor, making the
  simulated pattern depend on feature ordering. MNAR is a self-masking
  predictor mechanism. Conclusions are conditional on these mask generators
  and their calibration/repair rules.
- Binary precision, recall, and F1 use the lexicographically higher label as
  positive; the multiclass dataset uses macro averaging. Across-dataset means
  therefore combine different class semantics and imbalance regimes.
- The complete-data arm is a no-synthetic-mask baseline, not a ground-truth
  imputation-quality reference for naturally missing cells. The study
  measures downstream prediction, not cellwise recovery against known
  missing values.
- The very large regression values require follow-up. Historical imputed
  matrices and prediction traces were not retained. The retrospective
  controlled reconstruction below reproduces the selected masks and saved
  per-draw metrics, but it does not recover the original historical arrays or
  establish a single cause.
- The run's saved source hash predates the resumed evaluator source, and the
  worktree was dirty. The saved config and result rows are auditable, but the
  config does not pin the exact resumed source; exact end-to-end source
  provenance is incomplete.

## 11. Defensible research claims

The evidence supports the following limited statements:

- Under this exact numeric-only, two-seed grid, mean downstream classification
  metrics decline as synthetic predictor missingness increases from 10% to
  50%.
- The complete-data/no-synthetic-mask baseline has the highest unweighted
  average classification metrics in this run. Imputed methods have lower
  average accuracy, with heterogeneous condition-level differences.
- NFCP-MI is near parity with median and proper MICE in mean paired
  classification accuracy here, and below mean, KNN-5, single iterative,
  and missForest on that aggregate. It has favorable and unfavorable
  individual conditions.
- In the one House Prices dataset, Random Forest avoids the catastrophic
  Linear Regression values observed for single iterative, MICE, and NFCP-MI,
  but imputed-data Random Forest averages still trail the complete-data
  baseline.
- Proper MICE and NFCP-MI show severe, condition-specific Linear Regression
  instability under the implemented MNAR patterns. These results warrant
  diagnosis before relying on such configurations.

These are descriptions of this completed grid only. They are not estimates
of universal method performance.

## 12. Claims that must not be made

The saved results do not support claims that:

- NFCP-MI is a newly invented algorithm, generally superior, or generally
  inferior to every comparator.
- Predictive scores prove that the imputer recovered the hidden feature
  values accurately, or that its uncertainty is calibrated.
- Nonzero posterior/draw variation proves valid recovery or useful
  uncertainty.
- Any method is statistically significantly better, non-inferior, or
  equivalent. No confirmatory margin, confidence interval, hypothesis test,
  or multiplicity correction was used.
- The observed differences generalize to unseen datasets, categorical
  predictors, other splits, other MAR/MNAR definitions, or multiple
  regression problems.
- The enormous finite regression outputs are harmless or should be averaged
  away. They are substantive failures to report and investigate.

No NRMSE metric is present in this downstream output; no threshold-based
NRMSE conclusion is made.

## 13. Recommended next experiments

1. In a future separately versioned run, retain per-draw imputed matrices or
   auditable distribution summaries, prediction traces, out-of-training-range
   counts, and leverage/conditioning diagnostics for these flagged conditions.
   The selected conditions were retrospectively reconstructed for this audit;
   no historical arrays were saved, and no existing outputs were clipped or
   changed.
2. Repeat regression on several additional datasets with numeric and
   appropriately encoded categorical predictors. Predefine how dataset-level
   estimates will be weighted and report dataset-specific results alongside
   any aggregate.
3. Increase independent seeds/splits and MI draws based on a precision or
   power rationale. Estimate between-seed, between-draw, and between-dataset
   variability separately.
4. Add direct masked-cell recovery evaluation on known observed cells, with
   separate metrics for point recovery, distribution preservation, and
   uncertainty calibration. Keep these separate from downstream predictive
   utility.
5. Define primary estimands, comparisons, multiplicity handling, and
   uncertainty intervals before a confirmatory run. Do not reuse a provisional
   non-inferiority margin without scientific justification.
6. Refine the figures in a future report: separate mechanisms or clearly
   label their aggregation, prevent title/legend overlap, and use an explicit
   scale or robust companion panel for catastrophic regression values while
   retaining the raw linear-scale results.
7. Record the exact source hash and execution settings for every resumed
   segment in future runs, without changing historical configs.

## 14. Final research readiness assessment

**Computational readiness: complete.** The full 390-condition grid is present,
all 6,240 expected rows are complete and unique, all required metrics and
draw records validate, and the summary/paired tables match the raw results.

**Scientific readiness: exploratory only.** The classification results
support descriptive comparisons within this grid. The regression findings
are constrained by one dataset and dominated in some model-method conditions
by catastrophic errors. Two seeds and two draws do not support confirmatory
inference. The source-hash mismatch also limits exact provenance for the
resumed run. The selected regression conditions have now been reconstructed
with matching source data, masks, and per-draw metrics; this confirms the
prediction-concentration and support observations below, but does not restore
missing historical matrices or prove a unique numerical cause. Additional
stability diagnostics and broader, pre-specified experiments are required
before making general or confirmatory claims.

No Phase 6 work or preregistration changes were started in this audit.

## 15. Retrospective feature-support and regression diagnosis

### Diagnostic scope and procedure

The diagnosis covered all 16 Linear Regression rows for proper MICE and
NFCP-MI under MNAR at 10%, 20%, 30%, and 40%, seeds 11 and 12, plus the single
iterative-imputation row under MAR at 50%, seed 12. The raw rows and their
per-draw MAE, RMSE, and R2 records were inspected in
[regression_results.csv](./regression_results.csv).

The OpenML House Prices dataset was fetched into a temporary cache outside the
repository and matched the saved `dataset_sha256` exactly:
`b214efc1b289b5675b9f84316549c2a3f44cfaaa1f51ea2f4d0bcdd34fe33882`.
Using the run's 75/25 seed-based split, 36 numeric predictors (excluding
`Id`), training-median handling of natural missingness, saved mask-seed
derivation, and the existing mask and imputation implementations, all nine
targeted train/test mask-hash pairs matched the raw rows. The saved
`environment.json` versions (Python 3.11.9, NumPy 1.26.4, pandas 2.2.2,
scikit-learn 1.5.1, SciPy 1.15.3) also match the active diagnostic runtime.

The current evaluator reconstructed 33 completed-dataset draws (two draws for
each of the 16 selected MICE/NFCP-MI result rows, and one single-iterative
draw). Recomputed MAE, RMSE, and R2 matched every saved per-draw metric
exactly at the stored floating-point values; maximum absolute metric
difference was 0. This is a **controlled reconstruction**, not evidence that
the original completed matrices were persisted or are bitwise identical.
The selected imputed matrices and predictions were not saved by the
historical run, and the evaluator hash in the preserved config differs from
the evaluator hash at audit time. Thus the reconstruction strongly corroborates
the selected execution behavior but does not close the full resumed-run
provenance gap.

### Exact condition and per-draw results

The following table summarizes each saved raw result row. The draw-specific
RMSE/R2 columns are parsed from that row's `draw_metrics_json`; its exact
per-draw MAE and other stored fields remain in the linked raw CSV. “Mean” is
the saved average over one or two draws, not a pooled inference estimate.

| Method | Mechanism | Rate | Seed | Train/test masked | Draw 0 RMSE / R2 | Draw 1 RMSE / R2 | Saved mean RMSE / R2 |
|---|---|---:|---:|---:|---:|---:|---:|
| iterative_single | MAR | 50% | 12 | 49.60% / 49.54% | 1.065e+06 / -166.2329 | n/a | 1.065e+06 / -166.2329 |
| mice_proper | MNAR | 10% | 11 | 10.05% / 9.92% | 44,386.5 / 0.7232 | 45,731.5 / 0.7061 | 45,059.0 / 0.7146 |
| mice_proper | MNAR | 10% | 12 | 10.04% / 10.10% | 4.896e+07 / -3.537e+05 | 5.110e+07 / -3.853e+05 | 5.003e+07 / -3.695e+05 |
| mice_proper | MNAR | 20% | 11 | 19.79% / 20.18% | 1.589e+08 / -3.550e+06 | 5.946e+07 / -4.968e+05 | 1.092e+08 / -2.023e+06 |
| mice_proper | MNAR | 20% | 12 | 19.95% / 20.10% | 6.724e+07 / -6.671e+05 | 7.974e+07 / -9.383e+05 | 7.349e+07 / -8.027e+05 |
| mice_proper | MNAR | 30% | 11 | 30.12% / 29.56% | 4.517e+07 / -2.866e+05 | 5.785e+07 / -4.702e+05 | 5.151e+07 / -3.784e+05 |
| mice_proper | MNAR | 30% | 12 | 29.81% / 30.16% | 5.666e+08 / -4.738e+07 | 3.999e+08 / -2.360e+07 | 4.833e+08 / -3.549e+07 |
| mice_proper | MNAR | 40% | 11 | 39.93% / 40.49% | 64,425.3 / 0.4168 | 62,227.6 / 0.4559 | 63,326.5 / 0.4363 |
| mice_proper | MNAR | 40% | 12 | 39.87% / 39.27% | 1.098e+08 / -1.778e+06 | 1.511e+08 / -3.371e+06 | 1.304e+08 / -2.574e+06 |
| nfcp_mi | MNAR | 10% | 11 | 10.05% / 9.92% | 44,690.6 / 0.7194 | 43,890.5 / 0.7293 | 44,290.6 / 0.7243 |
| nfcp_mi | MNAR | 10% | 12 | 10.04% / 10.10% | 1.422e+08 / -2.984e+06 | 2.124e+07 / -6.656e+04 | 8.172e+07 / -1.525e+06 |
| nfcp_mi | MNAR | 20% | 11 | 19.79% / 20.18% | 3.643e+07 / -1.864e+05 | 8.283e+07 / -9.641e+05 | 5.963e+07 / -5.753e+05 |
| nfcp_mi | MNAR | 20% | 12 | 19.95% / 20.10% | 1.307e+07 / -2.520e+04 | 1.383e+07 / -2.820e+04 | 1.345e+07 / -2.670e+04 |
| nfcp_mi | MNAR | 30% | 11 | 30.12% / 29.56% | 3.382e+08 / -1.607e+07 | 1.888e+08 / -5.008e+06 | 2.635e+08 / -1.054e+07 |
| nfcp_mi | MNAR | 30% | 12 | 29.81% / 30.16% | 1.149e+08 / -1.947e+06 | 1.459e+08 / -3.142e+06 | 1.304e+08 / -2.545e+06 |
| nfcp_mi | MNAR | 40% | 11 | 39.93% / 40.49% | 63,227.6 / 0.4383 | 64,832.7 / 0.4094 | 64,030.1 / 0.4238 |
| nfcp_mi | MNAR | 40% | 12 | 39.87% / 39.27% | 1.643e+08 / -3.984e+06 | 1.225e+08 / -2.214e+06 | 1.434e+08 / -3.099e+06 |

Proper MICE has six catastrophic condition rows (RMSE > 1,000,000) and NFCP-MI
has six; the remaining two rows per method (10%/40%, seed 11) are not
catastrophic. The single-iterative MAR 50% seed-12 row is also catastrophic.
This pattern is not monotone in the configured rate: both methods have
ordinary-scale rows at 10% and 40% with seed 11, while several seed-12 rows
are catastrophic at those same rates.

### Support and imputed-feature diagnostics

**Confirmed by controlled reconstruction:** no investigated training
condition had a predictor with zero observed training values. The smallest
observed support count across all nine conditions was 503 (MAR 50%, seed 12);
within the eight MNAR conditions it was 630 (MNAR 40%, seed 12). Thus the
imputers did not encounter a fully unsupported training column in these
conditions.

Observed-constant predictors whose complete training values varied were
present in every MNAR condition: two at 10%, three at 20%, three to five at
30%, and four to five at 40%, depending on seed. The recurring names were
`PoolArea`, `BsmtHalfBath`, `3SsnPorch`, `LowQualFinSF`, and `ScreenPorch`.
The MAR 50%, seed-12 condition had no observed-constant predictor. Under the
protocol's still-provisional descriptive low-support rule (fewer than 20
observations **or** fewer than five distinct observed values), 7–12 predictors
were flagged per investigated condition. These counts are audit summaries
only: no feature was removed and no method received a different feature set.

For each reconstructed draw, imputed cells were compared in original feature
units with that feature's observed training min/max. Among catastrophic MICE
draws, 798–4,171 training imputations and 290–1,371 test imputations fell
outside those observed ranges. The corresponding NFCP-MI ranges were
804–4,200 and 286–1,350. Ordinary-scale draws also had many such values, at
similar rates. Common features among the out-of-range counts were the sparse,
zero-heavy porch/pool/basement variables listed above. Out-of-range values
are confirmed; their presence alone does not explain the catastrophic
predictions or demonstrate inaccurate recovery.

### OLS rank, conditioning, coefficients, and prediction concentration

**Confirmed by controlled reconstruction:** every one of the 33 completed
training matrices had 36/36 retained SVD directions at the evaluator's
relative cutoff of 1e-6 and numerical rank 36. There was no observed rank drop
or zero-support column. The retained-spectrum condition numbers were large:
60,265–216,587 for catastrophic MICE draws, 54,234–163,502 for its
ordinary-scale draws; 74,322–216,732 for catastrophic NFCP-MI draws,
77,951–201,758 for its ordinary-scale draws; and 767,007 for the
single-iterative draw. The large overlap between catastrophic and
ordinary-scale draw ranges means condition number alone does not discriminate
the failures. The numerical ranks are not deficient, but the retained
matrices have weak directions and are potentially sensitive.

The retained singular-value ranges make the conditioning concrete. For
catastrophic MICE draws, the largest singular value ranged from 84.56 to
128.94 and the smallest from 0.0005604 to 0.001420; for ordinary-scale MICE
draws, the ranges were 87.70–100.03 and 0.0006118–0.001617. Catastrophic
NFCP-MI draws ranged from 86.71–122.87 and 0.0005645–0.001167 respectively;
ordinary-scale NFCP-MI draws ranged from 88.71–100.40 and 0.0004976–0.001141.
The single-iterative draw had largest/smallest singular values 80.53 and
0.00010499. The values support weak-direction sensitivity as a possibility,
not a unique explanation for the extreme errors.

Reconstructed coefficient L2 norms were 35.9 million–157.7 million for
catastrophic MICE draws, 27.95 million–134.4 million for catastrophic NFCP-MI
draws, and 663.8 million for the single-iterative draw. The maximum absolute
predictions reached 10.80 billion (MICE), 6.461 billion (NFCP-MI), and 20.16
million (single iterative). The largest MICE and NFCP-MI predictions occurred
at MNAR 30%, with seed 12 and seed 11 respectively, matching the worst raw
rows' condition.

The prediction-residual decomposition directly confirms that a very small
number of test predictions dominate squared error. Across catastrophic
draws, the largest single squared residual contributed 94.16%–100% of total
SSE for MICE and 61.60%–100% for NFCP-MI; the five largest contributed at
least 99.999% for both. In the single-iterative failure, the largest residual
alone contributed 99.784% of SSE. Thus the huge RMSEs are not broad,
uniformly elevated errors: one to a few test predictions dominate these
particular condition/draw failures.

Between-draw variation is material in several failures. For example, the
proper-MICE MNAR 20%, seed-11 draw RMSEs are 158.9 million and 59.46 million;
NFCP-MI at MNAR 10%, seed 12 yields 142.2 million and 21.24 million. Two draws
are not enough to estimate the full imputation distribution, and different
downstream scores do not imply that either draw recovers hidden feature values.

### Evidence classification and causal interpretation

- **Confirmed by saved raw data:** the 13 catastrophic condition-level rows,
  exact train/test missing fractions, per-draw metrics, and nonzero draw
  variation listed above.
- **Confirmed by controlled reconstruction:** the source-data digest,
  all nine split/mask hash pairs, all 33 per-draw MAE/RMSE/R2 values, the
  support counts, imputed-value range checks, SVD rank/condition diagnostics,
  coefficients, and residual concentration.
- **Plausible explanation, not proven:** imputation draws on sparse,
  zero-heavy predictors may alter weak feature directions; retained
  ill-conditioned OLS then produces extreme coefficients and one or a few
  extreme test predictions. The concentration in residuals and large
  coefficient norms are consistent with this mechanism, but do not establish
  which feature or imputation step caused the extreme predictions.
- **Not testable with currently saved artifacts:** bitwise comparison with the
  original historical imputed matrices; the original row-level predictions
  and residuals; leverage/Cook's distance or exact influence diagnostics for
  historical fits; and a unique causal attribution to posterior draws,
  specific features, SVD directions, or the mask mechanism.

No values were clipped, no features were removed, and no model or imputation
method was changed. The diagnosis is retrospective and descriptive. It does
not justify a safeguard or benchmark-methodology change within this run.
