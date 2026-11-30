# NFCP-MI Submission Final Verification

Audit date: 2026-11-27

Scope: final repository and revised-DOCX evidence verification only.

Strict scope:

- No files were modified.
- No DOCX/PDF was rewritten.
- No source code or configuration was changed.
- No historical result was regenerated or overwritten.
- No new experiment was executed.
- Pinned-environment reproducibility is not claimed.

Documents checked:

- Revised DOCX: `/Users/pawankumar/Downloads/NFCP-MI_Research_Paper 12.docx`
- Repository report: `/Users/pawankumar/Downloads/ai-data-analyst-platform/NFCP_MI_Final_5_Issues_and_Coverage_Audit.md`
- Repository report: `/Users/pawankumar/Downloads/ai-data-analyst-platform/NFCP_MI_Paper_Evidence_Audit.md`

Status meanings:

- **VERIFIED**: direct exact repository/DOCX evidence exists.
- **PARTIALLY VERIFIED**: evidence exists but is incomplete or internally ambiguous.
- **NOT FOUND**: no exact evidence is available in repository/DOCX outputs.

## A. Executive summary

1. **NFCP-MI versus mean exact identity:** The saved Protocol A paired file contains exact identical numeric RMSE values for NFCP-MI and mean imputation in all 1,260 numeric matched pairs. The same is true for NFCP-MI versus deterministic single iterative imputation. The implementation contains separate code branches for mean, iterative, and MICE; however, the repository does not preserve completed matrices that would conclusively identify the numerical cause. Therefore the mechanistic cause is **NOT FOUND/UNRESOLVED**, while the exact equality in saved results is **VERIFIED**.

2. **KNN-5:** exact counts are 565 wins, 623 losses, 72 ties, total 1,260; this reproduces the reported wins/losses and the stated tie count.

3. **10-trial environment:** no environment file directly associated with the 10-trial raw-unit run is available. Exact Python/scikit-learn versions used to generate that benchmark are **NOT FOUND**.

4. **Section VI-D/Table V coverage:** The revised DOCX contains no Section VI-D coverage subsection and no coverage results in Table V. It only says coverage/width is still being addressed. The raw v4 coverage archive exists but is not reported in the revised DOCX.

5. **Document consistency:** the DOCX is generally consistent in stating 12 trials for the larger Protocol A, but Table III says 10 trials and 10-trial raw-unit values. It also uses “4.05” in a pilot section and references a coverage future case without exact coverage values.

6. **Bibliography:** 13 bibliography entries are present and numbered [1]–[13]. Several DOI/title records are confirmed by repository research material, but an external, item-by-item bibliography fact check is not available without external lookup and is marked PARTIALLY VERIFIED.

7. **Conference/page limit:** no conference name, conference template, official call, or page-limit rule is present in the repository or revised DOCX. This is **NOT FOUND**; no page-limit or double-blind implication can be asserted.

## B. Issue 1: NFCP-MI equals mean imputation across 1,260 pairs

### 1.1 Exact equality in original result files

**VERIFIED**

Primary paired source:

- `experiments/results/phase4_complete_20261103T1345/final_results/protocol_a_paired_comparisons.csv`

Primary metric source:

- `experiments/results/phase4_complete_20261103T1345/final_results/protocol_a_ground_truth.csv`

Exact calculation:

```python
import pandas as pd

df = pd.read_csv(
    "experiments/results/phase4_complete_20261103T1345/final_results/"
    "protocol_a_paired_comparisons.csv"
)
numeric = df[df["metric"].eq("numeric_rmse")]

for baseline in ("mean", "iterative_single", "median", "knn5"):
    pairs = numeric[numeric["baseline"].eq(baseline)]
    wins = (pairs["mice_value"] < pairs["baseline_value"]).sum()
    ties = (pairs["mice_value"] == pairs["baseline_value"]).sum()
    losses = (pairs["mice_value"] > pairs["baseline_value"]).sum()
```

Results:

- Mean: 1,260 exact ties
- Single iterative: 1,260 exact ties
- Median: 1,228 wins, 17 exact ties, 15 losses
- KNN-5: 565 wins, 72 exact ties, 623 losses

