# AI Interview Coach — Project Context

> **Last updated:** 2026-10-05 (initial creation — no code written yet)
> **Specification version:** v1.0 (`AI_Interview_Coach_Build_Spec.md`)
> **Status:** Pre-implementation — architecture analysis complete

---

## 1. Project Overview

**AI Interview Coach** is an AI-powered interview *simulation* platform. It is intentionally **not** "a chatbot with a system prompt" — it is a **conversational workflow** with explicit state, structured outputs, separation of concerns, and measurement.

The system allows a candidate to:
1. Choose a target role (optionally paste a job description)
2. Have the system generate a structured interview plan tailored to that role
3. Conduct a multi-turn mock interview (text or voice)
4. Receive evidence-based evaluation of every answer
5. Get a comprehensive feedback report with scores, strengths, weaknesses, and action items
6. Track improvement across multiple attempts

**Portfolio positioning:** This is a final-year CS student project targeting LLM/prompt-engineering/conversational-AI/voice-AI roles. Every resume claim must be technically true in the code and backed by measured results.

---

## 2. Problem Being Solved

Traditional interview preparation lacks structured, measurable feedback. This project solves:
- **Unstructured practice:** Replaces ad-hoc practice with a deterministic interview workflow covering warm-up → core → scenario → behavioral stages
- **Subjective feedback:** Replaces subjective impressions with rubric-based, evidence-grounded evaluation
- **No measurement:** Provides automated benchmark harness to measure prompt quality and system consistency
- **No tracking:** Persists all sessions in PostgreSQL with SQL analytics for cross-attempt comparison
- **Accessibility:** Supports both text and voice interaction modes

---

## 3. Overall System Architecture

### Layered Architecture (Strict Dependency Rule)

```
api/ (routers, request/response models, auth deps)
  → services (interview/, evaluation/, voice/)
    → core/ (config, llm_gateway, logging, enums)
    → db/ (models, repositories)
      → prompts/ (YAML registry)
        → PostgreSQL
```

**Dependency rule:** `api → services → (core, db)`. `core` and `db` MUST NOT import from `api` or `services`. `services/evaluation` MUST NOT import from `services/interview/interviewer.py` and vice-versa (enforces R4 — the information barrier between interviewer and evaluator).

### Key Architectural Decisions

| Decision | Rationale |
|----------|-----------|
| Interviewer ≠ Evaluator (R4) | Separate prompts, separate code paths. Interviewer never sees scores/rubric. Evaluator never writes candidate-facing text. |
| LLM never controls workflow (R5) | Stage transitions, follow-up limits, termination are deterministic Python. LLM only generates content. |
| Structured outputs everywhere (R6) | JSON schema + Pydantic validation + bounded repair loop. Schema validity is a measured metric. |
| Evidence = verbatim quotes (D7) | Deterministic grounding check validates every quote. Ungrounded quotes are dropped and counted. |
| Voice is an I/O layer only | The orchestrator receives text and returns text. No audio or speech metadata enters prompts. |
| No agent frameworks (non-goal) | No LangChain/LlamaIndex. Direct provider calls through the project's own thin LLM Gateway. |

---

## 4. End-to-End Data Flow

### Session Setup Flow
```
User fills role/level/type/difficulty/optional JD
  → POST /sessions (creates session, status=draft)
  → POST /sessions/{id}/analyze-role
    → RoleAnalyzer → LLM Gateway → RoleProfileLLM (validated by Pydantic)
    → Post-process: normalize weights, dedupe skills
    → Persist to role_profiles table
  → POST /sessions/{id}/blueprint
    → BlueprintGenerator → LLM Gateway → InterviewBlueprintLLM
    → Validate: stage mix, competency coverage, difficulty distribution, etc.
    → Deterministic fixer for benign issues
    → Persist to questions table, session status → ready
  → POST /sessions/{id}/start
    → Generate opening message (LLM)
    → Insert turn 1, session status → in_progress
```

### Core Interview Loop (per answer)
```
Candidate submits answer (text or reviewed voice transcript)
  → POST /sessions/{id}/turns (TurnSubmit)
  Phase A (TX1): Persist answer (durable before any LLM call)
  Phase B: Evaluate
    → EvaluationEngine.evaluate() → LLM Gateway → AnswerEvaluation
    → Grounding check on evidence quotes
    → Persist evaluation (TX2)
  Phase C: Decide + Generate next turn
    → decide_next_action() (pure deterministic Python)
    → InterviewerEngine.generate_message() → LLM Gateway → InterviewerMessage
    → Persist next turn + update session state (TX3)
  → Return next interviewer message to client
```

### Report Generation Flow
```
Session completed/abandoned with ≥1 evaluation
  → Load final evaluation per question thread (latest eval, cumulative D5)
  → Deterministic aggregation: competency scores, category scores, overall (weighted)
  → Select strongest 2 / weakest 2 answers (deterministic sort)
  → LLM: generate narrative (strengths, gaps, action plan, practice questions)
  → Validate ReportNarrative with Pydantic
  → Merge narrative + computed numbers into FinalReport
  → Persist/upsert to reports table
```

---

## 5. Technology Stack

### 5.1 Python ≥ 3.12 & Dependency Management (pyproject.toml + uv)

