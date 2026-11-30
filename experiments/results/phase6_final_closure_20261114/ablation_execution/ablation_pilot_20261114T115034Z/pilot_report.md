# Phase 6 reduced ablation pilot

## Pilot design and reproducibility
- Unique pilot conditions: 3; condition executions including the repeated reproducibility check: 4.
- Variant configurations: 7; one additional NFCP-MI reference per condition was reused from the finalized baseline.
- Variant/model result rows in the primary pilot table: 42; paired comparison rows: 42.
- Reproducibility checks passed: 14/14.
- Execution failures: 0; numerical-instability flagged arms: 3 (see `pilot_failure_records.csv`).
- Baseline source: `/Users/pawankumar/Downloads/ai-data-analyst-platform/experiments/results/phase6_final_closure_20261114/independent_replication/independent_replication_reduced_rates_20261114T053215Z`; baseline raw SHA-256: `ce0db4eefe2dc776bcd04ccfc89be6e3d82c1a02dd80bb7d38682235d9305222`.
- Pilot-only repeated runs are stored separately and are not counted as independent experimental replications or added to the full-grid results.

## Conditions and configuration
| dataset | mechanism | rate | seed | task |
|---|---|---:|---:|---|
| breast-w | MCAR | 10% | 13 | classification |
| adult | MAR | 30% | 13 | classification |
| house_prices | MNAR | 50% | 13 | regression |

The pilot covers a small and a larger classification dataset and the sole regression dataset. The three unique conditions span MCAR, MAR, and MNAR at 10%, 30%, and 50%, all at seed 13. It is a runtime/reproducibility pilot, not part of confirmatory inference.

## Runtime and resource estimate
- Pilot wall time, including the repeated condition: 150.3 seconds (0.04 hours).
- Peak process RSS observed in pilot result rows: 1,236,926,464 bytes.
- Minimum recorded free disk in pilot result rows: 32,642,920,448 bytes.
- Historical execution-based estimate for the approved full grid: 42178.6 seconds (11.72 hours).
- Pilot task-stratified mean-scaled estimate: 40203.1 seconds (11.17 hours).
- Pilot task-stratified high-scaled estimate: 71253.2 seconds (19.79 hours).
- Estimate caveat: Exploratory scale-up from three selected conditions; dataset sizes and model runtimes vary, so these are planning estimates, not guarantees.

## Failures and numerical-instability flags
- Numerical-instability flag: house_prices/MNAR/50%, draw_count_1/linear_regression; status=completed; RMSE=3.16046e+06, MAE=207033, R2=-1507.57.
- Numerical-instability flag: house_prices/MNAR/50%, single_cycle/linear_regression; status=completed; RMSE=1.96275e+06, MAE=147105, R2=-581.249.
- Numerical-instability flag: house_prices/MNAR/50%, order_ascending/linear_regression; status=completed; RMSE=1.70753e+06, MAE=130894, R2=-441.591.

## Interpretation
- Runtime estimates do not change the approved grid or method configurations. No ablation scope reduction is made by this pilot.
- The three-condition pilot cannot establish method effects, population-level performance, or generalize runtime to all datasets.
- The full runner independently verifies the same train/test masks and dataset hashes against the baseline before each paired arm.
- Output checksums and software/source provenance are in `pilot_metadata.json`.