The ground-truth file independently verifies each MICE/mean/iterative numeric RMSE is identical per saved trial. The maximum absolute difference across 1,260 MICE-vs-mean paired rows is 0.0. The maximum absolute difference across 1,260 MICE-vs-single-iterative paired rows is 0.0.

### 1.2 Preprocessing and feature selection

**VERIFIED**

Relevant code:

- `experiments/run_real_datasets.py`
- `run_protocol_a()`
- `_fit_masked_preprocessing()`
- `_metric_rows()`
- `_fit_transform_method()`
- `_project_mice_train_test()`
- `_project_mice_complete()`

Protocol A:

1. Naturally incomplete and constant-complete columns are removed.
2. Visible values after masking are encoded.
3. Category mappings and observed-data scaling are fit using visible values only.
4. Feature types are classified as:
   - continuous numeric
   - integer numeric
   - binary numeric
   - categorical
5. NFCP-MI is sent only continuous and integer numeric columns.
6. Binary/categorical columns receive mode fallback.
7. Integer imputed cells are rounded in original units after completion.
8. Numeric RMSE is standardized across the selected numeric cells:

`RMSE = sqrt(mean((estimate_scaled[numeric_mask] - truth_scaled[numeric_mask])^2))`

This is calculated in `_metric_rows()` at `experiments/run_real_datasets.py:388-432`.

### 1.3 Mean imputation branch

**VERIFIED**

In `_fit_transform_method()`:

- The mean branch fills only NFCP-supported numeric columns with `np.nanmean(numeric_train, axis=0)`.
- Unsupported binary/categorical columns receive mode fallback earlier in the same function.
- Observed values are preserved.

Relevant:

- `experiments/run_real_datasets.py:310-355`

### 1.4 Deterministic iterative branch

**VERIFIED**

In `_fit_transform_method()`:

- `iterative_single` creates `make_nfcp_imputer(seed, sample_posterior=False, skip_complete=True, keep_empty_features=True)`.
- It fits and transforms supported numeric columns.
- Unsupported columns remain mode-filled.

Relevant:

- `experiments/run_real_datasets.py:332-344`
- `ml-service/app/services/imputation_config.py`

The shared configuration is BayesianRidge with 20 iterations and random imputation order.

### 1.5 MICE branch

**VERIFIED**

In `_project_mice_train_test()`:

- 20 posterior-sampling imputation fits are created.
- `make_nfcp_imputer(seed+draw, sample_posterior=True, min_value=..., max_value=..., skip_complete=True, keep_empty_features=True)` is used.
- Completed training matrices and test matrices are averaged over the draws.

Relevant:

- `experiments/run_real_datasets.py:246-275`
- `experiments/run_real_datasets.py:346-351`
- `_project_mice_complete()` at `experiments/run_real_datasets.py:364-380`

This branch is structurally distinct from mean and deterministic iterative imputation.

### 1.6 Actual cause of exact equality

**NOT FOUND / UNRESOLVED**

The repository proves:

- Separate code branches exist.
- The saved method RMSE values are exactly identical.
- The equality occurs across every saved numeric MICE-vs-mean and MICE-vs-iterative paired cell.
- Integer rounding and supported-feature preprocessing are applied consistently.

The repository does not preserve, in Protocol A, the individual completed matrices or the per-method completed-cell values needed to distinguish:

- posterior-draw averaging collapse,
- deterministic-posterior mean equivalence,
- a bug in draw execution,
- a bug in result assembly,
- an accidentally copied result,
- a mask/evaluation condition that makes completed values irrelevant.

The `protocol_a_ground_truth.csv` has only final RMSE and no completed matrix. The source code has separate branches but no row-level result artifact showing completed filled values. Thus the actual numerical cause of the exact equality cannot be proven from repository evidence without reproducing completed matrices or reconstructing an old run, neither of which was performed.

**Conclusion:** exact equality is verified; the claim that it is implementation-correct posterior averaging or rounding equivalence is not verified.

The phrase “tied with mean and single iterative” is therefore safer than “equivalent imputation behavior,” and the equality should be disclosed as an unresolved implementation/result-assembly concern.

## C. Issue 2: KNN-5 pairwise counts

### Exact reproduction

**VERIFIED**

Source:

- `experiments/results/phase4_complete_20261103T1345/final_results/protocol_a_paired_comparisons.csv`

