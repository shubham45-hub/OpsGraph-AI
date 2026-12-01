# OpsGraph AI Phase 13B cloud migration

Phase 13B adds a hosted mode to your Phase 11 FastAPI, React and LangGraph application. The existing SQLite and Ollama mode is still available. A recruiter with a private demo account can select a synthetic incident, watch the investigation, review a recovery plan and approve a simulation. PostgreSQL holds both application data and LangGraph state.

The provider subdomains give you a stable URL across deploys. Availability depends on idle starts, quotas and provider terms.

## 1. Free-tier terms checked on 1 December 2026

| Service | Published terms and limits | How Phase 13B uses it |
| --- | --- | --- |
| Vercel Hobby | Personal, non-commercial use. Vercel describes deployments for financial gain as commercial use and can change the free plan or disable deployments. The plan lists 100 GB of fast data transfer. The proxied request limit is 120 seconds. | Use the static Vite app with a same-origin API rewrite. A personal portfolio may qualify. Confirm your recruiter-facing use with Vercel if eligibility is uncertain, or use the Render Static Site option. [Terms](https://vercel.com/legal/terms#hobby-plan) · [Fair use](https://vercel.com/docs/limits/fair-use-guidelines) · [Plan](https://vercel.com/docs/plans) · [Limits](https://vercel.com/docs/limits) |
| Render Free web service | 512 MB RAM, 0.1 CPU, ephemeral disk and a single instance. The web service sleeps after 15 minutes without inbound traffic and can take about a minute to wake. Free web services share 750 instance-hours per workspace each calendar month. The current Hobby workspace includes 5 GB outbound bandwidth and 500 build minutes per month. Without a payment method usage caps can suspend service or pause builds. Render supports streaming HTTP and publishes a 100-minute web-service response limit. | Run one Uvicorn process with the queue loop inside it. Keep the workspace on Hobby without a payment method for strict zero-cost use. External Neon and model traffic counts toward outbound bandwidth. The app recycles SSE connections at about 25 seconds and can replay them. Outbound SSE heartbeats do not replace inbound requests for free service idle accounting. [Free services](https://render.com/docs/free) · [512 MB resources](https://render.com/articles/from-side-project-to-production-scaling-your-first-app) · [Hobby quotas](https://render.com/docs/new-workspace-plans) · [Bandwidth](https://render.com/docs/outbound-bandwidth) · [SSE](https://render.com/articles/sse-vs-websockets-llm-streaming) |
| Neon Free | The current pricing page lists 100 CU-hours/month, 1 GB of PostgreSQL storage and 5 GB of monthly network transfer per project. Compute scales to zero after five idle minutes. Compute or transfer exhaustion suspends compute until the next period. The storage cap blocks further growth. pgvector is available on Free. | Use the pooled URL for short application transactions. Use a direct URL for checkpoints, session locking and owner operations. Monitor compute, indexes and checkpoint storage. [Pricing](https://neon.com/pricing) · [Pooling](https://neon.com/docs/connect/connection-pooling) · [pgvector](https://neon.com/docs/extensions/pgvector) |
| Gemini Developer API | Google lists free standard text inference for `gemini-3.1-flash-lite` and free standard text embeddings for `gemini-embedding-2`. Under unpaid data terms, Google may use submitted content and generated responses for product improvement, including possible human review. Google requires paid services when offering API clients to users in the EEA, Switzerland or UK. It also sets age and supported-region restrictions. Active RPM, token/minute and request/day quotas depend on your model and project. | Keep `fixture` for broad recruiter access. Enable `gemini` only for an eligible 18+ audience in locations where unpaid client use is permitted, using a project with billing disabled. Check both quotas in AI Studio. The application does not geofence visitors. [Pricing](https://aistudio.google.com/docs/pricing) · [Additional terms](https://aistudio.google.com/docs/terms) · [Rate limits](https://aistudio.google.com/docs/rate-limits) · [Regions](https://aistudio.google.com/docs/available-regions) |
| GitHub Actions | Public repositories can use standard GitHub-hosted runners for free. Private repositories use an included allowance. | Use standard Ubuntu runners without cloud credentials, with a disposable pgvector service for integration tests. [Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions) |

The fixture provider generates repeatable exercise RCA and lexical hash vectors. Recruiters can try pgvector retrieval and the full approval workflow without an external model call. Gemini mode replaces the embeddings and runs hosted structured RCA. A failed inference can fall back to the offline fixture and the report identifies the source. Remediation stays a local simulation in either cloud mode.

## 2. How the implementation works

```mermaid
flowchart LR
    Browser["Recruiter phone or desktop"] -->|"HTTPS and session cookie"| Frontend["React on Vercel or Render Static Site"]
    Frontend -->|"Same-origin /api rewrite"| API["FastAPI on Render"]
    API -->|"Scoped SQL"| DB[("Neon PostgreSQL")]
    API --> Worker["Demand-driven worker in the web process"]
    Worker -->|"Direct session and PostgresSaver"| DB
    Worker -->|"Optional synthetic inference and embeddings"| Gemini["Gemini Developer API"]
    Worker --> Simulation["Human approval and simulated recovery"]
    DB -->|"Durable event rows"| API
    API -->|"SSE or REST cursor replay"| Browser
```

```mermaid
flowchart TD
    Queue --> Detection["Detect and triage"]
    Detection -->|"No recorded failure"| Normal["No incident"]
    Detection --> Evidence["Collect evidence and retrieve runbooks"]
    Evidence --> RCA["Structured RCA"]
    RCA --> Validate["Validate evidence and confidence"]
    Validate -->|"Retry within limit"| RCA
    Validate -->|"Fails validation"| Escalate["Escalate for manual review"]
    Validate -->|"Passes"| Report["Persist report"]
    Report --> Plan["Propose simulation"]
    Plan --> Approval["Save approval interrupt"]
    Approval -->|"Revise"| Plan
    Approval -->|"Reject"| End["End exercise"]
    Approval -->|"Approve current plan"| Action["Apply an allowlisted fixture action"]
    Action --> Verify["Verify simulated recovery"]
    Verify --> Recovered
    Verify --> Rollback["Simulated rollback or escalation"]
```

```mermaid
erDiagram
    USERS ||--o{ SESSIONS : owns
    USERS ||--o| DEMO_WORKSPACES : assigned
    INCIDENTS ||--o{ INCIDENT_HISTORY : has
    INCIDENTS ||--o{ INVESTIGATIONS : has
    INCIDENTS ||--o{ JOBS : queues
    JOBS ||--o{ JOB_EVENTS : emits
    JOBS ||--o{ REMEDIATION_RUNS : seeds
    INVESTIGATIONS ||--o{ REMEDIATION_RUNS : supplies
    REMEDIATION_RUNS ||--o{ REMEDIATION_EVENTS : emits
```

- `ops_auth` stores users, revocable sessions, demo expiry, security audit and the atomic provider budget.
- `ops_main` holds owner data. Each `demo_<uuid>` schema holds one recruiter's incidents, reports, jobs, timelines, simulation records, traces and checkpoints. A signed-in recruiter cannot select a different schema.
- `ops_catalog` contains the bundled corpus. The API's database role can read this schema, while schema provisioning and catalog writes require the owner connection.
- Each workspace has LangGraph's checkpoint metadata, checkpoint, blob and pending-write tables. Investigation and remediation use distinct thread prefixes.

### Walk through one investigation

1. The browser logs in on the frontend origin. The rewrite forwards the request to FastAPI, which verifies an Argon2 password and returns a signed JWT in a Secure, HttpOnly, SameSite cookie on HTTPS. The live session and account role are checked server-side. Mutations require the configured browser origin.
2. The cloud middleware resolves the signed-in account to a workspace. A Python context variable lets the request handlers and thread offloads use that same workspace. The short SQL connection uses transaction-local `search_path` and parameter binding. The old SQLite read/check/write sections use transaction-level advisory locks in cloud mode. The runtime role can access the application schemas, so the isolation boundary depends on correct backend routing and keeping that database credential private.
3. Incident creation accepts a canonical synthetic service and log pair. A job row and the first event are committed together. The worker wakes on startup, sign-in/session checks or successful mutations. A direct PostgreSQL session holds exclusive worker ownership across rolling deployments. When the queue is empty the worker waits without steady polling.
4. LangGraph checks detection and triage, gathers fixture evidence, retrieves fixed runbooks with pgvector and validates structured RCA. The hosted provider reconstructs its payload from fixture constants and canonical citation IDs. Arbitrary logs, reviewer comments, account data and host metrics stay out of Google requests. Request limits are reserved atomically in PostgreSQL before network calls.
5. The investigation uses `PostgresSaver` with synchronous persistence. After a process restart, it reads the existing state and resumes unfinished nodes without a new initial input. A completed checkpoint can be projected to the same report ID derived from the job ID. Two automatic recoveries are allowed. A further interruption is recorded for explicit retry under the existing attempt limit. A crash before checkpoint persistence can repeat a provider call.
6. The remediation graph saves an approval interrupt. The submitted review ID and plan version must match the pending review. The server also binds the internal plan fingerprint. The review decision and its event are written together. The approved action changes simulation fixtures only. Journal events use stable keys so retrying a decision does not append a second action event.
7. Each timeline event has a durable ID. The API accepts the higher of `Last-Event-ID` and the `after_id` query parameter, then emits newer rows. EventSource reconnects with its last ID. A REST timeline fallback fetches missed events if a browser disconnects or a proxy buffers the response. The mobile layout uses a labeled horizontal navigation row, a wrapping header and guided fixture selectors.

### Read the changed files

| Files | What to look for |
| --- | --- |
| `backend/.env.example`, `backend/requirements.txt` | Runtime and owner settings, pinned psycopg and PostgreSQL checkpoint dependencies. |
| `backend/main.py` | Local or cloud lifespan, cloud schema check, scoped middleware, worker wiring and protected hosted metrics. |
| `backend/cloud/__init__.py`, `database.py` | Cloud package, validated workspace names, transactional SQL adapter and direct PostgresSaver connections. In the following rows, cloud filenames refer to this package. |
| `cloud/accounts.py`, `cloud/http.py` | Account-to-workspace lookup, expiry enforcement, session-bound context and wake signals. |
| `cloud/migrate.py`, `cloud/sql/auth.sql`, `workspace.sql`, `catalog.sql` | Owner DDL, grants, schemas, table and index definitions, demo provisioning and cleanup. LangGraph setup runs outside a transaction because it creates indexes concurrently. |
| `cloud/import_sqlite.py` | Explicit source columns, read-only SQLite, dry-run rollback, re-run handling and transactional identity sequence repair. |
| `cloud/fixtures.py`, `cloud/provider.py`, `cloud/catalog.py` | Canonical incident inputs, safe model payloads, fixture fallback, vector seed and ranking with pgvector cosine distance. The three-document corpus uses exact search. |
| `cloud/worker.py` | PostgreSQL advisory ownership, workspace rotation, queue wake and bounded retry after a temporary DB failure. |
| `backend/auth/{dependencies,permissions,router,schemas,store}.py` | Scoped database auth, recruiter approval permission, invite-only cloud sign-in, revocable sessions and SSE connection caps. |
| `backend/database/{connection,incident_repository}.py` | Select SQLite or Postgres, check a demo's incident cap and save cloud report projections idempotently. |
| `backend/graph/{advanced_state,persistent_graph}.py` | Persist analysis provenance and compile the existing graph with the cloud checkpointer. |
| `backend/agents/{monitoring_agent,rag_agent,structured_rca,escalation_agent}.py` | Restrict cloud evidence, retrieve curated knowledge, select a provider and include the provenance and references in reports. |
| `backend/jobs/{job_database,job_repository,investigation_runner,worker}.py` | Postgres queue persistence, active-job guard, crash recovery events, monotonic progress and checkpoint continuation. |
| `backend/services/incident_service.py`, `backend/observability/trace_repository.py` | Idempotent report projection, latest-job checkpoint history and workspace-scoped traces. |
| `backend/remediation/{planner,runner,store,workflow}.py` | Deterministic cloud plan, durable approval graph, existing simulator and paginated timeline queries. |
| `backend/routes/{incident_routes,job_routes,knowledge_routes,remediation_routes}.py`, `backend/streaming/sse.py` | Cloud API guards, canonical fixtures and cursor-based stream/replay endpoints. |
| `frontend/src/api/{client,incidentApi,remediationApi}.js` | Same-origin defaults, cold-start timeout, fixture lookup and timeline replay. |
| `frontend/src/hooks/{useDemoScenarios,useJobStream,useRemediationStream}.js` | Fixture loading, reconnection, cursor replay and event deduplication. |
| `frontend/src/components/auth/ProtectedRoute.jsx`, `frontend/src/components/layout/{Header,Layout,Sidebar}.jsx` | A retry path for startup, mobile navigation and wrapping controls. |
| `frontend/src/pages/{CreateIncident,KnowledgeBase}.jsx`, `frontend/src/components/investigation/RCAReport.jsx` | Fixture selectors, model provenance and visible report evidence. |
| `frontend/src/App.jsx`, `frontend/src/test/CloudDemo.test.jsx` | Lazy-load chart routes, test hosted fixture selection and preserve the local log form. |
| `frontend/vercel.json`, `render.yaml` | Same-origin rewrites and security headers, one free Render API, health path and auto-deploy gate. |
| `.github/workflows/ci.yml`, `backend/tests/test_cloud.py`, `README.md` | CI service, cloud integration checks and entry point for this guide. |


## 3. Prepare Neon, accounts and a rehearsal branch

1. Create a **Neon Free** project for the portfolio. Choose a region near Render and use a dedicated database. If you already have an application database, rehearse on a child branch before changing the production branch.
2. Connect as owner using the Neon SQL Editor and create a least-privilege runtime login. Generate a unique password and store it privately. A role created through SQL does not receive the administrative membership associated with console-created roles. Change `neondb` to your database name if needed. [Neon roles](https://neon.com/docs/manage/roles)

   ```sql
   CREATE ROLE opsgraph_runtime LOGIN PASSWORD '<generated-password>';
   GRANT CONNECT ON DATABASE neondb TO opsgraph_runtime;
   ```

3. Copy the owner's **direct** connection string. For the two runtime strings, use the restricted role, URL-encode its password, and use the console's direct and pooled endpoints. Preserve Neon TLS settings. Use `sslmode=verify-full` and an appropriate libpq trust store where supported. The owner applies DDL and stays out of the Render environment.
4. In PowerShell, start from the repository root. Reuse the current Python environment or create a new one with Python 3.12. Process-local environment values in this example go away when you close the terminal.

   ```powershell
   Set-Location backend
   py -3.12 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt -r requirements-dev.txt

   $env:OPSGRAPH_CLOUD = '1'
   $env:OPSGRAPH_PROVIDER = 'fixture'
   $env:OPSGRAPH_RUNTIME_ROLE = 'opsgraph_runtime'
   $env:MIGRATION_DATABASE_URL = '<owner-direct-DSN>'
   $env:DATABASE_URL = '<runtime-pooled-DSN>'
   $env:DATABASE_DIRECT_URL = '<runtime-direct-DSN>'

   python -m cloud.migrate upgrade
   python -m cloud.catalog
   ```

5. Create the first administrator and an individual recruiter account. If you plan to transfer existing account hashes, do the import first. Skip bootstrap if an existing admin was imported.

   ```powershell
   python -m auth.bootstrap
   python -m cloud.migrate demo recruiter-demo@example.com --days 7
   ```

   Demo passwords are entered at the prompt. Use a different account and password for each recruiter. The application sends no email. Share the website address and access credentials privately. The configured lifetime can be 1–30 days. The app caps the demo at 12 provisioned workspaces and 50 incidents per workspace. When you are ready to delete the data for expired demos, run `python -m cloud.migrate purge-expired` with the owner connection. The command deletes their account, session and workspace data permanently. The main workspace is outside the purge.

## 4. Import historical SQLite records

A public portfolio can start with the bundled fixtures. Import historical records into the owner workspace only if you have approval to store those records on your database project.

1. Stop the Phase 11 backend and copy the `data` directory while SQLite is quiescent. Keep matching WAL and SHM files with their database if present. The SQLite files remain your source backup. Docker Compose mounts your repository's data directory as `/data`.
2. From the backend directory, validate on a rehearsal branch with the owner DSN. The dry run performs inserts and identity changes inside a transaction, then rolls back. It reports source rows and the number that would be inserted per table.

   ```powershell
   python -m cloud.import_sqlite '..\data-backup'
   ```

3. Review the results and apply while the target is disconnected from live traffic.

   ```powershell
   python -m cloud.import_sqlite '..\data-backup' --apply
   ```

   Add `--include-accounts` to each invocation only if moving the approved Argon2 hashes and account audit records. Active login sessions are excluded. Existing keys are retained when they conflict with imported ones. A clean target avoids mixing unrelated IDs and makes counts easier to reconcile.
4. Check row counts for incidents, status history, investigations, audits, jobs, events, remediation and traces. Legacy in-progress jobs become interrupted. An unfinished SQLite remediation, including a pending approval, becomes a failed historical run marked for escalation. Keep the old checkpoint databases available locally for historical access. The PostgreSQL graph begins with clean checkpoints for new runs. The importer makes no hosted AI requests.
5. Local `all-minilm` vectors are tied to the Ollama embedding space. Run the synthetic catalog seed for the provider you selected. The local documents and historical retrieval remain available in Phase 11. The hosted demo uses the bundled corpus.

## 5. Deploy the API and frontend

### Render API

1. Import `render.yaml` through Render Blueprints with your GitHub repository, or create a **Free** Python Web Service with root directory `backend`. Use `python -m pip install -r requirements.txt` to build and the Blueprint's start command. It binds to Render's `PORT` with one worker. Use **After CI Checks Pass** on the production branch. [Python version](https://render.com/docs/python-version) · [Blueprint fields](https://render.com/docs/blueprint-spec) · [CI-gated deployment](https://render.com/docs/deploys)
2. Set the restricted `DATABASE_URL` and `DATABASE_DIRECT_URL`, `OPSGRAPH_CLOUD=1` and `OPSGRAPH_PROVIDER=fixture`. Set `OPSGRAPH_ORIGIN` to the exact production frontend origin, without a trailing slash.
3. Generate a private key with `python -c "import secrets; print(secrets.token_hex(32))"` and set `OPSGRAPH_JWT_KEY` in Render. Leave the owner credential out of Render and out of React. The Blueprint turns off external LangSmith tracing.
4. Confirm that the Render hostname's `/health` returns `{"status":"healthy"}`. This checks the web process. Use sign-in and one investigation to check database and worker behavior. Allow about a minute for a cold API to wake.

### Vercel frontend if eligible

1. Create a Vercel Hobby project from your personal GitHub repository. Set root directory `frontend`, framework Vite, Node 22, build `npm run build` and output `dist`. Use the included `vercel.app` URL and select your production branch.
2. Replace the example hostname in `frontend/vercel.json` with the real Render API hostname. Leave the API rewrite before the SPA rewrite. Leave `VITE_API_BASE_URL` unset so Axios and EventSource share the frontend origin. Set the backend `OPSGRAPH_ORIGIN` to the URL the recruiter will open.
3. Test via the production URL. An authenticated preview needs its own allowed origin and test database. [Vercel external rewrites](https://vercel.com/docs/routing/rewrites#rewrites-to-external-origins)

### Render Static Site fallback

1. Create a free **Static Site**, linked to the same repository. Use root directory `frontend`, build `npm ci && npm run build`, and publish directory `dist`. Set Node 22 or a compatible later LTS.
2. Add a **Rewrite** from `/api/*` to `https://<render-api>.onrender.com/api/*`. Then add the SPA rewrite `/*` to `/index.html`. Use the static site's HTTPS origin for `OPSGRAPH_ORIGIN` on the API. Copy the frontend security headers from `frontend/vercel.json` into the static site's settings.
3. Test sign-in and the event stream through the static site. Both Render services share usage caps. [Static Sites](https://render.com/docs/static-sites) · [Redirects and rewrites](https://render.com/docs/redirects-rewrites)

### Optional Gemini mode

Confirm eligible audience, region, account quotas and zero billing first. Create a Gemini-restricted key in Google AI Studio and keep it in Render and the local terminal only. Set `GEMINI_API_KEY` securely in each, then seed the catalog with the Gemini vectors before changing the API's provider mode. [Gemini keys](https://aistudio.google.com/docs/api-key)

```powershell
$env:OPSGRAPH_PROVIDER = 'gemini'
$env:OPSGRAPH_GEMINI_DAILY_LIMIT = '30'
python -m cloud.catalog
```

Set the same provider and cap in Render. The cap applies per model per Pacific-time day. Google's own request and token limits still apply. A transient embedding failure can leave RAG without references for that run. The catalog retains vectors for both models. It reads only from the active model's vector space. Switch back to fixture mode when broadening the audience.


## 6. Run CI and verify the public URL

### Local and GitHub checks

From `backend`, run `python -m pytest`. The integration tests need a **disposable local** database with pgvector, a local owner allowed to create test databases and a separate restricted test login. They skip when `OPSGRAPH_TEST_ADMIN_URL` and `OPSGRAPH_TEST_RUNTIME_URL` are unset. GitHub configures both automatically. Use a local test container for these URLs.

```powershell
docker run -d --name opsgraph-test-pg -e POSTGRES_PASSWORD=local-test-only -e POSTGRES_DB=opsgraph -p 127.0.0.1:5432:5432 pgvector/pgvector:pg17
docker exec opsgraph-test-pg pg_isready -U postgres -d opsgraph
docker exec opsgraph-test-pg psql -U postgres -d opsgraph -c "CREATE ROLE ops_runtime LOGIN PASSWORD 'local-runtime-only'"
$env:OPSGRAPH_TEST_ADMIN_URL = 'postgresql://postgres:local-test-only@127.0.0.1:5432/opsgraph'
$env:OPSGRAPH_TEST_RUNTIME_URL = 'postgresql://ops_runtime:local-runtime-only@127.0.0.1:5432/opsgraph'
python -m pytest
```

From `frontend`, run `npm ci`, `npm run test:run` and `npm run build`. The route-level dashboard and observability bundles load on demand so login and other routes do not fetch chart code up front.

Open a pull request into the production branch. Require backend, frontend and Docker checks in your repository rules if your plan allows, and merge once those checks pass. Vercel builds the selected production branch through its Git integration. Render waits for GitHub checks on the linked branch. The workflow holds no production secrets and runs no remote migrations. Run `python -m cloud.migrate upgrade` with the owner URL before deploying a future version that requires schema changes. For rollback, redeploy a compatible frontend/API pair. For a populated database, take a reviewed backup or branch before changing the schema.

### Recruiter acceptance checks

| Test | Expected result |
| --- | --- |
| Open the production link on a phone and sign in | The layout fits the phone and names the workspace clearly. The browser receives the Secure, HttpOnly, SameSite session cookie through the proxy. A cold API can be retried from the UI. |
| Run the checkout pool exercise | The timeline progresses, the report identifies the provider and references, and the incident reaches review. |
| Briefly go offline during an investigation | EventSource reconnects from its last ID, or the REST timeline supplies the missing IDs. Network tools should show streamed frames before the connection window expires. |
| Approve a recovery scenario after restarting the web service | The pending review survives. Submitting the same decision twice records one decision and one simulated action. |
| Run the verification or action-failure scenario | The exercise records the simulated rollback or escalation and retains the audit trail. |
| Sign in as another recruiter and reuse the first recruiter's incident, job or review URL | The second account sees its own workspace. Cross-account reads and streams return 404. |
| Reload a deep link and check the connected provider dashboards | The SPA route reloads. Check real Render memory and bandwidth, Neon compute and storage and, if enabled, Gemini's model quotas. |

Useful routes include `GET /api/incidents/demo-scenarios`, `POST /api/incidents`, `POST /api/jobs`, `GET /api/jobs/{id}/events` or `/timeline`, `POST /api/remediations`, `POST /api/remediations/{id}/decisions` and `GET /api/remediations/{id}/events` or `/audit`. Sign-in and logout are under `/api/auth`. Explore the API schema on the local development instance at `/docs`.

### Example request sequence

The browser sends the same origin along with the session cookie. Select `service_name` and `logs` from the scenario response for your incident body. Queue with `{"incident_id":"<id>"}`. Open the job response's `job_id` in its events or timeline route. To start recovery, post `{"job_id":"<id>","scenario":"recoverable"}` to the remediation route. When the returned run reaches `AWAITING_APPROVAL`, post the current `review_id` and `plan_version`, a decision of `approve`, `revise` or `reject`, and a `reason` to the decisions route. The event cursor is an integer tied to the relevant timeline.

### Verification scope

The application suite ran locally against disposable PostgreSQL with pgvector, a restricted runtime role and no Gemini key. A rehearsal using the repository's SQLite data validated 2 incidents, 3 investigations, 7 jobs and 1 remediation run plus their records and rolled back all writes. Account transfer was excluded from that rehearsal. A mobile browser exercised login, incident creation, investigation, approval, simulation and timeline replay after reloading a deep link. The test API ran under a 512 MiB Docker memory limit and 0.1 CPU. Its memory readings were about 108 MiB after startup and 143 MiB after the tested flow. These are local spot readings with fixture inference and a local database. Measure memory and time-to-first-event in Render before sharing the app.

Live Neon connectivity, provider quota and inference, Render cold starts, the Vercel/Render browser proxy and a public URL require account-side setup and the acceptance checks above.
