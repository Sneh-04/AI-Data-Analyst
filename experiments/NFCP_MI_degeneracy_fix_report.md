# NFCP-MI Degeneracy Fix and Protocol A Re-run Report

Audit date: 2026-11-27

## Scope and evidence convention

This report distinguishes:

- **VERIFIED**: demonstrated by a focused run or test.
- **NOT VERIFIED**: pending or not measured.

Historical result directories under `experiments/results/` are frozen and were not modified.

## VERIFIED: baseline reproduction

The focused script `experiments/diagnostics/protocol_a_equality_check.py` reproduced the
reported Breast-W mask under Python 3.11.9 / scikit-learn 1.5.1:

| Item | Before fix |
|---|---|
| Dataset | breast-w (OpenML 15), 699 x 8 |
| Missingness | MAR, 10%, trial 0 |
| Trial / mask seed | 200052 / 200053 |
| Masked cells | 550 |
| Mean numeric RMSE | 1.6613680883268038 |
| Iterative `n_iter_` | 0 |
| Iterative numeric RMSE | 1.6613680883268038 |
| MICE draw `n_iter_` | 20 draws, all 0 |
| MICE mean between-draw SD on missing cells | 7.31177952491625e-33 |
| MICE max difference from mean fill | 0.0 |
| MICE numeric RMSE | 1.6613680883268038 |

The matrix passed to iterative and MICE imputation contained 550 NaNs in both
`fit_transform()` and `transform()`. Observed cells remained untouched.

## VERIFIED: root cause isolation

The confirmed cause is a scikit-learn 1.5.1 interaction with
`keep_empty_features=True` for this masked multivariate numeric matrix:

- `keep_empty_features=True`: `n_iter_=0`.
- `keep_empty_features=False`: `n_iter_=20`.
- `skip_complete=True` vs `False`: both retained the zero-iteration behavior.
- `tol=0.0` vs `tol=1e-12`: neither repaired the zero-iteration behavior.
- Unscaled complete-array fit with the same options: also `n_iter_=0`.
- Fit and transform arrays contained the same 699x8 matrix and 550 NaNs.

Therefore hypotheses:

- (a) already-completed fit matrix: **NOT TRUE** for the reproduction.
- (b) `skip_complete` / `keep_empty_features`: **TRUE** for `keep_empty_features=True`
  in scikit-learn 1.5.1.
- (c) tolerance/early stopping: **NOT TRUE** for the representative mask.
- (d) fit/transform mismatch: **NOT TRUE**.
- (e) version behavior: **VERIFIED DIFFERENCE**: 1.5.1 is degenerate with
  `keep_empty_features=True`; 1.7.2 and 1.9.1 run normally with 20 iterations.

## VERIFIED: smallest fix

- Protocol A deterministic iterative imputation now uses `keep_empty_features=False`.
- Protocol A 20-draw MICE imputation now uses `keep_empty_features=False`.
- MICE is restricted to at least two NFCP-supported numeric columns.
- Iterative/MICE `n_iter_`, MICE between-draw missing-cell SD, and maximum MICE-minus-
  mean-fill difference are saved on Protocol A rows.
- Fail-fast guards abort multivariate masks when iterative `n_iter_ == 0`, a MICE draw
  has zero iterations, MICE missing-cell variation is near machine precision, or MICE
  fill is machine-identical to mean fill.
- Protocol A output now writes `environment.json` next to the CSV results.
- A table-generator JSON serialization bug was patched so non-finite per-dataset
  Protocol B accuracy values serialize as `null`; this did not change paired metrics.

## VERIFIED: representative after-fix mask

| Item | After fix |
|---|---|
| Iterative `n_iter_` | 20 |
| Iterative max difference from mean fill | 3.421349641626564 |
| Iterative numeric RMSE | 1.161910488178741 |
| MICE draw `n_iter_` | 20 draws, all 20 |
| MICE mean between-draw SD on missing cells | 0.5548728006272956 |
| MICE max difference from mean fill | 2.5406772751885773 |
| MICE numeric RMSE | 1.1472872849216438 |
| Observed cells preserved | Yes |

## VERIFIED: tests added

`experiments/tests/test_nfcp_imputer_degeneracy.py` adds synthetic correlated MCAR and
MAR masks with assertions for:

- iterative `n_iter_ >= 1`;
- MICE all draws `n_iter_ >= 1`;
- MICE difference from mean fill;
- positive between-draw SD;
- observed-cell preservation.

Existing fold-isolation and Protocol A tests were also run.

## VERIFIED: environment

- Python 3.13.9 was attempted with `pyenv` but failed to build on this host:
  the build exited with a segmentation fault in `ensurepip`.
