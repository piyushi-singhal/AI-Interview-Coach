# AI Interview Coach — Master Implementation Checklist

> **Last updated:** 2026-10-05 (initial creation)
> **Spec version:** v1.0 (`AI_Interview_Coach_Build_Spec.md`)
> **Status legend:**
> - `[ ]` Not started
> - `[~]` In progress
> - `[?]` Needs verification
> - `[!]` Blocked / requires decision
> - ~~`[x]` Completed and verified~~

---

## Phase 0 — Specification & Architecture

- [~] Analyze project specification (`AI_Interview_Coach_Build_Spec.md`, 3551 lines)
- [~] Cross-reference and validate all specification sections
- [ ] Identify and document all conflicts/ambiguities
- [~] Create `docs/context.md` (project knowledge base)
- [~] Create `docs/checklist.md` (this file)
- [ ] Create `docs/PROGRESS.md`
- [ ] Create `docs/DECISIONS.md`
- [ ] Define architecture understanding and produce initial phase plan
- [ ] Identify items requiring owner decision
- [ ] Confirm readiness to begin Phase 1

---

## Phase 1 — Foundation (Spec §22, Phase 1)

### Repository Scaffold
- [ ] Create repository structure per §6 (all directories, `__init__.py` files)
- [ ] Create `pyproject.toml` (ruff config, mypy config, pytest-asyncio auto mode, `live` marker)
- [ ] Create `requirements.txt` (pinned runtime deps)
- [ ] Create `requirements-dev.txt` (pinned dev deps)
- [ ] Create `.gitignore`
- [ ] Create `.dockerignore`
- [ ] Create `LICENSE` (MIT)

### Core Module
- [ ] Implement `app/core/config.py` (pydantic-settings `Settings`, `model_for(purpose)` → `ModelConfig`)
- [ ] Implement `app/core/enums.py` (all enums from §4.2 — single source of truth)
- [ ] Implement `app/core/errors.py` (`AppError` hierarchy + FastAPI exception handlers for uniform error envelope §10.10)
- [ ] Implement `app/core/logging.py` (structlog JSON config + request-id middleware)
- [ ] Implement `app/core/security.py` (bcrypt hash/verify, JWT create/decode with HS256, PyJWT)
- [ ] Implement `app/core/constants.py` (DISCLAIMER text)
- [ ] Implement `app/core/sanitize.py` (`neutralize_tags()`, `untrusted()` filter)

### Database
- [ ] Implement `app/db/base.py` (DeclarativeBase, naming convention)
- [ ] Implement `app/db/database.py` (async engine/sessionmaker)
- [ ] Implement `app/db/models.py` (all SQLAlchemy models matching §8 DDL — users, sessions, role_profiles, questions, turns, evaluations, reports, prompt_versions, llm_calls, evaluation_runs, evaluation_run_cases)
- [ ] Implement `app/db/repositories.py` (data-access functions grouped by aggregate — no business logic)
- [ ] Configure Alembic (async env, `alembic.ini`)
- [ ] Create `alembic/versions/0001_initial.py` migration (equivalent to §8.3 full DDL)
- [ ] Verify migration applies on clean PostgreSQL 16

### Auth Endpoints
- [ ] Implement `app/api/auth.py` — `POST /auth/register` (name, email, password 8-72 chars → 201 with JWT)
- [ ] Implement `app/api/auth.py` — `POST /auth/login` (email, password → 200 with JWT)
- [ ] Implement `app/api/auth.py` — `GET /auth/me` (→ user info)
- [ ] Implement `app/api/deps.py` — `get_db`, `get_current_user` (JWT decode + user load), `get_settings`

### Session CRUD
- [ ] Implement `app/api/sessions.py` — `POST /sessions` (create session, status=draft, enforce `MAX_SESSIONS_PER_USER_PER_DAY`)
- [ ] Implement `app/api/sessions.py` — `GET /sessions` (list own sessions, pagination, status filter)
- [ ] Implement `app/api/sessions.py` — `GET /sessions/{id}` (includes `open_turn` for resume)
- [ ] Implement `app/api/sessions.py` — `PATCH /sessions/{id}/status` (abandon/complete rules per §10.2)
- [ ] Implement `app/api/sessions.py` — `DELETE /sessions/{id}` (cascade)
- [ ] Implement `DELETE /auth/me` (delete user and all owned data)

