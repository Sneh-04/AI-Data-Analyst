# AI Data Analyst Project — Comprehensive Research-Paper Context

**Purpose:** Standalone evidence package for academic paper preparation.  
**Evidence standard:** All implementation claims are tied to repository files and symbols. "NOT AVAILABLE" means evidence was not found or not safely verifiable; it does not mean the feature/claim is false.

## Status key

- **IMPLEMENTED:** present in source and, when stated, supported by tests or execution evidence.
- **PARTIALLY IMPLEMENTED:** source exists but coverage, validation, integration, or reproducibility is incomplete.
- **PLANNED:** mentioned in documentation or schema but absent or incomplete in implementation.
- **NOT IMPLEMENTED / NOT VERIFIED:** no source or validated evidence was found.

---

## A. Project Overview

### Name and purpose
**AI Data Analyst** is a full-stack data-analysis platform combining a React browser interface, a Spring Boot API gateway, a FastAPI/Python statistical and ML service, and PostgreSQL/pgvector. Its purpose is to support upload, profiling, cleaning, missing-value handling, forecasting, reporting, chat/insight assistance, and pooled statistical inference.

Sources:
- Architecture description: `README.md`, lines 87–90.
- Project documentation: `docs/PROJECT_DOCUMENTATION.md`, lines 12–14 and 78–89.
- FastAPI router registration: `ml-service/app/main.py`, `app.include_router` lines 165–174.
- Frontend route navigation: `frontend/src/App.jsx`, `navigationGroups`, lines 23–54.

### Problem addressed
The platform addresses repetitive, interactive data-analysis tasks and, specifically, the difficulty of producing usable numeric analyses when datasets contain missing values. It separates:

1. point cleaning for a usable cleaned table;
2. multiple completed datasets and Rubin-pooled inference for target estimates; and
3. descriptive observed-versus-imputed comparisons that do not prove accuracy.

Sources:
- Cleaning separation: `ml-service/app/services/cleaning_service.py`, `fill_missing_values`, lines 176–189.
- Pooled inference: `ml-service/app/services/imputation_uncertainty.py`, `pool_rubins_rules`, lines 30–203.
- Descriptive-only diagnostics: `ml-service/app/services/imputation_diagnostics.py`, `observed_vs_imputed_diagnostics`, lines 54–152.

### Target users
The repository describes an authenticated analyst-oriented workspace. There are no formal human-subject or product-requirements studies. The UI labels include Dashboard, Data quality, Cleaning, EDA/charts, Forecasting, Insights, Inference, Chat, Reports, and Research.

Sources:
- Roles in `db/schema.sql`, `users.role`, line 12.
- Navigation: `frontend/src/App.jsx`, lines 23–54.
- Dataset ownership: `backend/src/main/java/com/aidataanalyst/service/DatasetAccessService.java`, `requireOwnedDataset`, lines 24–27.

### Objectives
1. Provide a secure, user-owned dataset workspace.
2. Profile datasets and detect missing/sentinel values.
3. Offer KNN, marginal, mean/median, and Bayesian Ridge-based multiple-imputation workflows.
4. Return pooled mean or OLS-slope estimates with uncertainty.
5. Add forecasting, visual/EDA output, deterministic insights, reports, and optional LLM chat.
6. Preserve versioned cleaning artifacts and provenance.
7. Support reproducible benchmark and experiment investigations.

### Research motivation
Missingness can bias estimates and downstream models, while a single filled value suppresses imputation uncertainty. The project examines multiple imputation with Bayesian Ridge-based conditional draws and Rubin-style pooling, but explicitly avoids claiming calibrated uncertainty or algorithmic novelty.

Sources:
- Caveat: `README.md`, limitations section.
- Inference warning behavior: `ml-service/app/routers/inference.py`, lines 280–360.
- Documentation limitation mapping: `research/research-matrix.md`.

### Scope and boundaries
The operational implementation is strongest for numeric tabular data and includes mixed-type UI/table handling. However:
- cleaning supports categorical and boolean fallbacks;
- numeric pooled inference is the only inferential MI path;
- categorical/mixed-type pooled inference is unsupported;
- missingness mechanism classification is not identifiable from observed data alone;
- real-world calibration and external validity are NOT AVAILABLE;
- GAIN and MIWAE are NOT IMPLEMENTED.

Sources:
- Unsupported-missing checks: `ml-service/app/services/multiple_imputation.py`, `impute_m_datasets`, lines 126–176.
- Identifier and domain validation: `ml-service/app/services/imputation_validation.py`, lines 57–218.
- Part 2 benchmark gap: `experiments/README.md`, “No GAIN or MIWAE implementation”.

---

## B. Problem Statement

Missing data can produce:
- smaller complete-case samples;
- biased summaries and regression estimates;
- invalid downstream model comparisons;
- underestimation of uncertainty when a point-filled dataset is analyzed once;
- misleading certainty in visualizations or reports.

Conventional imputation (mean/median/mode/KNN/single deterministic iterative imputation) does not generally represent the variability of plausible completed datasets. Multiple imputation instead creates several completed datasets and combines estimates and their sampling variances. The platform operationalizes that for numeric inference, while also maintaining a separate point-filled cleaning workflow for table usability.

### Core limitations addressed
- Standard mean/median and marginal fill methods are point-based.
- Cleaning can expose imputed values plus a per-cell draw-spread diagnostic.
- Pooled inference combines completed-data estimates and model variances.
- MNAR sensitivity is represented through target shifts expressed in observed target standard-deviation units.
- Observed values are restored after imputation in every completed dataset.

### Important caveat
An interval produced by the implementation does not prove nominal coverage or calibration. The repository itself warns that MNAR cannot be identified from observed data alone and that proper-imputation intervals remain unvalidated across arbitrary settings.

---

## C. Research Background

### Research areas
1. Missing-data mechanisms: MCAR, MAR, MNAR.
2. Fully conditional specification/chained equations (MICE).
3. Bayesian Ridge regression and posterior predictive draws.
4. Multiple imputation and Rubin pooling.
5. Imputation diagnostics and uncertainty quantification.
6. Benchmarks comparing point reconstruction and downstream predictive performance.
7. Real-world table profiling and missingness-sensitive data platforms.

### Approaches implemented/evaluated
- Mean imputation: implemented benchmark baseline and cleaning fallback.
- Median imputation: implemented benchmark baseline and cleaning fallback.
- KNN-5 imputation: evaluated baseline.
- Deterministic IterativeImputer/Bayesian Ridge: partially represented as `iterative_single`.
- Proper multiple imputation: bootstrap plus posterior-sampling IterativeImputer.
- Improper multiple imputation: posterior-sampling IterativeImputer without row bootstrap.
- MissForest: benchmark implementation.
- Marginal bootstrap fallback: implemented cleaning baseline.
- MNAR delta sensitivity: implemented.
- GAIN: NOT IMPLEMENTED.
- MIWAE: NOT IMPLEMENTED.

Sources:
- `ml-service/app/services/imputation_config.py`, `make_nfcp_imputer`.
- `ml-service/app/services/multiple_imputation.py`, `impute_m_datasets`.
- `experiments/README.md`, methods and gap sections.
- `experiments/phase4_part2_methods.py` for additional missForest/MNAR comparisons.

### Verified literature found in repository
- Rubin, D. B., “Inference and Missing Data,” *Biometrika*, 63(3), 581–592 (1976), DOI 10.1093/biomet/63.3.581. Foundation for missing-data analysis.
- Rubin, D. B., *Multiple Imputation for Nonresponse in Surveys* (1987), Wiley. Referenced by repository discussions and pooled-inference implementation; exact repository citation may require a full ISBN/edition check before submission.
- Little, R. J. A. and Rubin, D. B., *Statistical Analysis with Missing Data*, Wiley. Referenced generally; exact edition-specific metadata is NOT AVAILABLE in source.
- Troyanskaya et al., “Missing value estimation methods for DNA microarrays,” *Bioinformatics*, 17(6), 520–525 (2001), DOI 10.1093/bioinformatics/17.6.520. KNN comparison context.
- Stekhoven and Bühlmann, “MissForest—non-parametric missing value imputation for mixed-type data,” *Bioinformatics*, 27(18), 1127–1134 (2011), DOI 10.1093/bioinformatics/btr597.
- Van Buuren and Groothuis-Oudshoorn, “mice: Multivariate Imputation by Chained Equations in R,” *Journal of Statistical Software*, 45(3), 1–67 (2011), DOI 10.18637/jss.v45.i03. MICE implementation context.
- Bartlett et al., “Multiple imputation of covariates by fully conditional specification: Accommodating the substantive model,” *Statistical Methods in Medical Research*, 24(4), 462–487 (2015), DOI 10.1177/0962280214521348.
- Jäger, Allhorn, and Biessmann, “A Benchmark for Data Imputation Methods,” *Frontiers in Big Data*, 4, 693674 (2021), DOI 10.3389/fdata.2021.693674.
- Graham, “Missing Data Analysis: Making It Work in the Real World,” *Annual Review of Psychology*, 60, 549–576 (2009), DOI 10.1146/annurev.psych.58.110405.085530.

Repository literature map: `research/research-matrix.md`.

---

## D. System Architecture

```mermaid
flowchart LR
    Browser[React 18 frontend] -->|JWT /api| Gateway[Spring Boot 3.3.3 gateway]
    Gateway -->|owned dataset records| Storage[Local/backend artifact storage]
    Gateway -->|JSON + internal key| ML[FastAPI ML service]
    ML -->|optional provider| LLM[OpenAI or Ollama]
    Gateway --> DB[(PostgreSQL / pgvector)]
    ML -->|RAG database access| DB
```

### Implemented components
- React browser SPA with HashRouter and protected routes.
- Spring Boot authentication, ownership, dataset, cleaning, inference, reporting, forecasting, and versioning APIs.
- FastAPI ML endpoints for profiling, missingness, cleaning, inference, forecasting, insights, chat, reports, and stats.
- PostgreSQL relational entities and pgvector schema.
- Local filesystem storage for uploaded data and reports.
- Optional internal API key middleware on FastAPI.

### Frontend
React 18.3.1, React Router 6.26.0, Axios 1.7.4, Recharts 2.12.7, Vite 4.5.14. `frontend/src/App.jsx` registers protected routes and navigational modules. Dataset selection/records are kept in React context and localStorage; UI preview mode bypasses auth for demonstration.

