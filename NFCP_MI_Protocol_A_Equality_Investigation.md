# NFCP-MI Protocol A Equality Investigation

Audit date: 2026-11-27

Scope: one targeted, read-only/in-memory Protocol A diagnostic. No historical CSV or result was modified. No full experiment was rerun. The representative mask and completed matrices were reconstructed in memory from existing cache and source code.

## 1. Verdict: BUG

**VERDICT: BUG / IMPLEMENTATION DEGENERATION**

The exact equality is reproduced for a real Breast-W Protocol A mask. It is not evidence that NFCP-MI's 20 posterior draws, deterministic iterative imputation, and mean imputation independently produce equivalent models.

Verified result for Breast-W, MAR, 10%, trial 0:

- Mean RMSE: `1.6613680883268038`
- Single iterative RMSE: `1.6613680883268038`
- NFCP-MI MICE RMSE: `1.6613680883268038`

The implementation degenerates in this saved environment because:

- deterministic single iterative imputation reports `n_iter_ = 0`;
- all 20 NFCP-MI posterior draws report `n_iter_ = 0`;
- each MICE missing-cell fill is the same as the initial mean fill to machine precision;
- the final completed matrices therefore become indistinguishable.

This is an implementation/result-validity bug or at minimum a material convergence failure for the Protocol A point-RMSE comparison. It is not a verified mathematical reason for universal NFCP-MI/mean/iterative equality.

## 2. Root cause

### Pipeline locations

Dataset loading:

- `experiments/datasets/registry.py`
- `fetch_dataset()`
- `CACHE_DIR`, `DATASETS`

Feature selection and mask setup:

- `experiments/run_real_datasets.py`
- `run_protocol_a()`
- `experiments/preprocessing.py`
- `classify_experiment_features()`
- `nfcp_numeric_mask()`

Missingness:

- `experiments/run_real_datasets.py`
- `make_mask()`
- `_calibrate_intercept()`

Preprocessing:

- `_fit_masked_preprocessing()`
- `_fit_transform_method()`
- `EncodedFrame.fit_transformer()`
- `ObservedScaler.fit()`

Mean imputation:

- `_fit_transform_method(method="mean")`

Single iterative imputation:

- `_fit_transform_method(method="iterative_single")`
- `make_nfcp_imputer()`
- `ml-service/app/services/imputation_config.py`

NFCP-MI multiple imputation:

- `_project_mice_complete()`
- `_project_mice_train_test()`
- `_fit_transform_method(method="mice_multiple_NEW")`

Evaluation/export:

- `_metric_rows()`
- `_round_imputed_integer_cells()`
- `_significance_a()`
- `run()` CSV export

### Configuration passed

`make_nfcp_imputer()` creates:

- `BayesianRidge`
- `sample_posterior=True` for MICE
- `sample_posterior=False` for deterministic iterative
- `max_iter=20`
- `imputation_order="random"`
- `skip_complete=True`
- `keep_empty_features=True` for Protocol A

Relevant source:

- `ml-service/app/services/imputation_config.py`
- `experiments/run_real_datasets.py:292-351`

### Convergence failure

In the targeted Breast-W/MAR/10%/trial-0 diagnostic, direct inspection of the deterministic IterativeImputer showed:

- `n_iter_ = 0`
- 550 missing cells
- every missing-cell value remained at its observed-column mean
- max difference from mean-fill across missing cells: `0.0`

The 20 MICE draws showed:

- `n_iter_ = [0, 0, ..., 0]`
- every draw missing-cell output remained at the same observed-column mean
- maximum missing-cell difference from mean across all draws: `0.0`
- maximum posterior draw standard deviation: `2.278129578503827e-15`

Therefore the MICE implementation does not supply 20 meaningful completed datasets in this representative. It supplies 20 numerically degenerate mean-like draws.

### Source of the result bug

The exact equality is generated in `_project_mice_train_test()` and `_fit_transform_method()`:

