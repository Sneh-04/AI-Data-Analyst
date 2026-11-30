# Missingness-Induced Feature Support Loss and Downstream Stability

## Protocol status

**DRAFT / NOT FROZEN.** This document specifies a proposed study, not established
results. Items marked **Requires confirmation before protocol freeze** must be
resolved and time-stamped before any confirmatory benchmark is run. Existing
source code, historical benchmark outputs, and the operational NFCP-MI
implementation are not changed by this protocol.

NFCP-MI is used here as an operational name for the project's existing Bayesian
chained-equations implementation; it is not a claim that a new algorithm has
been introduced. No method is presumed to improve imputation accuracy or
prediction, and no superiority claim follows from the motivating diagnostic.

### Decision log (draft)

- **Supported by checked-out source** (`experiments/downstream_evaluation.py`):
  the evaluator has two classification model arms, `logistic_regression` and
  `random_forest`. Their explicit constructor parameters and shared condition
  seed are recorded in Section 5. The evaluator raises when a training
  predictor has no observed values; it does not currently implement a shared
  feature-exclusion rule.
- **Protocol policy adopted for evaluation design:** Exclude zero-observation
  predictors once, using the training partition's observed mask, from every
  method and downstream policy in that fold/condition. Retain and report the
  condition. This is a proposed fairness rule, not behavior validated by the
  current evaluator.
- **Descriptive-only sentinel:** `NRMSE > 10` is retained only as a descriptive
  extreme-failure flag. It is not a confirmatory endpoint; any future
  domain-specific threshold needs independent scientific justification.
- **Non-inferiority:** The proposed 5% relative RMSE margin is provisional and
  has no independent domain justification in the inspected repository. Unless
  co-investigators confirm a scientific rationale before freeze, make no
  confirmatory non-inferiority claim and report paired relative RMSE changes
  descriptively.
- **Version check:** A small synthetic posterior-sampling fixture was run in
  isolated scikit-learn 1.5.1 and 1.9.1 environments with matching Python,
  NumPy, SciPy, joblib, and threadpoolctl versions. It supports only the limited
  behavioral observations documented in Section 11; it does not reconcile the
  historical full environments or validate study-wide compatibility.
- **Still requires confirmation before freeze:** Select and pin the full
  benchmark environment; either obtain independent scientific justification
  for the provisional 5% margin or remove confirmatory non-inferiority claims;
  freeze all effective classifier parameters (including library defaults) and
  the classification metric set; justify any confirmatory regression endpoint;
  and complete investigator review/sign-off. No result from the small fixture
  is a scientific performance conclusion.

## 1. Research questions and hypotheses

The study has four linked experiments:

| Experiment | Research question | Hypothesis to be tested |
|---|---|---|
| **A. Posterior behaviour** | Does Bayesian Ridge introduce variation when the observed target feature is constant, nonconstant, or low variance? | With posterior sampling enabled, predictive draws may vary when the fitted predictive standard deviation is positive, including for a constant-zero observed target. Repeating a fixed seed should reproduce values; changing the seed should generally change sampled values. These are sampling hypotheses, not accuracy claims. |
| **B. Feature support** | What happens when masking removes every observed nonzero, rare, or otherwise informative training value? | Self-masking MNAR and higher missing rates may increase the frequency of observed-training support loss. The rate and predictive consequences must be measured, not assumed. |
| **C. Model stability** | How do truncated-SVD OLS and Ridge respond to completed data with weakly supported feature directions? | OLS may be sensitive to weak singular directions; training-only rank selection or regularization may alter that sensitivity. Neither improved stability nor improved prediction is assumed. |
| **D. Method fairness** | Do the same downstream treatments affect each imputation method consistently? | Treatment effects may vary by method and condition. All downstream treatments will be applied under identical rules to every method. |

## 2. Dataset scope and eligibility

Eligibility is determined from the registered dataset schema and task type
**before inspecting benchmark outcomes**. The pre-specified rule is the
downstream harness rule `n_numeric >= 2`, where `n_numeric` is the registry's
original numeric-predictor count. Numeric predictors are selected from the
loaded schema; the target is excluded. The harness also excludes `Id` from
`house_prices` as an identifier, leaving 36 numeric predictors from its 37
registered numeric fields. The target and identifier rules must remain fixed
throughout the study.

### Eligible datasets (13)

| Dataset | OpenML ID | Task | Registered numeric predictors | Eligibility note |
|---|---:|---|---:|---|
| adult | 1590 | Classification | 6 | Eligible |
| heart-statlog | 53 | Classification | 13 | Eligible |
| breast-w | 15 | Classification | 9 | Eligible |
| hepatitis | 55 | Classification | 6 | Eligible |
| cylinder-bands | 6332 | Classification | 18 | Eligible |
| credit-approval | 29 | Classification | 6 | Eligible |
| credit-g | 31 | Classification | 7 | Eligible |
| bank-marketing | 1461 | Classification | 7 | Eligible |
| wine-quality-red | 40691 | Classification | 11 | Eligible |
| diabetes | 37 | Classification | 8 | Eligible; registered sentinel zeros in `plas`, `pres`, `skin`, `insu`, and `mass` are treated as natural missing values, not measurements |
| telco-customer-churn | 42178 | Classification | 4 | Eligible; numeric-string conversion follows the registry |
| pc1 | 1068 | Classification | 21 | Eligible |
| house_prices | 42165 | Regression | 37 | Eligible; identifier `Id` is excluded, leaving 36 predictors |

