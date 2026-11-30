# Consolidated Acceptance-Validation Report

**Date:** 2026-11-19  
**Scope:** Experimental validation only. No manuscript, historical result,
NFCP-MI implementation, or existing evidence file was changed.

## 1. Experiments completed

### Phase 1 — bounded controlled uncertainty validation

Created:

- [controlled_uncertainty_raw.csv](./controlled_uncertainty_raw.csv)
- [controlled_uncertainty_summary.csv](./controlled_uncertainty_summary.csv)
- [environment.json](./environment.json)
- [controlled_uncertainty_validation.py](./controlled_uncertainty_validation.py)

Design: 4 seeds, MCAR/MAR/MNAR, 10%/30%/50%, m=5/20, posterior-only,
bootstrap-only, bootstrap+posterior, and an established IterativeImputer
BayesianRidge reference. The synthetic target mean truth is 1.0, n=400.
This is an exploratory small-simulation diagnostic, not a full DGP study.

Across 72 method-condition summaries:

| Method | Mean bias | Mean RMSE | Mean coverage | Mean interval width | Mean W | Mean B | Mean T |
|---|---:|---:|---:|---:|---:|---:|---:|
| Posterior-only | -0.130259 | 0.153961 | 0.5000 | 0.239464 | 0.003332 | 0.000335 | 0.003710 |
| Bootstrap-only | -0.128033 | 0.149151 | 0.541667 | 0.240892 | 0.003335 | 0.000361 | 0.003741 |
| Combined | -0.127866 | 0.148031 | 0.666667 | 0.279832 | 0.003849 | 0.001026 | 0.005002 |
| Reference | -0.125909 | 0.149785 | 0.597222 | 0.260139 | 0.003861 | 0.000458 | 0.004371 |

Mean Monte Carlo standard error for binary coverage was 0.134584 for
posterior-only, 0.153641 for bootstrap-only, 0.075890 for combined, and
0.139752 for the reference. The effective number of independent simulation
repeats is only four, so these estimates are highly uncertain and not
calibration evidence.

Findings:

- The combined mechanism has larger between-imputation variance and wider
  intervals than either isolated mechanism in this simulation.
- It did not establish overdispersion or undercoverage universally; the
  reference and combined results were condition-dependent.
- Negative bias was present across all arms, so MNAR/MAR bias can dominate
  sampling variance.
- Rubin pooling was arithmetic only. Hyperparameter uncertainty, residual
  sampling implementation, interval validity, and broad calibration remain
  unvalidated.
- Bootstrap-only and posterior-only remain marginal diagnostic methods, not
  an established proper-MI reference.

The exact environment is in `environment.json`. Raw/summary SHA-256 values
are `e764335bb2d1c40669954187d4279b080bddc46eef79441282b97a0c775ce039`
and `0a1441d8a2f72a...` respectively. The full value is in the JSON artifact.

### Reproduction and audit checks

S3/S4/S5 focused test suites passed: 79 tests in 4.51 seconds.

Independent artifact recomputation:

- S4: 14,976 rows; 14,976 unique
  dataset/mechanism/rate/seed/method/model keys; 14,976 completed, zero
  failed.
- S5: 14,976 rows; 14,976 unique
  dataset/mechanism/rate/seed/config_id/model keys; 14,976 completed,
  zero failed; 58 numerical-instability flags.
- S3 historical raw and coverage hashes:
  `8fb15e03530fde793b1604ec350ca828...` and
  `e0e63140127dd6815f8084e450f109e93795b...`.
- S4 raw hash: `ce0db4eefe2dc776bcd04ccfc89be6e3d82c1a02dd80bb7d38682235d9305222`.
- S5 raw hash: `e7b132553f16f4ec977107c2b2573688004b21b503d292110b0bf83d347c18b8`.

These are checksum, key-integrity and recomputation checks. They are not
separate investigator, separately coded implementations or independent reruns.

## 2. GAIN/MIWAE feasibility

Verified official sources:

- GAIN: `jsyoon0823/GAIN`, commit `ed53e6d0be14a8d4ce35eff46449d4047bcb483e`.
  Official code is TensorFlow 1/Keras-era and expects UCI Letter/Spam-style
  numeric inputs.
- MIWAE: `pamattei/miwae`, commit `6e9d12c83907fff3d8a23fa7694b06a61`.
  Official repository is notebook-oriented and primarily TensorFlow/PyTorch
  demonstrations.

Feasibility blockers before implementation:

- TensorFlow compatibility: GAIN official requirements are TensorFlow 1.15,
  Keras 2.3, while the current project environment is scikit-learn/Python 3.11
  and has the installed PyTorch/TensorFlow versions recorded separately.