### Spring gateway
Spring Boot 3.3.3, Java 21, Spring Security, JPA, JWT 0.12.5, PostgreSQL JDBC, Flyway.

Key handlers:
- `DatasetController`: dataset list/delete and most analysis routes.
- `UploadController`: CSV upload.
- `ImputationController`: start/status for dedicated NFCP-MI runs.
- `DatasetAccessService`: ownership enforcement.
- `MlServiceClient`: Spring-to-FastAPI JSON and timeout handling.
- `DatasetDeletionService` / transaction services: deletion lifecycle.

### FastAPI service
FastAPI 0.115.0 / Uvicorn 0.30.6 / Pydantic 2.8.2.

Routers are registered in `ml-service/app/main.py`, lines 165–174. Internal API-key middleware and bounded request handling are in `ml-service/app/main.py`, `InternalApiKeyMiddleware`, lines 42–160.

### PostgreSQL and pgvector
PostgreSQL 16 / pgvector is defined by `docker-compose.yml` and `db/schema.sql`. Tables include users, refresh tokens, workspaces, datasets, health scores, versions, dashboards, forecasts, reports, chat sessions/messages, and audit logs. Provider-specific embeddings are provider-specific 1536/768 vector columns.

Schema_json is defined, but the upload flow does not reliably populate it: `docs/PROJECT_DOCUMENTATION.md`, limitations 5.

### Data flow
1. Upload CSV to Spring.
2. Spring validates ownership and stores raw bytes at a UUID/path.
3. Spring persists dataset metadata.
4. Browser may restore dataset/records from Spring.
5. Analysis endpoint reloads stored records in most routes or receives a browser payload in legacy routes.
6. Spring calls FastAPI by JSON.
7. FastAPI validates and returns analysis/cleaning/output.
8. Spring persists versions, health scores, forecasts, reports, or imputation provenance as applicable.

Important source-of-truth caveat: the browser/record payload is not always reloaded for legacy cleaning/inference routes. `docs/PROJECT_DOCUMENTATION.md`, limitation 3.

---

## E. Functional Modules

### Dataset upload
**Implemented.** Spring `UploadController.upload` validates a `.csv` filename and multipart content, parses tabular data, creates an ownership-bound dataset, and stores the file.

Sources:
- `backend/src/main/java/com/aidataanalyst/controller/UploadController.java`, `upload`.
- `backend/src/main/java/com/aidataanalyst/service/TabularFileParser.java`.
- `backend/src/main/java/com/aidataanalyst/service/DatasetStorageService.java`.

Known gap: upload concurrency may leave an unassociated orphan if database save fails after bytes are written; latest design evidence and tests remain in Phase 7C documentation, not independent deployment evidence.

### Profiling
**Implemented.** Profile returns row/column/cell counts, duplicate rows, missing counts, complete rows, memory estimates, and per-column numeric/categorical profiles.

Sources:
- `ml-service/app/services/profiling_service.py`, `_validate_table`, `_summarize`, `profile_dataset`.
- Backend route: `DatasetController.profile`.

### Missingness analysis
**Implemented.** Detects native nulls and caller-supplied sentinels, counts missing cells, summarizes row/column missingness, identifies sentinel usage, and provides indicator patterns.

Source:
- `ml-service/app/services/profiling_service.py`, `analyze_missingness`.
- Health score MNAR signals: `ml-service/app/services/health_service.py`, `detect_mnar_signals`.

The MNAR signals are heuristic correlations/half-split differences, not an identification test.

### Cleaning
**Implemented.** Supports:
- mean, median, mode, zero, custom strategies;
- duplicate removal;
- IQR and IsolationForest outliers;
- type conversion;
- non-iterative marginal bootstrap;
- stochastic multiple imputation based on chained Bayesian Ridge draws.

Sources:
- `ml-service/app/services/cleaning_service.py`, `fill_missing_values`, `_multiple_impute_dataframe`, `_multiple_impute_column`, `remove_duplicate_rows`, `handle_outliers_iqr`, `handle_outliers_isolation_forest`.

The cleaning multiple-imputation output is explicitly point-filled. It does not return Rubin-pooled inference.

### NFCP-MI / dedicated imputation
**Implemented as an operational point-fill workflow and a pooled-inference workflow.**
- Point-fill API: `POST /api/ml/imputations`, 20 fixed seeds/draws, fixed seed 42 request contract.
- Pooled inference API: configurable `m`, method `proper`/`improper`, seed.

Sources:
- `ml-service/app/services/nfcp_point_fill.py`.
- `ml-service/app/services/multiple_imputation.py`.
- `ml-service/app/models/schemas.py`.
- `ml-service/app/routers/imputations.py`.
- `ml-service/app/routers/inference.py`.

### Visualization
**Frontend implemented.** EDA/charts are in `frontend/src/pages/Visualization.jsx`; Recharts is used. Exact chart/metric completeness should be inferred from source, and no independent screenshot-based verification is included here.

### Insights
**Deterministic implementation present.** `generate_offline_insights` reports anomalies, trends, and correlations. LLM summary hooks/providers exist, but current offline behavior may not call the provider.

Sources:
- `ml-service/app/services/insights_service.py`.
- `ml-service/app/services/llm_provider.py`.
- Backend route `DatasetController.insights`.

### Chat
**PARTIAL.** It supports deterministic numeric/column answers and RAG fallback using OpenAI or Ollama embeddings plus PostgreSQL vector search. External provider/database failures are handled generatively, and RAG integration has limited test evidence.

Sources:
- `ml-service/app/services/chat_service.py`.
- `ml-service/app/services/rag_service.py`.
- `ml-service/app/services/llm_provider.py`.
- `backend/src/main/java/com/aidataanalyst/controller/DatasetController.java`, `chat`.

### Forecasting
**Implemented.** Supports Holt, ARIMA, SARIMA, naive, seasonal naive, and ensemble, plus rolling-origin backtests and auto candidate shortlisting.

Sources:
- `ml-service/app/services/forecasting_service.py`, `_fit_*`, `_rolling_origin_splits`, `_shortlist_candidates`, `run_forecast`.
- Benchmark: `experiments/forecasting_benchmark.py`.

### Reports
**Implemented.** PDF and XLSX report generation through ReportLab/openpyxl. Spring stores report metadata/artifacts and streams/downloads binary output.

Sources:
- `ml-service/app/services/report_service.py`.
- `backend/src/main/java/com/aidataanalyst/service/ReportGenerationService.java`.

### Statistical inference
**Implemented.** Mean and OLS slope estimands, median-fill naive interval, proper/improper MI, Rubin pooling, Barnard–Rubin degrees of freedom, lambda/FMI-style measures, MNAR deltas, and optional m-stability diagnostics.

Sources:
- `ml-service/app/services/multiple_imputation.py`.
- `ml-service/app/services/imputation_uncertainty.py`.
- `ml-service/app/services/imputation_stability.py`.
- `ml-service/app/routers/inference.py`.

### Research and experiment modules
**Implemented at repository level.** Scripts cover imputation, forecasting, real-dataset benchmarks, Rubin coverage, downstream evaluation, ablations, and statistical analysis.

Primary scripts:
- `experiments/imputation_benchmark.py`
- `experiments/downstream_evaluation.py`
- `experiments/run_real_datasets.py`
- `experiments/rubin_coverage_benchmark.py`
- `experiments/phase6_final_replication.py`
- `experiments/phase6_final_ablation.py`

---

## F. NFCP-MI Methodology

**Operational definition:** "NFCP-MI" in this repository is a name for repeated numeric imputation using scikit-learn `IterativeImputer` with a `BayesianRidge` estimator and posterior sampling. It is not claimed or implemented as a newly invented algorithm.

### Point-fill configuration
`make_nfcp_point_fill_v1_imputer` in `ml-service/app/services/imputation_config.py`:
- estimator: `BayesianRidge`
- Bayesian Ridge `max_iter=300`
- estimator tolerance `0.001`
- `alpha_1=1e-6`, `alpha_2=1e-6`, `lambda_1=1e-6`, `lambda_2=1e-6`
- intercept: enabled
- `copy_X=True`
- `compute_score=False`
- `IterativeImputer.sample_posterior=True`
- `max_iter=20`
- `tol=0.001`
- `n_nearest_features=None`
- initial strategy: mean
- imputation order: random
- `skip_complete=True`
- verbose: 0
- `add_indicator=False`
- `keep_empty_features=False`
- explicit min/max bounds

### Multiple-imputation helper configuration
`make_nfcp_imputer` in `ml-service/app/services/imputation_config.py` creates `BayesianRidge()` with defaults, `sample_posterior=True` by default, `max_iter=20`, and `imputation_order="random"`.

`impute_m_datasets` uses:
- m >= 2;
- default m = 20;
- seed modulo \(2^{32}\);
- independent per-draw seed generated by `numpy.random.RandomState`;
- proper mode: row bootstrap then fit imputer on bootstrap, transform original rows;
- improper mode: fit and transform original rows;
- original observed values restored after drawing;
- max_iter = 20;
- random column order.

Source: `ml-service/app/services/multiple_imputation.py`, lines 126–307.

### Dedicated 20-draw point-fill workflow
The dedicated endpoint fixes:
- `seed=42`;
- `draw_count=20`;
- draws seeded `42` through `61`;
- configuration version `nfcp_point_fill_v1`;
- missing-value policy `phase7b-v1`.

It means a 20-draw average for each missing numeric cell, not a pooled inferential analysis.

Source: `ml-service/app/models/schemas.py`, `ImputationRequest`; `ml-service/app/services/nfcp_point_fill.py`, `NFCP_DRAW_SEEDS`.

### Posterior sampling
`sample_posterior=True` asks scikit-learn to draw imputation parameters/predictions from the Bayesian Ridge posterior rather than use deterministic conditional predictions. The repository does not add a custom posterior formula or custom MCMC sampler.

Source: `make_nfcp_point_fill_v1_imputer` and `make_nfcp_imputer`, `imputation_config.py`.

### Iteration count/order
- 20 iterative cycles per posterior-sampling imputation/draw.
- Random feature processing order.
- Iteration convergence metadata does not establish statistical chain convergence.

Source: `_imputation_convergence_diagnostic` and `summarize_convergence_diagnostics`, `multiple_imputation.py`, lines 33–123.