There are **12 classification datasets and one regression dataset**. The
classification and regression analyses will be reported separately; their
metrics and estimands will not be pooled.

### Schema-based exclusions (recorded, not silently dropped)

| Dataset | OpenML ID | Task | Registered numeric predictors | Exclusion reason |
|---|---:|---|---:|---|
| dermatology | 35 | Classification | 1 | Fails the pre-specified minimum of two numeric predictors |
| mushroom | 24 | Classification | 0 | All registered predictors are categorical; fails numeric-predictor eligibility |
| soybean | 42 | Classification | 0 | All registered predictors are categorical; fails numeric-predictor eligibility |

These are schema-based exclusions, not exclusions based on missingness results
or predictive performance. The run manifest must list every excluded dataset
and its reason. If schema validation changes an eligibility decision, the
protocol must be amended before examining outcomes.

## 3. Experimental design and factors

The planned benchmark grid is the Cartesian product of:

- The 13 eligible datasets above.
- Missingness mechanisms: **MCAR**, **MAR**, and **MNAR**.
- Missingness rates: **10%, 20%, 30%, 40%, and 50%**.
- Outer split seeds: **11 through 20 inclusive**.
- Imputation methods: mean, KNN-5, iterative single, proper MICE, missForest,
  and NFCP-MI.
- The downstream policies in Section 5.

The 10 outer seeds are the replicate identifiers, not independent datasets.
Each dataset × mechanism × rate × seed defines one paired condition.
Use one outer split and one synthetic train/test mask per condition, shared
across methods and policies. Split and mask seeds must be deterministically
derived from the outer seed, dataset ID, mechanism, rate, partition, and fold;
the exact derivation and realized mask hashes must be saved.

Use the existing target-excluded numeric feature ordering and freeze it in the
run configuration. The existing masking definitions are the starting point:
MCAR uses constant cellwise probability; MAR uses the predeclared first
eligible numeric feature as the observed driver and leaves that driver
unmasked; MNAR uses each feature's own value in its missingness propensity.
The exact propensity equations, intercept calibration, row/mask repair rules,
and realized rates must be copied into the frozen configuration. If these
implementation details change, record a protocol amendment before outcome
analysis.

The principal outer split is 75% training and 25% test, using each outer seed.
Within outer training data, use **five-fold shuffled inner CV**: stratified
folds for classification tasks and shuffled K-folds for regression. Inner-fold
assignments are deterministic functions of the outer seed and are recorded.
Inner folds are model-selection partitions, not additional independent
replicates.

### Imputation draws

Use **20 imputations** for proper MICE and NFCP-MI, matching the existing
default. Mean, KNN-5, iterative single, and missForest produce one completed
dataset per condition under their pre-specified implementations; do not
replicate a deterministic completion and count copies as independent draws.
The same imputed datasets must be reused across downstream policy comparisons
within a method and condition. Save all per-draw predictions and metrics or
equivalent auditable summaries. Imputation draws remain nested within their
condition.

## 4. Imputation methods

Evaluate the six methods on identical incomplete predictors, with identical
outer splits and masks:

1. **Mean** imputation.
2. **KNN-5** imputation.
3. **Iterative single** Bayesian Ridge imputation without posterior sampling.
4. **Proper MICE** using Bayesian Ridge, posterior sampling, and its
   pre-specified bootstrap procedure.
5. **missForest** under the current benchmark implementation and its fixed
   seed/configuration.
6. **NFCP-MI**, the operational name for the current repeated Bayesian
   chained-equations implementation, using 20 draws.

Method settings, including estimator, iteration count, bounds, feature order,
bootstrap behavior, and random-state derivation, must be recorded verbatim in
the run configuration. Do not alter the imputation model as part of this
study. Binary and categorical predictors are not supported by this numeric
imputation comparison; categorical-predictor limitations are retained in
Section 12.

## 5. Downstream policies and support treatments

All downstream policies use the same model-fitting/evaluation code for all six
imputation methods. The ordinary downstream model receives the completed
numeric matrices. Complete-data results, if included, are reported separately
as an oracle/reference and are not an imputation method or part of method
comparisons.

### Regression policies

The following regression policies are separate, pre-specified arms:

1. **Baseline truncated-SVD OLS:** the current benchmark policy, centered
   train matrix and relative singular-value cutoff `1e-6`. This is a comparator,
   not a threshold claimed to be optimal. Historical runs using `1e-12` are
   not equivalent.
2. **Numerical-rank OLS:** retain singular values greater than
   `max(n, p) * machine_epsilon * largest_singular_value`, calculated from
   training data only.