### System Endpoints
- [ ] Implement `app/api/system.py` — `GET /health` (DB check, registry status, 503 if down)
- [ ] Implement `app/api/system.py` — `GET /config/public` (stt/tts enabled, limits, defaults, disclaimer)

### Rate Limiting
- [ ] Implement slowapi rate limiting (per-IP + per-user, `/auth/*` stricter at 10/min/IP)

### Prompt Registry (Code + Tests, placeholder prompts)
- [ ] Implement `app/prompts/registry.py` — `PromptSpec` model, loader, validation, DB sync, hash verification
- [ ] Create `app/prompts/versions/active.yaml` (placeholder)
- [ ] Create `app/prompts/versions/prompts.lock.json` (placeholder)
- [ ] Create `app/prompts/versions/CHANGELOG.md`
- [ ] Implement `--write-lock` and `--verify` CLI commands
- [ ] Test registry with test fixture prompts

### Application Wiring
- [ ] Implement `app/main.py` — `create_app()` factory with lifespan startup sequence
- [ ] Configure middleware: request-id, access log, CORS, rate limiting
- [ ] Mount all routers

### Environment Configuration
- [ ] Create `.env.example` (all keys from §7)

### Docker & Infrastructure
- [ ] Create `docker/Dockerfile.api`
- [ ] Create `docker/docker-compose.yml` (db, migrate, api, web services)
- [ ] Create `docker/entrypoint.sh`
- [ ] Create `frontend/Dockerfile` (multi-stage: build + nginx)
- [ ] Create `frontend/nginx.conf` (security headers, `/api/*` proxy, SPA fallback)
- [ ] Create `Makefile` (all targets from §21.4)
- [ ] Create `.github/workflows/ci.yml` skeleton

### Frontend Foundation
- [ ] Initialize Vite + React 18 + TypeScript project in `frontend/`
- [ ] Configure Tailwind CSS with `tailwind.config.ts`
- [ ] Configure `tsconfig.json` (strict mode)
- [ ] Create `frontend/src/types.ts` (mirror backend enums + response models)
- [ ] Create `services/api.ts` (typed API client, bearer token, error envelope parsing)
- [ ] Create `services/auth.ts` (token storage, `useAuth` context)
- [ ] Set up React Router with route guard (redirect to `/login` on 401)
- [ ] Implement AuthPage (login/register with inline validation)
- [ ] Implement DashboardPage (session listing, empty state — charts deferred to Phase 9)
- [ ] Implement NewSessionPage step 1 (setup form only — role, level, type, difficulty, JD, advanced options)
- [ ] Implement Layout, Header, ThemeToggle (light/dark theme)
- [ ] Configure Vite dev server proxy for `/api`

### Phase 1 Tests
- [ ] `test_architecture.py` — dependency rule checks (import scanning)
- [ ] `test_api.py` — auth endpoints (register, login, me, duplicate email, invalid password)
- [ ] `test_api.py` — session CRUD (create, list, get, delete, ownership)
- [ ] `test_security.py` — JWT expiry/tamper, password hashing, rate limit 429
- [ ] Verify `docker compose up` from clean clone works
- [ ] Verify CI pipeline runs and passes

### Phase 1 Definition of Done
- [ ] User can register, log in, create a session in the UI and see it in the dashboard
- [ ] `GET /health` returns OK
- [ ] Migrations apply on empty DB
- [ ] `test_architecture`, `test_api` (auth/session), `test_security` (JWT, rate limit) pass
- [ ] CI green
- [ ] `docs/PROGRESS.md` updated

---

## Phase 2 — Role Analysis (Spec §22, Phase 2)

### LLM Gateway
- [ ] Implement `app/core/llm_gateway.py` — `LLMGateway` class with `generate()` method
- [ ] Implement `OpenAIProvider` adapter (native JSON-schema structured output, temperature fallback)
- [ ] Implement `AnthropicProvider` adapter (forced tool use pattern)
- [ ] Implement `FakeLLMProvider` (scripted + built-in deterministic handlers, `.calls` for assertions)
- [ ] Implement retry logic (tenacity: exponential backoff + jitter, Retry-After honor)
- [ ] Implement bounded repair loop (LLM_MAX_REPAIR_ATTEMPTS)
- [ ] Implement budget guard (per-session + global daily)
- [ ] Implement `llm_calls` audit logging (separate DB session, metadata only)
- [ ] Implement `to_provider_schema()` helper (inlines $defs, provider-specific cleanup)
- [ ] Add `get_gateway`, `get_registry` to `app/api/deps.py`