Tie definition for exact pair counts:

- Win: `mice_value < baseline_value`
- Tie: `mice_value == baseline_value`
- Loss: `mice_value > baseline_value`

For KNN-5:

- Wins: 565
- Exact ties: 72
- Losses: 623
- Total: 1,260

Calculation:

`565 + 72 + 623 = 1,260`

Wins excluding ties:

`565 + 623 = 1,188`

Therefore the reported 1,188 wins/losses are reproduced exactly. The 72 ties are reproduced from exact equality in the saved paired file.

This is not the table builder's 1% tolerance. The 1% rule is in `experiments/make_real_dataset_tables.py` and produces separate table counts. For KNN-5 against the selected best baseline, the all-dataset 1% table reports 21 ties and 84 losses, while the headline table reports 20 ties and 70 losses. These numbers are not the KNN exact paired 72-tie count.

## D. Issue 3: exact Python and scikit-learn versions for 10-trial raw-unit benchmark

### Exact evidence

**PARTIALLY VERIFIED / NOT FOUND for direct provenance**

The 10-trial raw-unit result is established by:

- `experiments/results/imputation_benchmark_summary.csv`
- `experiments/results/imputation_benchmark_raw.csv`
- `experiments/results/imputation_benchmark_comparisons.csv`
- `experiments/results/imputation_benchmark_report.md`

Those files prove:

- 10 trials
- raw target-unit RMSE in the report
- breast-cancer MAR 30% mean RMSE 4.080412373437836
- seed 42
- mechanisms mar/mnar
- configured rates 10/20/30/40

Relevant environment files:

- `experiments/results/environment_imputation.json`
- `experiments/results/paper_run_2026-10-11/imputation/environment_imputation.json`
- `experiments/results/paper_run_2026-10-11/reproducibility/run_1/environment_imputation.json`
- `experiments/results/paper_run_2026-10-11/reproducibility/run_2/environment_imputation.json`

The environment in `experiments/results/environment_imputation.json` records:

- Python 3.12.3
- scikit-learn 1.5.1
- NumPy 1.26.4
- pandas 2.2.2
- SciPy 1.13.1
- statsmodels 0.14.2

However, that environment file says `n_trials=12`, rates 10/30, and is therefore not the 10-trial/10/20/30/40 raw benchmark.

No direct environment JSON or run command identifies the Python/scikit-learn versions for the 10-trial raw-unit run.

**Exact Python/scikit-learn versions: NOT FOUND.**

The only exact environment for the 10-trial repository run is not present.

No pinned-environment value should be substituted:

- Python 3.13.9/scikit-learn 1.7.2 is not proven to have generated this run.
- Python 3.12.3/scikit-learn 1.5.1 is recorded for a different 12-trial environment file.

## E. Additional validation: Section VI-D and Table V coverage

### Revised DOCX coverage sections

**NOT FOUND**

The revised DOCX text does not contain a Section VI-D subsection or a numerical coverage table.

The DOCX text contains:

- “interval coverage property”
- “95% NFCP coverage and width” in a pilot sentence
- “Open items … coverage against known truth”
- Future-work coverage sentence
- Table V status: pinned-environment rerun incomplete

It contains no exact coverage percentages or interval widths.

Cross-check against original raw coverage output:

- `experiments/results/rubin_coverage_full_v4/raw.csv.gz`
- `experiments/results/rubin_coverage_full_v4/coverage.csv`
- `experiments/results/rubin_coverage_full_v4/width.csv`
- `experiments/results/rubin_coverage_full_v4/bias.csv`
- `experiments/results/rubin_coverage_full_v4/failures.csv`
- `experiments/results/rubin_coverage_full_v4/sanity_summary.csv`

Verified raw output:

- 254,000 raw rows
- 254,000 success rows
- 254,000 finite intervals
- 0 invalid intervals
- 101,692 covering intervals
- 152,308 non-covering intervals
- Overall coverage: 40.03622047244095%
- 95% nominal intervals
- 0 failed runs

Exploratory m=20/delta-zero primary subset:

- 36,000 rows
- 36,000 finite intervals
- 24,773 covering
- 11,227 non-covering
- Coverage: 68.8138888888889%
- Mean interval width: 1,126.2206146877572 across mixed units