3. **Training-CV SVD OLS:** select a relative cutoff from the fixed candidate
   grid `{1e-6, 1e-5, 1e-4, 1e-3, 1e-2}` using inner CV only.
4. **Training-CV Ridge:** select `alpha` from
   `{1e-4, 1e-3, 1e-2, 1e-1, 1, 10, 100, 1000, 10000}` using inner CV only.
   Feature and target standardization, where used, is fitted on inner-training
   rows and inverted for reported predictions. The exact Ridge solver and
   standardization implementation must be frozen before registration.

The candidate grids are **provisional** and require domain/statistical
justification before freeze. They may not be expanded, narrowed, or changed in
response to outer-test results.

### Primary support-aware treatment

For each outer condition, remove a predictor if it is **constant among the
observed outer-training values before imputation** (at least one observed value
and exactly one distinct value). Apply the resulting single feature subset to
every imputation method, completed training matrix, and outer test matrix in
that condition. This is a downstream treatment; it does not alter imputation
or force posterior values to any value. The analogous rule is applied
independently inside each inner-training fold during CV.

Before applying the observed-constant treatment or fitting any imputer, remove
every predictor with **zero observed training values** from the common predictor
set for that fold/condition. Use this same set for every imputation method and downstream policy in the
paired imputation comparison. The complete-data oracle/reference is reported
separately and is not included in that feature-removal treatment contrast.
Record the feature, fold/condition, and method-independent reason
(`zero_observed_training_values`), plus the number of such features. Retain the
condition in the evaluation; do not let an individual method retain or remove a
different feature. If no predictors remain, retain the condition in the run
record and mark every affected method/policy result unscorable with an explicit
reason; do not fabricate a predictor or silently omit the condition.

Zero-observation, observed-constant, and near-constant are distinct states.
A zero-observation feature has no observed training values and is excluded
uniformly before imputation. An observed-constant feature has at least one
observed training value and exactly one observed unique value; it is retained
in the baseline policy and removed only by the primary support-aware treatment.
The optional secondary low-support treatment remains separate and uses only
its separately frozen thresholds.

### Optional secondary support treatment

An optional, distinct arm may flag a predictor as low support if either:

- fewer than 20 observed training values remain, or
- fewer than five distinct observed training values remain.

These candidate thresholds are **provisional** and require confirmation
before protocol freeze. This treatment is evaluated separately from the
constant-feature treatment; do not combine flags or select thresholds from
test performance. If not confirmed before freeze, omit this secondary arm.
Within each condition and fold, every imputation method receives the same
feature subset.

### Classification policies

Apply the primary and, if frozen, secondary support treatments consistently
across the six methods. Report fixed downstream classifier performance under
the same train-only fitting rules in two separate arms:

1. **Logistic Regression:** `LogisticRegression(max_iter=2000,
   random_state=downstream_seed)`.
2. **Class-balanced Random Forest:** `RandomForestClassifier(n_estimators=30,
   random_state=downstream_seed, n_jobs=1, class_weight="balanced")`.

The evaluator derives the shared `downstream_seed` as:

```python
np.random.SeedSequence(
    [outer_seed, data_id, mechanism_index, rate_key, 4]
).generate_state(1, dtype=np.uint32)[0]
```

Here, `mechanism_index` is the index in `MAIN_MISSINGNESS_MECHANISMS` and
`rate_key = round(missing_rate * 100)`. The same condition seed is passed to
both classifiers and reused across imputation methods and draws. Keep both
arms; do not select whichever performs better after observing results.

The source does **not** explicitly set the remaining estimator parameters.
Logistic Regression's solver, penalty, `C`, tolerance, class-weight setting,
and other omitted arguments, and Random Forest's criterion, depth, feature
subsampling, leaf/split sizes, bootstrap behavior, and other omitted arguments
therefore depend on scikit-learn defaults. Do not invent values: record the
effective `get_params()` for both estimators under the selected, pinned
environment and resolve them before protocol freeze. The checked evaluator
uses `ObservedScaler` from `experiments/run_real_datasets.py`: center by the
finite-value mean and scale by the finite-value standard deviation, using a
scale of 1 when the standard deviation is zero. It fits this scaler on the
masked training matrix and applies it to train/test matrices. The nested-CV
implementation must fit its corresponding scaler independently in each
inner-training fold. The evaluator reports accuracy, precision, recall, F1,
ROC AUC, and PR AUC when defined; it does not currently report balanced
accuracy or log loss. For binary tasks it uses the larger sorted target label
as positive; for multiclass tasks it uses macro precision/recall/F1,
macro one-vs-rest ROC AUC, and macro average precision. The proposed
classification metric set and probability handling must therefore be
reconciled and frozen before registration. SVD OLS and Ridge policies apply
to regression only. No classification catastrophic endpoint is currently
specified.

## 6. Leakage prevention and nested CV

For every outer condition:

1. Create the outer train/test split before masking, preprocessing, support
   detection, or imputation.
2. Generate the fixed outer-training and outer-test masks using only the
   benchmark simulator. Store complete values separately for scoring/audit;
   never pass hidden values or mask probabilities to an imputer or predictive
   model.
