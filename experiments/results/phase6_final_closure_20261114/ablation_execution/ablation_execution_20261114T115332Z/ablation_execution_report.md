# Phase 6 independent replication — reduced ablation execution

## Execution status and provenance
- Ablation conditions: 936/936 planned dataset-seed-mechanism-rate conditions.
- New variants executed: 7; the NFCP-MI reference was reused from the independent eight-seed baseline.
- Result rows, including reference: 14,976; completed: 14,976; execution-failed rows: 0; numerical-instability-flagged variant rows: 58.
- Wall time: 9387.7 seconds (2.61 hours).
- Estimated incremental runtime before execution: 11.72 hours, scaled from the prior full 12-configuration execution.
- Prior observed peak RSS for the full ablation benchmark: 2,485,010,432 bytes; this run records its own peak in metadata.
- Baseline source: `/Users/pawankumar/Downloads/ai-data-analyst-platform/experiments/results/phase6_final_closure_20261114/independent_replication/independent_replication_reduced_rates_20261114T053215Z`; no Phase 5 or Phase 6 Part 1/2 historical results were changed.
- Completed paired rows have matched train/test mask hashes: True.
- Checkpoint records are fsynced by condition/configuration arm; resume is guarded by design, source, and baseline-result hashes.

## Experimental grid
- Datasets: all 13 Phase 5 datasets (12 classification; House Prices is the only regression dataset).
- New outer seeds: 13–20 (eight); mechanisms: MCAR, MAR, MNAR; configured rates: 10%, 30%, 50%.
- Every variant shares the baseline split, mask seeds, masks, and model seeds. The runner independently reconstructs masks and aborts if their hashes or dataset hashes differ from the baseline.
- The split is 75/25 and stratified for classification. Preprocessing and imputer fitting use training predictors only; targets are excluded from imputer predictors.
- Imputation draws are nested inside each seed-level condition and are not treated as independent experimental replicates.

## Configurations and controls
| configuration | setting | comparison |
|---|---|---|
| NFCP-MI reference (reused) | BayesianRidge, posterior sampling on, random order, max_iter=20, two draws | independent replication NFCP-MI rows |
| posterior_sampling_off | BayesianRidge, posterior sampling off, two draws | NFCP-MI reference |
| draw_count_1 | BayesianRidge, posterior sampling on, one draw | NFCP-MI reference |
| single_cycle | BayesianRidge, posterior sampling on, max_iter=1, two draws | NFCP-MI reference |
| order_ascending | BayesianRidge, posterior sampling on, ascending order, two draws | NFCP-MI reference |
| bayesianridge_deterministic | BayesianRidge, posterior sampling off, one draw | NFCP-MI reference and estimator control |
| estimator_extratrees | ExtraTreesRegressor, posterior sampling off, one draw | BayesianRidge deterministic control |
| mean_noniterative_reference | simple mean imputation, one output | NFCP-MI reference; broader method-family comparison |

## Results and interpretation
- `ablation_summary.csv` reports mean, sample SD, median, and range per dataset, mechanism, rate, model, metric, and configuration.
- `paired_comparisons.csv` contains seed-matched differences; `component_effect_summary.csv` contains within-dataset paired summaries, percentile bootstrap intervals over up to eight valid seed repetitions, and Cohen's dz where defined.
- No p-values or significance claims are reported. The comparisons are exploratory, span several components and conditions, and are not a confirmatory multiplicity-controlled family.
- The bootstrap intervals are descriptive and small-sample-sensitive; they do not establish population-level superiority or equivalence.
- The ExtraTrees comparison changes the conditional estimator relative to a BayesianRidge deterministic control; it is not compared with posterior-sampling ExtraTrees because that estimator does not provide the predictive standard deviation required by IterativeImputer.
- Mean imputation is a non-iterative method-family reference, not a pure one-component causal ablation. A one-cycle iterative method is not the same as a fully non-iterative imputer.
- Complete-data is not part of this ablation; it remains a no-synthetic-mask reference, not an imputation method.

