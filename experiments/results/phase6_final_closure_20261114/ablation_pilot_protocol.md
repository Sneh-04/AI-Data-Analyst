# Reduced ablation pilot protocol

**Status:** Declared before pilot execution  
**Purpose:** Runtime, resource, and deterministic-reproducibility check for the
approved seven-variant ablation. Pilot rows are not independent replications
and will not be included in the full-grid analysis.

## Prerequisites

- The approved three-rate, eight-seed baseline must be finalized.
- Its full result-key grid, unique keys, explicit statuses, dataset hashes, and
  matched train/test mask metadata must pass the ablation runner's baseline
  validation.
- The pilot reuses only the baseline `nfcp_mi` rows as references; it does not
  rerun or alter baseline results.

## Pilot conditions

Run all seven approved variants on these three baseline-matched conditions at
seed 13:

| dataset | task | mechanism | rate |
|---|---|---|---:|
| breast-w | classification | MCAR | 0.10 |
| adult | classification | MAR | 0.30 |
| house_prices | regression | MNAR | 0.50 |

This small selection spans the three synthetic mechanisms, the three approved
rates, a smaller and a larger classification dataset, and the sole regression
dataset. It is a runtime sample, not a representative sample for estimating
method performance across all datasets.

## Reproducibility check

Reconstruct and rerun the `breast-w` condition once using the identical
dataset, split, masks, seeds, and all seven configurations. Compare each
variant/model result's dataset and mask hashes, derived seeds, status, and
metrics. Require metric equality within `rtol=1e-10`, `atol=1e-12`; report the
maximum absolute difference. Repeated pilot rows are stored separately and do
not increase the experimental seed count.

## Runtime and resources

Record wall time for each unique pilot condition and the repeated condition,
per-arm runtime and process RSS from result rows, and free disk. Estimate the
full 936-condition ablation duration using the mean observed per-condition
time separately for classification and regression, scaled to the approved
grid's 864 classification and 72 regression conditions. Also report a
task-stratified high estimate using the largest observed classification
condition time and the observed regression condition time. Retain the prior
historical-throughput estimate as a separate reference. These are planning
estimates only; dataset/model runtime varies.

## Scope and safeguards

- The pilot executes the same seven fixed configurations and comparison
  controls approved in `ablation_scope_amendment.md`.
- It does not tune configurations, change the baseline or ablation grid, or
  test hypotheses about performance.
- The full ablation remains at 13 datasets, seeds 13–20, MCAR/MAR/MNAR, and
  rates 0.10, 0.30, and 0.50. No grid reduction is authorized by this pilot.
- The full run must use the finalized baseline and a checksum-validated pilot
  whose repeated results pass the declared reproducibility check.
- Any failures are retained and explicitly reported; a missing pilot or failed
  reproducibility check blocks the full run.
