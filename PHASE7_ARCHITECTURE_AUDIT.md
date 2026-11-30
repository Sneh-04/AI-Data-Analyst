# Phase 7 Architecture & Research Integration Audit

**Audit date:** 2026-11-15  
**Scope:** Read-only inspection of the current repository checkout. No application code, experiments, results, or configuration were changed for this audit.

> The checkout already contained unrelated modified and untracked application and research files before this audit. Findings below describe the files as present in this checkout; those existing changes were left untouched. Only the four requested Phase 7 audit documents were added.

## Executive summary

The platform already has a usable CSV-to-analysis workflow, an authenticated Spring Boot gateway, local persistent dataset and version storage, a stateless FastAPI analysis service, numeric/categorical descriptive statistics, data-quality scoring, and two distinct numeric imputation-related workflows:

1. Cleaning can save one completed dataset version and offers an NFCP-configured numeric multiple-imputation point fill, with categorical/mode handling.
2. Inference can generate multiple numeric imputations and Rubin-pooled intervals for a mean or OLS slope.

The application does **not** yet expose a dedicated dataset-profile or missingness-analysis API, a user-facing NFCP job/run contract, general-purpose multi-column categorical imputation, a complete imputation before/after comparison report, or persistent imputation reproducibility records. The existing research page displays a static research summary; it is not the application imputation workflow.

## 1. Frontend

### Routes and navigation

`frontend/src/App.jsx` uses React Router's `HashRouter`. All application pages are wrapped in `ProtectedRoute` except registration/login. In regular mode the route guard checks for a JWT in `localStorage`; API calls subsequently validate/refresh credentials. UI preview mode bypasses authentication and uses an in-memory sample dataset.

| Route | Page | Navigation group |
|---|---|---|
| `/` | `frontend/src/pages/Dashboard.jsx` | Workspace |
| `/upload` | `frontend/src/pages/Upload.jsx` | Workspace |
| `/overview` | `frontend/src/pages/Overview.jsx` | Analyze |
| `/cleaning` | `frontend/src/pages/Cleaning.jsx` | Analyze |
| `/visualization` | `frontend/src/pages/Visualization.jsx` | Analyze |
| `/forecasting` | `frontend/src/pages/Forecasting.jsx` | Analyze |
| `/insights` | `frontend/src/pages/Insights.jsx` | Analyze |
| `/inference` | `frontend/src/pages/Inference.jsx` | Analyze |
| `/chat` | `frontend/src/pages/Chat.jsx` | Assist |
| `/reports` | `frontend/src/pages/Reports.jsx` | Assist |
| `/research` | `frontend/src/pages/Research.jsx` | Research |
| `/login` | `frontend/src/pages/Login.jsx` | Authentication |
| `/register` | `frontend/src/pages/Register.jsx` | Authentication |

The shared components found in `frontend/src/components/` are `PageHeading.jsx`, `EmptyState.jsx`, `MyDatasets.jsx`, and `LogoutControl.jsx`. Navigation icons, the workspace header, authentication route guard, and selected-dataset bootstrap are implemented inside `App.jsx`. `DatasetContext.jsx` owns current dataset rows/headers, file name, id, and transient active-version state. Related helpers include `frontend/src/api/client.js`, `frontend/src/api/auth.js`, `frontend/src/api/uiPreview.js`, and the `frontend/src/utils/` modules for profiling, EDA, dashboard metrics, forecast defaults, and inference CSV serialization.

Charts are primarily page-local rather than a reusable chart-component library. `Visualization.jsx` uses the existing Recharts dependency for bar, line, area, pie, histogram, and scatter views; `Overview.jsx` renders a correlation table and profile tables; `Dashboard.jsx` renders a dataset preview. Recharts is already in `frontend/package.json`.

### Upload and dataset selection

1. `Upload.jsx` reads a selected CSV locally via `DatasetContext.loadFile` before upload. The browser parser handles quoted fields, checks row widths and non-empty headers, and opportunistically converts numeric-looking cells.
2. In normal mode, `Upload.jsx` posts multipart form data to `/api/datasets/upload`, then fetches the persisted rows from `/api/datasets/{id}/records`.
3. `MyDatasets.jsx` loads `/api/datasets`, fetches the selected dataset's records, and stores the selected id in `localStorage`. `DatasetBootstrap` in `App.jsx` restores that selection on other pages.
4. The frontend keeps the current dataset's records in memory and passes records in some analysis requests. The browser does not call FastAPI directly; `api/client.js` routes through Spring Boot and adds the bearer token.

UI preview mode is explicitly local and non-persistent; it disables real uploads and uses a preview adapter. It must not be confused with real API-backed functionality.

### Existing analysis and visualization behavior