### Component-level direction counts
Counts below compare each stratum's seed-mean paired difference; strata are not pooled into independent observations. Accuracy improvement is positive; RMSE improvement is negative.
- bayesianridge_deterministic — classification/accuracy: favorable in 153/216 strata, unfavorable in 63, tied in 0; median stratum mean difference 0.00454779.
- draw_count_1 — classification/accuracy: favorable in 111/216 strata, unfavorable in 103, tied in 2; median stratum mean difference 1.65885e-05.
- estimator_extratrees — classification/accuracy: favorable in 120/216 strata, unfavorable in 93, tied in 3; median stratum mean difference 0.000462589.
- mean_noniterative_reference — classification/accuracy: favorable in 141/216 strata, unfavorable in 74, tied in 1; median stratum mean difference 0.00286305.
- order_ascending — classification/accuracy: favorable in 106/216 strata, unfavorable in 109, tied in 1; median stratum mean difference -1.38778e-17.
- posterior_sampling_off — classification/accuracy: favorable in 151/216 strata, unfavorable in 65, tied in 0; median stratum mean difference 0.00454779.
- single_cycle — classification/accuracy: favorable in 95/216 strata, unfavorable in 118, tied in 3; median stratum mean difference -0.000134572.
- bayesianridge_deterministic — regression/RMSE: favorable in 15/18 strata, unfavorable in 3, tied in 0; median stratum mean difference -1446.74.
- draw_count_1 — regression/RMSE: favorable in 12/18 strata, unfavorable in 6, tied in 0; median stratum mean difference -151.08.
- estimator_extratrees — regression/RMSE: favorable in 14/18 strata, unfavorable in 4, tied in 0; median stratum mean difference -3028.13.
- mean_noniterative_reference — regression/RMSE: favorable in 10/18 strata, unfavorable in 8, tied in 0; median stratum mean difference -449.429.
- order_ascending — regression/RMSE: favorable in 8/18 strata, unfavorable in 10, tied in 0; median stratum mean difference 85.6364.
- posterior_sampling_off — regression/RMSE: favorable in 14/18 strata, unfavorable in 4, tied in 0; median stratum mean difference -1506.26.
- single_cycle — regression/RMSE: favorable in 4/18 strata, unfavorable in 14, tied in 0; median stratum mean difference 362.756.

### Failures and instability
- No execution-failed rows or non-finite task metrics were recorded. The 58 numerical-instability flags are completed variant rows, not execution failures.
- A separate threshold scan found 76 House Prices/linear-regression rows with RMSE above 1,000,000 target units: 58 flagged variant rows and 18 reused NFCP-MI reference rows inherited from the baseline, which are not marked by the ablation runner's variant-only flag. These high-RMSE rows occur under MNAR at 10%, 30%, and 50%, plus two variant rows under MAR at 30%; the maximum RMSE is about 490 million. They remain in the raw results and are not omitted from summaries or paired comparisons.
- The House Prices regression effects are consequently highly sensitive to extreme, unstable linear-regression outcomes and should not be read as evidence of general method performance. The run is completed operationally with numerical-instability findings, not a clean regression-performance validation.

## Prespecified scope omissions
- The approved rate grid is 0.10, 0.30, and 0.50; 0.20 and 0.40 are omitted in both the reduced baseline and its matched ablations.
- The reduced design omits `draw_count_5`, `draw_count_20`, `max_iter_5`, and `max_iter_40`. Therefore it does not complete the draw-count dose-response or iteration-budget sensitivity analyses.
- All datasets, eight seeds, three mechanisms, the three approved rates, and downstream models remain in scope; no condition was silently dropped.
- Dataset-level differences and seed variability remain distinguishable in the CSV outputs. Regression evidence is conditional on the single House Prices dataset.

## Limitations
- Each fixed dataset/mechanism/rate/model contrast has at most eight outer seed repetitions; intervals are exploratory and no formal inferential claims are made.
- The ablation only assesses downstream prediction under the benchmark's numeric-only, synthetic missingness protocol; it does not directly measure imputation accuracy or uncertainty calibration.
- The simulator's MCAR/MAR/MNAR constructions do not represent every real-world missingness process.
- The reference uses two imputation draws, which do not establish calibrated uncertainty.

Reproducibility inputs, configuration and source hashes are in `reproducibility_metadata.json`. Component-level results can be reproduced from the raw rows and the runner script.
