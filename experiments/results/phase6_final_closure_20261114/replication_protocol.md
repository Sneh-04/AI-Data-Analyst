# Phase 6 independent replication protocol

**Version:** 1.0  
**Declared:** 2026-11-14, before the new-seed pilot  
**Status:** Frozen for the Phase 5 operational-protocol replication described
here. This is exploratory replication, not a prospective confirmatory
preregistration. The broader feature-support draft remains separate and
unfrozen.

## Purpose and evidence separation

The primary objective is to assess whether the saved Phase 5 downstream
predictive patterns recur across new independently generated train/test splits
and missingness masks. This does not test imputation-cell accuracy, establish
uncertainty calibration, or assume NFCP-MI superiority.

The historical Phase 5 runs (seeds 11 and 12), Phase 6 Part 1 analyses, and
Phase 6 Part 2B historical ablations are retained as a distinct legacy
evidence set. The primary replication analysis uses only new seeds 13–20.
Historical seeds may be shown in a separate sensitivity comparison only if
method and outcome definitions are demonstrably aligned; they will not
increase the replication sample size or be treated as source-equivalent.

## Seed list and independent unit

The predeclared new outer seeds are **13, 14, 15, 16, 17, 18, 19, 20**.
These are eight new independent repetitions; with the historical seeds there
are ten seed labels in total, but historical and new evidence remain
separate. No seed will be added or removed based on observed performance.

One experimental observation is one result for a fixed dataset, outer seed,
mechanism, configured rate, method, model, and metric. Imputation draws are
nested within that observation and are averaged according to the benchmark
definition; they are never counted as independent outer repetitions. Dataset
observations will not be treated as independent seed replications.

## Grid and method configuration

Unless the post-pilot scope decision explicitly documents an approved
reduction, the replication grid is:

- The 13 Phase 5 datasets (12 classification, one regression).
- MCAR, MAR, and MNAR.
- Configured rates 0.10, 0.20, 0.30, 0.40, and 0.50.
- Seeds 13–20.
- Phase 5 methods: `complete_data` (a reference, not an imputer), `mean`,
  `median`, `knn5`, `iterative_single`, `mice_proper`, `missforest`, and
  `nfcp_mi`.
- Phase 5 downstream models: Logistic Regression and Random Forest for
  classification; Linear Regression and Random Forest for regression.
- Phase 5 metrics: accuracy, precision, recall, F1, ROC-AUC and average
  precision for classification; MAE, RMSE and R2 for regression.

Proper MICE and NFCP-MI use two draws per condition to match the saved Phase 5
operational configuration. Draw-level metrics are retained. The draft's
20-draw design is not silently substituted into this replication.

## Split, leakage, masking, and preprocessing

- Use the Phase 5 dataset versions, target exclusions, numeric predictor
  selection, and feature ordering. House Prices excludes `Id`.
- Split 75/25 with the outer seed; stratify classification. No inner CV,
  tuning, or test-based model selection is introduced.
- Fill native missing predictors using training-partition medians only.
- Derive train-mask, test-mask, imputation, and downstream seeds with
  `SeedSequence([outer_seed, data_id, mechanism_index, rate_key, stream_id])`,
  where stream IDs are 1, 2, 3, and 4 respectively and
  `rate_key=round(rate*100)`.
- Apply the same train and test mask to every method in each
  dataset/seed/mechanism/rate condition. The target is never included among
  imputer predictors.
- MCAR uses cellwise probability equal to the configured rate. MAR uses the
  first eligible numeric feature as the unmasked driver and calibrated
  logistic probabilities for the other features. MNAR uses calibrated
  feature-wise self-masking probabilities. The implementation clips logits,
  repairs near-all-masked columns and empty rows, then intersects masks with
  cells that were observed before synthetic masking.
- Fit the observed-value scaler and each imputer using training predictors
  only. Apply fitted transformations to test predictors; test data and targets
  do not influence imputer fitting, support selection, or model selection.
- Record both configured and realized train/test missing fractions and
  hashes for the train/test masks.

These are the Phase 5 simulator's specific MCAR/MAR/MNAR constructions, not
universal representations of real-world missingness.

## Failure handling, checkpointing, and outputs

Every dataset/seed/mechanism/rate/method/model key must have one explicit
completed or failed record. No failure is silently dropped. Outputs are
written only under this Phase 6 closure directory. Checkpoint writes must be
durable and resumable only when the full design/source fingerprint matches;
completed keys must be unique. A failed dataset fetch or condition setup must
be represented as a failure with its key and reason.