- **Dashboard:** dataset selector/library, row/column/missing/duplicate metrics, quality score, row preview, and workflow links.
- **Overview:** client-side column type/missing/distinct profile, server-side numeric and categorical statistics and correlations, health score and history, configurable quality-score weights, and heuristic missingness signals returned with quality scoring.
- **Cleaning:** client-side blank/null and duplicate counts; `auto`, `knn`, and `multiple` cleaning selections; outlier controls; repair-log display; saved version preview, activation and version history. It also labels type-conversion suggestions as unavailable through the current Spring API.
- **EDA:** browser-computed charts from the selected rows; numeric points are capped for scatter plots and the UI discloses omitted values.
- **Inference:** numeric mean and OLS-slope analysis controls, proper/improper comparison, sensitivity deltas, and a local CSV download. Results are transient in the page.
- **Forecasting, insights, chat, reports, and research:** corresponding pages exist. Research displays a versioned static summary, not an interactive production imputation experiment.

### Workflow gaps relevant to a complete dataset-analysis flow

- Profiling and missingness are split between client-side heuristics, separate statistics requests, and health-score signals. There is no single versioned profile/missingness contract that can be compared or cached consistently.
- The frontend currently retains and resends row data for some operations. A production imputation workflow should select a stored source version and let the gateway load it after ownership checks.
- Cleaning's “multiple” option produces a **single point-filled dataset**, not a pooled inference result. The UI warns about this, but no first-class run summary with selected method/configuration/source version is shown.
- There is no integrated before/after profile comparison or persistent imputation-quality report.
- Dataset upload UX and backend support are CSV-only; the current UI does not support Excel.
- Dataset selection is stored in browser `localStorage`; the selected dataset and `activeVersion` are not a durable server-side workspace selection.

## 2. Spring Boot backend

### Controllers and API surface

Controllers are under `backend/src/main/java/com/aidataanalyst/controller/`.

| Controller | Existing API responsibility |
|---|---|
| `AuthController.java` | Register, login, refresh, logout |
| `UploadController.java` | `POST /api/datasets/upload` |
| `DatasetController.java` | Dataset listing/deletion/records, cleaning, health score/history, stats, forecast, insights, inference, chat, versions/restore, report generation |
| `ResearchController.java` | `GET /api/research/v4/summary`, static research artifact |
| `ReadinessController.java` | Public `/health` readiness response |
| `UploadExceptionHandler.java` | Multipart-size overflow response |

`DatasetController` uses several untyped `Map<String,Object>` request/response contracts. `UploadController` handles multipart upload. Authentication request/response records exist in `backend/.../dto/`; there are no dedicated imputation or profiling DTOs.

The current application-facing analysis routes include:

- `POST /api/datasets/{id}/clean`
- `POST /api/datasets/{id}/health-score`; `GET /api/datasets/{id}/health-score/history`
- `POST /api/datasets/{id}/stats/numeric`, `/stats/categorical`, `/stats/correlation`
- `POST /api/datasets/{id}/forecast`, `/insights`, `/inference`, `/chat`
- `GET /api/datasets/{id}/records`, `/versions`
- `POST /api/datasets/{id}/versions/{versionNumber}/restore`
- `POST /api/datasets/{id}/reports`
- `DELETE /api/datasets/{id}`

There is no `/profile`, `/missingness`, or dedicated imputation-run route in the current Spring controller surface.

### Storage, versioning, and integration

- `DatasetStorageService.java` stores CSV files under configured local storage. Upload names are generated UUIDs rather than using the client filename as the storage key. Rows are parsed to JSON records before reaching FastAPI.
- `Dataset` records contain owner, workspace id, original filename, storage path, row/column counts, optional schema JSON and health score. `DatasetVersion` stores a version number, CSV path, operation, JSON operation parameters and JSON diff summary.
- `VersioningService.java` creates a full CSV snapshot after cleaning and can restore a version by writing its records to the dataset's base storage path. It does not maintain a separate current-version pointer. A restore changes the base file; reproducibility therefore needs an explicit immutable input/source identity.
- `DatasetDeletionService` and `DatasetDeletionTransactionService` mark a dataset as deleting, remove the base dataset, version, and report files, then remove the dataset record; failures can be retried. Completed deletion-job identifiers are redacted by migration `V3__redact_completed_dataset_deletion_jobs.sql`. The frontend warns that infrastructure backups may retain copies until expiration.
- Docker Compose uses a named `backend_uploads` volume. The non-production `application.yml` defaults storage to `/tmp/ai-data-analyst/uploads`; `application-prod.yml` requires `STORAGE_LOCAL_PATH`.
- `MlServiceClient.java` is the main Spring-to-FastAPI client. It adds `X-Internal-Key`, has connection/error mapping, and uses a longer timeout for inference. `ml-service/app/main.py` requires a constant-time-checked internal key for `/api/ml/*`; FastAPI has no direct database responsibility for these endpoints.
- Spring validates dataset ownership for dataset routes through `DatasetAccessService`. Inference and forecast reject client-supplied `records` and load data from the authorized storage object. Cleaning, health, statistics, and insights currently forward request-provided records after checking access to the dataset id; the incoming rows are not uniformly replaced by the authorized stored dataset. This contract inconsistency should be resolved for Phase 7 APIs.
- `ReportGenerationService.java` sends records to FastAPI to create PDF/XLSX bytes, saves the artifact, and inserts a report record. This provides downloadable exports, not an imputation-specific comparison/quality report.

