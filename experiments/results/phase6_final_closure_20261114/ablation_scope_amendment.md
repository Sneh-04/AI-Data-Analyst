# Phase 6 reduced-ablation scope amendment

**Approved before ablation execution:** 2026-11-14  
**Status:** Approved reduced exploratory design

## Scope

The eight-seed Phase 6 baseline replication remains unchanged. Once it is
finished, the ablation execution will reuse its `nfcp_mi` rows as the NFCP-MI
reference and execute these seven new configurations:

1. `posterior_sampling_off` — BayesianRidge, posterior sampling disabled.
2. `draw_count_1` — one imputation draw.
3. `single_cycle` — one iterative-imputation cycle.
4. `order_ascending` — ascending feature update order.
5. `bayesianridge_deterministic` — one deterministic BayesianRidge draw.
6. `estimator_extratrees` — one deterministic ExtraTreesRegressor draw,
   compared with the BayesianRidge deterministic control.
7. `mean_noniterative_reference` — one non-iterative mean-imputation output.

All variants retain the complete baseline grid: 13 datasets, new seeds 13–20,
MCAR/MAR/MNAR, configured missingness rates 0.10–0.50, and the original
downstream models. Split, train/test masks, and model seeds are reused from
the baseline condition. The runner independently reconstructs and checks
dataset and mask hashes before accepting a paired result.

## Explicit omissions and trade-offs

The reduced scope omits `draw_count_5`, `draw_count_20`, `max_iter_5`, and
`max_iter_40`. Therefore this execution does not complete the draw-count
dose-response or max-iteration-budget sensitivity analyses. It retains a
one-draw versus two-draw comparison and a one-cycle versus default-iteration
comparison, but those contrasts do not characterize the omitted settings.

The estimator contrast is ExtraTreesRegressor versus a deterministic
BayesianRidge control; it is not a posterior-sampling estimator comparison.
The mean-imputation condition is a method-family reference, not a pure
single-component ablation.

## Runtime and resource estimate

The prior 12-configuration Phase 6B run took 30,127.6 seconds for 390
conditions. Linear scaling to 1,560 conditions and seven executed variants
estimates **70,297.7 seconds (19.53 hours) incremental**. The baseline's
estimated 4.3 hours is separate; its NFCP-MI reference is reused. This is an
estimate, not a guarantee: dataset/model runtime varies by condition.

The prior ablation run's observed peak RSS was 2,485,010,432 bytes
(approximately 2.32 GiB). The currently running baseline showed substantial
CPU utilization, so the ablation workload will not run concurrently; it will
start only after the baseline process has exited and its finalized outputs
pass integrity checks.

## Analysis and evidence labels

These are exploratory controlled configuration contrasts. Descriptive
summaries and paired seed-level differences will be reported separately by
dataset, mechanism, rate, model, and metric. Bootstrap intervals, when
computable, will resample the outer seed differences within a fixed
dataset-condition and will be labeled exploratory. The run will not make
significance or superiority claims. Imputation draws will not be counted as
independent replications.

This amendment records the user's explicit approval of the reduced scope.
It does not modify Phase 5 outputs or prior Phase 6 reports/results.

## Amendment 2 — align ablations to the approved replication rates

**Approved:** 2026-11-14, after the baseline rate reduction was approved.
The seven ablation variants, 13 datasets, eight seeds, three mechanisms, and
downstream models remain unchanged. The ablation missingness-rate grid is
now exactly **0.10, 0.30, and 0.50**, matching the approved baseline; 0.20 and
0.40 will not be executed. The NFCP-MI reference will be reused only for
those baseline conditions.

The resulting ablation grid has 936 conditions and 6,552 new variant arms.
Scaling the prior ablation runtime by three rates and seven variants gives an
estimated incremental runtime of about **11.7 hours**. This supersedes the
earlier five-rate estimate of 19.5 hours. The excluded rates reduce the
resolution of rate-degradation analysis; they are not reported as completed.
