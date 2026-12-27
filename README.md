# AI Interview Coach

**A mock-interview platform that reads the candidate's resume, plans a role-specific interview around their own projects, conducts it by text or voice, and scores every answer against a rubric, with evidence quoted from the candidate's own words.**

**Live demo:** [ai-interview-coach-six-phi.vercel.app](https://ai-interview-coach-six-phi.vercel.app)

[![CI](https://github.com/piyushi-singhal/AI-Interview-Coach/actions/workflows/ci.yml/badge.svg)](https://github.com/piyushi-singhal/AI-Interview-Coach/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-3776AB)
![FastAPI](https://img.shields.io/badge/FastAPI-async-009688)
![React](https://img.shields.io/badge/React-18-61DAFB)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1)
![License](https://img.shields.io/badge/license-MIT-green)

> Scores are a practice signal produced by an automated system. They are not an objective assessment of ability and must not be used for hiring decisions.

---

## Overview

Most "AI interviewers" are a chatbot behind a single prompt. They drift off-topic, ask repetitive questions, give vague feedback and cannot explain a score.

AI Interview Coach treats an interview as a **structured workflow**:

- Language models **write content**: questions, follow-ups and feedback.
- **Deterministic code decides everything else**: what happens next, how many follow-ups are allowed, and how scores are combined.
- Every score is **traceable** to a rubric, a versioned prompt and verbatim quotes from the candidate.

## What it does

| Capability | Description |
|---|---|
| **Guided setup** | The candidate picks a target role from 26 roles in five groups (AI & Data, Software Engineering, Cloud & Security, Product & Business, Design & Research) or types their own, then chooses experience level, interview type and difficulty, and can add a job description. |
| **Resume analysis** | Reads an uploaded PDF or DOCX resume (or pasted text) into a profile of projects, experience and skills. Anything not written in the resume is discarded, and the candidate reviews the profile before the interview. |
| **Role analysis** | Converts a job title or pasted job description into a structured role profile of skills and competencies. |
| **Interview planning** | Builds a question plan across five stages (warm-up, core, scenario, behavioural, closing), with several questions about the candidate's own named projects or roles. Validation rules check coverage, difficulty balance, duplicates and resume anchoring. |
| **Live interview** | A consistent interviewer persona asks one question at a time and adapts with targeted follow-ups. Empty, one-word or off-topic replies are not accepted: the interviewer says so and asks again. Answers can be typed or spoken. |
| **Rubric scoring** | A separate evaluator scores each answer from 1 to 5 against competency-specific criteria. |
| **Evidence grounding** | Every quote used as evidence is checked against the candidate's actual answer. Fabricated quotes are discarded, and an unsupported high score is capped. |
| **Final report** | Overall, category and competency scores, strongest and weakest answers, repeated gaps, an action plan and practice questions. |
| **Progress analytics** | Score trends over time, weakest competencies, follow-up rates and side-by-side comparison of attempts. |
| **Benchmark harness** | Versioned test datasets and quality metrics, with a regression gate that blocks a prompt change if quality drops. |

## How an interview works

```mermaid
flowchart LR
    A["Role or<br/>job description"] --> B["Role profile"]
    R["Resume<br/>(reviewed)"] --> P["Candidate profile"]
    B --> C["Validated<br/>interview plan"]
    P --> C
    C --> D["Question"]
    D --> E["Candidate answer<br/>(text or voice)"]
    E --> F["Rubric evaluation<br/>+ evidence check"]
    F --> G{"Next step<br/>(decided in code)"}
    G -- "evidence gap" --> H["Follow-up"]
    G -- "non-answer" --> N["Redirect:<br/>ask again"]
    H --> E
    N --> E
    G -- "move on" --> D
    G -- "plan complete" --> I["Final report"]
```

Once the candidate answers, the next step is chosen by a pure, fully tested function. That function never lets the model decide:

```mermaid
stateDiagram-v2
    [*] --> Asking
    Asking --> Evaluating: answer received
    Evaluating --> Rephrase: clarification requested (once per question)
    Evaluating --> Redirect: empty, too short, off-topic or injection attempt
    Evaluating --> FollowUp: evidence gap and follow-up budget left
    Evaluating --> Asking: next planned question
    Evaluating --> Closing: plan complete or turn cap reached
    Rephrase --> Evaluating
    Redirect --> Evaluating
    FollowUp --> Evaluating
    Closing --> Report
    Report --> [*]
```

Replies with fewer than three words are classified as non-answers in code, without a model call; the model flags off-topic replies. Either way the interviewer says plainly that the question was not answered and asks again. Per-question and per-session follow-up limits, plus a hard turn cap, guarantee that every interview ends.

## Architecture

```mermaid
flowchart TB
    subgraph Client["Browser: React SPA"]
        UI["Interview, Report and<br/>Dashboard pages"]
        SPEECH["Speech input and<br/>read-aloud"]
    end

    subgraph API["FastAPI service (async)"]
        ROUTES["REST API<br/>auth · profiles · sessions · turns · reports · analytics"]
        PROFILES["Profile service<br/>resume parsing + grounding"]
        PLANNER["Planner<br/>resume + role profile, interview plan"]
        ORCH["Orchestrator<br/>resumable turn processing"]
        INTERVIEWER["Interviewer<br/>persona, follow-ups"]
        EVALUATOR["Evaluator<br/>rubric scoring + grounding"]
        REPORT["Report engine<br/>scores computed in code"]
        GATEWAY["LLM gateway<br/>retries · schema validation ·<br/>repair loop · budget guard"]
        PROMPTS[("Versioned prompts<br/>YAML + hash lock")]
    end

    DB[("PostgreSQL 16<br/>profiles · sessions · turns ·<br/>evaluations · reports · call audit")]
    LLM["LLM provider APIs"]

    UI --> ROUTES
    SPEECH --> UI
    ROUTES --> PROFILES & PLANNER & ORCH & REPORT
    PROFILES --> GATEWAY
    ORCH --> INTERVIEWER & EVALUATOR
    PLANNER & INTERVIEWER & EVALUATOR & REPORT --> GATEWAY
    GATEWAY --> PROMPTS
    GATEWAY --> LLM
    ROUTES & ORCH & GATEWAY --> DB
```

**Key design decisions**

- **Information barrier.** The interviewer never sees scores, rubrics or expected answers, and the evaluator never writes text the candidate reads. Architecture tests enforce this separation.
- **Structured outputs.** Every model response is validated against a strict schema before use. Invalid output goes through a bounded repair loop, and first-try validity is recorded for every call.
- **Resumable turns.** The answer is saved before any model call. If a call fails, retrying the same request resumes where it stopped, with no duplicate records and no repeated calls.
- **Provider-agnostic gateway.** All model traffic passes through one gateway with retries that honour `Retry-After`, an optional fallback provider, and per-session and daily call budgets. An offline deterministic provider runs the full test suite without network access.
- **Grounded resume profile.** Project names, employers, skills and stated metrics extracted from a resume are kept only if they are actually written in it. The candidate's review can remove items but never add them, and plan validation rejects an interview that ignores the confirmed profile.
- **Immutable prompts.** Prompts live in versioned YAML files, locked by SHA-256 hashes. Every stored result records the exact prompt version that produced it.

## Integrations

```mermaid
flowchart LR
    subgraph Browser
        SPA["React SPA"]
        WSA["Web Speech API<br/>speech-to-text + text-to-speech"]
        MR["MediaRecorder"]
    end

    subgraph Vercel
        CDN["Static hosting<br/>React build"]
        SVC["Python serverless function<br/>FastAPI under /api"]
    end
    PG[("Neon PostgreSQL")]

    EXT["LLM provider APIs<br/>(pluggable adapters)"]
    STT["Cloud speech-to-text<br/>(optional fallback)"]
    CI["GitHub Actions CI"]

    CDN --> SPA
    SPA <-- "HTTPS / JSON + JWT<br/>(same origin)" --> SVC
    SPA -- "resume file,<br/>parsed in memory" --> SVC
    SPA --- WSA
    MR -- "audio, never stored" --> SVC
    SVC --> PG
    SVC --> EXT
    SVC --> STT
    CI -. "lint · types · tests · image builds" .-> SVC
    GH["GitHub main branch"] -. "auto-deploy on push" .-> CDN
```

| Integration | Role |
|---|---|
| **LLM provider APIs** | Role analysis, planning, interviewing, evaluation and report narrative. Providers can be swapped per purpose through configuration. |
| **Web Speech API** | Speech input and read-aloud in the browser. The candidate always reviews the transcript before sending, and the best-sounding installed voice is selected automatically. |
| **Cloud speech-to-text** | Optional server-side transcription for browsers without built-in speech recognition. Audio is processed in memory and never stored. |
| **Neon PostgreSQL** | System of record, connected through the Vercel integration, plus analytics written in SQL (window functions, JSONB queries). |
| **GitHub Actions** | Runs linting, type checks, the backend and frontend test suites, and Docker image builds on every push. |
| **Vercel** | Hosts the frontend as static files and the FastAPI app as a Python serverless function on the same domain, with security headers and client-side routing. Every push to `main` deploys automatically. A Docker image of the same API is kept as the reference container deployment. |

## Data model

```mermaid
erDiagram
    USERS ||--o{ SESSIONS : owns
    SESSIONS ||--|| ROLE_PROFILES : "analysed into"
    SESSIONS ||--o{ QUESTIONS : plans
    SESSIONS ||--o{ TURNS : contains
    TURNS ||--o| EVALUATIONS : "scored by"
    SESSIONS ||--o| REPORTS : produces
    PROMPT_VERSIONS ||--o{ EVALUATIONS : "generated with"
    SESSIONS ||--o{ LLM_CALLS : audits
    USERS ||--o{ CANDIDATE_PROFILES : saves
    EVALUATION_RUNS ||--o{ EVALUATION_RUN_CASES : contains
```

## Evaluation methodology

Quality is measured, not assumed.

- **Datasets:** 36 evaluator cases (strong, average, weak, incomplete, irrelevant, adversarial, clarification and multi-turn answers), 8 planner cases (one contains an injected job description) and 12 follow-up decision cases. All are versioned and immutable once a baseline exists.
- **Metrics:**
  - score agreement (strict and ±1), mean absolute error and weighted kappa
  - flag accuracy, adversarial resistance and unsupported-claim rate
  - consistency across repeated runs
  - follow-up precision and recall
  - schema validity, and latency percentiles
- **Prompt variants:** zero-shot and few-shot evaluator prompts differ only by a block of calibration examples, so a comparison isolates that one change.
- **Regression gate:** each run is compared with a stored baseline against configured thresholds. A prompt change that lowers quality fails the gate.

**Status:** the harness is complete and tested. Benchmark results will be published here once runs against reviewed labels are complete. No metric is reported before it has been measured.

## Security and privacy

- **Authentication and limits:** bcrypt password hashing, signed JWT sessions, per-route rate limits, input-size limits, and per-session and global cost guards.
- **Prompt-injection defences:** untrusted text (answers, job descriptions, resumes) is wrapped in delimiters, there is a strict instruction hierarchy, outputs are schema-validated, and a leak guard checks interviewer replies.
- **No content in logs:** logs and call audit records contain metadata only, never answers, job descriptions or prompts.
- **Audio and resume files are never stored.** A resume is parsed in memory; only the reviewed profile and a hash of the text are saved. Users can delete saved profiles, individual sessions or their entire account.
- **Production safeguards:** the service refuses to start with a weak signing secret, content logging enabled, or a wildcard CORS policy.

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 (async), asyncpg, Alembic |
| Model access | Own LLM gateway, tenacity retries, Jinja2 prompt templates |
| Scoring support | RapidFuzz (evidence and resume grounding), pandas and scikit-learn (benchmark analysis) |
| Document parsing | pypdf, python-docx |
| Frontend | React 18, TypeScript (strict), Vite, Tailwind CSS, TanStack Query, React Hook Form + Zod, Recharts |
| Voice | Web Speech API, MediaRecorder |
| Quality | pytest (80% coverage gate), Vitest + Testing Library, ruff, mypy, ESLint, Prettier |
| Delivery | Vercel (static + Python serverless), Neon PostgreSQL, GitHub Actions; Docker and nginx for container hosting |

## Project structure

```text
api/              Vercel serverless entry point for the FastAPI app
app/
├── api/          REST endpoints and request/response schemas
├── core/         configuration, LLM gateway, security, errors, logging
├── db/           models, repositories, analytics SQL
├── interview/    planner, orchestrator, interviewer, state machine
├── evaluation/   evaluator, evidence grounding, report engine
├── profiles/     resume text extraction, profile grounding and review rules
├── prompts/      versioned prompt YAML and lock file
└── voice/        server speech-to-text and text-to-speech
frontend/         React single-page application
evaluation/       benchmark datasets, metrics, runner and regression gate
alembic/          database migrations
tests/            unit and integration tests
docs/             architecture, decisions, prompts, evaluation, deployment
```

## Documentation

- [Architecture](docs/architecture.md): component, sequence and lifecycle diagrams
- [Design decisions](docs/DECISIONS.md): architecture decision records
- [Prompt engineering](docs/PROMPTS.md): persona, variants, versioning and injection defences
- [Evaluation](docs/EVALUATION.md) and the [dataset card](evaluation/datasets/DATASET_CARD.md)
- [Deployment](docs/DEPLOYMENT.md)

## License

Released under the [MIT License](LICENSE).