### Role Analysis
- [ ] Create `app/prompts/planner/role_analysis.v1.yaml` (full prompt from §12.4)
- [ ] Update `versions/active.yaml` + generate lock
- [ ] Implement `app/interview/planner.py::RoleAnalyzer`
- [ ] Implement JD length validation (413 if > MAX_JD_CHARS)
- [ ] Implement JD vs role_only source detection (< 40 non-whitespace chars → role_only)
- [ ] Implement post-processing: weight normalization, skill dedup/lowercase
- [ ] Implement `app/api/sessions.py` — `POST /sessions/{id}/analyze-role`
- [ ] Implement re-analysis (deletes existing questions, resets to draft)

### Frontend
- [ ] Implement NewSessionPage step 2 "Preparing" (sequential calls: create → analyze-role)
- [ ] Show RoleProfile preview (skills chips, competencies with category badges)
- [ ] Show error states with retry buttons

### Phase 2 Tests
- [ ] `test_gateway.py` — retry/backoff on 429/5xx (respx), Retry-After, temperature fallback, fallback provider, schema conversion for both providers, `llm_calls` durability
- [ ] `test_planner.py` — RoleProfile validation, weight normalization, source detection, injected JD resistance
- [ ] `test_prompts.py` — role_analysis prompt validates as PromptSpec, variable matching, untrusted filter

### Phase 2 Definition of Done
- [ ] With Fake: structured RoleProfile generated, validated, persisted
- [ ] With real keys (owner-run): works for JD and role-only
- [ ] Injected-JD test passes
- [ ] Repair-loop and retry tests pass
- [ ] `llm_calls` rows written without content
- [ ] `docs/PROGRESS.md` updated

---

## Phase 3 — Interview Blueprint (Spec §22, Phase 3)

- [ ] Implement `interview/state.py::stage_mix()` function (§14.2)
- [ ] Create `app/prompts/planner/blueprint.v1.yaml` (full prompt from §12.4)
- [ ] Update `versions/active.yaml` + lock
- [ ] Implement `app/interview/planner.py::BlueprintGenerator`
- [ ] Implement all 9 semantic validators (§9.2 — count, sequence, stage mix, warmup, competency coverage, dedup, follow-up, difficulty distribution)
- [ ] Implement deterministic fixer (reorder stages, renumber, clamp follow-ups)
- [ ] Implement `app/api/sessions.py` — `POST /sessions/{id}/blueprint`
- [ ] Implement `BlueprintSummary` response (no question text, no objectives, no expected_evidence)
- [ ] Frontend: NewSessionPage step 2 completion (show BlueprintSummary) + Ready screen

### Phase 3 Tests
- [ ] `test_planner.py` — `stage_mix` properties for all `n ∈ [4,12]` × all interview types + n=8 table
- [ ] `test_planner.py` — each of 9 validator rules rejects a crafted bad blueprint
- [ ] `test_planner.py` — fixer reorders/renumbers correctly
- [ ] `test_planner.py` — unfixable → `blueprint_invalid` (502)
- [ ] `test_planner.py` — summary never leaks question text

### Phase 3 Definition of Done
- [ ] Questions cover competencies in required stage order and counts for all 4 types and n ∈ {4,6,8,12}
- [ ] Invalid blueprints repaired or rejected with `blueprint_invalid`
- [ ] Summary never leaks question text
- [ ] `docs/PROGRESS.md` updated

---

## Phase 4 — Text Interview (Spec §22, Phase 4)

### Interviewer Engine
- [ ] Create `app/prompts/interviewer/interviewer.v1.yaml` (full prompt from §12.5)
- [ ] Update `versions/active.yaml` + lock
- [ ] Implement `app/interview/interviewer.py::InterviewerEngine`
- [ ] Implement post-validators: one question per message, word limits, leak guard regex, no closing question marks
- [ ] Implement `app/interview/context.py` — `InterviewerContext` (frozen dataclass, enforces R4 barrier)
- [ ] Implement `build_interviewer_context()` (history window: last 6 turns, truncated at 1200 chars)

