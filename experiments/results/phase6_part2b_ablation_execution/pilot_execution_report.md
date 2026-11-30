# Phase 6 Part 2B ablation execution — pilot

## Pilot status
- Pilot conditions completed: 3 across 3 datasets and 12 configurations.
- Configuration/model rows: 72; failed rows: 0.
- Pilot wall time: 283.0 seconds; observed peak process RSS: 1522434048 bytes.
- Linear extrapolation to the full 13-dataset, 3-mechanism, 5-rate, 2-seed grid (390 conditions × 12 configurations): 10.22 hours, excluding overhead and configuration-specific runtime variation.

### Per-configuration imputation runtime across the pilot
| configuration | pilot imputation seconds |
|---|---:|
| draw_count_20 | 89.05 |
| estimator_extratrees | 46.26 |
| draw_count_5 | 22.62 |
| max_iter_40 | 19.18 |
| nfcp_reference | 8.81 |
| order_ascending | 8.78 |
| draw_count_1 | 4.40 |
| max_iter_5 | 2.28 |
| posterior_sampling_off | 1.29 |
| bayesianridge_deterministic | 0.75 |
| single_cycle | 0.48 |
| mean_noniterative_reference | 0.01 |

## Configuration clarifications
- Historical reference: the saved Phase 5 NFCP-MI configuration uses BayesianRidge, posterior sampling, random order, max_iter=20, and two draws. The two draws are nested outputs, not independent replications.
- Posterior-off uses two deterministic fits only to keep the downstream draw-count protocol matched; duplicated completions are not interpreted as independent draws or uncertainty.
- The design CSV did not specify an alternative estimator. ExtraTreesRegressor is evaluated only against BayesianRidge with posterior sampling disabled, because ExtraTrees does not expose the predictive standard deviation required by IterativeImputer posterior sampling.
- IterativeImputer has no zero-iteration mode. A one-cycle configuration is included as a reduced iterative-budget comparison; a separate mean-imputation arm is the non-iterative reference and is not described as an isolated causal ablation.
- The alternative estimator and non-iterative reference are additional, explicitly named comparisons; the preserved NFCP-MI implementation is unchanged.

## Matching and reproducibility
- Every pilot configuration was reconstructed using the Phase 5 split, seed derivation, train/test masks, and train-only observed-value scaling. The runner aborts if the pilot mask hashes differ from the preserved Phase 5 NFCP-MI rows.
- The original NFCP-MI reference reproduced every saved Phase 5 pilot metric exactly (maximum absolute difference 0 across the six dataset/model combinations).
- Pilot source and environment hashes are recorded in reproducibility_metadata.json.

## Execution decision
- No full-grid run or scope reduction was performed in this pilot step.
- A reduced option retaining every ablation arm, all 3 mechanisms, all 5 rates, and both seeds, but using breast-w, adult, and house_prices only, has 90 conditions and an estimated runtime of about 2.36 hours. It would materially reduce dataset coverage; regression would still be represented by only House Prices.
- This reduction has not been applied. Proceed only after explicit approval if selecting this option.
