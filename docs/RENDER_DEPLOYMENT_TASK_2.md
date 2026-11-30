# Render deployment preparation — Task 2

This report prepares separate Render web services for the React/Vite frontend,
Spring Boot backend, and FastAPI ML service. No service was created or deployed.
Database provisioning and durable file storage are intentionally deferred to
Task 3.

## Files inspected

- `docker-compose.yml`, `.env.example`, `.gitignore`
- `frontend/package.json`, `frontend/package-lock.json`,
  `frontend/vite.config.js`, `frontend/Dockerfile`, `frontend/nginx.conf`,
  `frontend/src/api/client.js`
- `backend/pom.xml`, `backend/Dockerfile`,
  `backend/src/main/resources/application.yml`,
  `backend/src/main/resources/application-prod.yml`,
  `backend/src/main/java/com/aidataanalyst/controller/ReadinessController.java`,
  `backend/src/main/java/com/aidataanalyst/service/MlServiceClient.java`,
  `backend/src/main/java/com/aidataanalyst/security/SecurityConfig.java`
- `ml-service/requirements.txt`, `ml-service/requirements.lock`,
  `ml-service/requirements-dev.txt`, `ml-service/Dockerfile`,
  `ml-service/app/main.py`

The worktree already contained extensive unrelated, uncommitted application and
research changes before this task. The existing Compose, app, backend Dockerfile,
and ML Dockerfile were left unchanged.

## Files changed

- Added [render.yaml](../render.yaml), defining three independent Docker web
  services on the Free plan.
- Added [frontend/Dockerfile.render](../frontend/Dockerfile.render), a
  deployment-only frontend image.
- Added [frontend/nginx.render.conf.template](../frontend/nginx.render.conf.template),
  which proxies same-origin `/api/` requests to `BACKEND_URL` and serves `/health`.
- Added this report.

The separate frontend image leaves the existing local frontend Dockerfile and
Compose Nginx configuration untouched. Its Vite bundle continues to use the
existing relative `/api` API base, so no browser CORS configuration is needed.

## Service configuration

The Render Blueprint uses the following per-service image and start commands.
The image-build commands are listed for exact reproduction; their Docker
execution was blocked by the unavailable local daemon.

| Service | Image build command (from repo root) | Start command |
| --- | --- | --- |
| Frontend | `docker build -f frontend/Dockerfile.render -t ai-data-analyst-frontend:render ./frontend` | Nginx image default: `nginx -g 'daemon off;'` |
| Backend | `docker build -f backend/Dockerfile -t ai-data-analyst-backend:render ./backend` | `java -jar app.jar` |
| ML | `docker build -f ml-service/Dockerfile -t ai-data-analyst-ml:render ./ml-service` | Render: `uvicorn app.main:app --host 0.0.0.0 --port 10000`; existing local image default uses port `8000` |

### Frontend

- Render service: `ai-data-analyst-frontend`, Docker, Free.
- Dockerfile/context: `frontend/Dockerfile.render` / `frontend/`.
- Build inside the image: `npm ci && npm run build` in the Node 20 stage.
- Start: Nginx's image entrypoint; it substitutes `BACKEND_URL` into the
  deployment Nginx template and listens on port `10000`.
- Health check: `GET /health` (returns HTTP 200 without calling the backend).
- Required variable: `BACKEND_URL`, set to the backend's public HTTPS
  `onrender.com` URL, without a trailing slash. The proxy maps `/api/...` to
  the same backend `/api/...` path.

### Backend

- Render service: `ai-data-analyst-backend`, Docker, Free.
- Dockerfile/context: `backend/Dockerfile` / `backend/`.
- Build: Dockerfile runs `mvn dependency:go-offline`, then
  `mvn package -DskipTests`.
- Start: Dockerfile runs `java -jar app.jar`; the production profile binds
  Spring to Render's `PORT` (default `10000`).
- Health check: `GET /health`; it executes `SELECT 1`, so it will fail until a
  reachable, schema-compatible database is configured.
- Required variables:
  - `SPRING_PROFILES_ACTIVE=prod`
  - `SPRING_DATASOURCE_URL`, `SPRING_DATASOURCE_USERNAME`,
    `SPRING_DATASOURCE_PASSWORD` — database provisioning is deferred.
  - `ML_SERVICE_BASE_URL` — configurable base URL for FastAPI, with no trailing
    slash; on Free services use the ML service's public HTTPS URL.
  - `JWT_SECRET` — at least 32 bytes.
  - `INTERNAL_API_KEY` — at least 32 bytes and identical to the ML service's
    value.
  - `STORAGE_LOCAL_PATH` — configured in the Blueprint as
    `/tmp/ai-data-analyst/uploads`; this is ephemeral, not durable storage.
- `CHAT_ENABLED=false` is set until its optional LLM and database dependencies
  are configured.

### ML service

- Render service: `ai-data-analyst-ml`, Docker, Free.
- Dockerfile/context: `ml-service/Dockerfile` / `ml-service/`; the image installs
  the existing hash-pinned `requirements.lock`.
- Build: Docker build using that Dockerfile.
- Start on Render: `uvicorn app.main:app --host 0.0.0.0 --port 10000`
  (Blueprint `dockerCommand`; the existing Dockerfile's local command remains
  on port `8000`).
- Health check: `GET /`, the existing unauthenticated FastAPI root health
  endpoint.