### Conversation Orchestrator
- [ ] Implement `app/interview/state.py::InterviewState` dataclass
- [ ] Implement `app/interview/state.py::decide_next_action()` (pure, deterministic — full decision table from §14.4)
- [ ] Implement `app/interview/orchestrator.py::start_interview()` (§14.6)
- [ ] Implement `app/interview/orchestrator.py::process_answer()` — resumable 3-phase algorithm (§14.5)
- [ ] Implement `app/interview/orchestrator.py::end_interview()` (§14.7)
- [ ] Implement state updates per decision (ADVANCE, FOLLOW_UP probe/redirect/rephrase, CLOSE)
- [ ] Implement temporary `PassThroughEvaluator` (score 3, no follow-ups) — TODO(phase5)

### API Endpoints
- [ ] Implement `app/api/sessions.py` — `POST /sessions/{id}/start` (→ 201 OpenTurnOut)
- [ ] Implement `app/api/interview.py` — `POST /sessions/{id}/turns` (TurnSubmit → next message)
- [ ] Implement `app/api/interview.py` — `GET /sessions/{id}/turns` (transcript, evaluations hidden until completed)
- [ ] Implement idempotent/resumable semantics (D13 — same turn_id with same text resumes; different text → 409)
- [ ] Implement 409 for stale turn_id, 413/422 for input limits

### Frontend
- [ ] Implement InterviewPage (chat UI, text mode only)
- [ ] Implement ChatMessage, ChatTranscript, TypingIndicator components
- [ ] Implement AnswerComposer (textarea, char counter, Ctrl/Cmd+Enter, auto-grow, maxLength)
- [ ] Implement progress bar (Q n/N, stage indicator)
- [ ] Implement "End interview" with confirm dialog
- [ ] Implement resume after page refresh (`GET /sessions/{id}` → `open_turn`)
- [ ] Implement 502 retry UX (keep typed text, show "Retry" button)
- [ ] Implement follow-up badge, opening/closing styling
- [ ] Implement `beforeunload` protection while in interview
- [ ] Implement elapsed timer
- [ ] Save draft to `sessionStorage` under `aic.draft.<turnId>`

### Phase 4 Tests
- [ ] `test_orchestration.py` — `decide_next_action` full decision table (every row from §14.4)
- [ ] `test_orchestration.py` — termination guarantee under adversarial evaluators
- [ ] `test_orchestration.py` — state updates per decision (ADVANCE resets follow_up_count, etc.)
- [ ] `test_orchestration.py` — invariants: one open turn, no gaps in turn_no, follow_up_count reset
- [ ] `test_orchestration.py` — `process_answer` resume after failure at Phase B and Phase C
- [ ] `test_orchestration.py` — duplicate concurrent submissions (asyncio.gather) → exactly one next turn
- [ ] `test_orchestration.py` — 409 on stale turn_id
- [ ] `test_orchestration.py` — early end
- [ ] `test_orchestration.py` — turn cap termination
- [ ] `test_architecture.py` — `InterviewerContext` has no forbidden fields (score, rubric, evidence, evaluation, reason)
- [ ] `test_api.py` — full text interview happy path (register → login → create → analyze → blueprint → start → N turns)

### Phase 4 Definition of Done
- [ ] Candidate completes full multi-turn text interview in browser
- [ ] Page refresh resumes correctly
- [ ] Duplicate/stale submissions handled
- [ ] Termination guarantee test passes
- [ ] One-question and leak-guard validators active
- [ ] No scores visible during interview
- [ ] `docs/PROGRESS.md` updated

---

## Phase 5 — Evaluation (Spec §22, Phase 5)