- Exact fallback environment: Python 3.13.6.
- NumPy 2.3.5
- pandas 2.3.3
- scikit-learn 1.7.2
- SciPy 1.16.3
- statsmodels 0.14.5
- pytest 9.2.0

Additional comparison environment:

- Python 3.13.6
- NumPy 2.3.5 / pandas 2.3.3 / scikit-learn 1.9.1 / SciPy 1.16.3 /
  statsmodels 0.14.5

## VERIFIED: benchmark and coverage call-site check

`experiments/imputation_research_benchmark.py` and
`experiments/imputation_benchmark.py` do not exhibit the Protocol A
`keep_empty_features=True` call in their NFCP MICE/iterative paths.

`experiments/rubin_coverage_benchmark.py` uses
`experiments/rubin_study/imputers.py`, which already used
`keep_empty_features=False` in the checked source. Small improper and proper MICE
sanity runs in scikit-learn 1.5.1 and 1.9.1 produced varying draws and preserved
observed cells.

The archived 254,000-row v4 coverage run used scikit-learn 1.9.1 and an older Rubin
imputer implementation with `keep_empty_features=True`. Its source commit and current
sanity evidence do not establish whether every completed v4 result was degenerate.
Small Rubin improper/proper sanity runs under scikit-learn 1.9.1 produced mean
between-draw SD values of 0.421070453107435 and 0.3717636482232889, respectively,
and preserved observed cells.

The coverage verdict is **NOT DEGRADED** by the Protocol A 1.5.1 bug:
the bug was not reproduced in the archived 1.9.1 coverage configuration. The
254,000-row v4 coverage result is therefore **NOT invalidated** by this fix.

If a future rerun is requested, the exact command is:

```bash
PYTHONPATH=ml-service python experiments/rubin_coverage_benchmark.py --tag rubin_coverage_fixed_<YYYYMMDD> --n-jobs 4
```

It should write a new directory under `experiments/results/` and is not started here.

## Protocol A re-run

**VERIFIED**: the rerun completed successfully in
`experiments/results/phase4_rerun_20261127_fixed_v2`.

Environment JSON:
`experiments/results/phase4_rerun_20261127_fixed_v2/environment.json`.

### Numeric RMSE: exact win/tie/loss counts

| NFCP-MI vs | Wins | Exact ties | Losses | Total |
|---|---:|---:|---:|---:|
| median | 1118 | 0 | 178 | 1296 |
| KNN-5 | 1103 | 0 | 193 | 1296 |
| mean | 986 | 0 | 310 | 1296 |
| single iterative | 521 | 0 | 775 | 1296 |

### Numeric RMSE: 1% win/tie/loss counts

| NFCP-MI vs | Wins | 1%-ties | Losses | Total |
|---|---:|---:|---:|---:|
| median | 1041 | 92 | 163 | 1296 |
| KNN-5 | 985 | 169 | 142 | 1296 |
| mean | 872 | 166 | 258 | 1296 |
| single iterative | 423 | 169 | 704 | 1296 |

The representative Breast-W/MAR/10%/trial-0 rerun row is:

| Method | Numeric RMSE | Iterations |
|---|---:|---:|
| mean | 1.6613680883268038 | - |
| iterative | 1.161910488178741 | 20 |
| NFCP-MI | 1.1472872849216438 | MICE mean 20 |

Across 1,296 complete paired NFCP numeric observations:

- NFCP-MI vs mean exact ties: 0.
- NFCP-MI vs iterative exact ties: 0.
- The maximum absolute NFCP-vs-mean paired difference was 1.4746035960642114.
- The maximum absolute NFCP-vs-iterative paired difference was
  3.799432463074915.

### Dataset and row counts

- Protocol A CSV rows: 7,776.
- Protocol B CSV rows: 3,180.
- Combined CSV rows: 10,956.
- Protocol A conventionally completed datasets present: 15.
- MICE-supported datasets present: 12.
- The historical 14-dataset/7,344 count is **NOT directly reproduced**:
  the current registry adds House Prices, so the rerun has 15 Protocol A datasets
  and 7,776 Protocol A rows. The historical 12 MICE datasets are preserved.
- Hepatitis has one supported numeric feature and was not MICE-run.
- Hepatitis/MAR has 36 mask pairs (3 rates × 12 trials) and no MICE numeric rows
  in the rerun.

Paired tables were regenerated into
`experiments/results/phase4_rerun_20261127_fixed_v2/tables`.

## NOT VERIFIED

- Whether the historical 14-dataset/7,344 result should be considered a
  controlled comparison with the current 15-dataset rerun without rerunning
  against the same historical registry, since House Prices is newly present.
