# AI Interview Coach — Architecture Decision Records (ADRs)

> **Last updated:** 2026-10-05 (Phase 0 initialisation)  
> **Authority:** Spec §2 (internal project specification) + Project Principles §1.3  

---

## 1. Up-Front Decisions (Authoritative from Spec §2)

| ID | Title | Status | Context & Decision | Rationale |
|:---|:---|:---|:---|:---|
| **D1** | Frontend: React 18 + Vite + TS + Tailwind | **Accepted** | Use React 18 with Vite, TypeScript, and Tailwind CSS instead of Streamlit. | Web Speech API (STT/TTS) is a native browser API requiring DOM access. A real SPA cleanly separates frontend and backend architectures and demonstrates enterprise readiness. |
| **D2** | Backend: Fully Async Stack | **Accepted** | FastAPI + SQLAlchemy 2.0 async + asyncpg + async provider SDKs (OpenAI / Anthropic). | LLM and DB calls are I/O bound. Pure async infrastructure allows hundreds of concurrent interview sessions on modest compute with non-blocking I/O. |
| **D3** | Authentication Strategy | **Accepted** | Email + password with bcrypt hashing and JWT bearer access token (24-hour expiration). No refresh tokens or email verification flows in v1. | Users table and cross-attempt analytics require stable identity. Scope is kept lean, secure, and production-tested. |
| **D4** | Turn Semantics & Lifecycle | **Accepted** | One `turns` row = one interviewer message + candidate's answer. When interviewer speaks, `candidate_text` is `NULL` (open turn). When candidate submits, row is updated. Closing message is a final turn with no candidate answer. | Directly maps to database schema, supports idempotent resumption on network or LLM failure, and makes state recovery deterministic. |
| **D5** | Cumulative Evaluation per Question Thread | **Accepted** | When follow-ups occur, each evaluation inspects all prior Q&A in that thread and scores competency evidence demonstrated *so far*. The last evaluation in a thread is the question's final score. | Prevents penalising a candidate twice for an initial gap that was successfully addressed in the follow-up answer. |
| **D6** | Deterministic Numeric Aggregation | **Accepted** | All score calculations, weighting, and statistical aggregations are performed strictly in Python and SQL, never delegated to an LLM. The report LLM only writes narrative synthesis. | Eliminates LLM calculation hallucination, guarantees mathematical consistency across attempts, and ensures reproducible scoring. |
| **D7** | Evidence Grounding via String Matching | **Accepted** | Evaluator output quotes must be verbatim candidate words. A deterministic grounding algorithm (normalised exact substring + RapidFuzz fallback ≥ 85% similarity) validates quotes. Ungrounded quotes are dropped and tallied. | Direct implementation of anti-hallucination guardrails and provides an objective, measurable "Unsupported Claim Rate" metric. |
| **D8** | Dual Voice Architecture | **Accepted** | Primary path: In-browser Web Speech API (`SpeechRecognition` + `speechSynthesis`). Fallback path: `MediaRecorder` audio upload to `POST /voice/transcribe` via OpenAI Whisper. | Zero cloud audio cost and near-zero latency by default; reliable fallback on unsupported browsers. Actual provider used is logged per turn. |
| **D9** | Prompt Registry Architecture | **Accepted** | File-based YAML with semantic versioning (`app/prompts/`), active versions pinned in `active.yaml`. Loaded prompts are hash-checked and mirrored into `prompt_versions` table on startup. | Auditable, version-controlled in Git, diffable, and fully reproducible across evaluation benchmarks. |
| **D10** | Evaluator Strategy Variant | **Accepted** | System supports both `zero_shot` and `few_shot` prompt variants configurable per session (`sessions.config.evaluator_variant`). Provisionally default to `few_shot`, subject to benchmark winner. | Enables rigorous A/B benchmarking to empirically validate few-shot vs zero-shot scoring accuracy and calibration. |
| **D11** | Live Score Visibility | **Accepted** | `show_live_feedback = false` by default. Evaluations are visible only after session completion (terminal state). | Preserves realistic interview conditions and avoids candidate distraction or prompt gaming. |
| **D12** | Fixed Stage Mix per Interview Type | **Accepted** | Blueprint generation strictly validates stage mix (e.g. system design: warm-up, architecture, deep-dive, trade-offs, wrap-up). | Guarantees comprehensive competency coverage without reliance on stochastic LLM stage choices. |
| **D13** | Idempotent Answer Processing | **Accepted** | Answer processing handles retries gracefully. If an LLM call fails mid-turn, retrying the request completes remaining steps without duplicating turn records or evaluations. | Production-grade fault tolerance for transient provider timeouts and connection resets. |