### Evaluation Engine
- [ ] Create `app/prompts/rubrics/rubric.v1.yaml` (full rubric from §13.1)
- [ ] Implement `app/evaluation/rubric.py` — loader + `rubric_text(category)` function
- [ ] Create `app/prompts/evaluator/evaluator.zero_shot.v1.yaml` (full prompt from §12.7)
- [ ] Update `versions/active.yaml` + lock
- [ ] Implement `app/evaluation/schemas.py` — all Pydantic models (AnswerEvaluation, ReportNarrative, etc.)
- [ ] Implement `app/evaluation/grounding.py` — `normalize()`, `is_grounded()` (exact + fuzzy)
- [ ] Implement `app/evaluation/evaluator.py::EvaluationEngine`
  - [ ] Deterministic pre-check for empty answers (no LLM call)
  - [ ] Build EvaluatorContext (R4: includes rubric, expected_evidence — separate from InterviewerContext)
  - [ ] Grounding check with repair on failure
  - [ ] Score cap at 2 when no quotes survive + `ungrounded_evidence` flag
  - [ ] Persist evaluation
- [ ] Remove `PassThroughEvaluator` from Phase 4

### Report Engine
- [ ] Create `app/prompts/report/report_narrative.v1.yaml` (full prompt from §12.9)
- [ ] Update `versions/active.yaml` + lock
- [ ] Implement `app/evaluation/report.py::ReportEngine`
  - [ ] Deterministic aggregation: final eval per thread → competency scores → category scores → overall (weighted)
  - [ ] Strongest/weakest answer selection (deterministic sort)
  - [ ] LLM narrative generation with validators (repeated gaps, practice question dedup)
  - [ ] Merge + persist/upsert
- [ ] Implement `app/core/constants.py` — DISCLAIMER constant

### API Endpoints
- [ ] Implement `app/api/evaluation.py` — `POST /sessions/{id}/evaluate/{turn_id}` (re-evaluate, phase rules)
- [ ] Implement `app/api/reports.py` — `POST /sessions/{id}/report` (generate/return, §10.8 rules)
- [ ] Implement `app/api/reports.py` — `GET /sessions/{id}/report`

### Frontend
- [ ] Implement ReportPage (all 13 sections per §16.3)
- [ ] Show category radar/bar chart (Recharts)
- [ ] Show competency bars (sorted ascending)
- [ ] Show strongest/weakest answer cards with evidence blockquotes
- [ ] Show repeated gaps, strengths, improvement areas
- [ ] Show action plan checklist (local-only tick state)
- [ ] Show practice questions
- [ ] Show collapsible full transcript with scores
- [ ] Show disclaimer (header caption + footer)
- [ ] Show prompt versions used
- [ ] Implement "Regenerate report" button with confirm
- [ ] Implement "Print/Save as PDF" (CSS print stylesheet)
- [ ] On interview completion: auto-generate report → navigate to report page with loading

### Phase 5 Tests
- [ ] `test_evaluation.py` — grounding: exact quote, whitespace/case drift, fabricated (reject), paraphrase (reject), too short (reject)
- [ ] `test_evaluation.py` — policy: all quotes ungrounded → re-call → cap score at 2 + flag
- [ ] `test_evaluation.py` — empty answer: deterministic eval, NO LLM call
- [ ] `test_evaluation.py` — schema repair loop: invalid JSON → repaired; unrecoverable → 502
- [ ] `test_evaluation.py` — AnswerEvaluation validators (follow_up requires reason+focus, score≥3 requires evidence, etc.)
- [ ] `test_evaluation.py` — aggregation math with hand-computed fixtures (category weights renormalized, partial coverage)
- [ ] `test_evaluation.py` — strongest/weakest selection
- [ ] `test_evaluation.py` — report narrative validators (repeated gaps, practice question dedup)
- [ ] `test_api.py` — full happy path through report generation
- [ ] `test_api.py` — `/evaluate` while in_progress → 403 (unless show_live_feedback)
- [ ] `test_api.py` — no evaluations → 409 on report generation

### Phase 5 Definition of Done
- [ ] Every answer gets structured, validated, grounded evaluation
- [ ] Follow-ups driven by evaluation scores
- [ ] Final report generated with correct numbers (hand-computed fixture tests)
- [ ] Report page renders all sections
- [ ] Disclaimer shown
- [ ] `docs/PROGRESS.md` updated

---

## Phase 6 — Prompt Engineering (Spec §22, Phase 6)