### Validation and error handling

- `application.yml` sets multipart limits to 20 MB per file and 25 MB per request (configurable). `UploadController` accepts a filename ending in `.csv`, parses UTF-8 bytes, and validates row widths. No Excel route, MIME/content-type verification, or file signature validation is present. Header name uniqueness and all-header non-emptiness are not comprehensively enforced at upload.
- FastAPI request schemas use Pydantic for several routes, but cleaning/inference errors are translated to HTTP errors and Spring maps ML 4xx responses to their status with a generic `"ML service rejected the request."` detail; connectivity failures map to gateway timeout. Spring upload size overflow is 413.
- The generic map-based Spring API makes field-level request validation and stable response contracts harder than a typed request/response DTO.
- No explicit logging call that logs dataset records was found in the inspected application/ML source. This does not establish that deployment/proxy/exception logs are free of sensitive metadata. Cleaning repair results include actual original/imputed cell values in the API response, and inference validation details can include column names.

### Authentication and authorization boundary

- `SecurityConfig.java` is stateless, permits `/health` and `/api/auth/**`, and requires authentication for other requests. `JwtAuthFilter.java` validates bearer JWTs; roles are attached as authorities, while dataset access is enforced by uploaded-user ownership checks.
- Refresh tokens are rotated/revoked server-side and stored as hashes (`RefreshTokenService.java`/entity). The browser stores access and refresh tokens in `localStorage`, which is an XSS exposure consideration.
- Workspaces and `workspace_members` exist in schema, but current dataset lookup is by `uploaded_by`; the code inspected does not implement workspace-member dataset sharing or role-specific dataset access.
- The internal backend/ML key is required to be at least 32 bytes. It is not a user JWT and should remain server-side.

## 3. FastAPI / ML service

### Exposed routes

`ml-service/app/main.py` registers these routers and protects every `/api/ml/*` route with the internal key:

- Cleaning: `POST /api/ml/cleaning/clean`, `/suggest-types`, `/convert-types`
- Statistics: `POST /api/ml/stats/numeric`, `/categorical`, `/correlation`
- Quality: `POST /api/ml/health/score`
- Inference: `POST /api/ml/inference/pooled`
- Forecasting, insights, chat and report generation routes

There is no profile-specific router and no missingness-only endpoint. The health scorer detects sentinel-like placeholders and computes correlation/time-half missingness signals, but its comments explicitly caution that missingness mechanism cannot be established from observed data alone.

### NFCP-MI implementation and scope

The application implementation is in `ml-service/app/services/imputation_config.py` and is used by `cleaning_service.py` and `multiple_imputation.py`. `make_nfcp_imputer` returns scikit-learn's `IterativeImputer` configured with `BayesianRidge`, posterior sampling, randomized imputation order, and `NFCP_MAX_ITER = 20`; the cleaning path defaults to `NFCP_DEFAULT_IMPUTATIONS = 20`. This is a project configuration around scikit-learn components, not evidence of a separate packaged NFCP library or a general mixed-type chained-equations implementation.

The exposed cleaning route accepts `strategy="multiple"`. In `cleaning_service.py` this workflow:

- Operates feature-aware only on numeric columns, standardizes them, and samples multiple posterior imputations before producing a point-completion.
- Falls back to marginal bootstrap draws if there are not enough usable numeric features or the numeric cell count exceeds the configured cap.
- Preserves/excludes recognized or caller-specified identifier columns; validates optional numeric min/max/integer constraints; rejects all-missing columns and missing date-like columns.
- Applies mode filling to object/category/string/boolean columns and binary numeric columns. This is categorical missing-value handling, but not a fitted categorical imputation model.
- Returns one `cleaned_records` dataset. The route explicitly labels multiple-strategy output `point_fill_only` and says it is not valid for pooled inference.

The `auto` cleaning default uses numeric median and nonnumeric mode (falling back to `"Unknown"` for a column with no mode). `knn` uses numeric KNN and nonnumeric mode. Custom cleaning has per-column mean/median/mode/zero/drop options.

`/inference/pooled` is a distinct workflow: it accepts numeric analysis targets, estimands, proper/improper methods, seed, `m` and sensitivity deltas, rejects missing nonnumeric predictors, and returns pooled results. It has a 20,000-row cap. It is not an endpoint returning a cleaned full dataset for application cleaning.

