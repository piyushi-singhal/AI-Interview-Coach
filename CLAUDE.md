# CLAUDE.md — working rules for this repository

You are building **AI Interview Coach**, the owner's flagship portfolio project (Applied AI + Backend). Correctness, honesty and testability matter more than feature count.

## 1. Read before writing any code (in this order)

1. `AI_Interview_Coach_Build_Spec.md`: the base spec. It is authoritative. Read all of it.
2. `docs/SPEC_ADDENDUM_v1.1.md`: extensions E1–E7 and the updated phase order. It overrides the base spec only where it says so explicitly.
3. `docs/DECISIONS.md`: accepted ADRs. New decisions start at ADR-021.
4. `docs/PROGRESS.md`: where the build currently stands.
5. `docs/checklist.md` and `docs/context.md`: the granular checklist and architecture notes.

At the start of every session, re-read `docs/PROGRESS.md` and continue from the first unfinished item. Don't trust your memory of an earlier session.

## 2. Current status

- **Phase 0 is done.** Next is **Phase 1**, which begins with the **audit** in addendum §0.2: the existing code in `app/core`, `app/db`, `app/prompts` and `alembic/` was written without tests.
- Follow the phase order in **addendum §9**. Don't start a phase until the previous one's Definition of Done is met and its tests pass.

## 3. Hard rules (summary — full text in base spec §0.2)

- **R1:** no secrets in code or commits; `.env.example` holds placeholders only.
- **R2:** tests never call real LLM APIs; use `FakeLLMProvider`. Real calls happen only in `make benchmark` and `@pytest.mark.live`.
- **R3:** no prompt text in Python. Prompts live in versioned YAML under `app/prompts/`. To change a prompt, create a new version file; never edit an existing version.
- **R4:** the interviewer and evaluator are separate code paths. The interviewer never sees scores, rubrics or expected evidence.
- **R5:** the LLM never controls workflow; Python decides transitions, limits and maths.
- **R6:** validate every LLM output with Pydantic before use.
- **R7:** wrap untrusted text (answers, job descriptions, résumés) in delimiter tags and treat it as data.
- **R8:** never log answers, job descriptions, résumés or transcripts.
- **R9:** **never fabricate metrics.** No number goes in the README, UI or comments unless a stored result file backs it.
- **R10:** typed (`mypy` clean), `ruff` formatted and linted, tested.
- **Schema changes go through Alembic migrations only.** Never use `create_all()` outside tests.
- **No new infrastructure** (queues, Redis, vector DBs, LangChain, Kubernetes, Prometheus). See addendum §8. If you think you need one, write an ADR proposal and stop.
- **Never run `terraform apply`, never deploy and never touch real cloud credentials.** The owner does that.

## 4. How to work

- Build in **small, reviewable steps**. After each meaningful step, run the checks below.
- When something isn't specified, pick the simplest option consistent with base spec §1.3 and record it in `docs/DECISIONS.md`. Don't invent product features.
- If two requirements conflict, stop, choose the stricter or safer one, and record an ADR.
- After each phase, update `docs/PROGRESS.md` with what you built, what you tested, test results, and what's deferred. Then tick the matching items in `docs/checklist.md`.
- Commit messages: `phase-N: <what>`, e.g. `phase-3.5: candidate profile extraction + grounding`. Don't push unless the owner asks.

## 5. Commands

| Task | Command |
|---|---|
| Install / sync deps | `uv sync` (ADR-019; never hand-edit `requirements*.txt`, export them from `pyproject.toml`) |
| Run full stack locally | `make up` (Docker Compose: db, migrate, api, web) |
| Migrate | `make migrate` |
| Lint + types | `make lint` (`ruff check`, `ruff format --check`, `mypy app evaluation`) |
| Tests | `make test` (`pytest -m "not live"`) |
| Benchmark (costs money, owner only) | `make benchmark` |
| Human agreement | `make agreement` |
| Load test (fake LLM only) | `make loadtest` |

If a `make` target doesn't exist yet, creating it belongs to the current phase.

## 6. Definition of "done" for any change

Lint passes, types pass, tests pass (with new tests for new behaviour), migrations upgrade and downgrade cleanly, `docs/PROGRESS.md` is updated, and no rule above is broken.