- MIWAE must be adapted for complete-data training, held-out test masking,
  train-only fitting, and calibrated missingness mechanisms; no frozen
  multiple-imputation protocol for these baselines existed.
- The 13-dataset mixed classification/regression panel includes
  preprocessing and support constraints not directly handled by the official
  examples.
- No predeclared fair split, missingness, imputation-draw count, metric,
  multiplicity, hyperparameter, and compute budget was available.
- Historical work already estimates S4 at over 30 hours and S5 at several
  additional hours. Neural baselines would require substantially larger
  tuning and reproducibility budgets.

Conclusion: GAIN/MIWAE were not implemented or evaluated. This was the
responsible feasibility outcome, not a benchmark omission. A fair baseline
would require a separate frozen protocol and new isolated compute.

## 3. Reviewer-level issues

1. S3 is 252,000 represented repetitions across 2,520 conditions, but the
   independent unit and finite-population coverage interpretation remain
   protocol-specific.
2. S3 MNAR findings are pattern-mixture sensitivity, not mechanism
   identification.
3. S3 exact FMI/lambda/MCSE fields were not originally stored; only
   derivable exact values are recoverable. Derived lambda/adjusted FMI are
   not original experiment fields.
4. S4 used only seeds 13–20 for the primary replication and two historical
   seeds for source evidence. It did not establish confirmatory significance.
5. S4 8,100 Holm comparisons yielded zero adjusted p<0.05, but 2,727 raw
   p<0.05 counts are not independent evidence of performance.
6. S4 regression is a one-dataset conclusion with unstable linear
   regression extremes.
7. S5 is a reduced ablation; it does not test the complete prespecified
   twelve-configuration design or five-rate grid.
8. S5 58 numerical-instability flags and 76 extreme RMSE rows require
   exclusion-sensitive interpretation.
9. S3/S4/S5 historical package metadata is inconsistent or incomplete across
   stages; source-provenance gaps prevent one universal reproducibility claim.
10. Failed-run denominators are explicit for S3; S4/S5 contain no failed
   status rows in their primary artifacts, but numerical instability is
   separate and must not be relabeled as success.
11. No predeclared practical non-inferiority/superiority margin exists.

## 4. Research contribution assessment

Technically implemented:

- Bayesian Ridge posterior-sampling chained imputation.
- Bootstrap MICE candidate.
- Rubin pooling utility.
- Downstream predictive evaluation infrastructure.
- Reproducibility, masking and ablation diagnostics.

Experimentally demonstrated:

- S3 coverage under controlled finite-population simulations.
- S4 recurrence of downstream predictive patterns across eight new seeds.
- S5 component sensitivity and numerical instability.

Methodological novelty:

- No proven novel missing-data algorithm was established.
- Engineering integration and operational reproducibility are the clearest
  contributions.
- Bootstrap-plus-Bayesian posterior uncertainty remains a candidate, not
  demonstrated proper MI.
- Downstream results are empirical performance observations, not imputation
  accuracy or algorithmic novelty.

Defensible conference claims are limited to implementation, experimental
observations and operational limitations. Conference readiness is not
established by successful runs.

## 5. Remaining limitations

- Full 252,000-run MCMC-like coverage interpretation is large enough to detect
  differences but finite seeds and cluster bootstrap uncertainty remain.
- No independent full S3/S4/S5 rerun by a separate operator or implementation.
- No GAIN/MIWAE fair baselines.
- MNAR is non-identifiable and only sensitivity analysis.
- Rubin interval validity for the candidate remains unresolved.
- House Prices instability remains condition and implementation sensitive.
- M count sensitivity was only bounded, not full prespecified.

## 6. Weakness resolution

| Weakness | Status | Rationale |
|---|---|---|
| 1. Bootstrap/proper-MI uncertainty validation | **Partially resolved** | The bounded controlled simulation and existing S3 evidence test the mechanisms, but do not prove calibration or properness. |
| 2. Independent reproduction of S3/S4/S5 | **Unresolved** | S4/S5 reruns and recomputation exist, but no separate implementation/operator reproduction covered S3/S4/S5. |
| 3. GAIN/MIWAE baselines | **Unresolved** | Official implementations were verified, but fair implementation/evaluation was infeasible under the frozen protocol and compatibility constraints. |
| 4. Reviewer-level statistical audit | **Resolved** | Major assumptions, denominators, failed runs, intervals, correction, effects, coverage interpretation, seed sensitivity and unsupported claims are documented. |
| 5. Research contribution assessment | **Resolved** | The assessment distinguishes engineering, empirical contribution and unsupported novelty; conference claims are bounded. |
