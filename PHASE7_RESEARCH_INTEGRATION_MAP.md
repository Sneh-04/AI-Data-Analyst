# Phase 7 Research-to-Application Integration Map

This map distinguishes currently exposed application functionality from research code and recommends the narrowest production integration. It does not assert experimental superiority or convert all research variants into user-facing methods.

## Capability mapping

| Research/application capability | Current implementation and evidence | Gap | Recommended application placement |
|---|---|---|---|
| **Numeric imputation using NFCP-MI** | `ml-service/app/services/imputation_config.py` configures `IterativeImputer(BayesianRidge)` with posterior sampling, randomized order and 20 iterations. `cleaning_service.py` uses repeated draws and averages to return one point-filled dataset when `strategy="multiple"`. `/api/ml/cleaning/clean` exposes it through `/api/datasets/{id}/clean`. | No dedicated imputation run contract; request rows come from the client; one point fill is not a pooled inferential result; fallback paths and eligibility need to be surfaced. | **ML service:** reuse the existing configured implementation, with explicit versioned request/response and method eligibility. **Spring:** add an owned-dataset operation that loads the chosen immutable source version and stores the output version. **Frontend:** Cleaning workflow explains point-fill versus inference. Do not copy experiment runners into the runtime. |
| **Categorical missing-value handling** | `auto` and `knn` cleaning use mode for nonnumeric columns; `multiple` uses mode for object/category/string/boolean columns and binary numeric columns. Custom cleaning includes mode. | No categorical statistical imputer or method-selection UI; all-missing categorical columns are not reliably fillable and need explicit policy. | **ML cleaning service:** keep mode as the supported baseline unless a separately validated production method is approved. Return per-column method/status and unresolved-cell count. **Frontend:** show exactly which method ran. Do not imply NFCP numeric model imputes categories. |
| **Dataset profiling** | `Overview.jsx` and `dataProfile.js` compute types/missing/distinct counts in-browser. `/stats/numeric`, `/stats/categorical`, `/stats/correlation` and health-score endpoints return selected statistics. | No unified profile API, no shared canonical type inference, and no persistent/source-version identity for profile data. | **FastAPI:** add profile aggregation and typed schemas, reusing `stats_service.py` where valid. **Spring:** owner-check and load source from `DatasetStorageService`. **Frontend:** consume one version-associated profile. Initially compute on demand; avoid profile persistence until cache freshness/version semantics are decided. |
| **Missingness analysis** | Cleaning UI calculates blank/null counts. `health_service.py` counts selected sentinels and emits heuristic correlation/time-half signals. | No dedicated analysis result or API; heuristic signals are not a formal MCAR/MAR/MNAR classifier, and sentinel identification can be domain-sensitive. | **FastAPI:** add a descriptive `/missingness` operation reporting true null/blank counts and explicitly configured/identified sentinel counts, per-column rates and pattern summaries. **Spring:** use authorized stored data. Keep inferred signals descriptive and uncertainty-qualified; do not assign or claim a missingness mechanism. |
| **Method validation and selection** | `CleaningRequest` accepts `auto`, `knn`, `multiple`, `custom`, outlier settings, numeric domain constraints, and identifier columns. `inference.py` validates numeric pooled-analysis inputs and limits `m` to 2–50. | Validation rules are split across request models, service functions and UI; no unified production eligibility/selection result exists. | **ML request models/services:** define explicit method capabilities and reject unsupported data/configurations with actionable field errors. **Spring DTOs:** typed API contract; allow only client options, never client dataset rows. **Frontend:** show eligible choices and reasons, not silent fallback behavior. |
| **Imputation diagnostics** | Cleaning has bounded repair logs and optional per-cell predictive draw spread. Inference returns convergence metadata and `observed_vs_imputed_descriptive_diagnostics`; optional nested-prefix stability results are opt-in. Relevant services are `imputation_diagnostics.py`, `imputation_stability.py`, and `imputation_validation.py`. | Cleaning lacks aggregate, durable diagnostics; diagnostic semantics differ from the inference route. Not all diagnostic code is called from cleaning. | **ML service:** return a small, schema-versioned diagnostic bundle per run. Reuse descriptive diagnostics only when their input/output assumptions hold. Label predictive spread separately from pooled SE, statistical convergence, and accuracy. Keep expensive stability calculations opt-in and out of default cleaning unless separately justified. |
| **Before/after comparisons** | Cleaning returns summary counts and a preview. Version history stores operation params and diff summary. Overview can reassess health scores. | No unified before/after profile/quality deltas pinned to source and output versions; restore can mutate the base file. | **Spring service:** compare source snapshot and result snapshot by version/hash; produce profile, missingness, rows/cells changed and score deltas. **Frontend:** compare without activating output, then explicitly activate/restore. Avoid value-by-value leakage in general logs. |
| **Quality reports** | Health score/history exist; `ReportGenerationService` creates downloadable PDF/XLSX, and report rows/artifacts are removed with dataset deletion. | Generic export is not an imputation quality report; no report states method, source, limitations or before/after diagnostics. | **Report service/ML report router:** extend existing report formats with an imputation section or add a clearly scoped JSON/PDF report if a format is approved. Include descriptive diagnostics and caveats, not unsupported claims. Persist report via existing `reports` infrastructure. |
| **Reproducibility metadata** | `DatasetVersion.operation_params`/`diff_summary` are JSONB. Cleaning saves the request parameters (minus records) and summary. Inference returns settings in the browser response but does not persist them. | No source hash, implementation version, resolved method, configuration fingerprint, or persistent record of inference/imputation. | **Spring version metadata:** record source version/hash, output version, operation, resolved strategy, config/schema version, seed, draw count and software/build identifier. Store no raw records or sensitive feature values in metadata. Use an additional table only if queryable run lifecycle/one-to-many outputs require it. |