3. For each inner fold, independently create incomplete inner-training and
   inner-validation partitions from outer-training rows. All methods and
   candidate policies in that fold receive the same masks.
4. Fit imputation using only the incomplete inner-training partition. Transform
   the inner-validation partition with that fitted imputer; do not fit or
   refit on validation values.
5. Fit feature scaling, support detection, and the downstream model using
   inner-training data only. Any target scaling is also fitted on
   inner-training targets only.
6. Select SVD or Ridge hyperparameters using only inner-validation performance.
   Average validation loss over the pre-specified imputation draws where a
   method has multiple draws; use the same fold assignments and draw-seed
   policy across candidate settings.
7. Refit the selected complete pipeline on the full outer-training partition,
   including imputation, scaling, and support selection.
8. Apply the fitted pipeline to the pre-masked outer test predictors and
   evaluate once against outer test targets. Outer test targets are not used in
   tuning, fitting, feature selection, or thresholds.

The outer test partition is untouched for model selection and fitting; its
predictors may be synthetically masked according to the pre-specified
condition and transformed by the fitted training pipeline. The mask simulator
may use complete values to realize MAR/MNAR, but the learning pipeline only
receives observed values and the resulting missingness pattern.

Any failure in an inner or outer pipeline must be logged with its condition,
method, policy, and reason. Do not silently drop failed candidates or
conditions; define failure handling before freeze.

## 7. Feature-support audit

For every feature, condition, and fold, record:

- Original training sample count and complete-data unique count/variance for
  simulation audit only.
- Number of observed training values, observed unique count, and observed
  variance before imputation.
- Number and fraction masked in training and test.
- Whether observed training support is constant while complete training truth
  varies, and whether every complete-data nonzero value was masked.
- For nonconstant support, the observed range and whether test values lie
  outside it.
- Whether each completed dataset is finite, the number of originally missing
  cells filled, and whether any observed value changed.
- For regression, singular values, retained rank, condition number, fitted
  coefficient norm, and extreme prediction diagnostics for each draw and
  downstream policy.

Truth-based support-loss labels are **audit outcomes only**. They must not
inform imputation, feature subset selection, hyperparameter selection, or
predictions. The deployable constant/low-support treatment uses observed
training data only.

## 8. Outcomes and definitions

### Descriptive regression extreme-failure sentinel

For a completed-dataset draw, define normalized RMSE as
`NRMSE = RMSE / SD(y_outer_train)`, where the denominator is calculated once
from the outer-training targets and reused for all methods and policies in the
condition. `NRMSE > 10` is a **descriptive extreme-failure sentinel only**. It
is not a confirmatory endpoint, acceptance criterion, or basis for a
significance claim. Any future confirmatory catastrophic threshold must be
distinct from this sentinel and independently justified before outcomes are
examined. Report the sentinel frequency by method, downstream policy,
condition, and draw (as a draw fraction for multiple-imputation methods), along
with the underlying untrimmed RMSE and predictions. If
`SD(y_outer_train) == 0`, NRMSE is undefined; report that case explicitly and
retain its raw error metrics.

No confirmatory primary downstream endpoint is selected in this draft.
Regression RMSE, classification metrics, and the sentinel are reported
descriptively until investigators pre-specify and justify an estimand before
protocol freeze. Do not average across unlike downstream models to define an
endpoint.

Because only one eligible regression dataset (`house_prices`) is registered,
regression summaries and any descriptive confidence intervals are conditional
on that dataset. A dataset-level population confidence interval cannot be
estimated from one regression dataset, and resampling its seeds does not
replace dataset-level replication. Any broader regression generalization
claim requires additional eligible regression datasets or must remain
explicitly unsupported.

### Predictive and stability outcomes

Report per-draw RMSE, MAE, and R-squared for regression. The classification
metric set must be reconciled with the checked evaluator before freeze: its
current metrics are accuracy, precision, recall, F1, ROC AUC, and PR AUC when
defined; balanced accuracy and log loss are proposed in this draft but are not
implemented in that evaluator. Report only the frozen, explicitly defined
metrics. Also report, without clipping:

- Prediction extrema and largest residuals.
- Singular spectrum, numerical rank, retained rank, and condition number.
- Coefficient norm and method/policy convergence or fitting failures.
- Metric mean, sample SD across imputation draws, and Monte Carlo standard
  error `SD / sqrt(m)` for multiple-imputation methods.

No classification catastrophic event is defined in this draft. Undefined
classification metrics and failed model fits must be reported with their
counts and reasons.

### Imputation and posterior outcomes

Report imputation errors only at synthetically hidden cells with known
simulation truth. These are reconstruction outcomes, not evidence of
real-world missing-value accuracy.

Experiment A uses separate, controlled fixtures with a **constant-zero**,
**nonconstant**, and **low-variance** target feature, each with fixed
conditioning predictors, a fixed missingness mask, and pre-specified random
seeds. Record for each masked target cell:

- Bayesian Ridge predictive mean and predictive standard deviation.
- Sampled imputed value and its draw seed.
- Same-seed reproducibility and different-seed variation.
- Observed-cell preservation and held-out truth error, reported separately.

The predictive mean/standard deviation must be captured at the estimator
prediction step (`return_std=True`) as well as recording the integrated
IterativeImputer output. Use the same fitting/sampling settings as the frozen
imputation methods. The synthetic version-compatibility check in Section 11
does not replace this separately pre-registered Experiment A. Exact fixture
size, data-generating equations, mask indices, and fixture seeds are
**Requires confirmation before protocol freeze** and must be fixed in a
fixture specification before running it.
Nonzero variation on a constant-zero observed feature demonstrates
posterior-predictive sampling under the fitted model; it does **not** show
accurate recovery of hidden values.

Predictive metric SD across imputations, its Monte Carlo error, uncertainty
from held-out test sampling, between-condition variation, and inferential
uncertainty pooled using Rubin's Rules are distinct quantities. Do not apply
Rubin's Rules to predictive metric variation. Rubin pooling is outside this
study unless a separate inferential estimand and analysis are registered.

## 9. Statistical analysis plan

### Pairing and estimands

All method and policy comparisons are paired on the same dataset, outer split,
mechanism, rate, seed, and generated masks. For support-treatment
comparisons, use the same completed data and imputation draw seeds under
baseline and support-aware policies. For regression, report the paired RMSE
difference and relative RMSE difference for each condition, method, and policy:

```text
relative_RMSE_change =
    (mean_draw_RMSE_support-aware - mean_draw_RMSE_baseline)
    / mean_draw_RMSE_baseline
```

The draw means are calculated within a condition and method; deterministic
methods have one draw. Report absolute RMSE changes, relative changes when
defined, per-dataset effects, and method-specific effects descriptively. Any
confidence intervals are descriptive uncertainty intervals, not a
confirmatory non-inferiority decision. Keep classification comparisons paired
and report changes in the frozen metrics using the same split, masks, and
downstream seed.

### Bootstrap and multiplicity

For multi-dataset descriptive summaries, use a hierarchical bootstrap with at
least 10,000 replicates: resample datasets with replacement, then resample
condition/seed units within each selected dataset with replacement. Keep
imputations nested within their condition; compute condition-level
draw-averaged outcomes before resampling conditions. If nested draw resampling
is used to quantify Monte-Carlo uncertainty, it must remain within the
selected condition and must not promote draws to independent experimental
units. Use a fixed bootstrap seed recorded in the protocol and run
configuration.

For the regression task, the single-dataset limitation above means a
dataset-level bootstrap has no informative between-dataset component.
Confidence intervals must be labeled conditional on `house_prices`; they do
not support generalization over datasets.

No confirmatory primary estimand or confirmatory secondary test family is
currently specified. If investigators later register confirmatory tests,
declare the complete family before freeze and apply Holm adjustment to
secondary comparisons. Until then, report method-by-policy interactions and
their descriptive uncertainty without confirmatory p-value claims. Do not
treat 20 imputation draws as independent datasets or use them as the sample
size for paired significance tests.

### Non-inferiority decision

The proposed **5% relative RMSE degradation margin is provisional**; the
repository provides no independent scientific or domain justification for
it. Do not describe 5% as a validated or scientifically acceptable loss. A
co-investigator/domain expert must provide an independent rationale before
the margin can support a confirmatory non-inferiority claim. If no such
justification is obtained before protocol freeze, remove confirmatory
non-inferiority claims and report the paired relative RMSE differences
descriptively as specified above. Never select or revise a margin after
examining benchmark results.

If a justified margin is approved through a dated pre-outcome amendment,
pre-specify its exact paired estimand, aggregation, one-sided confidence
interval and decision rule in that amendment. Until then there is no
non-inferiority decision rule. When baseline mean-draw RMSE is zero or no
greater than `1e-6 * SD(y_outer_train)`, relative change is undefined; report
the pair count and reason plus absolute RMSE change and RMSE normalized by
training-target SD. The `1e-6` floor is also provisional and must be confirmed
before any relative-effect analysis; do not silently replace denominators or
clip results.

## 10. Acceptance criteria and failure conditions

### Experiment A

The posterior-behaviour check passes only if:

- Repeated runs with the same fixture and seed reproduce predictive means,
  standard deviations, and sampled imputations within a pre-specified
  numerical tolerance.
- Different seeds yield different sampled values in at least one masked cell
  whenever predictive standard deviation is positive; report cases where
  variation does not occur.
- Observed cells remain unchanged.

Passing establishes behavior of the sampling implementation on the fixtures,
not imputation accuracy or downstream benefit.

### Safeguard evaluation

Until a confirmatory estimand and analysis are independently justified and
frozen, all downstream comparisons are descriptive. A numerical-stability
improvement alone does not establish predictive improvement. No result from
this study alone supports a claim that NFCP-MI is superior or that a method is
non-inferior.

### Failures and exclusions