### Seed strategy
- Pooled inference: caller seed reduced modulo \(2^{32}\), used to initialize `RandomState`; each draw seed is generated by that RNG.
- Dedicated point fill: fixed sequential seeds 42–61.
- Benchmark protocols: outer dataset/split/mask streams derive seeds through `SeedSequence`; actual run configurations are recorded in result metadata.

Source:
- `ml-service/app/services/multiple_imputation.py`, line 235.
- `ml-service/app/services/nfcp_point_fill.py`, line 33.
- `experiments/results/phase6_final_closure_20261114/replication_protocol.md`.

### Observed-value preservation
After scaling/transforming:
- `completed_model[model_observed] = model_values[model_observed]`;
- point-fill restore: `point_estimates[~feature_missing] = observed_values[~feature_missing]`;
- final validation also restores original values.

Sources:
- `multiple_imputation.py`, lines 288–297.
- `nfcp_point_fill.py`, lines 278–295.
- `imputation_validation.py`, `validate_imputed_values`, lines 200–218.

### Supported data
- Numeric pandas columns.
- Missing integer/numeric cells.
- Identifier columns are excluded from imputation and missing identifiers are rejected.
- Constant columns are filled with their only observed value if missing.
- Explicit numeric minimum, maximum, and integer constraints are supported.

### Unsupported data
- Missing non-numeric/string/datetime columns in pooled inference.
- All-missing columns.
- Infinite numeric values.
- Missing identifiers.
- Binary MNAR delta shifts.
- Categorical missing values in dedicated numeric NFCP-MI.
- Mixed/date/datetime data as direct numeric MICE targets.

Sources:
- `imputation_validation.py`.
- `multiple_imputation.py`, lines 126–176.
- `nfcp_point_fill.py`, lines 86–220.

### Validation and bounds
- Non-empty records and unique valid column names.
- At most 20,000 rows for pooled inference; profiling/imputation request limits exist.
- Domain bounds must be finite and not inverted.
- Observed values must satisfy declared constraints.
- Integer draws are rounded.
- Bounds are validated on imputed missing cells only.

Sources:
- `imputation_validation.py`.
- `inference.py`, `MAX_ROWS=20_000`.
- `nfcp_point_fill.py`, input limits and `_check_domain_constraints`.

### Point-filled cleaning versus pooled inference
| Workflow | Output | Inferential use |
|---|---|---|
| Cleaning `strategy="multiple"` | Mean of draws in one DataFrame plus per-cell spread | NOT valid for Rubin pooling |
| Dedicated point-fill endpoint | 20-draw mean point estimates | Point cleaned table; no pooled inferential interval |
| Pooled `/inference/pooled` | Estimate, within/between variance, SE, CI, df, FMI/lambda | Rubin-pooled inferential workflow |

Source: `cleaning_service.py`, lines 176–189; `routers/inference.py`.

### MNAR sensitivity
**Implemented as user-specified delta sensitivity.** Target missing cells are shifted by `delta * observed_target_sd` after completed datasets are generated. Observed target values are unchanged.

Source: `multiple_imputation.py`, `apply_mnar_delta`, lines 343–356; inference router delta loop.

This is a sensitivity scenario, not an estimate of the true missingness mechanism.

---

## G. Mathematical Formulation

### Bayes/Ridge conditional model
For a target numeric column \(X_j\), the chain-conditional model is based on Bayesian Ridge estimation. In concept:
\[
X_j \sim N(X_{-j}\beta,\sigma^2 I)
\]
\[
p(\beta,\alpha,\lambda\mid X_{-j},X_j)\propto p(X_j\mid X_{-j},\beta,\sigma^2)p(\beta\mid\lambda)p(\alpha)p(\lambda)
\]
The implementation uses scikit-learn's `BayesianRidge` and `IterativeImputer`; it does not expose or define custom hyperparameter posterior equations. Therefore, every variable should be interpreted at the scikit-learn implementation level:
- \(X_j\): target numeric feature;
- \(X_{-j}\): other numeric features;
- \(\beta\): regression coefficients;
- \(\sigma^2\): residual variance;
- \(\alpha,\lambda\): Bayesian Ridge precision/hyperparameters.

### Conditional iteration
Each incomplete column is updated conditional on the current values of the other columns in random order:
\[
x_j^{(t+1)}\sim p(x_j^{*}\mid x_{-j}^{(t)},D_{\mathrm{obs}})
\]
Only missing entries are replaced. \(t\) ranges up to 20 configured cycles.

Source: `imputation_config.py` and `multiple_imputation.py`.

### Multiple completed datasets
For draw \(d=1,\ldots,m\):
\[
\tilde D_d = D_{\mathrm{obs}}\cup \{\tilde X_{\mathrm{mis},d}\}
\]

In proper mode, row bootstrap draw \(d\) fits the imputer and applies it to the original row table. In improper mode, the imputer is fitted and applied without row bootstrap.

Source: `impute_m_datasets`, lines 235–269.

### Completed-data estimates
For mean:
\[
\hat q_d=\bar y_d,\qquad u_d=s_d^2/n_d
\]
\[
df_{\mathrm{complete}}=n_d-1
\]

For OLS slope:
\[
y=X\beta+\epsilon,\qquad \hat\beta_1_d,\qquad u_d=\operatorname{Var}_{HC3}(\hat\beta_1)
\]
\[
df_{\mathrm{complete}}=n_d-2
\]
The implementation uses `statsmodels.OLS(..., cov_type="HC3")`.

Source: `multiple_imputation.py`, `analyze_completed_data`, lines 311–341.

### Rubin pooling
Let \(q_d\) be the completed-data estimate and \(U_d\) its sampling variance.
\[
\bar q=\frac1m\sum_d q_d
\]
\[
U=\frac1m\sum_d U_d
\]
\[
B=\frac1{m-1}\sum_d(q_d-\bar q)^2
\]
\[
T=U+(1+1/m)B
\]
\[
SE=\sqrt T
\]

The implementation uses numerically scaled summation to reduce overflow/precision risk.

Source: `imputation_uncertainty.py`, `pool_rubins_rules`, lines 74–109.

### Relative increase in variance
\[
r=(1+1/m)\frac{B}{U}
\]
If \(U=0\), relative increase is returned as `None`.

### Rubin fraction/FMI and lambda
\[
\lambda=\frac{(1+1/m)B}{T}
\]
The repository labels this `lambda_fraction` and uses it as the compatibility `missing_information_fraction`. It is not always the finite-sample FMI.

### Barnard–Rubin degrees of freedom
\[
\nu_{\mathrm{old}}=\frac{m-1}{\lambda^2}
\]
\[
\nu_{\mathrm{obs}}=\frac{\nu_{\mathrm{com}}+1}{\nu_{\mathrm{com}}+3}\nu_{\mathrm{com}}(1-\lambda)
\]
\[
\nu_{\mathrm{BR}}=\left(\frac1{\nu_{\mathrm{old}}}+\frac1{\nu_{\mathrm{obs}}}\right)^{-1}
\]

The confidence interval is:
\[
\bar q\pm t_{1-\alpha/2,\nu_{\mathrm{BR}}}\sqrt T
\]
It is `None` if degrees of freedom are zero or other implementation conditions prevent a finite t interval.

Source: `imputation_uncertainty.py`, lines 158–189.

### Finite-DF adjusted FMI
If \(U>0\), the code reports:
\[
\mathrm{FMI}_{adj}=\frac{r+2/(\nu_{\mathrm{BR}}+3)}{1+r}
\]
If \(U=0,B>0\), it returns `None`.

### Relative efficiency
\[
RE=\frac1{1+\lambda/m}
\]

### Monte Carlo stability diagnostic
\[
MCSE_{\bar q}=\sqrt{\frac Bm}
\]
This is simulation error for the pooled point estimate, not pooled statistical standard error.

Source: `imputation_stability.py`, lines 27–112.

### MNAR delta
\[
\tilde y_{\mathrm{mis}}^{(\delta)}=\tilde y_{\mathrm{mis}}+\delta\,s_{y,\mathrm{obs}}
\]
\[
\tilde y_{\mathrm{obs}}^{(\delta)}=y_{\mathrm{obs}}
\]

Source: `apply_mnar_delta`, `multiple_imputation.py`.

---

## H. Experimental Methodology

### Legacy bundled imputation benchmark
The repository has a separate experiment benchmark under `experiments/`. It uses sketched MAR/MNAR masking and later real-dataset protocols.

Verified methods include:
- mean
- median
- KNN-5
- deterministic iterative
- project MICE
- marginal bootstrap
- missForest

Baselines and methods are controlled through benchmark scripts and source hashes recorded in result metadata.

### Real-dataset registry
The 15 OpenML datasets include Adult, Heart Statlog, Breast Wisconsin, Hepatitis, Cylinder Bands, Soybean, Credit Approval, Dermatology, Mushroom, German Credit, Bank Marketing, Red Wine Quality, Pima Diabetes, Telco Customer Churn, and PC1.

Source:
- `experiments/datasets/registry.py`.
- `experiments/datasets/manifest.json`.
- `experiments/README.md`, registered inventory.

Dataset information is not a claim that all 15 have complete benchmark results.

### Synthetic masked-truth
- Controlled masks: MCAR, MAR, MNAR.
- Configured rates include 10%, 20%, 30%, 40%, 50% in some historical/frozen protocols.
- New Phase 6 reduced baseline: 10%, 30%, 50%.
- 75/25 train/test split.
- Classification stratified.
- Mask, imputer, scaler, and downstream seeds controlled.
- Fit preprocessing and imputation on training predictors only.
- Target excluded from imputer predictors.

Sources:
- `experiments/results/phase6_final_closure_20261114/replication_protocol.md`.
- `experiments/run_real_datasets.py`.
- `experiments/downstream_evaluation.py`.

### Baselines
- Complete-data no-missing reference.
- Mean.
- Median.
- KNN-5.
- Deterministic iterative.
- Proper MICE.
- MissForest.
- NFCP-MI.

Not every baseline appears in every result.

### Metrics
Classification: accuracy, precision, recall, F1, ROC-AUC, average precision.

Regression: MAE, RMSE, R2.

Point-imputation: masked-cell RMSE and Wasserstein distance, in appropriate synthetic/diagnostic result sets.

