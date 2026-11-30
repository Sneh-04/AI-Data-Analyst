# NFCP-MI ablation study and component analysis

## Scope and evidence source
The preserved benchmark and Phase 6 Part 1 statistical files are the primary evidence base. No new benchmark was run for this Phase 6 Part 2 report. The analysis therefore separates (i) historical Phase 5 exploratory results, (ii) Phase 6 Part 1 inferential summaries, and (iii) proposed follow-up ablations that are not yet executed. This is a research-analysis and interpretation report, not an algorithm-development or tuning exercise.

## Candidate NFCP-MI components to isolate
- BayesianRidge estimator and posterior sampling enabled by `sample_posterior=True`.
- Multiple imputation draws (one draw versus multi-draw posterior completion).
- Iterative imputation loop versus a single pass deterministic fit.
- Randomized imputation order versus fixed-feature order.
- Iteration count / convergence budget.

## Scientifically meaningful ablation design
Ablations should be matched on dataset, missingness mechanism, rate, seed, split, mask, and downstream model. One component is varied at a time. The complete-data reference remains separate from the imputation methods and is never treated as an imputation method. The cloned ablation config should be reported under a new name such as `nfcp_ablation_posterior_off` rather than as NFCP-MI itself.

## Why this matters
Under the preserved benchmark, NFCP-MI and proper MICE are close on average, but their relative behavior is heterogeneous across datasets and mechanisms. That pattern is consistent with a component-sensitive method profile. The key question is not whether one value is larger in aggregate; it is which configuration level changes the outcome and under what conditions that happens.

## Existing exploratory evidence
The repository includes a historical MICE ablation summary in `experiments/results/mice_ablation_2026-10-21/tables/ABLATION_SUMMARY.md`. It is explicitly labeled descriptive-only and indicates that posterior-sampling variants often increase RMSE ratio compared with deterministic single iterative fits in several datasets, without making confirmatory claims. That is useful as a sanity check for the component logic but it is not a direct NFCP-MI ablation result.

## Reduced design if computational resources are limited
If a full grid is not practical, a defensible reduced design is to pilot the four most important components on a small subset of datasets: one easy dataset, one hard dataset, and one MNAR-heavy dataset. The reduced grid should vary only `sample_posterior`, `n_imputations`, and whether the iterative loop runs multiple steps. This keeps the design matched and interpretable while avoiding broad but underpowered exploration.

## Recommendation
Do not treat the preserved historical benchmark as a confirmatory ablation study. The analysis remains exploratory and should be reported as such until independent repeated experiments are available.