The study is incomplete or invalidated for any planned confirmatory inference
if masks or splits differ by method/policy, hidden values enter fitting or
selection, outer test outcomes influence a decision, a dataset/condition is
silently omitted, draw metrics are missing, or provenance cannot be
reconstructed. Log all numerical failures, non-finite imputations, singular
fits, missing metrics, and exclusions. Apply the zero-observation feature rule
uniformly; if no predictors remain, report the retained but unscorable
condition/method/policy results explicitly. Do not remove difficult datasets
or conditions because of poor results. Any changes to eligibility,
thresholds, grids, estimands, or failure rules require a dated protocol
amendment before confirmatory analysis.

## 11. Environment and reproducibility requirements

### Verified version evidence

The active interpreter was verified as Python **3.11.9**, scikit-learn
**1.5.1**, NumPy **1.26.4**, and SciPy **1.15.3**. The checked-in
`experiments/requirements.txt` pins scikit-learn **1.7.2**, NumPy **2.3.5**,
and SciPy **1.16.3**. `experiments/environment_pins.txt` says the existing
pins are maintained in `requirements.txt` and adds no version pins.
Historical Study 2 v4
(`experiments/results/rubin_coverage_full_v4/environment.json`) records Python
**3.14.5**, scikit-learn **1.9.1**, NumPy **2.5.3**, and SciPy **1.18.1**.
These are different environments; the active runtime is not the requirements
environment or historical v4 environment. This discrepancy is also noted in
`experiments/proposals/RUBIN_STUDY2_METHODOLOGY_AUDIT.md` and
`experiments/proposals/RUBIN_STUDY2_REVIEW_DRAFT.md`.

### Isolated Bayesian Ridge compatibility fixture

A small synthetic fixture—not a dataset experiment or benchmark—was run under
isolated Python 3.11.9 environments with scikit-learn **1.5.1** and **1.9.1**.
Both environments used NumPy **1.26.4**, SciPy **1.15.3**, joblib **1.4.2**,
and threadpoolctl **3.6.0**. The 1.9.1 environment also installed
`narwhals 2.28.0`. The historical v4 combination (Python 3.14.5, NumPy 2.5.3,
SciPy 1.18.1, scikit-learn 1.9.1) was not reproduced in this check.

The fixed fixture had 64 rows, two complete conditioning predictors, and
three targets: an all-zero observed feature whose masked truth values were
nonzero, a nonconstant feature, and a low-variance feature. The same nine
zero-based row indices (`3, 10, 17, 24, 31, 38, 45, 52, 59`) were masked in
each target. `BayesianRidge` used `max_iter=300`, `tol=1e-3`,
`alpha_1=alpha_2=lambda_1=lambda_2=1e-6`, unset initial alpha/lambda,
`compute_score=False`, `fit_intercept=True`, `copy_X=True`, and
`verbose=False`. The `IterativeImputer` used `missing_values=np.nan`,
`sample_posterior=True`, `max_iter=10`, `tol=1e-3`,
`n_nearest_features=None`, `initial_strategy="mean"`,
`imputation_order="ascending"`, `skip_complete=False`,
`min_value=-inf`, `max_value=inf`, `verbose=0`, `add_indicator=False`, and
`keep_empty_features=False`, with seeds 101 and 202; seed 101 was repeated.
The effective `get_params()` for both estimators matched across the tested
versions.

| Target feature | Predictive SD range, 1.5.1 | Predictive SD range, 1.9.1 | SD across nine masked cells, seed 101 (1.5.1 / 1.9.1) | Max same-seed cross-version imputed-cell difference |
|---|---:|---:|---:|---:|
| All-zero observed | 0.0001953–0.0002004 | 0.0001954–0.0001999 | 0.00019922 / 0.00019915 | 0.00000269 |
| Nonconstant | 0.029129–0.029898 | 0.029143–0.029814 | 0.891415 / 0.891367 | 0.00027862 |
| Low variance | 0.0001953–0.0002004 | 0.0001954–0.0001999 | 0.00017752 / 0.00017679 | 0.00000320 |

For the first masked cell (row index 3), the imputed values for seeds 101 and
202, respectively, were:

| Target feature | Seed 101 (1.5.1 / 1.9.1) | Seed 202 (1.5.1 / 1.9.1) |
|---|---|---|
| All-zero observed | -0.00018599 / -0.00018554 | -0.00022329 / -0.00022273 |
| Nonconstant | -1.40576785 / -1.40573645 | -1.39772054 / -1.39770933 |
| Low variance | 0.00013401 / 0.00013353 | -0.00001204 / -0.00001216 |

Direct `BayesianRidge.predict(return_std=True)` predictive-mean ranges over
the nine masked rows were 0 to 0 for the all-zero feature, -1.39325517 to
1.04959840 for the nonconstant feature, and -0.00005870 to 0.00006644 for
the low-variance feature; those means matched exactly between tested versions.
The largest cross-version predictive-standard-deviation differences were
0.00000174 (all-zero), 0.00026053 (nonconstant), and 0.00000174 (low
variance).

