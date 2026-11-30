# Phase 6 Part 1 statistical methodology audit

## Executive summary

The current Phase 6 Part 1 analysis is broadly coherent for an exploratory audit of the preserved Phase 5 benchmark, but it is not fully defensible as a confirmatory inferential study. The main methodological problem is not the use of dataset-seed units as the primary comparison unit; that is a reasonable choice for the preserved benchmark. The problem is that the analysis still reports paired t-tests for regression conditions where the sample size is only n=2, and the Markdown report says underpowered groups are omitted even though the CSVs still contain those tests.

This means the current implementation should not be treated as a final confirmatory statistical analysis. It can be used as an exploratory summary of the saved Phase 5 benchmark if the report is corrected to state explicitly that the benchmark is underpowered for regression inference and that significance tests are restricted to defensible groups. Independent repeated experiments are still required before any stronger claim is warranted.

## Audit findings

### 1) Definition of one independent observation

- Severity: major
- Evidence:
  - The script builds its analysis around `dataset`, `seed`, `mechanism`, `missing_rate`, `model`, and `method` in `phase6_statistical_validation.py`.
  - `summarize_long_form()` groups by `task`, `dataset`, `mechanism`, `missing_rate`, `model`, `method`, and `metric` for the primary dataset-level summary.
  - `_build_significance_table()` pivots by `index=["dataset", "seed"]` and compares method vs complete-data performance within that matched unit.
  - The generated outputs (for example `statistical_summary.csv`) show `scope` values like `dataset_seed_units` and `cross_dataset` rather than treating MI draw rows as individual observations.
- Why it matters:
  - The correct unit is not a raw row, not a single MI draw, and not an individual metric cell repeated within the same dataset/seed condition.
  - Using dataset-seed units avoids pseudo-replication from repeated masks or repeated draws on the same experimental condition.
- Correction required:
  - Yes, but only as clarification and documentation; the code is largely correct on this point.
- Recommended correction:
  - Make the primary analysis unit explicit in both the script and the Markdown report: one independent observation = one dataset/seed condition within a fixed mechanism, missingness rate, model, and metric.
  - Emphasize that MI draws are not independent experimental units.

### 2) Dataset, seed, mechanism, rate, model, and method matching

- Severity: none
- Evidence:
  - `pivot_table(index=["dataset", "seed"], columns="method", values="value")` ensures paired comparisons are matched on the same dataset and seed.
  - The data are then filtered by `mechanism`, `missing_rate`, `model`, and `metric` before running a paired comparison.
  - The code keeps `classification` and `regression` analyses separate in `_prepare_long_form()` and in the reports.
- Why it matters:
  - This is the key safeguard against comparing non-equivalent experimental conditions.
- Correction required:
  - No change required.
- Recommended correction:
  - Continue to keep the paired unit fixed to `(dataset, seed, mechanism, missing_rate, model, metric)` rather than pooling across different seed or mechanism definitions.

### 3) Accidentally treating correlated dataset-seed observations as independent

- Severity: minor
- Evidence:
  - The observed dataset-seed rows are not independent across datasets because datasets differ in distribution and difficulty; the code does not pretend otherwise.
  - The summary is split by mechanism and missingness rate, which prevents averaging over fundamentally different missingness mechanisms.
  - The cross-dataset summary is descriptive and does not claim that the selected dataset set is a random sample from a broader population.
- Why it matters:
  - It matters because pooled dataset-seed values can be treated as a descriptive average over the observed benchmark, but not as a population estimate.
- Correction required:
  - Not necessarily a change to the code, but the report should continue to say explicitly that the summary is over the observed benchmark grid, not over a population of datasets.
- Recommended correction:
  - Add a sentence in the report that all cross-dataset averages are conditional on the exact Phase 5 dataset subset and should not be interpreted as universal performance estimates.

### 4) Paired comparisons are genuinely matched

- Severity: none
- Evidence:
  - For each `(dataset, seed, mechanism, missing_rate, model, metric)`, the script aligns method values from the same output row and computes paired differences.
  - The paired difference calculation in `_paired_difference()` respects the metric direction (higher-is-better vs lower-is-better).
  - The paired bootstrap interval uses the vector of paired differences, not row-wise random sampling of independent observations.
- Why it matters:
  - This is the required design for a paired statistical comparison.
- Correction required:
  - No change required.
- Recommended correction:
  - None beyond keeping the existing matched-unit logic.

### 5) Paired t-tests with the available sample sizes

- Severity: critical
- Evidence:
  - `significance_tests.csv` includes many regression rows with `n = 2`.
  - Example rows from the generated output: regression `rmse` comparisons under `MAR`, `0.1`, `linear_regression`, `n = 2`.
  - The script computes paired t-tests in `_build_significance_table()` without an explicit `n >= 3` guard.
- Why it matters:
  - A paired t-test with n=2 is not remotely defensible for inferential testing. It is unstable, weakly identified, and not a reliable basis for decision-making.
  - The same issue applies to any regression significance test with only one dataset and two seeds.
- Correction required:
  - Yes, required.
- Recommended correction:
  - Do not generate paired t-tests for any condition with fewer than 3 independent matched units.
  - For regression with only one dataset and two seeds, report descriptive comparisons only. The CSV should not include p-values or significance claims for those rows.
  - If one insists on a nonparametric paired test for tiny n, Wilcoxon signed-rank is still not credible with n=2 and should still be omitted unless the sample size is sensibly larger.

