# FINAL PAPER CLOSURE AUDIT

**Audit target:** `/Users/pawankumar/Downloads/NFCP-MI_Research_Paper_12_revised.docx`

**Scope:** verification only; no files, datasets, configurations, historical results, or the DOCX were modified.

## 1. Protocol A dataset reconciliation

**Status: PASS**

The final rerun artifact is `experiments/results/phase4_rerun_20261127_fixed_v2/protocol_a_ground_truth.csv` with:

- 15 distinct datasets in Protocol A.
- 7,776 completed CSV rows.
- 1,620 rows for each conventional method (mean, median, KNN-5, and single iterative): 15 × 108.
- 1,296 MICE rows: 12 MICE-supported datasets × 108 masks.
- 12 MICE-supported datasets: adult, breast-w, credit-approval, credit-g, cylinder-bands, diabetes, heart-statlog, house_prices, pc1, telco-customer-churn, and wine-quality-red, plus bank-marketing. (Bank-marketing is the twelfth; it is also 108 MICE rows.)

The 15-dataset rerun list is confirmed in `experiments/results/phase4_rerun_20261127_fixed_v2/run_config.json`, `datasets_requested`, and the 16-row `dataset_summary.csv`/15 dataset rows in `protocol_a_ground_truth.csv`.

**Soybean:** excluded from Protocol A. `dataset_summary.csv`, row for `soybean`, columns `n_numeric=0`, `nfcp_supported_columns=[]`, `protocol_a_status=skipped`, and `protocol_a_skip_reason=Protocol A skipped: only 1 naturally complete feature columns.` The original 14-dataset scope is the 15-dataset registry with soybean excluded. Soybean is present in Protocol B rerun data.

**Hepatitis:** no MICE rows, not merely 36 absent masked pairs. It has 108 conventional-method rows and no `mice_multiple_NEW` rows in `protocol_a_ground_truth.csv`. It has 36 Hepatitis/MAR mask pairs (3 rates × 12 trials), each with no MICE numeric row because the dataset fails the ≥2 NFCP-supported numeric-feature rule. The CSV source can be reproduced by filtering `dataset=hepatitis`, `mechanism=MAR`, and `method=mice_multiple_NEW`: 0 rows.

**Historical count reconciliation:** 14-dataset × 4 conventional methods × 108 masks = 6,048; adding 12 MICE datasets × 108 = 1,296 gives 7,344 historical rows. The corrected rerun replaces this with 15-dataset Protocol A coverage for conventional methods (6,480 rows) plus 1,296 MICE rows, totaling 7,776.

## 2. Protocol B reconciliation

**Status: PASS**

`experiments/results/phase4_rerun_20261127_fixed_v2/protocol_b_natural_missingness.csv` has exactly 3,180 rows:

- 11 datasets × 12 repeats × 5 folds × 5 methods = 3,300, subject to mushroom and soybean row reductions:
- Mushroom: 240 rows (12 × 5 × 4 methods); soybean: 240 rows (12 × 5 × 4 methods); nine 300-row datasets: 2,700 rows. 2,700 + 240 + 240 = 3,180.
- Methods: mean 660, median 660, KNN-5 660, iterative 660, MICE 540.

The rerun excluded exactly five datasets:

1. heart-statlog — no naturally missing predictor entries.
2. credit-g — no naturally missing predictor entries.
3. bank-marketing — no naturally missing predictor entries.
4. wine-quality-red — no naturally missing predictor entries.
5. pc1 — no naturally missing predictor entries.

Evidence: `dataset_summary.csv`, columns `protocol_b_status=skipped_no_natural_missingness`, `protocol_b_skip_reason`, and `protocol_b_nfcp_status=skipped`.

**Paper/artifact mismatch:** the DOCX says in P56 that Protocol B produced 2,880 rows, which is stale and false for the rerun. P37 gives only the generic five-dataset exclusion statement and does not name the five datasets.

## 3. Degeneracy-fix report audit

**Status: PASS, with no unsupported numerical values found**

Source: `experiments/NFCP_MI_degeneracy_fix_report.md`.

- Representative Breast-W/MAR/10%/trial-0 row in `protocol_a_ground_truth.csv`:
  - mean = 1.6613680883268038;
  - iterative = 1.161910488178741, `iterative_n_iter_=20`;
  - MICE = 1.1472872849216438, `mice_mean_n_iter_=20`;
  - `mice_mean_between_draw_sd_missing=0.5548728006272956`;
  - `mice_max_abs_diff_from_mean_fill=2.5406772751885773`;
  - `n_numeric_evaluated=550`.