In both versions, seed-101 results were exactly reproducible, seed changes
altered sampled imputed values, and all originally observed values were
unchanged. No warnings were captured during the three `IterativeImputer` runs
per version, and direct `BayesianRidge` fits emitted no warnings. Maximum absolute
seed-101-versus-202 differences were 0.00029183 / 0.00029313 for the
all-zero-observed feature, 0.09350167 / 0.09314759 for the nonconstant feature,
and 0.00052218 / 0.00051854 for the low-variance feature (1.5.1 / 1.9.1).
Predictive means matched exactly in this fixture; predictive standard
deviations and imputed draws were close but not bitwise identical across
versions.

This fixture shows similar posterior-sampling behavior on these synthetic
inputs, not full version compatibility, imputation accuracy, calibrated
uncertainty, or downstream performance. Nonzero samples for the all-zero
observed feature demonstrate sampling under the fitted model only; they do not
show recovery of its hidden values. The observed small cross-version
differences are not, by themselves, evidence of a bug. Select and freeze one
benchmark environment after reviewing the different requirements and
historical environments. Do not modify or overwrite historical outputs.

Every new run must store:

- Git commit/revision, dirty-worktree boolean, and a hash of the complete
  worktree status (including untracked paths).
- SHA-256 hashes of all source files used by the run, including imputation,
  preprocessing, masking, evaluation, and runner code.
- Exact Python, NumPy, pandas, SciPy, scikit-learn, and other relevant
  dependency versions.
- Dataset source/version, downloaded/canonical data hash, feature/target
  schema, and post-filter predictor list.
- Full configuration, policy grids, thresholds, CV assignments, all random
  seeds, masks/hashes, imputation count, and failure/exclusion records.
- Separate output directory for each run; never overwrite or resume a
  historical run.

Historical artifacts without a verified source revision must be labeled
**legacy/unverified provenance**. Do not pool them with new results or present
them as equivalent replications.

## 12. Limitations

- The registered eligible set has 12 classification datasets but only one
  regression dataset. Regression uncertainty across datasets is therefore
  unidentified; broad regression claims require more eligible datasets.
- Categorical predictors are not handled by the numeric imputation comparison.
  Mixed datasets are evaluated on eligible numeric predictors only; categorical
  columns are excluded, not silently ordinalized as if that were validated
  categorical imputation.
- MCAR/MAR/MNAR are simulated mechanisms. Their controlled results do not
  establish performance under every real missingness process.
- A feature constant among observed training values can be detected without
  leakage, but the fact that its hidden complete values varied is available
  only to the simulator for retrospective audit.
- Posterior-predictive variation is not the same as recovery accuracy,
  calibrated uncertainty, or useful predictive variation.
- Results depend on the frozen imputation, scaling, mask, downstream model,
  and software-version choices. Sensitivity analyses are secondary unless
  pre-registered.
- The operational NFCP-MI label does not imply a novel or universally
  validated algorithm.

## 13. Pre-registration freeze checklist

Do not begin confirmatory benchmark execution until each item is resolved,
dated, and stored with the protocol:

- [ ] Confirm the 13 eligible datasets, 12 classification / 1 regression
      assignments, three schema-based exclusions, identifier handling, and
      natural-missing sentinel rules.
- [ ] Freeze the exact masking equations, driver feature/order, calibration,
      mask repair rules, and seed-derivation scheme.
- [ ] Freeze outer split and inner-fold construction, including all seeds and
      fold-generation rules.
- [ ] Review the limited 1.5.1/1.9.1 synthetic compatibility fixture; select
      and pin one full benchmark environment after reconciling the active
      runtime, requirements, and historical v4 metadata.
- [ ] Freeze imputation settings, draw count (20 for proper MICE and NFCP-MI),
      draw seeds, and per-draw data/metric retention.
- [ ] Confirm the provisional SVD and Ridge candidate grids and the exact
      train-only preprocessing/scaling procedure for Ridge.
- [ ] Confirm primary constant-feature treatment. Decide whether to include
      the separate secondary low-support treatment and, if so, freeze its
      provisional thresholds.
- [ ] Acknowledge the zero-observation feature policy and freeze the explicit
      no-predictors-remain failure disposition.
- [ ] Freeze both classification arms and their effective parameters under the
      selected scikit-learn version; reconcile the proposed and implemented
      classification metrics.
- [ ] Keep `NRMSE > 10` descriptive only. Any separate confirmatory
      catastrophic threshold requires independent domain justification and
      approval before outcomes.
- [ ] Obtain an independent rationale for the provisional 5% RMSE margin
      before any confirmatory non-inferiority claim. If unavailable, remove
      that claim and retain paired relative RMSE differences as descriptive.
- [ ] Confirm the provisional `1e-6 * SD(y_outer_train)` denominator floor
      before reporting relative RMSE differences.
- [ ] Specify the controlled posterior fixture sizes, data-generating
      equations, missing-cell indices, seeds, and numerical tolerances.
- [ ] Freeze the bootstrap seed, replicate count, and resampling hierarchy.
      If confirmatory secondary tests are proposed, declare their Holm family
      before protocol freeze.