### 6) Bootstrap resampling unit and paired structure

- Severity: minor
- Evidence:
  - `_paired_bootstrap_ci()` samples from the paired-difference vector itself, preserving the paired structure.
  - This is appropriate for a paired bootstrap on the matched condition differences.
- Why it matters:
  - This is correct when there are enough independent matched differences to bootstrap.
- Correction required:
  - No correction required to the bootstrap logic itself.
- Recommended correction:
  - Keep the bootstrap paired-difference unit, but require a minimum reasonable count before reporting the interval. With n=2, the bootstrap interval is not informative and should be omitted.

### 7) t-based confidence intervals with small n

- Severity: major
- Evidence:
  - The code checks `if values.size >= 3` before computing t-based mean CIs, which is appropriate.
  - The concern is not the code logic in the CI generation; it is that the report and significance tables still include underpowered comparisons and the report text overstates the inferential situation.
  - In the generated regression results, the paired t-tests and p-values are nevertheless reported with n=2.
- Why it matters:
  - A 95% t-based CI with n=2 is not a stable estimate of uncertainty; it is essentially a small-sample approximation with no meaningful calibration under the actual design.
- Correction required:
  - Yes, if the implementation is to be used as a final report.
- Recommended correction:
  - Restrict CIs and p-tests to groups with enough independent units. For the current preserved benchmark, the regression conditions are not large enough for inferential statistics beyond descriptive summaries.

### 8) Cohen's dz calculation

- Severity: none
- Evidence:
  - `_build_effect_table()` computes paired deltas and then `mean_delta / sd_delta` on those differences.
  - This is the standard paired Cohen's d_z for within-subject/paired designs.
- Why it matters:
  - This is the correct scale for paired differences, assuming the differences are computed over matched units.
- Correction required:
  - No change required.
- Recommended correction:
  - Keep the paired-difference formulation. Do not compute standardized effect sizes over raw method values rather than paired differences.

### 9) Holm correction family

- Severity: minor
- Evidence:
  - The script groups p-values by `(task, metric, model, mechanism, missing_rate)` and applies Holm adjustment within that family.
  - This is a reasonable family definition because it controls multiplicity across planned comparisons within the same metric/mechanism/rate family.
- Why it matters:
  - This avoids a severe multiple-testing problem while preserving interpretability.
- Correction required:
  - The core logic is acceptable, but it should be applied only to defensible comparisons (not n=2 regression tests).
- Recommended correction:
  - Keep the Holm step-down adjustment, but filter out underpowered groups before testing and before adjusting.

### 10) Complete-data comparisons are reference comparisons, not imputation methods

- Severity: none
- Evidence:
  - The code treats `complete_data` as the baseline in paired comparisons, with explicit reference labeling, not as an imputation method.
  - The report also distinguishes the complete-data condition as a reference condition and not a missing-data imputation arm.
- Why it matters:
  - This is statistically correct and avoids the mistake of comparing a reference condition as if it were an imputation method.
- Correction required:
  - No code change required.
- Recommended correction:
  - Keep the reference framing in the report and avoid language that implies complete-data is just another imputer.

### 11) Classification and regression kept separate

- Severity: none
- Evidence:
  - `classification_results.csv` and `regression_results.csv` are processed separately by `_load_result_tables()` and `_prepare_long_form()`.
  - The summary and significance tables explicitly retain `task` as a column and do not pool classification and regression metrics together.
- Why it matters:
  - This is essential because MAE/RMSE and accuracy are on different scales and meaning.
- Correction required:
  - No change required.
- Recommended correction:
  - Keep classification and regression separated throughout.

### 12) Consistency between the Markdown report and the CSV values

- Severity: critical
- Evidence:
  - The report text says: "The historical benchmark contains too little replication to support a stable paired-test inference for most settings. No inferential tests are reported for groups that would be underpowered or degenerate under the actual design."
  - But the generated `significance_tests.csv` still contains regression p-values with `n = 2` for many conditions.
  - The generated report is therefore not fully consistent with the actual CSV values.
- Why it matters:
  - It creates a contradiction between the claims in the narrative and the statistical outputs.
  - This is especially problematic because a reader could interpret the CSV as a valid inferential table when the design is actually underpowered.
- Correction required:
  - Yes, required.
- Recommended correction:
  - Either remove underpowered regression rows from the CSV before finalization, or add a clear disclaimer to both the report and the CSV that the entries are descriptive only and not actual confirmatory inference.
  - The safer option is to filter out tests with too few degrees of freedom and leave only descriptive regression summaries for the preserved benchmark.

## Overall recommendation

- Recommendation: needs corrections before closure as a final Phase 6 Part 1 statistical report.
- Why:
  - The paired design and matched-unit logic are mostly sound.
  - The main flaw is the generation of inferential p-values for underpowered regression conditions (n=2).
  - The report text also does not fully match the actual CSV outputs.
- What should be corrected:
  1. Restrict t-tests and paired bootstrap CIs to groups with enough independent matched units.
  2. Remove or clearly flag regression significance rows with n=2.
  3. Reconcile the report text with the actual CSV outputs.
  4. State explicitly that the benchmark is exploratory and that any confirmatory claim requires independent repeated experiments.
- Final status:
  - This is defensible only as an exploratory audit of the preserved Phase 5 benchmark.
  - It is not ready to be treated as confirmatory evidence or as a final strong statistical conclusion.
  - Independent repeated experiments are required before any stronger inferential claim is justified.