- Required variable: `INTERNAL_API_KEY`, same value as the backend's key.
- Optional LLM variables, only if LLM/chat functionality is intentionally
  enabled: `LLM_PROVIDER`, `OPENAI_API_KEY`, `OPENAI_EMBED_MODEL`,
  `OPENAI_CHAT_MODEL`, `OLLAMA_BASE_URL`, `OLLAMA_EMBED_MODEL`, and
  `OLLAMA_GENERATE_MODEL`. Ollama must be reachable from Render; a local
  `localhost` Ollama URL will not work there.
- Optional RAG database variables used by the ML service:
  `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, and
  `POSTGRES_PASSWORD`. They are not configured because database setup is
  deferred.

## Validation

Validation performed:

- Frontend: `cd frontend && npm test` — **24 passed, 0 failed**.
- Frontend build: `cd frontend && npm run build` — **passed**. Vite emitted its
  chunk-size warning for a minified JavaScript chunk over 500 kB.
- Backend tests: `mvn -f backend/pom.xml test` — **not fully passed**; nine
  PostgreSQL/Testcontainers integration cases errored because the Docker
  daemon was unavailable. The output also states the tests require Docker or
  externally supplied `DELETION_TEST_*` database settings.
- Backend follow-up: `mvn -q -f backend/pom.xml
  -Dtest='!DatasetDeletionPostgresIntegrationTest' test` — **passed**;
  `mvn -q -f backend/pom.xml -DskipTests package` — **passed**.
- ML service: `python3 -m pytest -q` — **394 passed, 1 skipped, 68 subtests
  passed** (113 warnings).
- Render Blueprint: Ruby YAML parser accepted `render.yaml`; a check confirmed
  three service definitions and a health-check path on each.
- Frontend proxy template: `envsubst '${BACKEND_URL}'` substituted the backend
  URL while preserving Nginx variables such as `$host`.
- Health-check paths were matched to the application routes: frontend's
  template defines `/health`, backend's permitted `/health` runs `SELECT 1`,
  and ML's `/` returns its existing root status response. No live container
  health request was possible; backend readiness also requires the unconfigured
  database.
- Docker: CLI version 29.7.2 was present, but `docker build` for each of the
  three images could not run because the daemon socket
  (`/var/run/docker.sock`) was unavailable. **No Docker image build is claimed
  as successful.** A Render-specific schema validator or deploy was not run.

## Remaining blockers and Free-tier constraints

- **Database:** the production backend requires PostgreSQL connection variables,
  performs a database query on `/health`, and validates the expected schema.
  No production database is provisioned or configured by this task.
- **Uploaded files:** backend storage is configured to a local temporary path.
  Render Free services have ephemeral filesystems and do not support persistent
  disks. Uploads and generated local files can be lost on restart, deploy, or
  spin-down.
- **Free service networking:** Render Free web services cannot receive private
  network traffic. Configure the frontend's `BACKEND_URL` and backend's
  `ML_SERVICE_BASE_URL` with the corresponding public HTTPS service URLs.
  The ML service's `/api/ml/...` routes require the shared internal API key.
- **Sleeping/cold starts:** Free web services spin down after 15 minutes without
  inbound traffic and can take about a minute to start on the next request.
  A backend request can also incur the ML service's cold start; the user-facing
  call may time out. Service restarts may happen at any time.
- **Memory/compute:** each Free web service has 512 MB RAM and 0.1 CPU. Pandas,
  SciPy, scikit-learn, and statsmodels workloads can exceed the ML service's
  memory/compute budget on larger inputs; no representative production load
  test was run.
- **Free instance hours:** Free web services share the workspace's 750 monthly
  instance hours. Multiple services can consume that allowance while active.
- **Free Postgres caveat:** if a Free Render Postgres is selected in Task 3, it
  has 1 GB storage, no backups, and expires after 30 days unless upgraded.
- These constraints mean the Free-tier configuration is for initial evaluation,
  not a production-ready persistent deployment.

## Render dashboard setup (when explicitly ready to deploy)

1. Connect the repository in Render and select **New → Blueprint Instance**;
   review `render.yaml` and the selected region/branch before creating services.
2. Set all Blueprint `sync: false` variables in the Dashboard. Generate distinct
   random values for `JWT_SECRET` and the shared `INTERNAL_API_KEY`, each at
   least 32 bytes; enter the *same* internal key on backend and ML services.
   Never commit these values.
3. Configure the database variables only after the separate Task 3 database
   decision. Confirm migrations/schema compatibility before relying on backend
   readiness.
4. After the ML service has a public URL, set backend
   `ML_SERVICE_BASE_URL=https://<ml-service>.onrender.com`. After the backend
   has a public URL, set frontend
   `BACKEND_URL=https://<backend-service>.onrender.com`.
5. Confirm the service settings remain on the Free plan; check backend
   `/health`, ML `/`, and frontend `/health` in their Render URLs. Do not treat
   a passing backend health check as possible before database configuration.
   Keep the frontend and ML listener on port `10000`; backend uses Render's
   default `PORT=10000`.
6. Do not configure persistent-disk or database provisioning as part of this
   task.

## Render references

- [Blueprint YAML reference](https://render.com/docs/blueprint-spec)
- [Free service limitations](https://render.com/docs/free)
- [Web service port binding](https://render.com/docs/web-services#port-binding)