---

## 2. Additional Architectural Decisions (Phase 0 Clarifications)

### ADR-014: Strict Layered Backend Architecture
- **Context:** Spec §3 requires strict separation of concerns to avoid circular imports and spaghetti business logic.
- **Decision:** Enforce the following dependency hierarchy:
  `api/` (routers, schemas, auth) → `services/` (domain orchestration) → `core/` (config, gateway, logging, errors) & `db/` (models, repositories). Models and core modules never import from `api` or `services`.
- **Reason:** Keeps business logic independent of transport layer (FastAPI), simplifies unit testing, and ensures clean mocking.

### ADR-015: FakeLLMProvider for CI & Deterministic Testing
- **Context:** Integration tests and CI pipelines must run fast, free of cloud costs, and deterministically without external API dependencies.
- **Decision:** Implement `FakeLLMProvider` satisfying the LLM gateway interface with configurable canned responses, recording prompt calls, latency simulation, and schema validation.
- **Reason:** Guarantees 100% reproducible test runs in seconds without requiring real API keys.

### ADR-016: Alembic Migrations as Sole Schema Source of Truth
- **Context:** The database schema has 10 tables plus 1 benchmark table with foreign keys, checks, and jsonb columns.
- **Decision:** All database schemas must be created and updated via explicit Alembic migrations (`alembic/versions/`). Never use `Base.metadata.create_all()` in production code.
- **Reason:** Ensures database upgrade and downgrade reproducibility across development, test, and containerised deployments.

### ADR-017: Error Response Envelope Format
- **Context:** Consistent API error contracts are essential for frontend handling and observability.
- **Decision:** All error responses return a standardized JSON envelope:
  ```json
  {
    "error": {
      "code": "STRING_ENUM_CODE",
      "message": "Human readable explanation",
      "details": {}
    }
  }
  ```
- **Reason:** Conforms to spec §16 error conventions and eliminates ambiguous HTTP error parsing in the frontend.

### ADR-018: Structured Logging with structlog
- **Context:** High-concurrency async operations and LLM call auditing require structured contextual logs.
- **Decision:** Use `structlog` formatted as JSON in production and colored key-value in local development, binding `session_id`, `turn_no`, and `request_id` to logger context.
- **Reason:** Enables fast filtering and tracing across distributed async turns and benchmark runs.

### ADR-019: Python Dependency Management via pyproject.toml and uv
- **Context:** The project requires fast, reliable, reproducible dependency resolution, virtual environment management, and lockfile generation without overhead.
- **Decision:** Use `pyproject.toml` as the single primary source of truth for project metadata, build settings, and dependencies. Use `uv` (by Astral) for virtual environment creation, package installation, and locking via `uv.lock`. Do not use Poetry. Any `requirements.txt` needed (e.g. for Docker builds) is derived/exported directly from `pyproject.toml` using `uv pip compile` / `uv export`, never edited manually.
- **Reason:** `uv` provides instant dependency resolution, standardized PEP 517/518/621 compliance via `pyproject.toml`, deterministic lockfile reproducibility across environments, and eliminates tool sprawl.