1. `_project_mice_complete()` invokes `_fit_transform_method("mice_multiple_NEW", masked, masked, ...)`.
2. `_fit_transform_method()` invokes `_project_mice_train_test()` for supported numeric features.
3. `_project_mice_train_test()` creates 20 `make_nfcp_imputer(...)` fits and averages `test_stack`.
4. `_project_mice_complete()` returns the averaged completed matrix.
5. `_metric_rows()` evaluates the same completed matrix and returns RMSE.

In this representative, every MICE draw's matrix is numerically mean-filled. Thus the result assembly is not incorrectly selecting mean RMSE directly; rather, the MICE completed matrix itself is degenerate.

## 3. Exact source files and functions

Primary source locations:

1. `experiments/run_real_datasets.py`
   - `run_protocol_a()`
   - `_fit_masked_preprocessing()`
   - `_fit_transform_method()`
   - `_project_mice_train_test()`
   - `_project_mice_complete()`
   - `_metric_rows()`
   - `_round_imputed_integer_cells()`
   - `_significance_a()`

2. `experiments/preprocessing.py`
   - `classify_experiment_features()`
   - `nfcp_numeric_mask()`

3. `ml-service/app/services/imputation_config.py`
   - `make_nfcp_imputer()`

4. `experiments/datasets/registry.py`
   - `fetch_dataset()`

## 4. Representative dataset and mask

**VERIFIED**

Dataset:

- `breast-w`
- OpenML ID 15
- 699 rows
- 8 retained complete numeric features
- Breast-w Protocol A supported numeric features:
  - Clump_Thickness
  - Cell_Size_Uniformity
  - Cell_Shape_Uniformity
  - Marginal_Adhesion
  - Single_Epi_Cell_Size
  - Bland_Chromatin
  - Normal_Nucleoli
  - Mitoses

Mask:

- Mechanism: MAR
- Configured missing rate: 10%
- Realized missing rate: `0.0983547925608011`
- Trial: 0
- Seed: 42
- Trial seed: `200052`
- Mask seed: `200053`
- Masked cells: 550
- Matrix size: 699 × 8
- Numeric evaluated cells: 550

Original ground-truth evidence:

- `experiments/results/phase4_complete_20261103T1345/final_results/protocol_a_ground_truth.csv`
- Rows for `breast-w/MAR/0.1/trial=0`
- Mean, iterative and MICE all show numeric RMSE `1.6613680883268038`

## 5. Matrix comparison results

### Matrix shape

- Original matrix after complete-column selection: 699 × 8
- 550 missing values
- 5,042 observed values

### Mean-imputed matrix

- Missing values were filled with observed-column means in scaled units.
- Max missing-cell difference from the mean-fill reference: `0.0`.

### Deterministic iterative-imputed matrix

- Direct `IterativeImputer.n_iter_ = 0`.
- Missing values remained exactly equal to observed-column means.
- Max difference from mean-fill reference: `0.0`.

### NFCP-MI completed matrices

- All 20 `n_iter_ = 0`.
- Max draw standard deviation: `2.278129578503827e-15`.
- MICE missing-cell difference from mean-fill: `0.0`.
- MICE versus mean completed matrix: max absolute difference `0.0`.
- MICE versus deterministic iterative completed matrix: max absolute difference `1.2325951644076232e-32` scaled? No: source diagnostic reported `mice_complete vs iter before external rounding 1.2325951644076232e-32` because we did not round in latest. This is effectively machine precision.

### Final metric

The `_metric_rows()` calculation for this mask returns:

- Mean: `1.6613680883268038`
- Deterministic iterative: `1.6613680883268038`
- MICE: `1.6613680883268038`

The MICE result is not a separate posterior-completed point estimate in this mask: it is mean-like completed data.

## 6. Accidental reuse and other hypotheses

Checked:

