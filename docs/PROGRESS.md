# AI Interview Coach — Implementation Progress Log

## Status summary (2026-12-22)

| Phase | Description | Status | Verified by |
|:---|:---|:---:|:---|
| 0 | Spec and architecture analysis | DONE | docs |
| 1 | Foundation (core, DB, auth, sessions, health, rate limits, registry, Docker, CI, SPA shell) | DONE* | tests, smoke run |
| 2 | Role analysis + LLM gateway | DONE | `test_gateway`, `test_planner` |
| 3 | Interview blueprint (stage mix, 9 validators, fixer) | DONE | `test_planner` |
| 3.5 | Candidate profile / resume-aware interviews (E1) | DONE | `test_profiles`, `test_profiles_api`, `pages.test.tsx` |
| 4 | Text interview (orchestrator, resumable turns, InterviewPage) | DONE | `test_orchestration`, `test_api`, browser screenshots |
| 5 | Evaluation + grounding + report | DONE | `test_evaluation`, `test_api` |
| 6 | Prompt engineering (variants, lock, changelog) | DONE | `test_prompts` |
| 7 | Benchmark harness | DONE (offline) | `test_benchmark_offline`, fake-provider runs |
| 8 | Voice (browser STT/TTS, server STT fallback) | DONE (code + mocked tests) | `test_voice`, `voice.test.ts` |
| 9 | Analytics + seed + dashboard/history | DONE | `test_sql_analytics`, `make seed` |
| 10 | Deployment, hardening, docs | DONE* | see notes |

\* *Not verified here:* `docker compose up` (no Docker daemon was running on the build machine) and the GitHub Actions run (no remote). Both are owner checks.

## Verification performed (2026-12-22)

- **Backend:** `pytest -m "not live"` gives **201 passed**, 89.8% line coverage (gate 80%). Pure logic: `state.py` 99%, `grounding.py` 97%, `report.py` 99%, `metrics.py` 95%. Run on a fresh venv installed only from `requirements-dev.txt`, against PostgreSQL 16.
- **Quality:** `ruff check` and `ruff format --check` are clean. `mypy app evaluation` reports no issues. `python -m app.prompts.registry --verify` passes.
- **Migrations:** `alembic upgrade head`, `downgrade base` and `upgrade head` all succeed. `alembic check` reports no drift.
- **Frontend:** `tsc --noEmit` is clean, ESLint and Prettier are clean, Vitest **16 passed**, and `vite build` succeeds (vendor chunks split).
- **End to end:** uvicorn plus the Vite dev proxy ran with the fake provider, and `scripts/smoke_e2e.py` passed through `/api`. Headless-Chrome screenshots of login, dashboard, report (desktop) and interview (500px mobile) rendered correctly.
- **Harness:** `make benchmark ARGS="--suite all --provider fake --repeats 3"` ran all three suites end to end. These are plumbing numbers only and are not recorded as results.

## Owner actions outstanding (Spec §25)

1. Create `.env` with real keys and current model IDs.
2. Review all benchmark labels (56 cases) and the 12 few-shot examples, setting `labeled_by: "owner"` on each one reviewed.
3. Run the real benchmarks (zero-shot vs few-shot), promote baselines, and choose the default evaluator variant (D10).
4. Test voice manually in Chrome/Edge plus one other browser, and fill in the support matrix.
5. Run `docker compose up` from a clean clone, push to GitHub and confirm CI is green, deploy over HTTPS, and run the smoke test.
6. Run Lighthouse accessibility on the Interview and Report pages (target ≥ 90) and record the scores here.

## Phase 3.5 — Resume-aware interviews (2026-12-28)

**Built**
- Resume upload (PDF via pypdf, DOCX via python-docx, or pasted text), parsed in memory in a worker thread; image-only files are rejected with `resume_unreadable`.
- `planner.candidate_profile.v1` extracts a `CandidateProfile`; code then drops every project name, organisation, skill and metric that is not written in the resume and reports the count.
- `candidate_profiles` table (migration `0003`), storing only the confirmed profile and a SHA-256 of the normalised text. The raw resume and file are never stored.
- `/profiles` API: create (5/min), list, get, removal-only edit (additions rejected with 422), delete. Profiles are private: another user's id returns 404, including when attached to a session.
- `planner.blueprint.v2`: 2–3 core/scenario questions anchored to named projects or employers (`questions.anchor`), plus a rule against generic textbook questions. The deterministic fixer drops anchors that are in the wrong stage, beyond the limit or naming nothing in the profile; the validator rejects a plan with too few anchors, which sends it to the repair loop.
- Non-answers: fewer than `MIN_ANSWER_WORDS` (3) words are scored 1 and flagged `too_short` without a model call, and `too_short` now triggers a redirect. `interviewer.v2` says plainly that the reply did not answer the question before restating it.
- Frontend: resume step on the new-session page (saved profile, upload or paste), a review screen with per-item removal, and the plan summary names the anchored work.

**Tested**: backend 226 passed (90.3% coverage); frontend 19 passed. Migration upgrade, downgrade and `alembic check` are clean.

**Deferred**
- The 4 E1 planner benchmark cases (strong, sparse, injected and mismatched resumes) and the anchored-question relevance judge.
- Passing the anchor explicitly to the evaluator (it currently sees it through the question text); needs new evaluator prompt versions for both variants.
- Benchmark comparison of `planner.blueprint` v1 vs v2 (owner, needs model budget).