Inference: coverage, Monte Carlo SE, pooled standard error, FMI/lambda, finite-DF adjusted FMI.

### Runtime and environment
Phase 6 ablation runtime: 9,387.667776916 seconds (2.61 hours), 936 conditions, 14,976 result rows.

Software recorded for Phase 6:
- Python 3.11.9
- NumPy 1.26.4
- pandas 2.2.2
- scikit-learn 1.5.1
- SciPy 1.15.3

Experiment pinned environment:
- NumPy 2.3.5
- pandas 2.3.3
- scikit-learn 1.7.2
- SciPy 1.16.3
- statsmodels 0.14.5
- matplotlib 3.11.2

Production ML:
- pandas 2.2.2
- NumPy 1.26.4
- scikit-learn 1.5.1
- statsmodels 0.14.2
- SciPy <1.16

---

## I. Experimental Results

### Category 1 — Synthetic masked-ground-truth accuracy

The paper-run imputation table (`experiments/results/paper_run_2026-10-11/tables/imputation_mean_rmse.md`) reports trial-mean RMSE across 4 datasets, 96 runs each:

| Mechanism | Mean | Median | KNN-5 | Deterministic Iterative | NFCP/MICE multiple |
|---|---:|---:|---:|---:|---:|
| MAR | 1.17079 | 1.19385 | 0.761192 | 0.680856 | 0.774713 |
| MCAR | 1.00011 | 1.02629 | 0.708725 | 0.650886 | 0.656957 |
| MNAR | 1.67817 | 1.71008 | 1.26937 | 1.15994 | 1.19105 |

Method labels in source table:
- `mice_multiple_NEW` = project MICE multiple-imputation implementation;
- `iterative_single` = deterministic iterative baseline;
- `marginal_bootstrap_OLD` = marginal comparator.

Conditions: 4 datasets, 96 runs per mechanism-method cell. This table is synthetic masked-truth evidence and must not be described as real-world imputation accuracy.

Source: `experiments/results/paper_run_2026-10-11/tables/imputation_mean_rmse.md`.

### Rubin coverage

The Rubin coverage full-v4 study contains 100 successful seed repetitions for many dataset/mechanism/rate/method/m/delta cells. It is useful for:
- inferential coverage;
- MNAR delta sensitivity;
- comparison of proper/improper MI;
- m=5/20.

It does not establish external or real-world calibration. Exact selected values are in `experiments/results/rubin_coverage_full_v4/rubin_coverage_tables.md`.

Examples:
- Adult, mean, MAR, 10%, m=5, mice_improper, delta=0, coverage 0.97.
- Bank Marketing, mean, MCAR, 50%, m=20, mice_improper, coverage 0.86.

Both example labels are verified directly in the coverage result CSV as the `mice_improper` variant. They are the repeated-posterior/no-bootstrap variant and must not be renamed or assigned to NFCP-MI without additional evidence. NFCP-MI is a product/implementation name; the coverage study's `mice_improper` and `mice_proper` labels identify study methods. The source and table artifact are:
- `experiments/results/rubin_coverage_full_v4/coverage.csv`
- `experiments/results/rubin_coverage_full_v4/rubin_coverage_tables.md`
- `experiments/results/rubin_coverage_full_v4/rubin_coverage_tables.tex`

### Real-dataset benchmark

Real-dataset Protocol A synthetic masking was run on 10 headline numeric datasets. The result summary reports:
- NFCP-MICE multiple wins 18, ties 12, losses 60 versus best baseline across saved result cells.
- Mean/median/KNN/deterministic iterative win counts are no more than those 18 MICE wins.
- Under MNAR numeric-RMSE, reported dataset-level exact sign-flip p=0.00195312 and Holm p=0.046875 versus mean, median, and KNN under the 24-comparison family.
- Same Holm significance was reported for MAR/MCAR versus deterministic iterative for numeric RMSE.

These are historical paired tests pooled by dataset-level protocol. The repository cautions that they are not a dataset-random-sample generalization test.

Sources:
- `experiments/results/real_datasets_2026-10-12_full/tables/HEADLINE_SUMMARY.md`.
- `experiments/results/real_datasets_2026-10-12_full/tables/protocol_a_dataset_level_significance.md`.
- `experiments/results/real_datasets_2026-10-12_full/tables/protocol_a_effect_sizes.md`.

### Downstream predictive evaluation

The independent Phase 6 reduced replication:
- 13 datasets;
- 12 classification and 1 regression;
- MCAR/MAR/MNAR;
- 10%, 30%, 50%;
- seeds 13–20;
- 936 conditions;
- 14,976 result rows;
- 0 execution-failed rows.

No Holm-adjusted p<0.05 finding was reported in this new-seed replication.

Source: `experiments/results/phase6_final_closure_20261114/analysis/replication_analysis_reduced_rates_20261114T053215Z/statistical_validation_report.md`.

House Prices is a severe warning: many linear-regression rows had extreme RMSE, and at least 76 high-RMSE linear-regression rows were found. Regression conclusions are conditional on this one dataset.

### Ablation

Phase 6 reduced ablation:
- 7 variants plus reused NFCP reference;
- 14,976 rows;
- 58 numerical-instability-flagged variant rows;
- 0 execution failures;
- 2.61-hour wall time.

No p-values or confirmatory significance claims.

Source: `experiments/results/phase6_final_closure_20261114/ablation_execution/ablation_execution_20261114T115332Z/ablation_execution_report.md`.

### Forecasting
M3 subset: 20 series, paired Wilcoxon tests. No p_holm was below 0.05. Auto versus fixed ARIMA mean MASE difference was 0.0569086; p_raw 0.784126, p_holm 1.

Source: `experiments/results/paper_run_2026-10-11/followup_tables/m3_auto_comparisons.md`.

### Descriptive observed-versus-imputed diagnostics
The diagnostic implementation compares observed values with imputed values through:
- observed/imputed summaries;
- concatenated imputed draws;
- Wasserstein distance.

It is explicitly `"real_data_descriptive_only"` and is not an accuracy or calibration measure.

Source: `ml-service/app/services/imputation_diagnostics.py`, `observed_vs_imputed_diagnostics`.

### Not available
- A universal best imputation method.
- External multicenter/real deployment validity.
- Nominal 95% coverage across arbitrary datasets.
- Categorical pooled inference.
- GAIN/MIWAE benchmark evidence.
- Independent privacy or deletion sign-off.

---

## J. Testing and Validation

### Latest verified acceptance evidence
The latest Phase 7C evidence summary reports:

| Area | Verified result |
|---|---:|
| Backend/PostgreSQL | 99 passed, 0 failed/errors/skips; 9 PostgreSQL integration tests |
| ML service | 161 passed, 15 subtests passed, 113 warnings |
| Frontend | 24 passed; production build succeeded |
| Browser E2E on disposable profile | Upload, profile, NFCP run, provenance, restore succeeded |

Source: `PHASE7C_PRODUCT_OWNER_REVIEW_CHECKLIST.md`, lines 650–657 and 834–836.

The browser E2E report states:
- 231 missing cells filled;
- 0 unresolved;
- observed values preserved semantically;
- source/output hashes matched;
- disposable environment evidence only.

### Earlier test counts
Repository README says:
- Backend 48 passed;
- ML 83 passed plus 15 subtests;
- frontend 4 passed;
- Docker smoke 11 passed.

These are older release counts, not the latest Phase 7C evidence.

### Test coverage
- Backend: Spring MVC/service/unit and disposable PostgreSQL integration.
- ML: imputation, cleaning, uncertainty, stability, profiling, request limits, forecast and health logic.
- Frontend: Node test suite; build.
- Experiments: benchmark/test modules.

### NOT VERIFIED
- Full public-cloud deployment.
- Independent end-to-end privacy/deletion sign-off.
- External provider reliability.
- Production pgvector RAG quality.
- Long-duration continuous writer/deletion behavior.
- Browser workflows at every role/state.

Source: `PHASE7C_PRODUCT_OWNER_REVIEW_CHECKLIST.md`, open items.

---

## K. Security, Privacy and Data Handling

### Authentication
- Spring JWT access tokens.
- Refresh tokens hashed with SHA-256 and stored as revocable tokens.
- BCrypt password hashing.
- Bearer filter maps valid tokens to user roles.
- `/api/auth/**` and `/health` public; other Spring routes require authentication.

Sources:
- `SecurityConfig.java`.
- `JwtAuthFilter.java`.
- `JwtService.java`.
- `RefreshTokenService.java`.
- `db/schema.sql`.

### Authorization
Ownership is checked by `DatasetAccessService.requireOwnedDataset`; dataset queries require the authenticated user's ID and active status.

Source:
- `DatasetAccessService.java`.

### Internal ML security
FastAPI protects `/api/ml/*` by an internal API key middleware and has bounded JSON/request handling. The key must be at least 32 bytes.

Source:
- `ml-service/app/main.py`, `InternalApiKeyMiddleware`.
- `docker-compose.yml`.

### Upload validation
- `.csv` filename is required.
- nonempty content required;
- Spring parser validates tabular structure;
- request and dataset size limits exist.

Sources:
- `UploadController.java`.
- `TabularFileParser.java`.
- `nfcp_point_fill.py` and profiling payload limits.

### Deletion
Implemented deletion workflow evidence:
1. ownership checks and deletion-job coordination are implemented;
2. dataset-row locking, writer coordination, and fail-closed deletion gating have database/concurrency test evidence;
3. supervisor receipt validation and local writer-drain timeout scenarios have been tested;
4. a valid positive receipt is required before participating writers may be drained and known local artifacts may be swept;
5. actual operating-system worker termination and reaping are NOT VERIFIED;
6. complete open-handle closure and prevention of post-reap artifact recreation are NOT VERIFIED;
7. production deletion verification and independent deletion sign-off are NOT AVAILABLE.

Sources:
- `DatasetDeletionService.java`.
- `DatasetDeletionTransactionService.java`.
- `DatasetArtifactWorkerSupervisor.java`.
- `DatasetArtifactWriterRegistry.java`.

The disposable PostgreSQL and browser evidence does not establish production deletion reliability. In the disposable full-stack browser workflow, deletion returned HTTP 503 because the required deletion-safety capability was unavailable; the dataset remained in deletion-pending state and the source artifact remained. This demonstrates fail-closed behavior, not successful deletion.