- [ ] Create `app/prompts/evaluator/evaluator.few_shot.v1.yaml` (identical to zero_shot + examples block §12.8)
- [ ] Create `app/prompts/evaluator/fewshot_examples.v1.yaml` (12 examples: 4 categories × 3 quality levels §13.3)
  - [ ] problem_solving examples (strong/5, partial/3, weak-polished/2) — provided in spec
  - [ ] technical examples (strong/5, partial/3, weak-polished/2) — must write
  - [ ] behavioral examples (strong/5, partial/3, weak-polished/2) — must write
  - [ ] communication examples (strong/5, partial/3, weak-polished/2) — must write
- [ ] Verify all 12 examples: evidence is verbatim substring of answer, validates against AnswerEvaluation schema
- [ ] Update `versions/active.yaml` + regenerate lock
- [ ] Implement evaluator variant selection via session config / server default
- [ ] Create `docs/PROMPTS.md` (experiment template, prompt engineering workflow)
- [ ] Create `versions/CHANGELOG.md` entries for all v1 prompts
- [ ] Implement `--write-lock` and `--verify` CLI tooling (if not done in Phase 1)
- [ ] Frontend: advanced option for evaluator variant in NewSessionPage

### Phase 6 Tests
- [ ] `test_prompts.py` — both variants run end to end with FakeLLM
- [ ] `test_prompts.py` — prompt versions recorded in DB on every call/result
- [ ] `test_prompts.py` — lock verification fails if released prompt file edited
- [ ] `test_prompts.py` — zero_shot and few_shot differ ONLY by examples block (diff test)
- [ ] `test_prompts.py` — few-shot examples validate against AnswerEvaluation and evidence is grounded
- [ ] `test_prompts.py` — example answers disjoint from benchmark cases

### Phase 6 Definition of Done
- [ ] Both variants run end to end
- [ ] Prompt versions recorded in DB
- [ ] Lock verification works (fail on edit)
- [ ] Zero-shot vs few-shot differ only by examples block
- [ ] `docs/PROGRESS.md` updated

---

## Phase 7 — Automated Benchmark (Spec §22, Phase 7)

### Datasets
- [ ] Create `evaluation/datasets/evaluator_cases.v1.jsonl` (36 target, min 20 — §17.2 coverage matrix)
- [ ] Create `evaluation/datasets/planner_cases.v1.jsonl` (8 cases — §17.2)
- [ ] Create `evaluation/datasets/followup_cases.v1.jsonl` (12 cases — §17.2)
- [ ] Create `evaluation/datasets/DATASET_CARD.md` (versioning, labeling guide, authorship, honesty)

### Benchmark Harness
- [ ] Implement `evaluation/metrics.py` — all metric functions (§17.3, pure, unit-tested)
- [ ] Implement `evaluation/run_benchmark.py` — CLI entrypoint (§17.4)
- [ ] Implement `evaluation/compare.py` — baseline vs candidate comparison + gating
- [ ] Implement `evaluation/analyze_results.py` — pandas analysis + optional plots
- [ ] Create `evaluation/thresholds.yaml` (§17.5)
- [ ] Implement DB persistence for evaluation_runs / evaluation_run_cases
- [ ] Create `evaluation/results/.gitkeep`

### Judge Prompts
- [ ] Create `app/prompts/judge/followup_relevance.v1.yaml` (§12.10)
- [ ] Create `app/prompts/judge/question_relevance.v1.yaml` (§12.10)
- [ ] Update `versions/active.yaml` + lock

### API & Frontend
- [ ] Implement `app/api/system.py` — `GET /evaluation-runs` (list with metrics)
- [ ] Implement EvaluationPage (table of runs, zero-shot vs few-shot comparison, empty state)

### Documentation
- [ ] Create `docs/EVALUATION.md` skeleton ("No benchmark run recorded yet")

### Phase 7 Tests
- [ ] `test_benchmark_offline.py` — metrics functions on hand-built inputs with known answers
- [ ] `test_benchmark_offline.py` — threshold gating pass/fail behavior
- [ ] `test_benchmark_offline.py` — results-file schema validation
- [ ] `test_benchmark_offline.py` — deterministic exit codes
- [ ] `test_benchmark_offline.py` — `unsupported_claim_rate` with fake that returns fabricated quote
- [ ] Verify `make benchmark ARGS="--suite evaluator --provider fake"` runs end to end