The DOCX makes no unsupported claim that these coverage values are achieved. It is internally limited: it says coverage is the unresolved intended experiment. That is consistent with the raw v4 evidence being exploratory/post-hoc rather than a completed paper coverage claim.

Table V does not conflict with raw v4 because it labels coverage/part phases as incomplete or future work. It is internally consistent with the repository's explicit exploratory labelling.

## F. Cross-section consistency in revised DOCX

### Abstract

**VERIFIED**

The abstract:

- reports 1,228 median wins
- reports 565 wins/623 losses versus KNN
- reports mean/single iterative ties
- explicitly says comparisons are descriptive
- does not claim universal superiority
- says coverage is not established

The abstract's 565/623 KNN count matches the original paired file.

### Results

**PARTIALLY VERIFIED**

Table III says 10 trials and gives breast-cancer MAR mean RMSE 4.080. Repository evidence supports a 10-trial raw-unit benchmark for this value.

Table IV:

- median 1,228 is verified
- KNN 565/623 is verified
- mean/single iterative ties are verified as exact equality in the saved pair file

Table IV uses no tie denominator and no exact tie count for mean/single iterative. It is acceptable if exact equality is the intended tie definition, but the table does not state it.

Protocol A/B statement:

- 7,344 Protocol A rows is verified
- 12 repetitions/10/20/30 is verified
- 2,880 Protocol B rows is verified
- "no experiment failures" is partially dataset/status dependent but the final saved Protocol A/B package is complete for reported statuses

### Discussion

**VERIFIED**

The discussion correctly:

- separates cleaning and inference
- limits claims to descriptive results
- says coverage remains unresolved
- notes categorical limitation
- says GAIN/MIWAE are excluded

### Limitations

**VERIFIED**

The limitations and open items match repository evidence:

- 10–12 trial variation applies to fixed datasets
- MAE/Wasserstein missing from final Protocol A/B
- downstream and categorical MI remain incomplete
- coverage against known truth remains open

### Conclusion

**PARTIALLY VERIFIED**

The conclusion does not claim MF/coverage superiority and says coverage, categorical, GAIN/MIWAE and repeat environment work remain future work.

The phrase “does outperform in every other regard” is unsupported. It has no exact metric definition and conflicts with the preceding descriptive limitation. It should be removed or replaced with an enumerated structural/implementation statement.

## G. All-table, figure, equation, numerical and denominator consistency

### Tables

**PARTIALLY VERIFIED**

Table III:

- 10-trial vs 12-trial mismatch remains.
- Breast-cancer MAR mean 4.080 is verified in the 10-trial raw benchmark.
- Table III has no scikit-learn/Python version.
- KNN/iterative/proposed values are verified in the 10-trial report.

Table IV:

- 1,228 median wins is verified.
- 565/623 KNN wins/losses is verified.
- Mean/iterative exact ties are verified.
- No tie count is shown for mean/iterative.

Table V:

- Status text matches repository status:
  - coverage open
  - pinned rerun open
  - GAIN/MIWAE deferred
  - downstream evaluation not started in the DOCX/revised study state

### Figures

**PARTIALLY VERIFIED**

The DOCX text references a mean-RMSE figure with log scale. It does not reproduce exact image extraction in plain text. Existing saved figure files were not checked by this audit for pixel-level correspondence.

No coverage figure or coverage table is present in the revised DOCX.

### Equations

**NOT FOUND**

No substantive equation list or numbered equation could be verified from the extracted DOCX text. The DOCX text includes Rubin/Barnard concepts but no exact equation block.

### Dataset counts

**VERIFIED/PARTIALLY VERIFIED**

- 15 registry datasets exist.
- 14 Protocol A eligible datasets are saved in the final run.
- Soybean is excluded for eligibility.
- Dermatology and Mushroom do not contribute MICE-MI Protocol A rows.
- Hepatitis/MAR numeric observations are absent in 36 numeric pairs.

The revised DOCX says “15-dataset study” in its title text and “14 eligible datasets” in the longer Protocol A discussion. The contradiction is explained by 15 registry datasets, 14 completed Protocol A datasets, and excluded datasets. It should say “14-completed-dataset Protocol A” if precision is required.

