# Phase 6 completion audit — final independent audit

**Audit date:** 2026-11-14

**Status:** Execution and artifact audit complete for the approved reduced
scope. This is exploratory replication, not statistical confirmation.

## Phase 6 final execution

- The independent replication is in
  `independent_replication/independent_replication_reduced_rates_20261114T053215Z/`.
  It uses 13 datasets, seeds 13–20, MCAR/MAR/MNAR, and rates 0.10, 0.30, and
  0.50: 936 conditions and 14,976 method/model rows.
- The final ablation is in
  `ablation_execution/ablation_execution_20261114T115332Z/`. It covers the
  same 936 conditions and seven approved variants: 6,552 variant arms, plus
  the reused NFCP-MI reference, for 14,976 raw result rows.
- The approved amendments explicitly omit baseline rates 0.20 and 0.40 and
  ablation variants `draw_count_5`, `draw_count_20`, `max_iter_5`, and
  `max_iter_40`. This is not completion of the original five-rate,
  twelve-configuration design or the separate unfrozen draft preregistration.

## Independent audit findings

- All 14,976 raw result keys are unique and exactly match the expected
  dataset/mechanism/rate/seed/configuration/model grid. Every row has status
  `completed`; there are no execution-failed rows or non-finite task metrics.
- The JSONL checkpoint has 6,552 unique arm records, all with the expected
  design fingerprint and two completed model rows. Each checkpointed variant
  row reconciles to its raw result metrics. No duplicate keys, malformed
  records, or incomplete final line were found.
- All eight output configurations have 1,872 rows each. Per-row configuration
  JSON, component labels, paired-reference IDs, and variant draw counts were
  checked. Saved draw-level metrics reproduce each row's aggregate metrics.
- The 13,104 saved paired-comparison rows independently reconcile to raw
  variant/reference rows, status, metric differences, and matched train/test
  mask hashes.
- The 10,800 ablation summary rows were independently recomputed from raw
  outcomes; all values and keys match. The 9,450 component-effect rows were
  independently recomputed from seed-level paired differences, including
  descriptive bootstrap intervals; all keys and values match.
- The NFCP-MI reference configuration is BayesianRidge, posterior sampling
  enabled, random order, `max_iter=20`, two draws, consistent with the saved
  Phase 5 operational configuration. All 1,872 reference result rows match
  the corresponding finalized Phase 6 baseline NFCP-MI rows exactly on
  metrics. The new seeds are 13–20, so direct metric parity with Phase 5
  seeds 11–12 is not expected.
- Input, source, protocol, and six listed output hashes in
  `reproducibility_metadata.json` were verified. The execution report's
  condition denominator and summary filename were corrected, and its
  metadata checksum was updated. Raw results, checkpoints, and historical
  Phase 5 outputs were not changed.
- The final ablation runner reports `completed_with_failures` because
  numerical-instability rows are included in its failure artifact; its
  `failed_rows` count refers only to rows with status `failed` and is zero.

## House Prices and numerical diagnostics

- The ablation raw table contains 1,152 House Prices regression rows, of
  which 576 are linear-regression rows. Seventy-six linear-regression rows
  have RMSE above 1,000,000 target units; all are finite and all are
  House Prices. The maximum is approximately 489,975,500, with very negative
  R2 values in the most extreme cases.
- Fifty-eight of those rows are numerical-instability-flagged variant rows
  and are present in `failure_records.csv`. Another 18 are reused NFCP-MI
  baseline reference rows; they exceed the same RMSE threshold but have no
  ablation-runner flag because those rows were reused rather than executed by
  the variant runner. This distinction is explicit in the corrected
  ablation execution report. No other dataset has flagged rows, and no
  non-finite task metrics or execution-failed rows were found.
- All 76 high-RMSE rows occur under MNAR at 10%, 30%, or 50%, except for two
  variant rows under MAR at 30%. House Prices regression effects are therefore
  highly sensitive to unstable linear-regression outcomes and should not be
  interpreted as general method-performance evidence.

## Reports, methods, and statistical claims

- The final ablation report now states 936/936 conditions, points to
  `ablation_summary.csv`, separates execution failures from numerical flags,
  and records the additional inherited reference anomalies.
- The frozen replication protocol and approved amendments match the executed
  reduced grid. The pilot report remains a runtime/reproducibility pilot, not
  an additional replication. Earlier Phase 6 Part 1, Part 2, and Part 2B
  reports remain historical analyses on their original Phase 5 evidence and
  are not pooled with this independent-seed run.
- Phase 6 Part 1's historical tests are not confirmatory: its classification
  seed/dataset pooling does not make heterogeneous datasets independent
  seed-level repetitions. The older Part 2B comparisons use only historical
  seeds 11 and 12. The Phase 5 source-provenance limitation documented in the
  historical audit also remains.
- The final ablation uses at most eight outer seed repetitions per fixed
  stratum, one regression dataset, a numeric-predictor/synthetic-missingness
  protocol, and the reduced variant/rate scope. Its summaries and bootstrap
  intervals are exploratory; no p-values or multiplicity-controlled
  confirmatory family are provided. Neither these data nor the historical
  analyses establish superiority, significance, broad generalization,
  imputation accuracy, or calibrated uncertainty.

## Verification commands and result

- Phase 6 focused suite:
  `PYTHONPATH=. pytest -p no:cacheprovider experiments/tests/test_phase6_final_ablation.py experiments/tests/test_phase6_final_analysis.py experiments/tests/test_phase6_final_replication.py experiments/tests/test_phase6_part2_research_analysis.py experiments/tests/test_phase6_part2b_ablation.py experiments/tests/test_phase6_resource_monitor.py experiments/tests/test_phase6_statistical_validation.py`
  — **48 passed**.
- `git diff --check` — **passed**.
- No experiment was rerun. No commit or push was made. Existing unrelated
  worktree changes and prior experiment outputs were preserved.

## Closure decision

Phase 6 can legitimately be declared **execution-complete for the approved,
explicitly reduced exploratory scope**, with the numerical-instability
findings and historical limitations retained. It cannot be described as a
completed full five-rate/twelve-configuration study or as statistical
confirmation of NFCP-MI superiority or generalization.
