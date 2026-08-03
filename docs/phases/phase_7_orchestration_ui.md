# Phase 7 — Workflow Orchestration, Progress Streaming, and Product UI

## Goal

Turn the capabilities completed in Phases 0–6 into a workflow-driven product layer.

Phase 7 is **additive**. It does not rewrite parsing, indexing, retrieval,
analysis, or graph services. It orchestrates them behind a small workflow layer
with progress visibility and a minimal UI, so end-to-end usage becomes a
first-class experience.

## Scope

- Workflow orchestration with persistent job lifecycle
- Progress reporting via polling **and** SSE
- Minimal Jinja2 UI with a 7-tab shell, dashboard, and workflow detail page
- Two v1 workflows:
  - `paper_process` : parse -> index -> build_graph -> finalize
  - `analysis`      : dispatch to qa / summarize / summarize-section /
                      explain-persian / generate-code

## Frozen design decisions

| Area                  | Decision                                              |
|-----------------------|-------------------------------------------------------|
| Storage               | SQLite tables via shared SQLAlchemy `Base`            |
| Progress transport    | Polling + SSE (JS uses SSE, falls back to polling)    |
| UI                    | Jinja2 templates + minimal static JS/CSS              |
| Workflows in v1       | `paper_process`, `analysis`                           |
| Background execution  | FastAPI `BackgroundTasks`                             |
| Cancellation          | Not supported in v1                                   |
| UI scope v1           | Dashboard + workflow launch + workflow detail         |
| Result payloads       | Typed `PaperProcessResult` / `AnalysisResult`         |

## New packages
src/scholarmind/orchestration/
init.py
schemas.py
models.py
storage.py
workflows.py
service.py

src/scholarmind/ui/
init.py
routes.py
viewmodels.py
templates/
base.html
index.html
workflow_detail.html
placeholder.html
partials/
tab_nav.html
static/
app.css
app.js

src/scholarmind/api/routers/
workflows.py

text


## New / modified endpoints

### Workflows API

| Method | Path                                | Purpose                                    |
|--------|-------------------------------------|--------------------------------------------|
| POST   | `/workflows/process/{paper_id}`     | Start a paper-process workflow (202)       |
| POST   | `/workflows/analysis`               | Start an analysis workflow (202)           |
| GET    | `/workflows/jobs`                   | List jobs (filters: type, status, limit)   |
| GET    | `/workflows/jobs/{job_id}`          | Get full job state (polling-friendly)      |
| GET    | `/workflows/jobs/{job_id}/events`   | SSE stream of step events + final `done`   |

### UI routes

| Path                              | Purpose                                     |
|-----------------------------------|---------------------------------------------|
| `/ui`                             | Dashboard: KPIs, recent papers, recent jobs |
| `/ui/workflows/{job_id}`          | Workflow detail with live progress          |
| `/ui/search` ... `/ui/settings`   | Placeholder tab pages                       |
| `/ui-static/*`                    | Static CSS and JS                           |

## Data model

Two SQLite tables added under the shared `Base`:

- `workflow_jobs`
  - `id`, `workflow_type`, `paper_id`
  - `status` (queued / running / completed / failed)
  - `current_step`, `progress_percent`
  - `request_json`, `result_json`, `error_message`
  - `started_at`, `updated_at`, `completed_at`, `created_at`
- `workflow_job_events`
  - `id`, `job_id`, `sequence`
  - `step`, `status`, `message`, `timestamp`
  - Cascade delete on job removal

## Workflow behavior

### `paper_process`

Steps: `parse -> index -> build_graph -> finalize`

- Parse and index failures are **fatal** and mark the job as `failed`
  while persisting a partial `PaperProcessResult`.
- Graph build failure is **non-fatal**: the graph step is recorded as
  `failed`, but the overall job completes successfully so the paper is
  still usable for retrieval and analysis.

### `analysis`

Steps: `prepare_retrieval -> retrieve_context -> run_analysis -> finalize`

- Dispatches to one of five underlying analysis operations based on
  `analysis_type`.
- `retrieval_mode` and `analysis_type` are normalized in the request
  schema (uppercase / lowercase respectively) and validated against
  allowed sets.
- `graph_context_used` is recorded in the artifact refs when
  `retrieval_mode` is `GRAPH` or `HYBRID_GRAPH`.

## Progress delivery

- **Polling**: `GET /workflows/jobs/{job_id}` returns the full current state,
  including step history, progress percent, current step, and result.
- **SSE**: `GET /workflows/jobs/{job_id}/events` emits `event: step` frames
  for each new event and a final `event: done` frame when the job reaches
  a terminal state. Uses a lightweight ~500ms tick with a hard iteration
  cap to prevent runaway streams. The UI opens SSE by default and falls
  back to polling on error.

## UI

- 7-tab shell using palette `#EEEDEB`, `#E0CCBE`, `#747264`, `#3C3633`.
- Dashboard shows KPIs (papers, running/completed/failed jobs), a paper
  list with a "Run paper-process" launch button, and a recent-jobs table.
- Workflow detail page renders current status, progress, step log, and
  the typed result payload; JS attaches SSE for live updates and reloads
  the page once the job reaches a terminal state so the server-rendered
  result block appears.
- The other tabs (Search / Upload / Library / Analyze / Compare / Graph /
  Settings) render a shared placeholder page. Their full functionality is
  available today via the existing HTTP API.

## Anti-drift rules preserved

- Additive only. No parsing / indexing / graph / retrieval / analysis
  service was rewritten.
- No heavy infra (no Redis / Celery / RabbitMQ) was introduced.
- No heavy frontend stack (no React / Next.js / Node build) was introduced.
- Local-first, zero-cost by default.
- PowerShell-only developer workflow.

## Tests

- `tests/unit/test_workflow_schemas.py`
- `tests/unit/test_workflow_models.py`
- `tests/unit/test_workflow_storage.py`
- `tests/unit/test_workflow_service.py`
- `tests/unit/test_workflow_execution.py`
- `tests/integration/test_workflow_api.py`
- `tests/integration/test_workflow_sse_api.py`
- `tests/integration/test_ui_flow.py`

## Verification
pytest -q # 338 passed
ruff check . # All checks passed

text