- Exact RMSE win/tie/loss counts against MICE:
  - median: 1,118 wins, 0 ties, 178 losses, 1,296 total;
  - KNN-5: 1,103 wins, 0 ties, 193 losses, 1,296 total;
  - mean: 986 wins, 0 ties, 310 losses, 1,296 total;
  - single iterative: 521 wins, 0 ties, 775 losses, 1,296 total.
- The 1% tolerance counts in the report match the rerun CSV:
  - median 1,041/92/163;
  - KNN-5 985/169/142;
  - mean 872/166/258;
  - iterative 423/169/704.
- Total paired observations are 1,296 (12 MICE datasets × 3 mechanisms × 3 rates × 12 trials).
- The reported maximum absolute paired differences are confirmed:
  - MICE versus mean = 1.4746035960642114;
  - MICE versus iterative = 3.799432463074915.
- Protocol A 7,776 and MICE 12-dataset counts match `protocol_a_ground_truth.csv`.
- Hepatitis/MAR 36-pair count is confirmed with 0 MICE rows.
- Coverage: `rubin_coverage_full_v4/raw.csv` has 254,000 successful rows and 0 failures; `failures.csv` has 0 rows.
- The coverage complete-data sanity has 20 dataset–estimand cells; `no_missing_sanity.csv` contains values ranging from 91% to 98%, average 94.6%, all inside the stated 91–99% band.
- The report’s `0.421070453107435` and `0.3717636482232889` small Rubin sanity SD values are not cross-checkable against the final authoritative coverage CSVs because those detailed sanity draws are not stored in the final authoritative coverage CSV schemas. Therefore they are **UNVERIFIED**, even though the report marks them verified.
- The report’s claim that 254,000 coverage result rows came from the 1.9.1 configuration is confirmed by `environment.json`; its broader “not invalidated by Protocol A bug” inference is supported by the separate coverage configuration and 254,000 successful draws, but is an interpretive coverage conclusion rather than direct invalidation evidence.

No stale or unsupported win/loss count was found in the report itself. The remaining report disclaimer that 14-dataset/7,344 should not be directly compared remains valid.

## 4. Environment claims

| Check | Status | Verified evidence |
|---|---|---|
| Protocol A rerun | PASS | `phase4_rerun_20261127_fixed_v2/environment.json`: Python 3.13.6, scikit-learn 1.7.2. |
| Bug investigation | PASS | `NFCP_MI_degeneracy_fix_report.md`, baseline reproduction: Python 3.11.9, scikit-learn 1.5.1. |
| Coverage environment | PASS | `rubin_coverage_full_v4/environment.json`: Python 3.14.5, scikit-learn 1.9.1. |
| Table III environment | PASS (unavailable claim) | No environment.json/run_config containing the earlier three-dataset 10-trial Table III environment was found; the DOCX’s P46 statement that it was not recorded is supported. |

Minimum paper correction: P46/P75/P68 currently claim the “12-trial paper run” used Python 3.11.9 / scikit-learn 1.5.1; the final corrected Protocol A rerun used 3.13.6 / 1.7.2. The paper must distinguish historical bug-run, final rerun, and coverage environments. The coverage Python claim is consistent with 3.14.5 and sklearn 1.9.1.

## 5. Double-blind readiness

**Status: FAIL**

Identifying information found in the DOCX:

- DOCX core metadata: `docProps/core.xml` — creator `Kunduru Snehalatha Reddy et al.` and last modified by `Mohan Krishna`.
- Paper acknowledgment, P79: “Department of CSE at Kalasalingam Academy of Research and Education,” an affiliation/institution identifier.
- Code/data line P75: `https://github.com/Sneh-04/AI-Data-Analyst`, including GitHub account `Sneh-04` and repository identifier `AI-Data-Analyst`.
- P7 uses “our analysis platform” and P15 identifies the project architecture, but P75 is the direct repository location; no separate author names or affiliations appear in extracted body text.

Minimum correction for double-blind submission: remove or retain the creator/last-modified metadata only according to venue policy, replace P75 with a de-identified repository statement or remove direct GitHub URL, remove the named department/acknowledgment, and identify the author block/cover sheet if one is present outside extracted body text. The DOCX should not be anonymized automatically; these locations require venue-specific decision.