- [ ] Acknowledge the single-regression-dataset limitation and restrict
      regression generalization claims accordingly or add eligible regression
      datasets in a protocol amendment before outcomes are examined.
- [ ] Confirm all methods receive the same masks, support subsets, nested-CV
      rules, and downstream policies; keep complete-data results separate.
- [ ] Confirm run provenance fields, immutable new output directories, and
      the **legacy/unverified provenance** label for historical artifacts.
- [ ] Record protocol version, date, responsible investigators, approvals, and
      any amendments before running the first confirmatory experiment.

## 14. Retrospective execution reconciliation

**Added 2026-11-13, after the Phase 5 Part 2 benchmark. This is a retrospective
reconciliation, not a prospective preregistration, protocol freeze, or dated
pre-outcome amendment.** The protocol above remains a draft of the planned
follow-up study. The completed benchmark is an exploratory evaluation and
must not be represented as having followed this protocol in full.

The actual execution is recorded in
`experiments/results/phase5_part2/downstream_evaluation_20261112T100259.626626Z/config.json`,
its environment metadata, run status, and raw result files. The following
differences are explicit:

| Protocol item | Planned design | Actual completed run | Reconciliation |
|---|---|---|---|
| Dataset and condition coverage | 13 eligible datasets, 10 seeds (11–20), 3 mechanisms, 5 rates | 13 datasets (12 classification, 1 regression), seeds 11 and 12, 3 mechanisms, 5 rates; 390 conditions | Full dataset/mechanism/rate grid ran, but only two of ten planned seeds. |
| Split and tuning | 75/25 outer split plus five-fold shuffled inner CV | One 75/25 split per seed; stratified for classification; no inner CV | The evaluated methods/models were fixed; no tuning or CV-based policy selection was performed. |
| Imputation methods and baseline | Six imputers; complete-data reference separated from imputation methods | Mean, median, KNN-5, single iterative, proper MICE, missForest, NFCP-MI, and a complete-data/no-synthetic-mask reference | The complete-data arm is a paired reference in the raw tables, not an imputation method. |
| Multiple imputation | 20 draws for proper MICE and NFCP-MI | 2 draws for each; per-draw prediction metrics and diagnostics saved | Draw count is lower than planned and is not sufficient to characterize posterior variation. |
| Regression policies | Baseline SVD OLS, numerical-rank OLS, training-CV SVD OLS, training-CV Ridge | Centered truncated-SVD OLS with relative cutoff 1e-6 and Random Forest only | The three additional regression policies were not executed. |
| Feature-support treatments | Common zero-observation feature removal; primary observed-constant removal; optional low-support arm | No support-aware feature removal; imputers were fit on the full selected numeric predictor set, and zero-observation failures would be recorded as failures | Support diagnostics below are retrospective only. They did not alter the completed benchmark. |
| Classification outcomes | Freeze metrics and effective estimator parameters before protocol freeze | Accuracy, precision, recall, F1, ROC-AUC, and average precision (`pr_auc`) where defined; Logistic Regression and class-balanced Random Forest | Reported outcomes and estimator defaults are descriptive implementation choices, not prospectively frozen protocol decisions. |
| Missingness and preprocessing | Freeze existing mechanisms and equations, then use common masks and train-only fitting | MCAR, first-numeric-feature-driven MAR, and feature-wise self-masking MNAR; separate train/test masks shared across methods; train-only imputer/scaler fitting | This implements the configured downstream benchmark mechanism, but does not make the mechanisms universal representations of MCAR/MAR/MNAR. |
| Statistical inference | Future confirmatory estimands, bootstrap plan, and multiplicity family to be frozen | Descriptive tables only; no confirmatory estimand, inferential test family, or confidence interval | No superiority, equivalence, or non-inferiority conclusion is authorized. The proposed 5% margin remains unjustified and unused. |
| Extreme-failure sentinel | NRMSE > 10 retained as descriptive-only sentinel | Not a configured endpoint in the completed downstream outputs | Do not retroactively treat it as a pass/fail criterion or confirmatory result. |
| Provenance | Exact source hashes and environment for every execution segment | Config/environment and source hashes exist, but the saved evaluator hash predates the resumed run's current evaluator; config states the worktree was dirty | Provenance for the complete resumed execution is incomplete. A controlled reconstruction may corroborate selected behaviors but cannot repair historical provenance. |

Resolved as facts about the completed exploratory run: the dataset grid, seeds,
rates, mechanisms, method/model arms, two-draw setting, metrics, and saved
result paths are specified by the run artifacts. Still unresolved for a
future confirmatory study: investigator sign-off; a frozen full environment;
the ten-seed and 20-draw design; inner-fold construction; the support-removal
rules and zero-predictor disposition; the extra OLS/Ridge arms and their
candidate grids; classification metric/parameter pre-specification; primary
estimands and multiplicity; domain justification for any non-inferiority
margin; and source provenance that pins every resumed segment.

The original protocol text and checklist are retained for historical context.
The benchmark outputs have not been amended to make them appear conformant.
Any future confirmatory work requires a separately dated, prospective
protocol version and a new immutable results directory.