### Sensitive data
No secrets or credentials are to be placed in research outputs. The repository uses environment interpolation for PostgreSQL/JWT/internal API/LLM credentials.

### Known security limitations
- FastAPI CORS/wildcard behavior and internal key boundary require deployment validation.
- Development credentials must be replaced.
- Browser can send some payloads; most routes should re-load server records.
- Audit log schema exists but feature completeness is NOT VERIFIED.
- Role declarations exist; complete role-based UI/API behavior is not fully documented.

---

## L. Technology Stack

| Technology | Version | Purpose | Actual usage |
|---|---:|---|---|
| React | ^18.3.1 | SPA UI | Protected routes and pages |
| React Router DOM | ^6.26.0 | Routing | HashRouter |
| Axios | ^1.7.4 | HTTP client | Spring API calls |
| Recharts | ^2.12.7 | Visualization | Charts |
| Vite | 4.5.14 | Frontend build | Static production bundle |
| Node | >=20 Docker build | Runtime/build | Docker Node 20; package declares 20 range |
| Java | 21 | Backend runtime | Spring Boot JAR |
| Spring Boot | 3.3.3 | API gateway/persistence | Web, JPA, Security |
| JWT jjwt | 0.12.5 | Authentication | Access/refresh support |
| PostgreSQL | 16 | Database | Persistence |
| pgvector | pg16 | Vector search | RAG embeddings |
| FastAPI | 0.115.0 | ML API | Routers/services |
| Uvicorn | 0.30.6 | ASGI server | FastAPI runtime |
| Pydantic | 2.8.2 | Request schemas | Validation |
| pandas | 2.2.2 production | Dataframes | Profiling/analysis/imputation |
| NumPy | 1.26.4 production | Numeric arrays | Imputation/statistics |
| scikit-learn | 1.5.1 production | IterativeImputer/BayesianRidge/KNN/forecast | Core benchmark/modeling |
| statsmodels | 0.14.2 | OLS, inference | HC3 slope inference |
| SciPy | <1.16 | t quantiles/Wasserstein | Pooling/diagnostics |
| ReportLab/openpyxl | unpinned | Reports | PDF/XLSX |
| OpenAI Python | unpinned | Optional chat/embeddings | Provider |
| Ollama | external HTTP | Optional chat/embeddings | Provider |
| Docker Compose | local setup | Deployment | Three app services plus Postgres |

Sources:
- `frontend/package.json`.
- `backend/pom.xml`.
- `ml-service/requirements.txt`.
- `docker-compose.yml`.

---

## M. Research Contributions

### Implemented engineering contributions
- Authenticated dataset workspace with ownership checks.
- Versioned cleaning and dataset artifacts.
- Numerical profiling and missingness/sentinel diagnostics.
- Dedicated 20-draw Bayesian Ridge point-fill API.
- Proper/improper multiple-imputation pooled inference API.
- Rubin and Barnard–Rubin uncertainty calculations.
- MNAR delta sensitivity interface.
- RAG-enhanced chat and optional LLM providers.
- Reproducible benchmark protocols and run metadata.

### Methodological contribution
The project integrates established FCS/MICE-style Bayesian Ridge conditional models with application-level validation, bounds, observed-value preservation, pooled mean/slope inference, and uncertainty diagnostics. It does not establish a new imputation algorithm.

### Experimental contribution
- Synthetic masked-truth benchmark.
- Real-dataset benchmark.
- Rubin coverage exploration.
- Independent-seed downstream replication.
- Reduced ablation.
- Reproducibility hash/checkpoint evidence.

### Potential contribution requiring further validation
- An end-to-end platform combining point cleaning and pooled inference.
- Domain-bounded posterior imputation for numeric tabular data.
- M-stability diagnostics for pooled estimates.
- A practical sensitivity workflow for MNAR shifts.

These are engineering/research integrations, not proof of methodological novelty or superior performance.

---

## N. Limitations and Future Work

### Implementation limitations
- Numeric-only pooled NFCP-MI; categorical missing values unsupported.
- Missing datetime, date, and mixed-type columns unsupported for numeric inference.
- Identifier names and explicit identifier lists determine exclusion.
- Iteration convergence is not established by `n_iter_` metadata.
- Proper row bootstrap is an implementation choice; improper comparisons lack the same uncertainty mechanism.

### Statistical limitations
- Rubin calibration is not established across arbitrary populations.
- FMI reported as lambda is not universally equivalent to finite-sample FMI.
- Complete-data df assumptions may not fit complex downstream estimands.
- Delta sensitivity cannot identify MNAR.
- Subsampling to 20,000 rows in inference can affect generalization.

### Experimental limitations
- Historical experiments differ in protocols and source provenance.
- Real-dataset synthetic masks are not natural missingness.
- New replication is limited to 13 datasets, three rates, and eight seeds.
- Only House Prices supplies regression evidence.
- House Prices has numerical instability/extreme linear-regression outcomes.
- K-fold, external validity, and independent cohort validation are NOT AVAILABLE.
- No confirmatory Holm-significant result in the independent Phase 6 replication.

### Baseline gaps
- GAIN and MIWAE absent.
- KNN and mean/median coverage are uneven.
- MissForest evidence is narrower than full ablation/reproducibility needs.
- Baseline fairness/hyperparameter parity may require independent audit.

### Deployment gaps
- Local Docker Compose is not production deployment evidence.
- Backend uploads/reports volume is local and Compose-mounted only for a PostgreSQL volume.
- Persistent object storage absent.
- TLS, reverse proxy, secrets management, Kubernetes, and CI/CD absent.
- FastAPI authentication is internal-key middleware, not user-level authorization.

### Privacy/deletion gaps
- Physical deletion tests exist in disposable PostgreSQL/local storage contexts.
- Independent deletion and data-retention sign-off is NOT AVAILABLE.
- External provider prompt/data handling requires policy review.

### Recommended future work
1. Preregister a confirmatory multi-dataset benchmark with independent seeds.
2. Add natural missingness held-out recovery and mechanism-specific diagnostics.
3. Extend pooled inference to mixed/categorical variables with substantively compatible conditional models.
4. Run imputation coverage simulations across multiple sample sizes and missing rates.
5. Test inference against established software implementations of Rubin pooling.
6. Add baseline hyperparameter tuning and leakage controls.
7. Quantify runtime and memory on reproducible hardware.
8. Add independent external deployment, privacy, and deletion audits.

---

## O. Reproducibility Guide

### Repository structure
- `frontend/`: React UI.
- `backend/`: Spring Boot gateway.
- `ml-service/`: FastAPI and Python methods.
- `db/`: PostgreSQL DDL.
- `experiments/`: benchmark and research scripts/results.
- `docs/`: project documentation.
- `research/`: research matrices/status.
- `docker-compose.yml`: local multi-service deployment.

### Requirements
- Java 21/Maven.
- Node >=20 for Docker; package engine explicitly Node >=20 <21.
- Python 3.11 or 3.13 for reproducible environments.
- PostgreSQL 16/pgvector for full app.

### Setup
Use environment variables and never commit secrets.