### Diagnostics and research-only code

- The inference route already returns convergence metadata and observed-versus-imputed descriptive summaries. The latter explicitly warns that repeated draws are descriptive, not independent observations and do not establish imputation accuracy. Optional stability diagnostics are behind `include_stability_diagnostics` and are not an automatic stability claim.
- Cleaning returns bounded repair-log entries (up to 500, with truncation indicator); a predictive draw spread may be present. The UI labels this spread as not calibrated inference.
- `experiments/` contains research/benchmark scripts and artifacts, including Phase 6 materials. These are not FastAPI application routes. The separate `/api/research/v4/summary` serves a static checked summary artifact via `ResearchSummaryService`; it does not run research experiments or profile the current user dataset.
- The implementation map and plan below treat the existing app route/service code as the integration base. They do not promote every ablation, benchmark method, or research script to production functionality.

## 4. Data and security observations

| Area | Observed state | Phase 7 implication |
|---|---|---|
| Dataset storage | Filesystem CSV plus PostgreSQL metadata; UUID upload names; local filesystem path configured per environment | Keep use of authorized storage at gateway boundary; define storage durability/backup and maximum supported data volume |
| Versioning | Cleaning snapshots are CSV files and JSONB metadata; restore overwrites base content | Pin immutable source/version and hash for every imputation run |
| Isolation | Dataset endpoints generally check `uploaded_by`; no workspace sharing implementation found | Apply the same ownership check to all new endpoints before loading rows |
| Temporary data | FastAPI receives JSON records in memory; no ML-side dataset persistence is used by these routes | Bound payload/row/cell counts and avoid temporary raw-dataset files |
| Upload validation | CSV extension and parse/row-width checks; size limit; no XLSX support | Decide whether to retain CSV-only for 7B–7G; do not imply Excel support |
| Sensitive data | No explicit record logging found in inspected services; repair responses can include cell values | Redact data values from logs/errors; restrict repair-log exposure and report/download access |
| Deletion | Deletes base/version/report files then database dataset with retry status; backup copies may persist | Test all new artifacts in deletion; define backup retention and deletion completion semantics |
| Error surfaces | FastAPI validation and Spring status mapping exist; general request maps and some generic messages | Preserve validation details useful to users without echoing raw data or secrets |
| Research separation | Research summary is a static artifact; benchmark code lives under `experiments/` | Production calls must be versioned service APIs, not imports of experiment runners/results |

## 5. Existing functionality classification

### Exists

- React pages/routes for upload, saved dataset selection, overview, cleaning, EDA, forecasts, insights, inference, chat, reports, and research.
- Spring JWT-protected gateway and per-user dataset access checks.
- CSV file storage, dataset metadata, saved cleaning versions, restore, reports, health-score history, and deletion lifecycle.
- FastAPI statistics, health score, cleaning, pooled numeric inference, and other analysis routes.
- Numeric point fill with NFCP-configured iterative multiple imputation; numeric median/KNN; mode-based categorical handling.
- Numeric inference diagnostics and optional pooled-estimate stability diagnostics.

### Partial

- Dataset profiling: browser-derived column type/missing/distinct counts and service-derived numeric/categorical stats are split across implementations.
- Missingness analysis: counts and health-score heuristic signals exist, but there is no dedicated, versioned missingness result contract.
- NFCP integration: accessible through the cleaning strategy, but is a single point-filled cleaning output, takes client-provided records, and has no dedicated run metadata/report contract.
- Quality reporting: health score and generic PDF/XLSX exports exist, but not imputation-specific before/after diagnostics or a reproducibility record.
- Versioning: full snapshots exist, but the base file can change on restore and no source hash/current-version pointer links analytical results to an immutable input.
- Categorical handling: mode fill is implemented; richer method selection/validation is not.

### Missing for the requested Phase 7 workflow

- Authorized server-loaded profiling and missingness APIs with stable typed contracts.
- Explicit method eligibility/selection and categorical policy in a first-class imputation workflow.
- A reproducible imputation run record that pins source version/hash and method/config/software version/seed.
- Durable before/after comparison and imputation-specific quality report.
- Frontend review/approval workflow that distinguishes descriptive diagnostics, point-fill output and inferential output.
- Integrated end-to-end tests across authorization, versioning, ML, report generation and deletion for the new features.

## Audit conclusion

The application has sufficient foundations to start Phase 7B planning and implementation: data ownership checks, a server-side file store, API gateway, ML authentication, existing numeric/categorical summaries and test scaffolding exist. **The application is ready to begin Phase 7B**, provided Phase 7B starts with an API contract decision: analysis must load the stored authorized dataset server-side, profiling definitions and sentinel treatment must be explicit, and the CSV-only/size-bounded scope must be preserved unless separately approved.