### ADR-020: Clean LLM Provider Abstraction & FakeLLMProvider for Early Phases
- **Context:** Phase 1 and Phase 2 development and testing must proceed without requiring live OpenAI or Anthropic API keys. Live providers must be cleanly integrable later without changing business logic.
- **Decision:** Define an abstract base class `LLMProvider` in `app/core/llm_gateway.py` with an async `generate()` method returning validated structured responses. Concrete implementations:
  - `FakeLLMProvider`: Deterministic, configurable canned responses for development, CI, and test suites.
  - `OpenAIProvider`: Calls OpenAI API via async client when configured.
  - `AnthropicProvider`: Calls Anthropic API via async client when configured.
  All application services (interviewer, evaluator, role analyzer, report engine) interact exclusively with the `LLMProvider` abstraction through `LLMGateway`. No provider-specific SDK logic or imports are permitted in domain services. Real API keys are loaded strictly from environment variables when introduced; no fake keys or placeholders exist in source code.
  Furthermore, LLM integration is only considered complete when verified through the full end-to-end pipeline:
  `Application / Domain Service → LLMGateway → LLMProvider → Provider Implementation → Raw Text/Tool Output → Pydantic Schema Validation & Repair → Domain Service Consumption`.
- **Reason:** Enables zero-cost local development, completely reproducible automated testing, zero API key dependencies in early phases, and strict separation between domain logic and LLM vendor APIs.


---

## 3. Implementation Decisions (Phases 1–10, 2026-12-22)

Each entry resolves a gap or conflict found while implementing the spec (§0.1 rule 4/5).