Dataset source/version, canonical data hash, predictor list, method/model
configuration, all seeds, mask hashes, realized rates, statuses, failure
reasons, per-draw metrics, source-file hashes, Git revision/status hash,
software versions, timestamps, runtime, memory, and disk measurements will be
recorded.

The repository cache and manifest are already modified by pre-existing
worktree changes. Any data fetch required by this protocol will use an
isolated cache below this closure output directory, not the existing
`experiments/datasets/` cache or manifest.

## Statistical analysis plan

The primary inferential unit for a fixed dataset/mechanism/rate/model/metric
comparison is the **new seed**, n=8. Classification and regression remain
separate; regression conclusions are conditional on House Prices.

The primary method contrasts are each imputing method versus NFCP-MI, with
metric direction retained in the raw difference. Complete-data is a
no-synthetic-mask reference and is not grouped as an imputation method.

For each fixed comparison, report n, mean paired difference, sample SD,
median, range, percentile paired bootstrap CI over seed-level differences,
and paired standardized mean difference (Cohen's dz where the difference SD
is nonzero). Use an exact two-sided paired sign-flip permutation test on the
eight seed-level paired differences. Apply Holm correction across all
predeclared method comparisons for each task/metric/model family. This
exploratory test plan does not define a universal primary estimand; adjusted
p-values will not be interpreted as practical importance or proof of
superiority. Report assumption and small-sample limitations explicitly.

Cross-dataset summaries are descriptive and conditional on the fixed dataset
panel. The 12 classification datasets will not be treated as a random sample
of all classification problems. A single regression dataset cannot support
between-dataset regression inference. Historical Phase 5 observations will
not be pooled into the primary n=8 replication tests.

## Ablation scope

The historical 12-configuration ablation design is recorded in
`experiments/results/phase6_part2_research_analysis/ablation_design.csv` and
its executed outputs in
`experiments/results/phase6_part2b_ablation_execution/`. Repeating all arms
for eight new seeds has a preliminary runtime estimate above 30 hours.
Baseline results will be piloted first. Before running any new ablation arm,
the final scope (full 12 configurations or an explicitly justified reduced
subset) must be declared in an amendment in this directory. The choice will
be made on feasibility and scientific coverage, not observed outcomes.

## Deviations and claims

Any reduction in datasets, mechanisms, rates, methods, models, seeds, or
ablation configurations must be recorded with the affected keys and its
reason. A reduced grid is not a full Phase 5 replication. No
superiority/equivalence/non-inferiority claim is predeclared. No downstream
prediction result is interpreted as imputation accuracy, and between-draw
spread is not uncertainty calibration.

## Amendment 1 — approved reduced-rate replication

**Approved:** 2026-11-14, after the initial runtime pilot and first live-grid
throughput check. This amendment supersedes the five-rate grid above for the
new-seed execution only. The original Phase 5 five-rate outputs and this
version 1.0 protocol record remain unchanged.

The approved new-seed replication uses exactly rates **0.10, 0.30, and 0.50**
(10%, 30%, and 50%). No 0.60 rate is included. All other grid dimensions are
retained: 13 datasets, the eight methods and applicable downstream models,
seeds 13–20, and MCAR/MAR/MNAR. This is 936 dataset/seed/mechanism/rate
conditions and 14,976 method/model result keys. The reduction removes the
0.20 and 0.40 rates, so it preserves low/mid/high comparisons but not the
five-point degradation curve.

At transition, the original full-grid runner had durably checkpointed 14
unique Adult/seed-13 conditions. Eight completed conditions at rates 0.10,
0.30, or 0.50 are eligible for reuse in the reduced grid:

- MAR at 0.10, 0.30, and 0.50.
- MCAR at 0.10, 0.30, and 0.50.
- MNAR at 0.10 and 0.30.

The six completed 0.20/0.40 conditions remain in the original five-rate run
directory and are excluded from the reduced run. The original checkpoint is
preserved byte-for-byte; only the eight eligible records are copied into a
new run directory after validation and are assigned the reduced design's
fingerprint. The in-flight 0.50 MNAR condition was not checkpointed at
transition and will be executed normally in the reduced run. No duplicate
condition keys are accepted.

The first 14 conditions took approximately 27 minutes, implying a provisional
estimate of about 30–31 hours for the reduced baseline after reuse. This
estimate is based on early Adult/seed-13 throughput and is uncertain across
datasets. The approved seven-variant ablation is aligned to the same three
rates and is estimated at approximately 11.7 additional hours from the
historical ablation throughput. The ablation will run only after the baseline
is finalized and validated.

All statistical conclusions remain exploratory. The rate reduction narrows
the resolution for examining performance degradation and ranking changes.