```bash
cd frontend
npm install
npm test
npm run build

cd ../backend
mvn test

cd ../ml-service
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Use `.env.example` as a template for Docker Compose.

### Experiment setup
```bash
python3.13 -m venv /tmp/ai-data-analyst-experiments
source /tmp/ai-data-analyst-experiments/bin/activate
python -m pip install -r experiments/requirements.txt
```

Documented benchmark commands:
```bash
cd experiments
PYTHONPATH=../ml-service python imputation_benchmark.py
PYTHONPATH=../ml-service python forecasting_benchmark.py
```

For real-dataset benchmarks:
```bash
PYTHONPATH=ml-service python experiments/run_real_datasets.py --quick
PYTHONPATH=ml-service python experiments/run_real_datasets.py --protocol both --repeats 12 --seed 42
```

Do not rerun or overwrite frozen historical outputs without explicit authorization.

### Docker
```bash
docker compose up --build
```

This starts local services and requires PostgreSQL/JWT/internal-key environment variables.

### Reproduction evidence
- Hashes and environment pins in `experiments/results/`.
- Phase 6 output metadata in `experiments/results/phase6_final_closure_20261114/*/reproducibility_metadata.json`.
- Byte-identical imputation repeat evidence in `experiments/results/paper_run_2026-10-11/followup_tables/imputation_reproducibility.md`.

---

## P. Academic Paper Preparation

### Potential title options
1. “Uncertainty-Aware Numeric Missing Data Handling in an Integrated Data Analysis Platform”
2. “Bayesian Ridge-Based Multiple Imputation and Pooled Inference in a Full-Stack Data Analysis System”
3. “Evaluating a Numeric FCS/MICE-Style Imputation Workflow for Data Analysis Platforms”

### Research questions
RQ1. How does posterior-sampling Bayesian Ridge multiple imputation compare with mean, median, KNN, deterministic iterative, and missForest baselines under synthetic MCAR/MAR/MNAR masking?

RQ2. How do within-dataset, between-dataset, and multiple-imputation uncertainty diagnostics behave under missingness rates and downstream predictive tasks?

RQ3. Does Rubin-pooled inference produce usable coverage and FMI estimates across synthetic numeric datasets?

RQ4. What implementation and system properties are necessary to expose multiple imputation safely in a multi-user platform?

RQ5. What limitations prevent categorical and real-world missingness support from being generalized?

### Hypotheses
Only exploratory, because no confirmatory superiority finding exists:
- \(H_1\): Under MNAR synthetic masking, posterior-sampling MICE may reduce point-estimate error relative to marginal baselines.
- \(H_2\): Proper imputation may improve interval coverage relative to single-imputation intervals.
- \(H_3\): Higher missingness rates will increase pooled uncertainty and degrade predictive performance.

Each must be prefixed with “[EVIDENCE REQUIRED]” until independently preregistered and statistically confirmed.

### Safe claims
- The repository implements a full-stack platform with a separate Python analysis service.
- The production and experiment code use scikit-learn `IterativeImputer` and `BayesianRidge`.
- Point cleaning averages completed draws but does not perform Rubin pooling.
- Pooled inference implements Rubin’s within/between/total variance and Barnard–Rubin df.
- Observed values are restored.
- Historical synthetic benchmarks show some point-accuracy patterns.
- The independent replication found no Holm-adjusted significance in the analyzed family.
- The system has no verified GAIN/MIWAE implementation.

### Claims to avoid
- “NFCP-MI is a new or novel algorithm.”
- “NFCP-MI outperforms all baselines.”
- “The intervals are calibrated.”
- “MNAR was detected by the platform.”
- “The platform has production-grade privacy.”
- “PostgreSQL/object storage are deployed in production.”
- “Descriptive Wasserstein distance proves imputation accuracy.”
- “Real-dataset results generalize to arbitrary populations.”
- “Numerical instability does not affect published conclusions.”

### Suggested figures
1. Mermaid architecture diagram.
2. NFCP-MI workflow: data → scaling → chain draws → observed restoration → mean or pooling.
3. Missingness mechanism/rate experimental grid.
4. Point-RMSE comparison table.
5. Rubin coverage by method/missingness/rate.
6. Downstream accuracy/RMSE replication plots.
7. Ablation component-effect forest or paired-difference plot.
8. MNAR sensitivity curves.

### Suggested tables
1. Technology stack.
2. Implemented modules and source evidence.
3. Mean/median/KNN/deterministic/NFCP synthetic RMSE.
4. Real-dataset downstream results.
5. Rubin coverage and FMI.
6. Phase 6 replication and ablation scope.
7. Limitations/threats to validity.

---

## Q. Verification Index

### Core implementation files
- `ml-service/app/services/imputation_config.py`
- `ml-service/app/services/nfcp_point_fill.py`
- `ml-service/app/services/multiple_imputation.py`
- `ml-service/app/services/imputation_uncertainty.py`
- `ml-service/app/services/imputation_stability.py`
- `ml-service/app/services/imputation_diagnostics.py`
- `ml-service/app/services/imputation_validation.py`
- `ml-service/app/services/cleaning_service.py`
- `ml-service/app/services/profiling_service.py`
- `ml-service/app/routers/inference.py`
- `ml-service/app/routers/imputations.py`

### Backend/security/storage
- `backend/src/main/java/com/aidataanalyst/controller/DatasetController.java`
- `backend/src/main/java/com/aidataanalyst/controller/UploadController.java`
- `backend/src/main/java/com/aidataanalyst/controller/ImputationController.java`
- `backend/src/main/java/com/aidataanalyst/security/SecurityConfig.java`
- `backend/src/main/java/com/aidataanalyst/security/JwtAuthFilter.java`
- `backend/src/main/java/com/aidataanalyst/service/DatasetAccessService.java`
- `backend/src/main/java/com/aidataanalyst/service/DatasetDeletionService.java`
- `backend/src/main/java/com/aidataanalyst/service/DatasetDeletionTransactionService.java`
- `db/schema.sql`

### Experiments
- `experiments/README.md`
- `experiments/run_real_datasets.py`
- `experiments/downstream_evaluation.py`
- `experiments/rubin_coverage_benchmark.py`
- `experiments/phase6_final_replication.py`
- `experiments/phase6_final_ablation.py`
- `experiments/results/paper_run_2026-10-11/tables/imputation_mean_rmse.md`
- `experiments/results/real_datasets_2026-10-12_full/tables/HEADLINE_SUMMARY.md`
- `experiments/results/rubin_coverage_full_v4/rubin_coverage_tables.md`
- `experiments/results/phase6_final_closure_20261114/replication_protocol.md`
- `experiments/results/phase6_final_closure_20261114/phase6_completion_audit.md`

### Test/acceptance evidence
- `README.md`
- `reports/project-audit.md`
- `PHASE7C_PRODUCT_OWNER_REVIEW_CHECKLIST.md`
- `PHASE7C_FINAL_ACCEPTANCE_AUDIT.md`

## R. Final Readiness Assessment

**For a preliminary paper draft:** YES. The repository contains enough source, protocol, benchmark, and test evidence to write a defensible methodology and exploratory-results draft.

**For submission as a confirmatory research paper:** NOT YET. Missing evidence includes:
- confirmatory pretrained/independent-seed superiority tests;
- broad missingness calibration coverage;
- mixed/categorical imputation evidence;
- external real-world dataset validation;
- prospective reproducibility by independent investigators;
- verified interval coverage beyond existing simulations;
- privacy/deletion and production-deployment sign-off.

## T. Proper/Improper MI and Rubin Implementation Verification

### Implementation facts

**Improper MI.** `ml-service/app/services/multiple_imputation.py`, `impute_m_datasets`, draws a distinct `IterativeImputer` seed for each completed dataset and calls `fit_transform` on the original numeric scaled matrix with `make_nfcp_imputer(..., sample_posterior=True)`. It does not resample rows.

**Proper-MI candidate.** For each draw, `multiple_imputation.py` uses the same seeded random stream to generate a row-bootstrap candidate of length `n` by sampling rows with replacement. It retries up to 100 times until every variable column has observed values and every originally incomplete model column remains missing in the bootstrap sample. It fits `IterativeImputer` on `scaled_values[bootstrap]`, then transforms the original scaled masked sample to produce the completed original-n-row dataset. The source implementation also restores observed values and validates imputed bounds.

**Posterior sampling.** `make_nfcp_imputer` in `ml-service/app/services/imputation_config.py` creates `BayesianRidge` `IterativeImputer(..., sample_posterior=True)`. `sklearn` performs posterior/predictive sampling in its IterativeImputer implementation. Repository source does not replace or independently reimplement that sampling.

**Rubin pooling.** `ml-service/app/services/imputation_uncertainty.py`, `pool_rubins_rules`, uses:
- within variance `W = mean(U_j)`;
- between variance `B = sample variance of Q_j, ddof=1`;
- total variance `T = W + (1+1/m)B`;
- standard error `sqrt(T)`;
- lambda `=(1+1/m)B/T`;
- relative efficiency `=1/(1+lambda/m)`;
- Barnard-Rubin degrees of freedom from the implementation's `df_old=(m-1)/lambda^2` and `df_obs=((df_com+1)/(df_com+3))*df_com*(1-lambda)`, with harmonic combination.

The implementation sets confidence intervals to `None` if Barnard-Rubin degrees of freedom are zero or unavailable. It also sets lambda/fraction fields to `None` when total variance is zero, and relative increase to `None` when within variance is zero or overflow conditions apply.

**Lambda versus adjusted FMI.** Lambda in this implementation is explicitly Rubin's fraction `((1+1/m)B)/T`; it is stored as `lambda_fraction` and also copied to `missing_information_fraction`. The implementation additionally computes a distinct `finite_df_adjusted_fmi` using relative increase in variance and the Barnard-Rubin degrees of freedom. They must not be reported as the same quantity.

**MCAR/MAR/MNAR and coverage.** `rubin_coverage_benchmark.py` and `experiments/rubin_study/` implement mask and proper/improper methods. The actual full-v4 coverage run is in `experiments/results/rubin_coverage_full_v4/`. Production source does not demonstrate calibration by this simulation.

### Overlapping uncertainty: unresolved

The project does not contain sufficient evidence to decide whether its proper-MI bootstrap plus BayesianRidge posterior-sampling implementation introduces overlapping or incorrectly correlated uncertainty sources. The repository's own source description permits only that both are present. It is **an unresolved methodological question requiring human review**. The question must not be answered by asserting independent parameter, bootstrap, and residual variability.

### Convergence and validation

Iteration count and convergence warnings are diagnostic only in `multiple_imputation.py`. Reaching `max_iter` or warnings do not establish statistical chain convergence. Exact-pool reference tests are in `ml-service/tests/test_imputation_uncertainty.py`; fixed-value pooling behavior, zero/undefined variance, and interval behavior are test targets.

## U. Environment and Reproduction Reconciliation

| Evidence scope | Python | NumPy | pandas | scikit-learn | SciPy | statsmodels |
|---|---|---|---|---|---|---|
| Application requirements | 3.11 declared/runtime image | 1.26.4 | 2.2.2 | 1.5.1 | 1.15.3 in lock, `<1.16` requirement | 0.14.2 |
| Application Docker | 3.11-slim pinned base digest | 1.26.4 | 2.2.2 | 1.5.1 | 1.15.3 | 0.14.2 |
| Dataset manifest/registry fetch | 3.11.9 | 1.26.4 | 2.2.2 | 1.5.1 | NOT AVAILABLE in manifest | NOT AVAILABLE in manifest |
| Paper-run imputation | 3.14.5 | 2.5.3 | 3.0.6 | 1.9.1 | 1.18.1 | 0.15.0 |
| Phase 5 downstream run | 3.11.9 | 1.26.4 | 2.2.2 | 1.5.1 | 1.15.3 | 0.14.2 |
| Phase 6 replication and ablation | 3.11.9 | 1.26.4 | 2.2.2 | 1.5.1 | 1.15.3 | NOT AVAILABLE in report metadata |

Sources: `ml-service/requirements.txt`, `ml-service/requirements.lock`, `ml-service/Dockerfile`, `experiments/datasets/manifest.json`, `experiments/results/paper_run_2026-10-11/imputation/environment_imputation.json`, `experiments/results/phase5_part2/downstream_evaluation_20261112T100259.626626Z/environment.json`, `experiments/results/phase6_final_closure_20261114/independent_replication/independent_replication_reduced_rates_20261114T053215Z/replication_config.json`, `ablation_config.json`.

Do not claim application and experiment environments are identical merely because Python 3.11 appears in both: the manifest and application lock use NumPy/pandas/sklearn versions 1.26.4/2.2.2/1.5.1, whereas the paper-run environment used NumPy 2.5.3/pandas 3.0.6/sklearn 1.9.1. The historical paper-run file must remain unchanged.

### Verified S1–S5 commands

- Synthetic paper benchmark: `cd experiments && PYTHONPATH=../ml-service python imputation_research_benchmark.py --help` — verify the current script's exact CLI before execution. The repository README does not define a paper-run command with a frozen output because some retained run directories are historical.
- Real-dataset smoke/final: `PYTHONPATH=ml-service .venv/bin/python experiments/run_real_datasets.py --quick`; `PYTHONPATH=ml-service .venv/bin/python experiments/run_real_datasets.py --protocol both --repeats 12 --seed 42`. Source: `experiments/README.md`.
- Downstream independent run: `PYTHONPATH=ml-service python experiments/run_downstream_evaluation.py --...` — exact retained run command is not fully verified as a frozen shell transcript; use `experiments/results/.../replication_config.json` and `experiments/README.md`, and do not infer a missing command.
- Rubin coverage: `PYTHONPATH=../ml-service python rubin_coverage_benchmark.py --help` from `experiments/` or inspect `experiments/RUBIN_COVERAGE_PROTOCOL.md`.
- Phase 6 analysis/ablation: `PYTHONPATH=. pytest -p no:cacheprovider experiments/tests/test_phase6_final_ablation.py experiments/tests/test_phase6_final_analysis.py experiments/tests/test_phase6_final_replication.py experiments/tests/test_phase6_part2_research_analysis.py experiments/tests/test_phase6_part2b_ablation.py experiments/tests/test_phase6_resource_monitor.py experiments/tests/test_phase6_statistical_validation.py` — 48 passed. This verifies tests, not reruns of historical experiments.

## V. Phase 7C Deployment and Deletion Evidence

### Implemented coordination

**Implemented source behavior.** Application-level imputation writer registration, PostgreSQL-backed deletion transaction state, local writer-drain timeout, retryable deletion-pending behavior, final artifact sweep, and a positive `DatasetArtifactWorkerSupervisor` receipt gate are implemented in `DatasetDeletionService`, `DatasetDeletionTransactionService`, `DatasetArtifactWorkerSupervisor`, and `DatasetArtifactWriterRegistry`. Database race tests cover deletion versus reservation, source capture, and publication.

**Database-level deletion concurrency tests.** PostgreSQL integration tests cover both ordered outcomes for deletion versus run reservation/source capture/publication and fail/retry behavior. Synthetic supervisor receipts are injected in success tests.

**Local writer-drain timeout tests.** Same-JVM registry drain tests cover timeout and no-passage to permanent deletion.

**Supervisor receipt validation.** Invalid, missing, unavailable, and thrown-stop supervisor outcomes leave deletion pending/fail closed.

**Actual worker termination/reaping.** NOT VERIFIED. The default provider is unavailable and repository code does not supply a real process supervisor.

**Open-handle closure.** NOT VERIFIED by production evidence.

**Prevention of artifact recreation.** NOT VERIFIED as an end-to-end production property. Local fences and sweeps are coordination mechanisms, not proof of process termination or no recreation.

**Production deletion verification.** NOT AVAILABLE.

**Independent deletion review.** NOT AVAILABLE; no independent reviewer sign-off.

**Disposable browser deletion result.** `.../phase7c-once-browser-e2e-report.json` records deletion as HTTP 503 `fail-closed`; the dataset remained `DELETING` and the source artifact remained. It proves a local fail-closed response only, not permanent deletion.

### Storage and deployment

- Current local filesystem storage is `STORAGE_LOCAL_PATH`, with Docker Compose volume `backend_uploads`; database rows store paths.
- PostgreSQL and pgvector remain the relational/vector architecture.
- No configured persistent object-storage provider, S3/R2 adapter, or object-storage interface is present.
- `render.yaml` is preparation-only and `STORAGE_LOCAL_PATH=/tmp/ai-data-analyst/uploads`; no Render resources or credentials were created. It is not actual deployment evidence.
- Docker Compose is local topology, not a production deployment.
- Production privacy/deployment evidence gaps include real deployed image identity, target architecture, supervisor identity, writer inventory, open handles, post-reap sweep, traces, and independent sign-off.

Sources: `docs/RENDER_DEPLOYMENT_TASK_3.md`, `docs/RENDER_REVIEWER_DEMO_READINESS.md`, `PHASE7C_PRODUCT_OWNER_REVIEW_CHECKLIST.md`, `PHASE7C_IMPLEMENTATION_PLAN.md`, disposable browser report, `docker-compose.yml`, `render.yaml`, `backend/src/main/resources/application-prod.yml`.

## W. Claude-Ready Evidence Checklist

### 1. Verified facts Claude can safely use

- Repository implementation, routes, classes, tests, protocols, and exact result artifact locations listed in this document.
- S1 synthetic bundled-data RMSE values and protocol-specific limitations.
- S3 coverage result cells and that the manuscript examples are labelled `mice_improper`.
- S4 936-condition/14,976-row new-seed replication and zero Holm-adjusted p<0.05.
- S5 7 variants plus reused NFCP reference, 58 numerical-instability flags, zero execution failures, and no ablation p-values.
- Proper-MI source uses bootstrap then imputer fit on bootstrap and transform original masked sample; improper MI uses repeated fit_transform.
- Rubin implementation equations and the source distinction between lambda and finite-DF adjusted FMI.
- Phase 7C local/database/browser tests and fail-closed 503 behavior.

### 2. Results requiring careful qualification

- Synthetic RMSE: masked-ground-truth accuracy only.
- Real-dataset downstream metrics: predictive behavior, not imputation accuracy or uncertainty calibration.
- Coverage: specific finite-population simulation coverage; not external calibration.
- Independent replication: exploratory n=8 seed inference, heterogeneous datasets, no Holm-adjusted significance.
- Ablation: descriptive, no confirmatory ranking.
- Disposable browser flow: validated local stack, not production.

### 3. Missing evidence that must not be invented

- Exact full-v4 run configuration or `coverage.csv` clone could only be used from artifacts above.
- GAIN/MIWAE implementation/evaluation.
- Production deletion/retention result.
- Independent privacy and deletion review sign-off.
- Deployed-image identity and production runtime.
- A confirmatory superiority/non-inferiority trial.
- General categorical/mixed pooled-inference calibration.

### 4. Methodological questions requiring human review

- Whether row bootstrap and BayesianRidge posterior sampling overlap or duplicate uncertainty in the proper-MI implementation.
- Whether the current bootstrap candidate is statistically proper under the study's FCS and missingness conditions.
- Whether convergence diagnostics and 20-iteration limits are adequate for chained-equation statistical convergence.
- Whether the downstream performance protocol can support any confirmatory claims.

### 5. Claims that must not be made

- NFCP-MI is confirmed superior or statistically better.
- Rubin intervals are externally calibrated.
- Proper and improper variants are equivalent or universally proper/improper.
- Coverage results prove NFCP-MI calibration.
- Two downstream MI draws establish uncertainty calibration.
- Production deletion is reliable or independently verified.
- A deployment was completed from preparation manifests.

### 6. Additional experiments recommended before conference submission

- Pre-register a prospective confirmatory study with independent datasets, seeds, missingness types/rates, and multiplicity families.
- Add broad missingness coverage with MCAR/MAR/MNAR and at least categorical, mixed, and regression datasets.
- Test proper-MI implementation against a validated proper-MI reference and separately bootstrap/posterior variance components.
- Add out-of-sample interval calibration and MNAR sensitivity for real estimands.
- Add independent-seed downstream replication with a larger seed count and predefined effect/equivalence margins.
- Complete actual production deletion, privacy, deployment, and independent-review evidence.

### 7. Source files and artifacts Claude should consult

- Implementation: `ml-service/app/services/multiple_imputation.py`, `imputation_config.py`, `imputation_uncertainty.py`, `imputations.py`.
- Protocols: `experiments/RUBIN_COVERAGE_PROTOCOL.md`, `experiments/results/phase6_final_closure_20261114/replication_protocol.md`, `experiments/README.md`.
- S1: `experiments/imputation_research_benchmark.py`, `experiments/results/paper_run_2026-10-11/`.
- S2: `experiments/run_real_datasets.py`, `experiments/results/phase4_complete_20261103T1345/final_results/`, `experiments/PHASE5_FINAL_REPORT.md`.
- S3: `experiments/rubin_coverage_benchmark.py`, `experiments/rubin_study/`, `experiments/results/rubin_coverage_full_v4/`.
- S4: `experiments/phase6_final_replication.py`, `experiments/results/phase6_final_closure_20261114/independent_replication/`, `experiments/results/phase6_final_closure_20261114/analysis/`.
- S5: `experiments/phase6_final_ablation.py`, `experiments/results/phase6_final_closure_20261114/ablation_execution/`.
- Phase 7C: `PHASE7C_ARCHITECTURE_DECISIONS.md`, `PHASE7C_IMPLEMENTATION_PLAN.md`, `PHASE7C_PRODUCT_OWNER_REVIEW_CHECKLIST.md`, `/Users/pawankumar/.copilot/session-state/9601f1f5-9a15-447b-a44e-69244253cdc7/files/phase7c-once-browser-e2e-report.json`.

---

## S. Stage-by-Stage Evidence Reconciliation

This section is an evidence index, not a proposal to rerun or alter experiments.

### S1. Synthetic masked-ground-truth accuracy

**Purpose and protocol.** The saved paper-run benchmark masks observed values in four bundled datasets, imputes them, and scores the reconstruction against the originally observed hidden truth. It is a synthetic reconstruction experiment, not a real-world missingness or uncertainty-calibration experiment.

**Datasets and source.** `diabetes` (442 rows, 10 features), `wine` (178 rows, 13 features), first 10 mean features of `breast_cancer` (569 rows), and `iris` (150 rows, 4 features). Source: `experiments/imputation_research_benchmark.py`, lines 8–12 and 63–69.

**Design.** Mechanisms: MCAR, MAR, MNAR. Configured rates: 10% and 30%. Trials: 12. Seed: 42. Five/draw methods are mean, median, KNN-5, deterministic iterative, marginal bootstrap, and project MICE multiple. The saved mean-RMSE table reports 96 runs per mechanism/method cell (`4 datasets × 12 trials × 2 rates`), as follows.

| Mechanism | Mean | Median | KNN-5 | Deterministic iterative | Marginal bootstrap | Project MICE multiple |
|---|---:|---:|---:|---:|---:|---:|
| MAR | 1.170789 | 1.193846 | 0.761192 | 0.680856 | 1.255155 | 0.774713 |
| MCAR | 1.000108 | 1.026295 | 0.708725 | 0.650886 | 1.096638 | 0.656957 |
| MNAR | 1.678170 | 1.710078 | 1.269370 | 1.159944 | 1.716759 | 1.191047 |

**Artifacts.** `experiments/results/paper_run_2026-10-11/tables/imputation_mean_rmse.csv`; `imputation_mean_rmse.md`; `experiments/results/paper_run_2026-10-11/imputation/imputation_raw.csv`; `imputation_summary.csv`; `imputation_significance.csv`; `environment_imputation.json`. Exact two-repeat reproducibility is recorded in `experiments/results/paper_run_2026-10-11/followup_tables/imputation_reproducibility.csv/.md`.

**Environment.** The saved environment is Python 3.14.5, NumPy 2.5.3, pandas 3.0.6, scikit-learn 1.9.1, SciPy 1.18.1, statsmodels 0.15.0: `experiments/results/paper_run_2026-10-11/imputation/environment_imputation.json`. This differs from later application and Phase 5/6 environments and must not be pooled or silently rewritten.

**Interpretation.** These numbers describe masked-cell RMSE. They do not establish calibration, external validity, or downstream predictive benefit.

### S2. Real-dataset imputation benchmarks

**Purpose and protocols.** This stage contains two distinct protocols and must not be pooled:
- **Protocol A:** train or full-evaluator synthetic masking of complete features, with masked-ground-truth recovery and numeric/categorical paired comparisons.
- **Protocol B:** natural missingness with 5-fold predictive recovery and a 10% holdout of observed test-fold cells.

**Dataset registry.** The 15 registered OpenML datasets are in `experiments/datasets/registry.py` and `experiments/datasets/manifest.json`. `15` registrations is not evidence that all 15 were used by every experiment. Dataset provenance and dimensions are not reproduced here for each run; all stage claims must use the stage artifact rather than the full registry.

**Final Protocol A run.** `experiments/results/phase4_complete_20261103T1345/final_results/` contains 14 datasets with 7,344 method-by-mask rows. Soybean was excluded because only one naturally complete feature met eligibility. It used seed 42, 12 repeats, MCAR/MAR/MNAR, and 10%/20%/30%. `experiment_failures.csv` has zero rows. Key artifact: `protocol_a_ground_truth.csv`; complete result and significance tables: `protocol_a_method_summary_by_dataset_mechanism_rate.csv`, `protocol_a_paired_comparisons.csv`, `protocol_a_significance.csv`.

**Final Protocol B run.** The same final package contains 10 completed datasets and 2,880 method-by-fold rows. Heart Statlog, German Credit, Bank Marketing, Red Wine Quality, and PC1 were excluded because they lacked naturally missing predictor entries. Key artifact: `protocol_b_natural_missingness.csv`. It is a natural-missingness/downstream predictive recovery protocol, not an additional result for all registry datasets.

**Historical paired significance, if reported.** Protocol A significance outputs exist in `experiments/results/phase4_complete_20261103T1345/final_results/protocol_a_significance.csv`, but the exact sign-flip/Holm values must be interpreted only within that saved protocol. Protocol A and Protocol B do not share a common inferential unit.

**Real-dataset downstream Phase 5 grid.** A separate 390-condition run used 12 classification datasets and House Prices for regression: 360 classification conditions / 5,760 rows and 30 regression conditions / 480 rows. Configured missing rates were 10%, 20%, 30%, 40%, and 50%; seeds were 11 and 12; models and methods are documented in `experiments/PHASE5_FINAL_REPORT.md`. Artifacts: `experiments/results/phase5_part2/downstream_evaluation_20261112T100259.626626Z/`.

**Reconciliation warning.** No cell-recovery claim should be inferred from downstream predictive metrics. Phase 5 and Phase 6 are separate grids; only Phase 6 is an independent-seed replication.

### S3. Rubin coverage simulation

**Purpose and estimands.** For each of 10 eligible OpenML datasets, the full target-observed population is finite truth. Primary estimands are:
1. arithmetic mean of `x2`;
2. OLS slope of `x2` on `x1`, fit with intercept.

The protocol is `experiments/RUBIN_COVERAGE_PROTOCOL.md`. Selected datasets are Adult, Bank Marketing, Breast Wisconsin, Credit Approval, German Credit, Heart Statlog, PC1, Telco Customer Churn, Red Wine Quality, plus the bundled Diabetes dataset. Diabetes is included by this coverage protocol as a registered run despite not being in the OpenML registry inventory. Protocol details: `experiments/rubin_study/study2_config.json`.

**Methods and variants.**
- Median: single deterministic, naive interval.
- KNN-5: single deterministic, naive interval.
- `mice_improper`: repeated posterior-sampling `IterativeImputer` without row bootstrap.
- `mice_proper`: pre-specified bootstrap-row-resampling candidate followed by fitting and imputation of the original masked sample.

Both MICE variants use m=5 and m=20. The protocol uses nominal 95% intervals, 100 pre-specified seeds per cell, MCAR/MAR/MNAR, and 10%/30%/50% masks. MNAR also uses delta in `{-1, -0.5, 0, 0.5, 1}` observed standard deviations.

**Coverage table size.** `experiments/results/rubin_coverage_full_v4/coverage.csv` has 2,520 summary rows and 252,000 attempted seed records (2,520 × 100); all 252,000 attempted cells are represented as 100 successful repetitions in the saved summary and `failed_runs` sums to zero. It covers 10 datasets, 2 estimands, 3 mechanisms, 4 methods, 3 rates, and m/delta combinations. Exact rows are in `coverage.csv`; headline and tables are in `headline_coverage.csv`, `rubin_coverage_tables.md`, and `.tex`.

**Empirical examples.** Adult, mean, MAR, 10%, m=5, `mice_improper`, delta=0: coverage 0.97, coverage MCSE 0.0170587, 100 successful runs. Bank Marketing, mean, MCAR, 50%, m=20, `mice_improper`, delta=0: coverage 0.86, coverage MCSE 0.0346987, 100 successful runs. Both come from `coverage.csv`; the labels are `mice_improper`, not evidence for NFCP-MI.

**Proper versus improper.** Proper means bootstrap row resampling plus BayesianRidge posterior-sampling imputation. Improper means posterior-sampling imputation without row bootstrap. The study does not claim universal properness of either implementation.

**Limitations.** Coverage is finite-dataset simulation coverage, not external calibration. The full-population truth and HC3 mean/slope variance are protocol-specific. MNAR sensitivity is pattern-mixture sensitivity and does not identify the mechanism.

### S4. Independent-seed downstream replication

**Purpose.** Assess recurrence of downstream predictive patterns across eight new outer seeds. It does not test imputation-cell accuracy or calibration.

**Grid and rows.** 13 datasets (12 classification, House Prices regression), MCAR/MAR/MNAR, rates 10%/30%/50%, seeds 13–20, eight imputation/reference arms and applicable downstream models: 936 conditions and 14,976 completed result rows. Source: `experiments/results/phase6_final_closure_20261114/independent_replication/independent_replication_reduced_rates_20261114T053215Z/`. The raw SHA-256 is `ce0db4eefe2dc776bcd04ccfc89be6e3d82c1a02dd80bb7d38682235d9305222`.

**Metrics.** Classification: accuracy, precision, recall, F1, ROC-AUC, average precision; regression: MAE, RMSE, R². All raw and summary values are in `raw_replication_results.csv`, `statistical_summary.csv`, `paired_comparisons.csv`, `effect_sizes.csv`, `confidence_intervals.csv`, and `significance_tests.csv`.

**Paired comparisons.** The primary unit is the fixed dataset/mechanism/rate/model/metric contrast across eight seed-level paired differences versus NFCP-MI. Complete-data is a reference, not an imputation method. MI draws are nested, not independent outer repetitions.

**Tests.** Exact two-sided paired sign-flip permutation tests were applied to 8,100 contrasts (7,776 classification and 324 regression). Holm correction was applied within each `task x metric x model` family across all datasets, mechanisms, rates, and imputation methods. Zero contrasts reached Holm-adjusted p<0.05. Raw p<0.05 occurred for 2,727 contrasts, but this count is explicitly descriptive and does not establish practical or confirmatory significance.

**Effect sizes and instability.** Cohen's dz and seed-level paired differences are in `effect_sizes.csv`. The House Prices linear-regression output had extreme finite RMSE/R² instability. No failed experiment row is present in the primary run; numerical flags and performance tails are separate.

**Interpretation.** The absence of Holm-adjusted significance is explained by the 8,100-family correction, small n=8 seed units, zero inferential exclusions, and heterogeneous dataset/condition effects. It does not establish predictive superiority or non-inferiority.

### S5. Reduced ablation

**Purpose.** Seven reduced variants plus reuse of the NFCP-MI reference test component changes in downstream prediction.

**Configurations.** Exact variants are in `experiments/results/phase6_final_closure_20261114/ablation_execution/ablation_execution_20261114T115332Z/ablation_config.json`:

| Config | Exact configuration |
|---|---|
| NFCP-MI reference | BayesianRidge, posterior sampling on, random order, max_iter=20, m=2 |
| posterior_sampling_off | BayesianRidge, posterior sampling off, random order, max_iter=20, m=2 |
| draw_count_1 | BayesianRidge, posterior sampling on, random order, max_iter=20, m=1 |
| single_cycle | BayesianRidge, posterior sampling on, random order, max_iter=1, m=2 |
| order_ascending | BayesianRidge, posterior sampling on, ascending order, max_iter=20, m=2 |
| bayesianridge_deterministic | BayesianRidge, posterior sampling off, random order, max_iter=20, m=1 |
| estimator_extratrees | ExtraTreesRegressor, posterior sampling off, random order, max_iter=20, m=1 |
| mean_noniterative_reference | mean imputation, m=1 |

**Grid and execution.** 13 datasets, 3 mechanisms, 3 rates, 8 seeds, 936 conditions, 14,976 raw result rows. Runtime: 9,387.667776916 seconds (2.61 hours). Peak RSS: 2,761,736,192 bytes. Source: `ablation_execution_report.md` and `reproducibility_metadata.json`.

**Numerical instability.** 58 completed variant rows were numerical-instability flagged. A threshold scan found 76 House Prices linear-regression rows with RMSE >1,000,000: 58 variant rows and 18 reused NFCP-MI baseline rows. No execution-failed rows; 14,976 rows completed. Source: `phase6_completion_audit.md` and `failure_records.csv`.

**Statistical testing.** No p-values or Holm-adjusted tests were run in the ablation. `component_effect_summary.csv` contains descriptive paired differences, percentile bootstrap intervals over up to eight seeds, and Cohen's dz where defined. These ablation results do not establish a statistically significant ranking.

**Scope omissions.** 20%/40% rates and `draw_count_5`, `draw_count_20`, `max_iter_5`, `max_iter_40` variants were omitted. Therefore this is not a complete five-rate/twelve-configuration ablation.