- **Accidental reuse of mean-imputed data:** verified the MICE and iterative branches separately call separate imputer functions, but the final matrices are mean-like. This is not direct reuse of a mean DataFrame.
- **Incorrect variable assignment:** no evidence of mean/mice RMSE values being assigned from the wrong CSV column.
- **Fallback behaviour:** Breast-W has no categorical/binary fallback. All 8 supported columns are numeric.
- **Feature-selection errors:** NFCP-MI receives all 8 Breast-W supported numeric columns. It is not omitting an unsupported numeric target.
- **Target/predictor separation:** Breast-W target is excluded before Protocol A mask generation. The 8 matrix features are used for imputation/evaluation.
- **Random seed reuse:** trial seed/mask seed are not the cause of degenerate convergence; mean/iterative/MICE each use related but distinct seeds and all still have no effective iteration.
- **Multiple-imputation draw collapse:** verified. The 20 draws collapse to mean-like values.
- **Wrong CSV aggregation:** no evidence of wrong column selection. `_significance_a()` reads `mice_multiple_NEW` and method rows from the saved ground-truth file.
- **Cached or duplicated results:** no evidence of duplicated result reuse. The mask and all three method cells are genuine trial rows, but the MICE completed matrices are implementation-degenerate.

## 7. Root-cause confidence

**VERDICT: BUG**

High-confidence facts:

- exact equality is real;
- MICE 20 draws are numerically degenerate;
- deterministic iterative reports no iterations;
- mean, iterative and MICE final matrices are machine-identically equal in the representative mask.

Remaining root-cause detail:

- It is not fully proven whether `n_iter_=0` is caused by a scikit-learn 1.5.1 iteration/convergence implementation issue, the specific scaling/mask, the `skip_complete=True`/`keep_empty_features=True` combination, or a configuration interaction.
- The environment in which this Protocol A run was generated is Python 3.11.9/scikit-learn 1.5.1.

Relevant saved final run environment:

- `experiments/results/phase4_complete_20261103T1345/final_results/run_config.json`
- Python 3.11.9
- scikit-learn 1.5.1

## 8. Whether Protocol A needs rerun

**YES, focused rerun required before final publication**

Protocol A should not be considered validated until at least:

1. The representative Breast-W/MAR/10%/trial-0 mask is rerun with the final imputer configuration.
2. Iterative and MICE `n_iter_` values are saved.
3. Completed matrices or at least completed missing-cell arrays are saved.
4. Mean, iterative, MICE completed matrices are compared elementwise.
5. Draw variance is nonzero where posterior sampling is enabled.
6. The 1,260 paired comparisons are regenerated under a corrected/proven configuration.

A full rerun is not justified until the representative-code correction is established.

## 9. Minimum safe correction to the paper

Until a corrected Protocol A rerun exists:

1. Remove or qualify the statement that mean and single iterative are exact ties unless it explicitly says the equality was an implementation/result-assembly concern.
2. Do not present the exact equality as a validated substantive finding.
3. State that the 1,260 paired denominator has a reproducibility/implementation issue: representative Breast-W/MAR/10%/trial-0 produced `n_iter_=0` for both deterministic and 20-draw MICE paths.
4. Label NFCP-MI MICE point-RMSE comparisons exploratory or not valid for superiority claims.
5. Retain median/KNN exact count claims only as descriptive observations if the same paired file is not used to imply calibrated MI behavior.
6. Add the protocol rerun as an open validation item.

Minimum correction to Table IV:

- Preserve the reported 1,260 numeric observations and exact KNN/median counts only if provenance is restated.
- Change “Recorded as ties” to “Recorded as numerically identical in the saved artifact; implementation convergence requires correction/revalidation.”
- Do not infer that posterior MICE and deterministic mean/iterative imputers are mathematically equivalent.

## 10. Minimum safe code correction

The exact one-cell fix is not proven because the final `n_iter_=0` cause is not fully isolated. The safe minimum process is:

1. Save a representative completed matrix and imputer `n_iter_` values.
2. Recreate a hand-checked IterativeImputer run with `initial_strategy="mean"` explicitly documented.
3. Verify that at least one effective iterative update occurs.
4. Verify 20 posterior draws have nonzero variation.
5. Add a test that `mice_multiple_NEW` completed matrices differ from mean fill at a controlled synthetic mask.
6. Abort Protocol A if:
   - iterative `n_iter_==0`,
   - MICE all 20 draws have near-zero missing-cell variation,
   - MICE mean output is machine-identical to mean fill.
7. Do not accept exact tie claims until this test passes.

No source code was changed and no historical result was overwritten.