### Trial counts

**PARTIALLY VERIFIED**

- Canonical 12-trial paper run: verified.
- 10-trial old target-only benchmark: verified.
- Table III says 10 trials while the larger Protocol A run says 12 trials.
- The two counts are valid for different experiments, but the DOCX does not clearly distinguish them.

### Comparison denominators

**VERIFIED**

- Median exact numeric pairs: 1,260
- KNN exact numeric pairs: 1,260
- Mean exact numeric pairs: 1,260
- Iterative exact numeric pairs: 1,260
- 1,188 is the KNN wins/losses excluding 72 ties
- 1,296 is 12 supported MICE datasets ×108, but 36 Hepatitis/MAR numeric pairs are unavailable

## H. References and bibliography verification

**PARTIALLY VERIFIED**

The revised DOCX contains references [1]–[13].

Repository evidence:

- `research/research-matrix.md`
- `RESEARCH_PAPER_PROJECT_CONTEXT.md`
- `experiments/RESEARCH_PAPER_PROJECT_CONTEXT.md` only if present; not required
- `experiments/results/phase6_part2_research_analysis/published_research_comparison.md`

Bibliography entries verified by repository text:

1. Rubin (1987) book
2. Little and Rubin (2019) book
3. van Buuren and Groothuis-Oudshoorn (2011)
4. Rubin (1976), Biometrika
5. Barnard and Rubin (1999), Biometrika
6. White, Royston and Wood (2011)
7. Pedregosa et al. (2011), JMLR
8. Troyanskaya et al. (2001), Bioinformatics
9. Stekhoven and Bühlmann (2012), Bioinformatics
10. Yoon, Jordon and van der Schaar (2018), ICML
11. Mattei and Frellsen (2019), ICML
12. Muzellec, Josse, Boyer and Cuturi (2020), ICML
13. Jäger, Allhorn and Bießmann (2021), Frontiers in Big Data

Repository DOI references are present for entries [3], [4], [6], [8], [9], [10?], [12?], [13].

An item-by-item external citation lookup was not performed. Therefore:

- Internal title/authorship/year formatting: VERIFIED
- DOI/publication metadata completeness: PARTIALLY VERIFIED
- Citation-to-repository claim mapping: PARTIALLY VERIFIED

No unnumbered reference or repeated undefined citation was identified in the extracted text.

## I. Unsupported claims and unresolved placeholders

### Unsupported claims

**PARTIALLY VERIFIED**

The following need qualification or removal:

1. “The proposed imputed table restores some accuracy in breast-cancer MNAR.”
   - Supported qualitatively by 10-trial raw unit data but not as a universal advantage.

2. “NFCP-MI does outperform median imputation in point accuracy.”
   - Supported as a descriptive 1,228-pair median comparison.
   - Not a universal performance claim.

3. “does outperform in every other regard.”
   - Unsupported: no valid coverage/MAE/Wasserstein/downstream superiority results across every other metric.

4. “NFCP-MI and mean/single iterative ties.”
   - Exact equality is verified, but the cause is unresolved.

5. “coverage 95% NFCP coverage and width” in pilot sentence.
   - No exact coverage values are included.
   - The repository has coverage output, but it is exploratory and not presented in this DOCX.

6. “15-dataset study.”
   - Registry has 15 datasets, but 14 have completed Protocol A. Precise wording is required.

### Placeholders

**NOT FOUND**

No literal placeholder such as `TODO`, `TBD`, `[INSERT]`, or blank reference marker was found in the extracted revised DOCX text.

There are still open-status narrative items:

- pinned-environment rerun incomplete
- coverage against known truth
- GAIN/MIWAE
- downstream evaluation
- mixed/categorical MI
- exact NFCP-MI coverage

These are explicit open items, not placeholders.

## J. Conference/page limit and double-blind implications

**NOT FOUND**

No conference name, official conference template, submission guidelines, author block, or page-limit statement is present in:

- revised DOCX first-page text
- repository
- bibliography/report files

No conference format or page limit can be verified.

The DOCX has an author block and institution text. If a conference is double-blind:

- no repository evidence proves which template rules apply
- no submission implication can be asserted
- a separate official guideline/template check is required

No guess is provided.