### Phase 7 Definition of Done
- [ ] Benchmark runs end to end with Fake provider and writes results
- [ ] Gating returns correct exit codes
- [ ] Metric functions verified on hand-built inputs
- [ ] First real-LLM baseline run is owner action (§25)
- [ ] `docs/PROGRESS.md` updated

---

## Phase 8 — Voice (Spec §22, Phase 8)

### Frontend Voice Hooks
- [ ] Implement `hooks/useVoiceCapabilities` (detect browser STT/TTS + server capabilities from `/config/public`)
- [ ] Implement `hooks/useSpeechRecognition` (§15.2 — continuous, interim, auto-restart, error mapping)
- [ ] Implement `hooks/useSpeechSynthesis` (§15.4 — chunking, voice selection, autoplay handling)
- [ ] Implement `hooks/useMediaRecorder` (§15.3 — MIME type selection, max recording length, upload)

### Frontend Voice Components
- [ ] Implement VoiceControls (start/stop toggle, Space hold-to-talk optional)
- [ ] Implement RecordingIndicator (animated, elapsed time, auto-stop at 180s)
- [ ] Implement SpeakingIndicator (animated waveform/pulse)
- [ ] Implement review-before-send flow (editable textarea with transcript)
- [ ] Implement voice mode toggle in interview header
- [ ] Implement "Read questions aloud" toggle
- [ ] Implement Mute/Replay controls
- [ ] Implement privacy note near microphone

### Backend Voice
- [ ] Implement `app/voice/stt.py` — `STTProvider` protocol + `OpenAISTT` adapter
- [ ] Implement `app/api/voice.py` — `POST /sessions/{id}/voice/transcribe`
  - [ ] Validate MIME type (415) and size (413) before reading body
  - [ ] Process audio in memory only, never write to disk/DB
  - [ ] 501 when STT_PROVIDER=browser
- [ ] Implement `app/voice/tts.py` — optional server TTS interface (stretch)
- [ ] Per-turn voice metadata storage (input_mode, stt_provider, transcript_confidence, answer_duration_ms)

### Phase 8 Tests
- [ ] `test_voice.py` — STT endpoint validation (415/413/501), fake STTProvider
- [ ] `test_voice.py` — audio never written to disk
- [ ] Frontend: useSpeechRecognition with mocked SpeechRecognition (final/interim assembly, auto-restart cap)
- [ ] Frontend: AnswerComposer limits + keyboard shortcuts

### Phase 8 Definition of Done
- [ ] Same interview completable in voice mode (browser STT/TTS) and switchable mid-session
- [ ] Server-STT fallback works with fake provider in tests
- [ ] Audio never persisted
- [ ] Mic permission/error states handled
- [ ] Hooks tested with mocks
- [ ] README voice section with honest provider labelling
- [ ] `docs/PROGRESS.md` updated

---

## Phase 9 — Analytics (Spec §22, Phase 9)

### SQL Analytics
- [ ] Implement `app/db/analytics.sql.py` — all 7 SQL queries (A–G from §8.6) as named constants
- [ ] Implement `app/api/reports.py` — `GET /analytics/sessions` endpoint

### Seed Data
- [ ] Create `scripts/seed_demo.py` (demo user + 2 completed sessions with reports, using FakeLLMProvider)
- [ ] Verify `make seed` works

### Frontend
- [ ] Implement DashboardPage charts: score-over-time line chart (analytics A), category radar for latest session
- [ ] Implement DashboardPage summary cards (sessions completed, latest score, best/weakest category)
- [ ] Implement HistoryPage (filterable table, sortable columns, select two → compare panel)
- [ ] Implement ReportPage "Compare with previous attempt" section (category deltas)

### Phase 9 Tests
- [ ] `test_sql_analytics.py` — each query A–G against seeded fixtures with hand-computed expected results

### Phase 9 Definition of Done
- [ ] Dashboard shows trends and weakest competencies from seeded + real data
- [ ] Analytics tests pass with hand-computed expectations
- [ ] `docs/PROGRESS.md` updated

---

## Phase 10 — Deployment & Polish (Spec §22, Phase 10)