## Production and research boundary

- `ml-service/app/routers/` defines runtime API routes. `experiments/` contains benchmarks, statistical analysis, ablation studies, and historical outputs; it is not an application API.
- `ResearchController` and `ResearchSummaryService` expose an integrity-checked, static `/api/research/v4/summary` artifact. The frontend `Research.jsx` visualizes that artifact. It is separate from analysis of a user's uploaded dataset.
- The app's current `strategy="multiple"` cleaning request yields **one point-filled dataset** and explicitly marks it invalid for pooled inference. Do not expose it under labels that imply an inferential multiple-imputation result.
- `/api/ml/inference/pooled` is a different workflow: numeric-only inferential variables, a set of completed datasets, Rubin pooling, and scalar estimands. It does not currently return a production cleaning snapshot for every dataset.
- Phase 7 should integrate a small supported production surface. Experimental variants, benchmark controls, research-only diagnostics and ablations should remain outside the product unless separately reviewed and approved.

## Recommended contracts by layer

### Frontend

- Use the existing `DatasetContext` selection only to identify the dataset; do not serialize row contents into new profiling/imputation requests.
- Display source dataset/version, selected method, point-fill versus pooled-inference semantics, and unresolved-cell/warning status.
- Reuse existing Recharts and table patterns for missingness and comparisons; no additional chart dependency is indicated by the current code.

### Spring Boot gateway

- Authenticate the user, resolve dataset ownership, reject non-active/deleting datasets, load the selected source snapshot and then call ML with the internal key.
- Use typed request/response DTOs for new endpoints. Accept settings (method, seed, constraints) but not records.
- Persist output snapshots and run metadata transactionally enough to avoid a version record pointing to a missing file; make file cleanup/retry explicit.

### FastAPI

- Add dedicated profiling/missingness route(s) under the existing internal-key-protected `/api/ml/` namespace.
- Reuse `cleaning_service.py` and `imputation_config.py` for supported numeric behavior; keep categorical policies explicit and separately labeled.
- Keep analysis deterministic/reproducible from explicit settings, return bounded diagnostics, validate shape/types/limits, and report validation failures rather than silently accepting fallback.

### Persistence and reporting

- Existing JSONB version fields are a plausible initial place for compact method/config metadata. Include stable source/output version identifiers and a cryptographic source hash; do not store raw rows in metadata.
- Use existing report persistence for downloadable artifacts. Add a migration/table only if a concrete queryable imputation-run lifecycle or multiple output datasets cannot fit the existing version/report model.
- Ensure deletion removes every new version/report/artifact and test retry behavior.

## Decisions that must not be implied by the research implementation

1. Whether missing placeholder strings such as `"unknown"` or `"-99"` are missing is domain-dependent. Current health scoring uses heuristics, while cleaning normalization only normalizes a smaller set. Do not automatically rewrite sentinel values without an explicit documented policy.
2. Numeric `multiple` cleaning performs point aggregation of stochastic fills. The point output is not itself a Rubin-pooled inferential estimate.
3. Observed-versus-imputed distribution similarity is descriptive and does not prove imputation correctness.
4. IterativeImputer iteration metadata does not establish statistical chain convergence; current inference code states this.
5. Neither health-score heuristics nor data alone establish MCAR/MAR/MNAR.
6. Research benchmark evidence, ablation variants, and local result files do not automatically justify user-facing defaults or guarantees.
