# AI Interview Coach

A mock-interview platform built as a **structured conversational workflow**, not a chatbot with a system prompt. You pick a role (and optionally paste a job description). The system then:

1. Turns the role or job description into a structured **role profile**.
2. Plans a validated **interview blueprint**.
3. Runs a multi-turn interview by **text or voice**.
4. Scores every answer with a **separate, rubric-based evaluator** whose evidence quotes are checked against your actual words.
5. Decides follow-ups **deterministically**.
6. Writes a **final report** whose numbers are computed in code.

> This score is a practice signal produced by an AI system. It is not an objective assessment of your ability and must not be used for hiring decisions.

*Screenshots / GIF: owner to add.*

---

## Key features

- **Role → role profile → blueprint.** Competencies span technical, problem-solving, communication and behavioural categories. The blueprint is checked by 9 semantic validators (exact stage mix, competency coverage, no near-duplicate questions, difficulty distribution, and more), with a deterministic fixer for benign problems.
- **Separate interviewer and evaluator.** The interviewer (persona "Alex", role prompting) never sees scores, the rubric or expected evidence. The evaluator never writes text the candidate sees. Tests enforce this barrier.
- **Zero-shot and few-shot evaluators.** The variant is selectable per session. The two prompts differ only by a calibration-examples block (enforced by a test).
- **Evidence grounding.** Every evidence quote is checked against the candidate's answers (normalised substring match plus RapidFuzz). Fabricated quotes are dropped and counted. If a score of 3 or more has no verifiable evidence, the evaluator is asked once more, and the score is capped at 2 if nothing grounds.
- **Deterministic control flow.** The LLM produces content; Python decides what happens next. Per-question and per-session follow-up caps plus a hard turn cap guarantee the interview ends (tested against adversarial evaluators).
- **Resumable turns.** If the AI service fails mid-turn, your answer is already saved. Retrying the same request picks up where it failed, without duplicate rows or extra LLM calls.
- **Structured outputs.** Every LLM output is validated with Pydantic. Invalid output goes through a bounded repair loop, and schema validity is recorded per call.
- **Versioned, locked prompts.** Prompts are YAML with SHA-256 lock files. A modified released prompt stops the app from starting, and every result records the prompt version that produced it.
- **Analytics.** SQL window functions and JSONB queries power score trends, category trends, weakest competencies, repeated gaps and follow-up rates.
- **Benchmark harness.** Versioned datasets, metric functions, threshold gating against a baseline, and results written to JSON and the database.
- **Voice.** Speech input uses the browser Web Speech API, with an optional OpenAI speech-to-text fallback. Questions can be read aloud with the browser's speech synthesis. You always review the transcript before sending.

## Architecture

Full diagrams (components, information barrier, resumable turn sequence, lifecycle, data model) are in [docs/architecture.md](docs/architecture.md).

```mermaid
flowchart LR
    UI["React SPA"] --> API["FastAPI"]
    API --> PL["Planner"] & OR["Orchestrator"] & RE["Report engine"]
    OR --> IN["Interviewer"] & EV["Evaluator + grounding"]
    PL & IN & EV & RE --> GW["LLM gateway"] --> P["OpenAI / Anthropic / Fake"]
    API --> DB[("PostgreSQL 16")]
```

## Tech stack

| Area | Technology | Used for |
|---|---|---|
| API | FastAPI, Uvicorn, Pydantic v2 | REST API, validation, error envelope |
| Data | PostgreSQL 16, SQLAlchemy 2 (async), asyncpg, Alembic | persistence, analytics SQL, migrations |
| LLM | `openai`, `anthropic` SDKs behind the project's own `LLMGateway`; tenacity | structured outputs, retries, repair loop, budget guard |
| Prompts | YAML + Jinja2 (`StrictUndefined`) | versioned prompt registry |
| Grounding | rapidfuzz | evidence quote verification |
| Security | bcrypt, PyJWT, slowapi | auth, rate limits |
| Frontend | React 18, TypeScript (strict), Vite, Tailwind, TanStack Query, react-hook-form + zod, Recharts | SPA |
| Voice | Web Speech API (`SpeechRecognition`, `speechSynthesis`), MediaRecorder | voice I/O |
| Quality | pytest, Vitest + Testing Library, ruff, mypy, ESLint, Prettier, GitHub Actions | tests and CI |
| Analysis | pandas, scikit-learn (κ), matplotlib | offline benchmark analysis |

## Prompt-engineering approach

See [docs/PROMPTS.md](docs/PROMPTS.md). In summary:

- Role prompting and persona shaping for the interviewer.
- Zero-shot versus few-shot calibrated evaluator.
- Structured output per prompt.
- Immutable versions with a lock file and changelog.
- Layered prompt-injection defences: delimiter tags with tag neutralising, instruction hierarchy, schema validation, leak-guard regex, no second-order path from the raw job description, an evaluator injection flag, and least data for the interviewer.

## Conversation flow and state machine

The stage order is warm-up → core → scenario → behavioural → closing. The stage mix is fixed per interview type. After each answer, the pure function `decide_next_action` chooses the next step:

| Condition (checked top to bottom) | Outcome |
|---|---|
| turn cap reached | close |
| `clarification_request` (once per question) | free rephrase |
| empty / irrelevant / injection, and budget left | redirect follow-up |
| evidence gap, score ≤ ceiling, and budget left | probe follow-up on the neutral `follow_up_focus` |
| otherwise | next question, or close |

## API overview

Interactive docs are served at `/docs` on the API. The main routes are:

- `/auth/*`
- `/sessions` (CRUD, `analyze-role`, `blueprint`, `start`, `status`)
- `/sessions/{id}/turns`
- `/sessions/{id}/evaluate/{turn_id}`
- `/sessions/{id}/voice/transcribe`
- `/sessions/{id}/report`
- `/analytics/sessions`
- `/health`, `/config/public`, `/prompts`, `/evaluation-runs`

Every error uses the envelope `{"error": {code, message, details, request_id}}`.

## Evaluation methodology

See [docs/EVALUATION.md](docs/EVALUATION.md) and [the dataset card](evaluation/datasets/DATASET_CARD.md).

- **Datasets:** 36 evaluator cases, 8 planner cases (one contains an injected job description) and 12 follow-up cases.
- **Metrics:**
  - score agreement (strict and ±1), MAE and weighted κ
  - flag accuracy, adversarial resistance and unsupported-claim rate
  - consistency across repeats, follow-up precision and recall, schema validity and latency percentiles
  - LLM-judged relevance, clearly labelled as such
- **Gating:** `thresholds.yaml` sets the limits, and the runner exits with 1 on regression.
- **Labels:** all labels are currently **draft labels written by the AI agent** and still need owner review.

## Results

**No benchmark has been recorded yet. Run `make benchmark`.** The only runs so far used the offline fake provider to check the plumbing. Those numbers say nothing about model quality and are not reported here.

## Voice implementation (exact providers)

- **Speech-to-text:** the browser **Web Speech API** (`SpeechRecognition` / `webkitSpeechRecognition`; best supported in Chromium browsers).
  - Fallback: if the browser has no recogniser and `STT_PROVIDER=openai`, audio is recorded with `MediaRecorder` and sent to **OpenAI speech-to-text**, using the model set in `STT_MODEL`.
  - The provider actually used is stored on every turn.
- **Text-to-speech:** the browser `speechSynthesis` API. An optional OpenAI TTS endpoint exists behind `TTS_PROVIDER=openai`.
- **How it fits:** voice is only an input/output layer. The conversation engine receives and returns text, and **audio is never stored**.

The browser support matrix is for the owner to fill in after manual testing.

## Setup

### Docker (recommended)

```bash
cp .env.example .env           # set JWT_SECRET; LLM_DEFAULT_PROVIDER=fake works without keys
docker compose -f docker/docker-compose.yml up --build -d    # or: make up
docker compose -f docker/docker-compose.yml exec api python scripts/seed_demo.py   # optional demo data
open http://localhost:8080     # demo login: demo@example.com / demo-password
```

To use real models, set `LLM_DEFAULT_PROVIDER=openai` (or `anthropic`), the API key, and a **current model ID for every purpose** (`ROLE_ANALYSIS_MODEL`, `BLUEPRINT_MODEL`, `INTERVIEWER_MODEL`, `EVALUATOR_MODEL`, `REPORT_MODEL`, `JUDGE_MODEL`). Model IDs are never hard-coded.

### Local development

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt          # or: uv sync --extra dev
docker compose -f docker/docker-compose.yml up -d db
alembic upgrade head
make dev                                      # API on :8000
cd frontend && npm ci && npm run dev          # SPA on :5173, proxies /api -> :8000
```

### Tests and quality

```bash
make test            # pytest against PostgreSQL (coach_test), FakeLLMProvider only
make lint typecheck  # ruff + mypy
make frontend-test frontend-lint
make prompts-verify  # released prompts unchanged
make smoke           # end-to-end against a running stack (BASE_URL, default http://localhost:8080/api)
```

## Environment variables

Every variable is documented in [.env.example](.env.example). In production (`APP_ENV=production`) the app refuses to start if:

- `JWT_SECRET` is shorter than 32 characters or is the example value,
- `LOG_CONTENT=true`, or
- `CORS_ORIGINS` contains `*`.

## Deployment

1. Provision managed PostgreSQL 16 and set `DATABASE_URL`.
2. Deploy the API image (`docker/Dockerfile.api`) and run `alembic upgrade head` as a release step. Use production values for every setting: a strong `JWT_SECRET`, `APP_ENV=production`, restrictive `CORS_ORIGINS`, and a low `GLOBAL_DAILY_LLM_CALL_BUDGET`.
3. Deploy the web image (`frontend/Dockerfile`) with `/api` proxied to the API, **over HTTPS**. Browsers only allow the microphone on secure origins.
4. Run `BASE_URL=https://<host>/api python scripts/smoke_e2e.py`.
5. Seed demo data (`make seed`) and only then add the live URL here.

## Privacy and data handling

- **Stored:** account (name, email, bcrypt hash), sessions, transcripts (text only), evaluations, reports, and LLM call metadata (no prompt or response content).
- **Never stored:** audio. Logs contain metadata only, never answers, job descriptions or prompts.
- **Sent to third parties:**
  - Prompts go to the configured LLM provider.
  - With browser speech recognition, audio goes to the browser vendor's speech service.
  - With server transcription, audio goes to OpenAI.
- **Deleting data:** sessions can be deleted from the dashboard. *Settings → Delete my account* removes everything you own.
- **Token storage:** the JWT is kept in `localStorage` (`aic.token`). This is simple, but readable by any script running on the page, so XSS must be prevented. React escapes output, `dangerouslySetInnerHTML` is lint-banned, and nginx sends a strict Content-Security-Policy.

## Limitations and future work

- Benchmark labels are drafts until the owner reviews them, and no real-model results exist yet.
- Voice is turn-based, with no streaming or barge-in. Speculative next-question generation and SSE streaming are not implemented.
- Rate limiting uses slowapi's in-memory store, which is per process. Use Redis for multi-instance deployments.
- Practice questions can be copied, but "Practice this" (creating a focused session) is not implemented.

## License

MIT. See [LICENSE](LICENSE).