## 6. Paper consistency

**Status: FAIL**

The following sections contain stale or contradicted counts:

- P2/Abstract: says 14 datasets, 12 MICE, 1,228/1,260 median, exact 1,260 ties. Final rerun has 15 datasets, 12 MICE, 7,776 rows, 1,296 exact paired observations, and 1,118 median wins.
- P8: 14 eligible datasets / 12 MICE. Change to 15-dataset Protocol A scope, soybean excluded, 12 MICE-supported datasets.
- P37: 14-dataset Protocol A and NFCP 12 of 14 is stale after current rerun, although soybean exclusion logic remains correct.
- P56: 7,344 rows and 2,880 Protocol B rows are stale. Correct to 7,776 Protocol A and 3,180 Protocol B.
- P56: Hepatitis/MAR 36 masks is stale as it says 1,260 complete pairs. Correct to 36 Hepatitis/MAR masks with no MICE row and 1,296 MICE paired observations.
- P57–P59/Table IV: all old 1,260 values are stale.
- P68: exact equality statement must be removed or replaced as the rerun fixes the former 1.5.1 degeneracy and shows distinct values.
- P75/P46: environment text confuses historical and final rerun packages.
- P77 conclusion: “recorded as tied with mean and iterative” is stale. The rerun has zero exact ties.
- P77 Table IV description/Abstract conclusion: median win claims are stale.

**Correct final exact counts:**

- MICE vs median: 1,118 wins, 0 exact ties, 178 losses.
- MICE vs KNN-5: 1,103 wins, 0 exact ties, 193 losses.
- MICE vs mean: 986 wins, 0 exact ties, 310 losses.
- MICE vs iterative: 521 wins, 0 exact ties, 775 losses.
- 1% tolerance: median 1,041/92/163; KNN-5 985/169/142; mean 872/166/258; iterative 423/169/704.

NFCP-MI is not claimed to outperform deterministic iterative imputation in point accuracy: 521 wins, 775 losses, 0 ties. The paper already has the correct qualitative no-point-advantage statement, but it must be updated to final rerun counts and no longer describe exact equality.

Inference and coverage claims remain supported as exploratory: the 254,000 coverage fits succeeded, 20 complete-data cells passed sanity, and the coverage discussion appropriately cautions that masks are fixed-dataset repeated trials and results are post-hoc. The paper must retain those caveats and not convert the coverage result into a definitive general inference guarantee.

## 7. Remaining discrepancies

1. The DOCX has no final rerun counts in Abstract, VI-B, Table IV, or conclusion.
2. Protocol B 3,180 rows and five exact exclusions need replacement for 2,880 and generic exclusion text.
3. Environment claims blend the 1.5.1 bug investigation package and 1.7.2 final rerun.
4. The degenerate equality finding is stale and unresolved text remains in P68.
5. Double-blind metadata and repository/acknowledgment information remain identifying.
6. The degeneracy report’s 1.5.1 small-sample sanity SD values are not directly reproducible from final CSV schemas and are UNVERIFIED.

## 8. Minimum corrections needed

The minimum paper text corrections are:

1. Abstract and P8/P37: 15-dataset current Protocol A scope; soybean excluded; NFCP-MI on 12 datasets.
2. P56: 7,776 Protocol A rows and 3,180 Protocol B rows.
3. P56/VI-B/Table IV: replace 1,260 with 1,296 paired observations and all exact counts with the 1,118/1,103/986/521 win counts above.
4. Hepatitis: state that it has 36 MAR mask pairs but contributes zero MICE numeric rows because it has fewer than two NFCP-supported numeric features.
5. P57/Abstract/conclusion: replace exact equality of mean/iterative with zero exact ties and state NFCP-MI loses to iterative 775–521.
6. P46/P75/P68: separate the final rerun (3.13.6/1.7.2), bug investigation (3.11.9/1.5.1), and coverage (3.14.5/1.9.1); retain Table III as environment-unavailable.
7. P37/P56: name the five Protocol B exclusions or add an exact five-dataset sentence.
8. P75/P79/docProps: remove GitHub and institutional/author metadata for double-blind submission according to venue policy.

## Final submission-readiness verdict

**FAIL — NOT READY FOR BLIND SUBMISSION**