- **What it is:** The primary backend programming language and tooling.
- **Dependency & Environment Management:** Managed via `pyproject.toml` (single source of truth for project metadata, dependencies, scripts, and tool configuration) and `uv` (Astral's high-performance package manager) with `uv.lock`.
- **Lockfile & Reproducibility:** `uv.lock` guarantees bit-for-bit reproducible installs. If `requirements.txt` is required for specific tooling or container builds, it is generated directly from `pyproject.toml` via `uv pip compile` / `uv export` and never edited by hand. Poetry is explicitly not used (ADR-019).
- **Where it is used:** All backend code, virtual environments, CI/CD, scripts, and local development.
- **Files involved:** `pyproject.toml`, `uv.lock`, all files under `app/`, `tests/`, `evaluation/`, `scripts/`
- **Dependencies:** Everything in the backend depends on Python and the uv environment.
- **What would break if removed:** The entire backend execution and dependency lifecycle.


### 5.2 FastAPI (API Framework)

- **What it is:** Async Python web framework with automatic OpenAPI docs
- **Why it is used:** Native async support (LLM calls are I/O-bound), built-in Pydantic validation, automatic API documentation at `/docs`
- **Where it is used:** `app/main.py` (app factory), `app/api/*.py` (all route handlers)
- **How it connects:** Routes → Services → Core/DB. FastAPI dependencies handle auth, DB sessions, and gateway injection.
- **Inputs:** HTTP requests from the React frontend (via nginx reverse proxy stripping `/api` prefix)
- **Outputs:** JSON responses conforming to the schemas in §9.3 and the error envelope in §10.10
- **What would break if removed:** All API endpoints, middleware (CORS, request-id, rate limiting), dependency injection

### 5.3 SQLAlchemy 2.0 (async) + asyncpg (ORM / DB Access)

- **What it is:** Async ORM for Python with PostgreSQL async driver
- **Why it is used:** Typed `Mapped[]` declarative models, async support for non-blocking DB access during concurrent interviews, JSONB support
- **Where it is used:** `app/db/models.py` (model definitions), `app/db/repositories.py` (data access functions), `app/db/database.py` (engine/session factory)
- **How it connects:** Services call repositories → repositories use AsyncSession → asyncpg talks to PostgreSQL
- **Important rules:**
  - No lazy loading in async code (use explicit `selectinload`)
  - Repositories contain NO business logic
  - Row locking with `SELECT ... FOR UPDATE` for orchestrator state mutations
  - Multiple explicit transactions per turn-processing flow (answer durable before LLM calls)
- **What would break if removed:** All data persistence, session management, analytics

### 5.4 PostgreSQL 16 (Database)

- **What it is:** Relational database with advanced features
- **Why it is used:** JSONB for semi-structured data (competencies, evidence, config), `percentile_cont` for latency metrics, window functions for score trends, partial unique indexes for invariant enforcement (one open turn per session)
- **Where it is used:** All persistent storage — 10 tables (users, sessions, role_profiles, questions, turns, evaluations, reports, prompt_versions, llm_calls, evaluation_runs, evaluation_run_cases)
- **Key design decisions:**
  - UUIDs as primary keys (except `prompt_versions` uses `bigserial`)
  - Enums stored as `text` with `CHECK` constraints (not native PG enums) for simpler migrations
  - Alembic is the ONLY way schemas change
  - Cascade deletes from users to all owned data
- **Analytics queries:** 7 named SQL queries (A–G) in `app/db/analytics.sql.py` covering score trends, category averages, weakest competencies, repeated gaps, follow-up rates, LLM latency percentiles, and prompt-variant comparison

### 5.5 Alembic (Database Migrations)

- **What it is:** Database migration tool for SQLAlchemy
- **Why it is used:** Safe, versioned schema evolution. No `create_all()` in production code.
- **Where it is used:** `alembic/` directory, async migration environment
- **How it connects:** Run as a one-shot container (`migrate` service) before the API starts
- **Files involved:** `alembic/env.py`, `alembic/versions/0001_initial.py`, `alembic.ini`

### 5.6 Pydantic v2 + pydantic-settings (Validation / Settings)

- **What it is:** Data validation library and settings management
- **Why it is used:** Validates ALL LLM outputs (schema validity is a measured metric), validates API requests/responses, manages configuration from env vars
- **Where it is used:**
  - `app/core/config.py` — Settings class reads all env vars, exposes `model_for(purpose)` helper
  - `app/evaluation/schemas.py` — All LLM output models (`RoleProfileLLM`, `InterviewBlueprintLLM`, `InterviewerMessage`, `AnswerEvaluation`, `ReportNarrative`, `JudgeVerdict`)
  - `app/api/*.py` — Request/response models
- **Critical rule:** All LLM output models extend `StrictModel(extra="forbid")` — unexpected fields cause validation errors, triggering the repair loop
- **What would break if removed:** Schema validation, settings loading, LLM output verification, API input validation

### 5.7 OpenAI SDK (async) — LLM Provider

- **What it is:** Python SDK for the OpenAI API
- **Why it is used:** Default LLM provider for all purposes (role analysis, blueprint, interviewer, evaluator, report, judge). Also used for server-side STT fallback.
- **Where it is used:** ONLY in `app/core/llm_gateway.py` (the OpenAIProvider adapter). No other module may import `openai`.
- **How it connects:** LLM Gateway → OpenAI SDK → OpenAI API
- **Structured output:** Uses native JSON-schema structured output (`response_format` with `json_schema`) when compatible; falls back to JSON mode + repair loop
- **Important:** Model IDs are configuration (env vars), NEVER hard-coded. SDK internal retries disabled (`max_retries=0`) — the gateway owns retries.

### 5.8 Anthropic SDK (async) — LLM Provider (Alternative)

- **What it is:** Python SDK for the Anthropic API
- **Why it is used:** Alternative/benchmark provider for comparison experiments
- **Where it is used:** ONLY in `app/core/llm_gateway.py` (the AnthropicProvider adapter)
- **Structured output:** Forced tool use pattern — defines one tool (`emit_result`) whose `input_schema` is the Pydantic model's JSON schema, forces tool choice, reads the `tool_use` block's input

### 5.9 FakeLLMProvider (Testing)

- **What it is:** Deterministic, offline LLM provider for testing
- **Why it is used:** R2 — unit tests must NEVER call a real LLM API. Also used by `make seed` for demo data.
- **Where it is used:** All unit/API tests, benchmark offline tests, seed script
- **How it works:**
  - Accepts optional script: `{prompt_name: [responses]}` consumed in order (can inject invalid JSON, schema violations, exceptions)
  - Falls back to built-in deterministic handlers keyed on `prompt.name` that read `prompt.variables`
  - Exposes `.calls` list for test assertions

### 5.10 React 18 + TypeScript (Frontend Framework)

- **What it is:** SPA framework with strict TypeScript
- **Why it is used:** Decision D1 — Web Speech API (STT/TTS) is a browser API; Streamlit cannot use it. A real SPA demonstrates proper client/API separation.
- **Where it is used:** `frontend/src/` — all UI pages and components
- **How it communicates with backend:** One typed API client (`services/api.ts`) → HTTP requests to `/api/*` → nginx reverse proxy → FastAPI
- **State management:**
  - Server state: TanStack Query
  - Client state: React context + hooks (no Redux)
- **Pages:** AuthPage, DashboardPage, NewSessionPage (3-step wizard), InterviewPage (chat UI), ReportPage, HistoryPage, EvaluationPage, NotFoundPage

### 5.11 Vite (Build Tool)

- **What it is:** Modern frontend build tool
- **Why it is used:** Fast dev server with HMR, efficient production builds
- **Where it is used:** `frontend/vite.config.ts`
- **Dev proxy:** `server.proxy['/api'] = { target: 'http://localhost:8000', rewrite: p => p.replace(/^\/api/, '') }`

### 5.12 Tailwind CSS (Styling)

- **What it is:** Utility-first CSS framework
- **Why it is used:** Rapid UI development with `dark:` classes for theme support
- **Where it is used:** All frontend components
- **Theme:** Light and dark theme (follows OS preference, manual toggle in header)

### 5.13 TanStack Query (Server State)

- **What it is:** React data-fetching/caching library
- **Why it is used:** Handles loading/error/stale states for server data, mutation support with retry semantics
- **Where it is used:** `hooks/useInterview`, all data-fetching hooks
- **Query keys:** `['session', id]`, `['turns', id]`, `['report', id]`, `['analytics']`, `['sessions', filters]`

### 5.14 Recharts (Charts)

- **What it is:** React charting library
- **Why it is used:** Score-over-time line charts, category radar/bar charts on dashboard and report pages
- **Where it is used:** DashboardPage (score trend), ReportPage (category breakdown, competency bars)

### 5.15 Browser Web Speech API (Voice — Primary)

- **What it is:** Browser-native APIs for speech recognition and synthesis
- **Why it is used:** Decision D8 — free + low latency by default. Honest, documentable provider labelling.
- **Where it is used:**
  - **STT (input):** `SpeechRecognition` / `webkitSpeechRecognition` in `hooks/useSpeechRecognition`
  - **TTS (output):** `speechSynthesis` in `hooks/useSpeechSynthesis`
- **How it connects:** Browser STT → transcript text → editable review box → user confirms → `POST /turns` with `input_mode=voice`, `stt_provider=browser`
- **What happens if not supported:** Falls back to MediaRecorder + server-side STT (if configured). If neither available, voice toggle disabled with tooltip; text mode always works.
- **Important privacy note:** Browser speech recognition may send audio to the browser vendor's speech service (must be disclosed in README and UI).

### 5.16 MediaRecorder + Server STT (Voice — Fallback)

- **What it is:** Browser recording API + server-side transcription via OpenAI
- **Why it is used:** Fallback when browser SpeechRecognition is unavailable
- **Where it is used:** `hooks/useMediaRecorder` → `POST /sessions/{id}/voice/transcribe` → `voice/stt.py` → OpenAI speech-to-text
- **Audio handling:** Processed in memory only, NEVER stored to disk or DB, never logged. `STORE_AUDIO=false` by default and the code path for storing audio MUST NOT exist in v1.

### 5.17 Jinja2 (Prompt Templating)

- **What it is:** Template engine for rendering prompt templates
- **Why it is used:** Prompt templates in YAML files use Jinja2 variables for dynamic content
- **Where it is used:** `app/prompts/registry.py` — renders templates with `StrictUndefined` (missing variables raise errors)
- **Custom filters:**
  - `untrusted(tag)` — wraps text in delimiter tags after neutralizing injection attempts
  - `bullets` — formats list items with `- ` prefix
  - `tojson` — compact JSON serialization
- **Critical rule:** All untrusted strings (JD, candidate answers) MUST pass through `untrusted()`

### 5.18 RapidFuzz (Evidence Grounding)

- **What it is:** Fast fuzzy string matching library
- **Why it is used:** Decision D7 — validates that evaluator evidence quotes actually appear in candidate answers
- **Where it is used:** `app/evaluation/grounding.py`
- **Algorithm:** Exact substring match first → fuzzy `partial_ratio` ≥ threshold (90 default) for punctuation/whitespace tolerance
- **What would break if removed:** Evidence grounding check, the `unsupported_claim_rate` metric, score capping for ungrounded evidence

### 5.19 structlog (Logging)

- **What it is:** Structured JSON logging library
- **Why it is used:** Machine-readable logs with consistent fields (request_id, user_id, session_id)
- **Where it is used:** `app/core/logging.py` + all backend modules
- **Critical rule (R8):** NEVER log candidate answers, JD text, transcripts, prompts, model outputs, audio, passwords, tokens, or API keys. Log metadata only. `LOG_CONTENT=true` is dev-only and forbidden in production.

### 5.20 Docker + Docker Compose (Infrastructure)

- **What it is:** Container runtime and orchestration
- **Why it is used:** Reproducible deployment — one command (`docker compose up`)
- **Services:**
  - `db` — PostgreSQL 16 with health check
  - `migrate` — One-shot Alembic migration (must finish before API starts)
  - `api` — Uvicorn + FastAPI
  - `web` — nginx serving static SPA + reverse proxy `/api/*` → `:8000`
- **Files:** `docker/Dockerfile.api`, `docker/docker-compose.yml`, `frontend/Dockerfile`, `frontend/nginx.conf`

### 5.21 pytest + pytest-asyncio (Testing)

- **What it is:** Python testing framework with async support
- **Why it is used:** Unit, integration, and API tests. Uses real PostgreSQL (not SQLite — JSONB, partial unique indexes, window functions are part of the design).
- **Where it is used:** `app/tests/` — all test files
- **Coverage target:** ≥80% line coverage on `app/core`, `app/interview`, `app/evaluation`; critical pure logic ≥95%
- **Markers:** `@pytest.mark.live` for tests requiring real LLM API calls (excluded by default)

---

## 6. Frontend Architecture

### Route Structure
| Route | Page | Auth | Purpose |
|-------|------|------|---------|
| `/login`, `/register` | AuthPage | public | Email/password authentication |
| `/` | DashboardPage | required | Summary cards, score trends, recent sessions |
| `/new` | NewSessionPage | required | 3-step wizard: Setup → Preparing → Ready |
| `/interview/:sessionId` | InterviewPage | required | Chat-based interview UI with voice support |
| `/report/:sessionId` | ReportPage | required | Comprehensive feedback with charts and evidence |
| `/history` | HistoryPage | required | Session list with filtering and comparison |
| `/evaluation` | EvaluationPage | required | Read-only benchmark metrics view |

### State Management
- **Server state:** TanStack Query with typed query keys
- **Client/UI state:** React context + hooks (no Redux/global store)
- **Draft persistence:** `sessionStorage` under `aic.draft.<turnId>` — restored on reload, cleared after send
- **Auth token:** `localStorage` under `aic.token` (XSS trade-off documented in README)

### Key Frontend Components
`ChatMessage`, `ChatTranscript`, `AnswerComposer`, `VoiceControls`, `RecordingIndicator`, `SpeakingIndicator`, `CategoryRadar`, `CompetencyBars`, `EvidenceQuote`, `ScoreBadge`, `TrendChart`, `CompareTable`, `ConfirmDialog`, `Toast`, `ErrorBanner`, `Skeleton`, `DisclaimerNote`, etc.

---

## 7. Backend Architecture

### Module Responsibilities

| Module | Responsibility |
|--------|---------------|
| `app/main.py` | App factory, routers, middleware, lifespan (loads prompt registry) |
| `app/api/deps.py` | Dependency injection: get_db, get_current_user, get_gateway, get_registry |
| `app/api/auth.py` | Register, login, me endpoints |
| `app/api/sessions.py` | Session CRUD, analyze-role, blueprint, start, status |
| `app/api/interview.py` | POST/GET turns |
| `app/api/evaluation.py` | POST evaluate (re-evaluate completed answers) |
| `app/api/voice.py` | Server-side STT fallback |
| `app/api/reports.py` | Report generation and analytics |
| `app/api/system.py` | Health, public config, prompts metadata, evaluation runs |
| `app/core/config.py` | pydantic-settings Settings with `model_for(purpose)` helper |
| `app/core/enums.py` | All enums (single source of truth, mirrored in frontend `types.ts`) |
| `app/core/errors.py` | AppError hierarchy + exception handlers (uniform error envelope) |
| `app/core/llm_gateway.py` | LLMGateway + provider adapters (the ONLY module that imports openai/anthropic) |
| `app/core/logging.py` | structlog config + request-id middleware |
| `app/core/security.py` | bcrypt password hashing, JWT create/decode |
| `app/core/sanitize.py` | Untrusted-text wrapping/escaping for prompt injection defense |
| `app/interview/planner.py` | RoleAnalyzer + BlueprintGenerator + validators |
| `app/interview/orchestrator.py` | process_answer(), start_interview(), decide_next_action() |
| `app/interview/interviewer.py` | InterviewerEngine — generates interviewer messages |
| `app/interview/state.py` | InterviewState dataclass + transitions + stage_mix function |
| `app/interview/context.py` | Builds prompt context objects (enforces R4 barrier) |
| `app/evaluation/evaluator.py` | EvaluationEngine (+ grounding integration) |
| `app/evaluation/grounding.py` | Evidence quote verification (exact + fuzzy) |
| `app/evaluation/rubric.py` | Loads rubrics, produces rubric_text(category) |
| `app/evaluation/report.py` | ReportEngine + deterministic aggregation |
| `app/evaluation/schemas.py` | All Pydantic models for LLM outputs |
| `app/prompts/registry.py` | PromptSpec model + loader + DB sync + immutability check |
| `app/voice/stt.py` | Server-side STT (OpenAI) behind STTProvider protocol |
| `app/voice/tts.py` | Optional server-side TTS behind interface |
| `app/db/models.py` | SQLAlchemy models (one per table) |
| `app/db/repositories.py` | Data-access functions (no business logic) |
| `app/db/database.py` | Async engine/session factory |

---

## 8. Database Architecture

### Tables (10 + 1 benchmark)
1. **users** — Authentication and identity
2. **sessions** — Interview attempts with orchestrator state columns
3. **role_profiles** — Structured requirements extracted from JD/role (1:1 with session)
4. **questions** — The interview blueprint (planned primary questions)
5. **turns** — Interviewer message + candidate answer pairs
6. **evaluations** — Per-answer structured evaluations with grounding stats
7. **reports** — Final reports with computed scores and LLM narrative
8. **prompt_versions** — Audit trail of every prompt template ever loaded
9. **llm_calls** — Metadata-only audit of every LLM call (NO content)
10. **evaluation_runs** — Benchmark harness results
11. **evaluation_run_cases** — Per-case benchmark results

### Key Invariants
1. At most one open turn per session (enforced by DB partial unique index + service check)
2. `turns.turn_no` strictly increasing per session, starting at 1, no gaps
3. Closing turn has `question_id IS NULL`, `candidate_text IS NULL`, no evaluation
4. `evaluations.evidence` contains ONLY grounded quotes
5. `sessions.follow_up_count` reset to 0 on advance to new primary question
6. `sessions.turn_count <= max_total_turns` always (hard cap)
7. Reports exist only for sessions with ≥1 evaluation (upsert on session_id)
8. `llm_calls` rows NEVER contain prompt or response text
9. `prompt_versions` rows are immutable (hash mismatch = startup error)

---

## 9. LLM Architecture

### LLM Gateway (`core/llm_gateway.py`) & Provider Abstraction

The central abstraction through which ALL LLM calls flow. It handles:
- Provider selection and configuration behind an abstract interface
- Structured output enforcement (JSON schema + Pydantic `StrictModel`)
- Bounded repair loop (up to `LLM_MAX_REPAIR_ATTEMPTS` retries on schema failure)
- Network retries with exponential backoff + jitter (tenacity)
- Budget guards (per-session and global daily limits)
- Audit logging to `llm_calls` table (metadata only, separate DB session for durability)

### Provider Class Hierarchy (ADR-020)

```
LLMProvider (Abstract Base Class / Protocol)
├── FakeLLMProvider (Active in Phase 1 & 2: deterministic canned responses, zero cloud costs)
├── OpenAIProvider (Async client adapter for OpenAI API when keys configured)
└── AnthropicProvider (Async client adapter for Anthropic API when keys configured)
```

**Key Architectural Rules:**
1. **Zero Provider Coupling:** Business logic (interviewer, evaluator, role analyzer, blueprint generator, report engine) never imports provider SDKs (OpenAI, Anthropic) directly. All requests pass through `LLMGateway` to the configured `LLMProvider`.
2. **Phase 1 & 2 Execution:** Development and testing in Phase 1 and Phase 2 strictly use `FakeLLMProvider`. Live keys are NOT required or committed.
3. **No Fake Keys in Code:** Real API keys are loaded strictly from environment variables when introduced. No placeholder strings or fake keys in code.
4. **End-to-End Verification Pipeline:** LLM integration is never considered complete merely because a provider class exists. Verification requires proving the complete flow:
   `Application / Domain Service → LLMGateway → LLMProvider → Provider Implementation → Raw Output → Pydantic Validation & Repair → Consuming Component`.

### Purpose-Specific Configuration
Each LLM purpose has its own provider/model/temperature/timeout settings:
- `ROLE_ANALYSIS` — Structured extraction (temp 0.2)
- `BLUEPRINT` — Question plan generation (temp 0.4)
- `INTERVIEWER` — Natural conversation (temp 0.7)
- `EVALUATOR` — Consistent scoring (temp 0.0)
- `REPORT` — Narrative writing (temp 0.3)
- `JUDGE` — Benchmark judging (temp 0.0)


---

## 10. Prompt Architecture

### Registry System
- **File format:** One YAML file per prompt version: `app/prompts/<group>/<name>.v<N>.yaml`
- **Immutability:** Once released and recorded in `prompts.lock.json`, a file MUST NOT change. Any edit = new file with `version+1`.
- **Activation:** `versions/active.yaml` pins the active version per prompt name
- **DB audit:** On startup, upsert every prompt into `prompt_versions` with content hash. Hash mismatch = startup error.
- **Traceability:** Every LLM call logs `prompt_version_id`; questions, turns, evaluations, reports all store the prompt that produced them.

### Prompt Inventory
| Prompt Name | Purpose | Strategy |
|------------|---------|----------|
| `planner.role_analysis` | Convert role/JD → RoleProfile | structured |
| `planner.blueprint` | Convert RoleProfile → question plan | structured |
| `interviewer` | Generate interviewer messages (opening/question/follow-up/closing) | role |
| `evaluator.zero_shot` | Evaluate answers (baseline, no examples) | zero_shot |
| `evaluator.few_shot` | Evaluate answers (with calibration examples) | few_shot |
| `evaluator.fewshot_examples` | 12 calibration examples (4 categories × 3 quality levels) | few_shot |
| `report.narrative` | Write feedback report narrative from computed scores | structured |
| `judge.followup_relevance` | Benchmark: judge follow-up question quality | structured |
| `judge.question_relevance` | Benchmark: judge question relevance to competency | structured |

---

## 11. Conversation State Machine

### Session Status Lifecycle
```
[*] → draft → draft (analyze-role) → ready (blueprint generated) → in_progress (start)
  → completed (closing turn / user ends with ≥1 eval) → [*]
  → abandoned (user cancels / no evaluations) → [*]
```

### Per-Answer Decision Function (`decide_next_action`)
Pure, deterministic, exhaustively tested:

1. **Turn cap hit** → CLOSE (hard termination guarantee)
2. **Clarification request** (first time) → FOLLOW_UP rephrase (free, doesn't use budget)
3. **Empty/irrelevant/injection** + caps OK → FOLLOW_UP redirect (uses budget)
4. **Same flags, caps exhausted** → ADVANCE/CLOSE
5. **Evidence gap** + score ≤ ceiling + caps OK → FOLLOW_UP probe
6. **Evidence gap, caps exhausted** → ADVANCE/CLOSE
7. **No follow-up needed** → ADVANCE/CLOSE
8. **No more primary questions** → CLOSE (finished)

### Stage Mix (Deterministic)
Warm-up is always exactly 1. Remaining `n-1` distributed by interview type using largest-remainder method:
- `technical`: heavy on core (50%)
- `behavioral`: heavy on behavioral (62.5%)
- `situational`: heavy on scenario (50%)
- `mixed`: balanced spread

---

## 12. Interviewer Engine

- **Purpose:** Generate natural, persona-consistent interviewer messages
- **Persona:** "Alex" — professional, calm, concise, respectful, probing but never hostile, neutral
- **Context:** ONLY receives role info, conversation history (last 6 turns), current question/objective, stage, competency name/description, voice_mode flag
- **NEVER receives:** Scores, rubric text, expected_evidence, follow_up_reason, any evaluation field
- **Post-validators:** One question per message, word limits (text ≤160, voice ≤90), leak guard regex, no praise/judgment
- **Follow-up modes:** `probe` (gap in evidence), `redirect` (empty/irrelevant), `rephrase` (clarification request)

---

## 13. Evaluation Engine

- **Purpose:** Score every candidate answer against a rubric with evidence
- **Two variants:** `zero_shot` (instructions + rubric only) and `few_shot` (+ calibration examples)
- **Temperature:** 0 (consistency)
- **Process:**
  1. Deterministic pre-check for empty answers (no LLM call)
  2. Build EvaluatorContext with rubric, expected_evidence, thread history
  3. LLM call → AnswerEvaluation
  4. Grounding check: validate each evidence quote against candidate answers
  5. If score ≥3 and no quotes survive: one repair attempt, then cap score at 2 + flag
  6. Persist evaluation
- **Cumulative scoring (D5):** Each evaluation sees all prior Q&A in the thread. The last evaluation is the question's final score.

---

## 14. Feedback / Report Generation

All numeric aggregation is done in Python/SQL, NEVER by the LLM (D6):

1. **Question scores:** Final eval per question thread
2. **Competency scores:** Mean of question scores grouped by competency
3. **Category scores:** Mean of question scores grouped by category; communication = mean of `communication_score`
4. **Overall score:** Weighted average over assessed categories (renormalized weights)
5. **Strongest/weakest answers:** Top 2 / bottom 2 by deterministic sort
6. **LLM narrative:** Generates summary, strengths, improvement areas, action plan, repeated gaps, practice questions from the computed numbers
7. **Disclaimer:** Constant text always shown: "This score is a practice signal…"

---

## 15. Voice Architecture

**Principle:** Voice is an I/O layer. The orchestrator receives and produces text only.

| Capability | Primary | Fallback |
|-----------|---------|----------|
| STT (input) | Browser `SpeechRecognition` | `MediaRecorder` → server STT (OpenAI) |
| TTS (output) | Browser `speechSynthesis` | Optional server TTS (OpenAI, stretch) |

**Flow:** Speak → STT → editable transcript → review/edit → confirm → `POST /turns` with text
**Audio handling:** Never stored, never logged, processed in memory only
**Provider honesty:** README and Report footer must state actual STT/TTS used

---

## 16. API Architecture

### Conventions
- JSON in/out (except audio upload)
- Auth: `Authorization: Bearer <JWT>` on most endpoints
- Ownership: sessions scoped to authenticated user (404 for other users, not 403)
- Pagination: `?limit=` (default 20, max 100), `?offset=`
- Request ID: `X-Request-ID` header on every response
- Error envelope: `{"error": {"code", "message", "details", "request_id"}}`

### Error Codes
`bad_request` (400), `unauthorized`/`invalid_credentials` (401), `forbidden_phase` (403), `not_found` (404), `conflict_state`/`email_taken`/`no_evaluations` (409), `payload_too_large` (413), `unsupported_audio_type` (415), `validation_error` (422), `rate_limited` (429), `stt_not_configured`/`tts_not_configured` (501), `llm_unavailable`/`llm_schema_failure`/`blueprint_invalid`/`stt_failed` (502), `llm_budget_exhausted`/`db_unavailable` (503), `internal_error` (500)

---

## 17. Authentication and Security

### Auth
- Email + password, JWT bearer access token (24h), bcrypt (cost 12)
- No refresh tokens, no email verification in v1
- Generic `invalid_credentials` on login failure (no email enumeration)

### Prompt Injection Defense (Defense in Depth)
1. **Delimiting:** Untrusted text wrapped in `<tag>…</tag>` via `untrusted()` filter after `neutralize_tags()`
2. **Instruction hierarchy:** System prompts declare tagged content is DATA
3. **No second-order path:** Raw JD only given to role analyzer; blueprint prompt gets app-built JSON
4. **Structured outputs:** Injected instruction cannot change output shape
5. **LLM has no authority:** Cannot call tools, change state, or end interview
6. **Detection:** `prompt_injection_attempt` flag in evaluator
7. **Least data:** Interviewer never has rubric or expected evidence

### Abuse Controls
- Rate limits (slowapi): per-IP + per-user
- `MAX_SESSIONS_PER_USER_PER_DAY`
- `MAX_LLM_CALLS_PER_SESSION`
- `GLOBAL_DAILY_LLM_CALL_BUDGET`
- Input size limits on answers, JD, audio

---

## 18. Evaluation and Benchmarking

### Benchmark Harness
The harness runs real prompts against fixed, versioned datasets, computes metrics, stores results, compares against baseline, and **fails** when regressions exceed thresholds.

### Three Evaluation Suites
1. **evaluator** — Score agreement, flags, evidence grounding, schema validity, consistency
2. **planner** — Schema validity, stage mix, competency mapping, question relevance, injection resistance
3. **followup** — Follow-up relevance, one-question rule, leak rate

### Key Metrics
- `schema_validity_first_pass`, `evaluation_agreement_strict/tolerant`, `score_mae`, `weighted_kappa`
- `unsupported_claim_rate`, `adversarial_resistance`, `flag_accuracy`
- `consistency_range_le1`, `followup_relevance_judged`, `latency_p50/p95`
- `prompt_regression_rate`

### Threshold Gating
Absolute thresholds (e.g., schema validity ≥90%, agreement ≥80%) and relative thresholds (max regression rates). Failed checks → non-zero exit code → CI blocks prompt changes.

---

## 19. Testing Architecture

### Principles
- NO real LLM calls in tests (R2) — everything uses FakeLLMProvider
- Real PostgreSQL 16 for DB tests (not SQLite)
- Coverage: ≥80% on core modules, ≥95% on critical pure logic
- Deterministic: no sleeping, no network, fixed seeds

### Required Test Files
| Test File | Coverage |
|-----------|----------|
| `test_architecture.py` | Dependency rules, R4 barrier, no inline prompts |
| `test_prompts.py` | YAML validation, variable matching, immutability, grounding of examples |
| `test_planner.py` | stage_mix properties, blueprint validators, injection resistance |
| `test_orchestration.py` | Decision table, termination guarantee, state transitions, idempotent resume |
| `test_evaluation.py` | Grounding, score capping, schema repair, aggregation math, report validators |
| `test_api.py` | Full happy path, auth, phase rules, input limits, error envelope |
| `test_security.py` | JWT, rate limits, budget guards, no content in logs |
| `test_voice.py` | STT validation, audio never stored |
| `test_benchmark_offline.py` | Metric functions, threshold gating, harness plumbing |
| `test_sql_analytics.py` | All analytics queries with hand-computed expected results |
| `test_gateway.py` | Retry/backoff, schema conversion, fallback provider |

---

## 20. Observability

- **structlog** JSON logs to stdout with standard fields
- Domain events logged as metadata only (never content)
- `llm_calls` table is the metrics store (no Prometheus/Grafana in v1)
- `/health` endpoint checks DB and registry

---

## 21. Deployment

### Docker Compose Architecture
```
User browser → web (nginx: SPA + reverse proxy /api) → api (uvicorn, FastAPI) → db (postgres:16)
              migrate (one-shot: alembic upgrade head) → db
              api → OpenAI/Anthropic (HTTPS)
```

### Required `make` Targets
`up`, `down`, `logs`, `migrate`, `revision`, `test`, `lint`, `fmt`, `typecheck`, `prompts-lock`, `seed`, `smoke`, `benchmark`, `benchmark-baseline`, `frontend-dev`, `frontend-test`

---

## 22. File-by-File Responsibility Map

> **Status:** Pre-implementation — files listed are planned from the specification. Will be updated as files are created.

See Section 7 (Backend Architecture) above for the full module responsibility mapping.

---

## 23. Component Dependency Map

```
React SPA → API Client → nginx (/api/* proxy) → FastAPI Routers
  → API Dependencies (auth, db, gateway, registry)
    → Services:
      → interview/planner.py (RoleAnalyzer, BlueprintGenerator)
      → interview/orchestrator.py (process_answer, decide_next_action)
      → interview/interviewer.py (InterviewerEngine)
      → evaluation/evaluator.py (EvaluationEngine)
      → evaluation/grounding.py (evidence verification)
      → evaluation/report.py (ReportEngine)
    → Core:
      → core/llm_gateway.py → OpenAI/Anthropic/Fake providers
      → core/config.py (Settings)
      → core/security.py (JWT, bcrypt)
      → core/sanitize.py (injection defense)
    → DB:
      → db/repositories.py → db/models.py → asyncpg → PostgreSQL
    → Prompts:
      → prompts/registry.py → YAML files → prompt_versions table
```

---

## 24. Important Design Decisions

| ID | Decision | Rationale | Spec Section |
|----|----------|-----------|-------------|
| D1 | React 18 + Vite + TypeScript + Tailwind (not Streamlit) | Web Speech API is a browser API; need real SPA | §2 |
| D2 | Fully async backend | LLM calls are I/O bound; async makes concurrent interviews cheap | §2 |
| D3 | Email + password, JWT (24h) | Identity required for cross-attempt comparison; kept minimal | §2 |
| D4 | One turn = one interviewer msg + candidate answer | Matches blueprint columns; makes state recovery trivial | §2 |
| D5 | Cumulative evaluation per question thread | Prevents penalizing twice for a gap fixed in follow-up | §2 |
| D6 | All numeric aggregation in Python/SQL, never LLM | Reliability and reproducibility | §2 |
| D7 | Evidence = verbatim quotes with grounding check | Prevents evaluator from inventing evidence | §2 |
| D8 | Primary voice = browser Web Speech API; fallback = server STT | Free + low latency; honest provider labelling | §2 |
| D9 | File-based YAML prompt registry, immutable versions | Auditable, Git-diffable, reproducible | §2 |
| D10 | Two evaluator strategies (zero_shot, few_shot) | Real, measurable experiment; default set by benchmark | §2 |
| D11 | No live scores during interview | Keeps interview realistic | §2 |
| D12 | Fixed stage mix per interview type | Deterministic coverage | §2 |
| D13 | Resumable/idempotent answer processing | Production-grade failure handling | §2 |

---

## 25. Known Limitations

1. **No real-time duplex voice** (barge-in, streaming audio over WebSockets) in v1. Voice is turn-based.
2. **No video analysis**, facial/emotion analysis, proctoring, or cheating detection.
3. **No multi-tenant**, admin, payments, email verification, or social login.
4. **No RAG, vector DBs, or agent frameworks** (by design).
5. **No native mobile app.** Responsive web only.
6. **Small benchmark dataset** (20–50 cases). Single labeler initially.
7. **LLM-judged metrics** (follow-up relevance, question relevance) must be labeled as such.
8. **Token stored in localStorage** — XSS risk (documented, acceptable for this project).
9. **Browser Web Speech API availability** varies by browser. Chrome works best.
10. **No Prometheus/Grafana** in v1 — `llm_calls` table is the only metrics store.

---

## 26. Current Implementation Status

> **Status:** Pre-implementation
> **Date:** 2026-10-05

No code has been written yet. The project is in the specification analysis and planning phase.

---

## 27. Specification → Implementation Traceability

| Requirement | Description | Implementation | File(s) | Test | Status |
|------------|-------------|----------------|---------|------|--------|
| R1 | Never commit secrets | env vars only, `.env.example` | `core/config.py`, `.env.example` | `test_security.py` | Not started |
| R2 | Unit tests never call real LLM | FakeLLMProvider | `core/llm_gateway.py` | all tests | Not started |
| R3 | No prompt text inline in Python | YAML files in `app/prompts/` | `prompts/*.yaml` | `test_architecture.py` | Not started |
| R4 | Interviewer/evaluator separation | Separate code paths, prompts, contexts | `interview/interviewer.py`, `evaluation/evaluator.py`, `interview/context.py` | `test_architecture.py` | Not started |
| R5 | LLM never controls workflow | Deterministic state machine | `interview/orchestrator.py`, `interview/state.py` | `test_orchestration.py` | Not started |
| R6 | Every LLM output validated with Pydantic | StrictModel + repair loop | `evaluation/schemas.py`, `core/llm_gateway.py` | `test_evaluation.py`, `test_gateway.py` | Not started |
| R7 | Untrusted text wrapped in delimiter tags | `untrusted()` filter + `neutralize_tags()` | `core/sanitize.py`, `prompts/registry.py` | `test_security.py`, `test_prompts.py` | Not started |
| R8 | No candidate content in logs by default | Metadata-only logging | `core/logging.py` | `test_security.py` | Not started |
| R9 | No fabricated metrics | Metrics from real runs only | README, UI, `docs/EVALUATION.md` | Manual review | Not started |
| R10 | Typed, formatted, linted code | mypy, ruff | `pyproject.toml` | CI | Not started |
| D1–D13 | All decision log items | Various | Various | Various | Not started |