| ID | Context | Decision | Reason |
|:---|:---|:---|:---|
| **ADR-021** | §8.6 names the analytics module `app/db/analytics.sql.py`, which is not importable. | Module is `app/db/analytics_sql.py`; queries A–G kept verbatim except ADR-030. | Python cannot import a dotted file name. |
| **ADR-022** | §14.2: the `situational` proportion row (0.25/0.5/0.125) yields core 2 / scenario 4 / behavioral 1 for n=8, contradicting the *required* n=8 table (2/3/2). | Use 0.25/0.375/0.25 for situational (still sums to 1 with warm-up 0.125). | Reproduces the required table exactly; the table is the stricter, testable requirement. |
| **ADR-023** | §8.3 `evaluations` has no `follow_up_focus`, but a resumed `POST /turns` (D13) must generate the same probe without re-calling the evaluator. | Migration `0002_eval_follow_up_focus` adds a nullable `follow_up_focus` column. `0001` is unchanged. | Resumability without duplicate LLM calls; additive migration. |
| **ADR-024** | §9.2 `AnswerEvaluation.flags` Literal omits `clarification_request`, but the evaluator prompts, §11.9 and §14.4 depend on it. | Added `clarification_request` to the Literal and to the "must score ≤ 2" rule. | Otherwise the rephrase path in the decision table is unreachable. |
| **ADR-025** | §6 puts tests in `app/tests/`; the repo was scaffolded with `tests/` and `pyproject` `testpaths = ["tests"]`. | Tests live in `tests/unit` and `tests/integration`. | Keeps test code out of the deployable package. |
| **ADR-026** | §11.2 says only `llm_gateway.py` imports provider SDKs, but §15.3 server STT must call OpenAI speech-to-text. | `app/voice/stt.py` and `tts.py` may import `openai`; `test_architecture` allows exactly these three files. | Voice is an I/O layer outside the LLM gateway. |
| **ADR-027** | §11.5 steps 4–5: semantic validators trigger repair, *then* a fixer; but once the gateway raises, the output is gone. | The validator passed to the gateway runs `validate(fix(items))`; the fixer is applied to the accepted output. Schema failure after repairs ⇒ `502 blueprint_invalid`. | Benign problems never cost a repair call; unfixable ones still get precise repair feedback. |
| **ADR-028** | §11.2 budget guard counts calls "in `llm_calls`". | `DBCallCounter` counts `llm_calls` rows (per session / since UTC midnight); rows are written by `DBAuditSink` in a separate short session. Tests and the CLI use an in-memory counter. | Survives restarts and multiple workers; audit rows persist on rollback. |
| **ADR-029** | Retries in the original gateway never fired because adapters wrapped every error as non-retryable. | Adapters map SDK errors to `ProviderNetworkError` (timeout, connection, 429, 5xx, with `Retry-After`) or `ProviderFatalError`. Only the former is retried; unknown provider names are an error, not a silent fallback to fake. | Correct §11.2 retry semantics; misconfiguration must not return fake content. |
| **ADR-030** | Query B's `date_trunc('month', timestamptz)` depends on the DB server time zone. | Truncate `ended_at AT TIME ZONE 'UTC'`. | Deterministic month buckets across environments. |
| **ADR-031** | `FinalReport.coverage` (§11.9 step 6) has no column in `reports`. | Coverage is computed on read from evaluations and questions. | Avoids a schema change for derivable data. |
| **ADR-032** | `SessionCreate.jd_text` max 8000 would return 422; `analyze-role` returns 413 for the same condition. | Both endpoints return **413 payload_too_large** above `MAX_JD_CHARS` (also applied to answers > `MAX_ANSWER_CHARS`). | One consistent, configurable limit per §10.10. |
| **ADR-033** | §14.3 says `rephrase_count` is "computed from thread evals". | `rephrase_count = follow-up turns in the current thread − sessions.follow_up_count` (rephrases do not increment `follow_up_count`). | Exact and cheap; no extra column. |
| **ADR-034** | Report page section 12 ("compare with previous attempt") needs the previous report for the same role. | Added `GET /sessions/{id}/report/previous` (scoped to the user). | Avoids loading every report client-side. |
| **ADR-035** | `judge.followup_relevance.v1` inserted the candidate answer without the `untrusted` filter (violates R7). | Fixed **before** the first `prompts.lock.json` was written, so v1 was never released in the old form. | R7 compliance without a version bump. |
| **ADR-036** | Tests need PostgreSQL (no SQLite, §18.1) without touching dev data. | `docker/initdb/01-test-db.sql` creates `coach_test`; tests use `TEST_DATABASE_URL`, migrate once per session and truncate per test. | Isolation and realism. |
| **ADR-037** | The original `app/db/database.py` created a global engine at import time and duplicated `get_db`. | `database.py` now only provides `create_engine()` and `create_sessionmaker()` factories, used by the app factory and the seed script. Requests use `api/deps.get_db` with the container's sessionmaker. | One engine per process; keeps the blueprint §14 file layout; testable dependency injection. |
| **ADR-038** | Hard-coded model names (`gpt-4o`) violated §3.4. | Model IDs default to empty; real providers require configuration (startup warns, harness errors). Fake provider uses `fake`. | §3.4 compliance. |
| **ADR-039** | `make seed` must never spend API credits. | `scripts/seed_demo.py` forces the fake provider for all purposes. | Spec §8.7. |
| **ADR-040** | Owner chose Vercel for hosting; the API was built for a long-running container. | `api/index.py` serves the unchanged FastAPI app as a Vercel Python function under `/api` on the same origin. It builds the container on first request (lifespan events are not guaranteed), uses `NullPool` (connections cannot outlive an invocation's event loop), prefers the unpooled database URL (asyncpg prepared statements break behind PgBouncer), and keys rate limits on `X-Forwarded-For`. The Docker image stays the reference deployment. | Single platform, same-origin API (no CORS), no new infrastructure. Trade-offs: in-memory rate limits are per instance, and cold starts add latency. |
| **ADR-041** | Addendum E1 names migration `0002_candidate_profiles`, but `0002` was already used; it fixes 2 anchored questions; grounding covers only project names and metrics. | Migration is `0003_candidate_profiles`. `MAX_PROFILE_ANCHORED_QUESTIONS` defaults to 3 with a minimum of 2 when the profile has at least two items, after owner feedback that questions should come from the resume. Grounding also drops organisations and skills not written in the resume. Answers under 3 words are deterministic non-answers. | Owner asked for resume-driven interviews and firm handling of gibberish; stricter grounding is the safer choice (R9). |
