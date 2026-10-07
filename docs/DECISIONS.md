# AI Interview Coach — Architecture Decision Records (ADRs)

> **Last updated:** 2026-10-05 (Phase 0 initialisation)  
> **Authority:** Spec §2 (`AI_Interview_Coach_Build_Spec.md`) + Project Principles §1.3  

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

