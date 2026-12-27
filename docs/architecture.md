# Architecture

## Components

```mermaid
flowchart LR
    U["Browser (React SPA)"] -->|"/api/*"| N["nginx (web)"]
    N --> A["FastAPI (api)"]
    A --> PL["Planner: RoleAnalyzer + BlueprintGenerator"]
    A --> OR["Orchestrator (deterministic state machine)"]
    OR --> IN["InterviewerEngine"]
    OR --> EV["EvaluationEngine + grounding"]
    A --> RE["ReportEngine (aggregation + narrative)"]
    PL & IN & EV & RE --> GW["LLMGateway (retries, repair loop, budget, audit)"]
    GW --> P["LLM provider adapters (hosted APIs / offline fake)"]
    A --> DB[("PostgreSQL 16")]
    GW -->|"llm_calls (metadata only)"| DB
    A --> STT["voice/stt.py (optional server STT)"]
```

## Layering (enforced by `tests/unit/test_architecture.py`)

`api → services (interview/, evaluation/, voice/) → core/, db/`. `core` and `db` never import `api` or services. The evaluation package never imports `interview/interviewer.py`. Only `core/llm_gateway.py` and `voice/` import provider SDKs (ADR-026).

## Information barrier (R4)

```mermaid
flowchart LR
    S["Role profile, question text, Q&A history"] --> I["Interviewer prompt"]
    S --> E["Evaluator prompt"]
    R["Rubric, expected_evidence, few-shot examples"] --> E
    E -->|"AnswerEvaluation"| O["Orchestrator"]
    O -->|"follow_up_focus only (neutral phrase)"| I
```

`InterviewerContext` (a frozen dataclass) has no score, rubric, evidence, evaluation or reason field. A test checks this by reflection.

## One answer turn (resumable, D13)

```mermaid
sequenceDiagram
    participant UI
    participant API as POST /turns
    participant DB
    participant EV as Evaluator
    participant IN as Interviewer
    UI->>API: {turn_id, candidate_text}
    API->>DB: TX1 lock session, store answer, commit
    API->>EV: evaluate thread (no lock held)
    API->>DB: TX2 insert evaluation ON CONFLICT DO NOTHING
    API->>API: decide_next_action (pure)
    API->>IN: generate next message (no lock held)
    API->>DB: TX3 lock, insert next turn (UNIQUE turn_no guard), update state
    API-->>UI: next message (no scores)
```

A retry with the same `turn_id` and text resumes at whichever phase failed. A different text for an already-answered turn returns 409.

## Session lifecycle

```mermaid
stateDiagram-v2
    [*] --> draft: POST /sessions
    draft --> ready: blueprint validated
    ready --> draft: analyze-role re-run
    ready --> in_progress: POST /start
    in_progress --> completed: closing turn (finished | turn_cap | user_ended)
    draft --> abandoned
    ready --> abandoned
    in_progress --> abandoned
```

## Data model

Tables: `users`, `sessions`, `role_profiles`, `questions`, `turns`, `evaluations`, `reports`, `prompt_versions`, `llm_calls`, `evaluation_runs`, `evaluation_run_cases`. They are defined by `alembic/versions/0001_initial.py` plus `0002_eval_follow_up_focus.py`. `alembic check` reports no drift from `app/db/models.py`. Key invariants are enforced in the database:

- One open turn per session (partial unique index).
- `UNIQUE(session_id, turn_no)`.
- `UNIQUE(turn_id, prompt_version_id)` on evaluations.
- `UNIQUE(session_id)` on reports.

## Deployment

`docker compose -f docker/docker-compose.yml up --build` runs four services: `db` (postgres:16), `migrate` (one-shot `alembic upgrade head`), `api` (uvicorn), and `web` (nginx serving the SPA and proxying `/api/` to the API with security headers).