### Docker & CI Finalization
- [ ] Finalize Docker Compose (production-ready configuration)
- [ ] Finalize CI pipeline (all jobs: backend, frontend, docker build)
- [ ] Add optional manual benchmark workflow (workflow_dispatch)
- [ ] Verify `docker compose up` from clean clone

### Security Hardening
- [ ] Production startup checks: JWT_SECRET length ≥32, not example value, LOG_CONTENT=false, CORS no wildcard
- [ ] HTTP security headers in nginx (all from §19.7)
- [ ] Verify no content in logs (test with marker string)
- [ ] Verify `llm_calls` rows contain no content
- [ ] Verify audio never stored

### End-to-End Testing
- [ ] Create `scripts/smoke_e2e.py` (register → full text interview → report → assert structure)
- [ ] Verify smoke test passes with Fake provider
- [ ] Verify smoke test passes against composed stack

### Documentation
- [ ] Create full README.md (§23 — all sections in order, honesty rules)
- [ ] Create `docs/architecture.md` (all Mermaid diagrams from §5, kept in sync)
- [ ] Update `docs/EVALUATION.md` with methodology (no real results until owner runs benchmark)
- [ ] Finalize `docs/context.md`
- [ ] Finalize `docs/checklist.md`
- [ ] Finalize `docs/PROGRESS.md`
- [ ] Finalize `docs/DECISIONS.md`
- [ ] Create `docs/PROMPTS.md` with experiment template
- [ ] CSS print stylesheet for ReportPage

### Accessibility
- [ ] Semantic HTML, labelled inputs, visible focus rings
- [ ] `aria-live="polite"` on transcript
- [ ] Color contrast ≥ WCAG AA
- [ ] `prefers-reduced-motion` support
- [ ] Chart data available as text tables

### Phase 10 Definition of Done
- [ ] Reproducible from clean clone with README only
- [ ] CI green
- [ ] Smoke test passes against composed stack
- [ ] All §24 checklist boxes checked or marked "owner action"
- [ ] `docs/PROGRESS.md` updated

---

## Phase 11 — Final Verification

### Specification Checklist (§24)
- [ ] Multi-turn interview works end to end
- [ ] Role/JD requirements → structured RoleProfile
- [ ] Question blueprint generated and validated
- [ ] Interviewer/evaluator separate workflows (tests enforce barrier)
- [ ] Zero-shot baseline exists
- [ ] Few-shot evaluator version exists
- [ ] Role prompting implemented
- [ ] Persona shaping implemented
- [ ] Conversation flow/state machine implemented (deterministic, capped)
- [ ] Structured JSON / Pydantic validation works (with repair loop)
- [ ] PostgreSQL persists sessions and evaluations
- [ ] SQL analytics queries exist and tested
- [ ] Automated benchmark dataset exists (20–50 cases, versioned)
- [ ] Prompt regression test/gate exists
- [ ] Voice input works
- [ ] Voice output works
- [ ] Final report works
- [ ] Prompt versions tracked in Git (immutable, locked, changelogged)
- [ ] README includes architecture and evaluation methodology
- [ ] All resume metrics backed by actual results (owner action)

### Additional Specification Checks
- [ ] `docker compose up` works from clean clone; `make test` green; CI green
- [ ] Error envelope used for every error; idempotent/resumable `POST /turns`
- [ ] Evidence grounding implemented and benchmarked
- [ ] No candidate/JD content in logs or `llm_calls`; audio never stored
- [ ] Rate limits, input limits, and global cost guard active
- [ ] Disclaimer shown on report, README, and evaluation page
- [ ] All docs exist and are current

---

## Owner Actions (Cannot Be Done by Agent — §25)

- [ ] Create `.env` from `.env.example` with real API keys and current model IDs
- [ ] Review and correct benchmark labels (all 3 datasets) and 12 few-shot examples; flip `labeled_by` to `"owner"`
- [ ] Run first real benchmarks (evaluator, planner, followup; zero-shot vs few-shot), promote baselines
- [ ] Decide default evaluator variant (D10) based on benchmark results
- [ ] Hand-verify ~10 LLM-judged cases per run
- [ ] Test voice manually in Chrome/Edge and one other browser
- [ ] Deploy, run smoke test, add live URL to README
- [ ] Write resume bullets only from measured numbers
