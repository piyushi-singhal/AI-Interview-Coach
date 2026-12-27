# Build Checklist (Spec §24) — status as of 2026-12-22

Legend: `[x]` done and verified · `[~]` done, not verifiable on the build machine · `[ ]` owner action

## Blueprint checklist

- [x] Multi-turn interview works end to end (API tests, smoke run, browser)
- [x] Role/JD converted into a structured RoleProfile
- [x] Question blueprint generated and validated (9 rules + fixer)
- [x] Interviewer and evaluator are separate workflows (barrier tests)
- [x] Zero-shot baseline exists
- [x] Few-shot evaluator version exists
- [x] Role prompting implemented
- [x] Persona shaping implemented
- [x] Deterministic, capped state machine
- [x] Structured JSON / Pydantic validation with repair loop
- [x] PostgreSQL persists sessions and evaluations
- [x] SQL analytics queries exist and are tested
- [x] Benchmark dataset exists (36 / 8 / 12 cases, versioned), **labels are drafts**
- [x] Prompt regression gate exists (`compare.py`, exit codes tested)
- [x] Voice input (browser STT + server STT fallback), tested with mocks
- [x] Voice output (browser TTS), tested with mocks
- [x] Final report works
- [x] Prompt versions tracked (immutable, locked, changelogged)
- [x] README includes architecture and evaluation methodology
- [ ] All resume metrics backed by real results *(owner: run real benchmarks)*

## Additional

- [x] `docker compose up` (db, migrate, api, web) runs; smoke test passes through nginx (2026-12-22)
- [x] `make test` green (201 passed)
- [x] CI green: backend, frontend and docker jobs pass on GitHub Actions (run 51072009331)
- [x] Error envelope on every error; idempotent/resumable `POST /turns`
- [x] Evidence grounding implemented; `unsupported_claim_rate` metric implemented *(real benchmark pending)*
- [x] No candidate/JD content in logs or `llm_calls`; audio never stored (tests)
- [x] Rate limits, input limits, per-session and global cost guards active (tests)
- [x] Disclaimer on report, README and evaluation page
- [x] `docs/DECISIONS.md`, `PROGRESS.md`, `PROMPTS.md`, `EVALUATION.md` and `architecture.md` exist

## Owner handoff (§25)

- [ ] `.env` with real keys and current model IDs
- [ ] Review and correct all benchmark labels and few-shot examples
- [ ] First real benchmark runs (zero- vs few-shot); promote baselines; pick the default variant
- [ ] Hand-verify about 10 LLM-judged cases per run
- [ ] Manual voice test in 2+ browsers; fill in the support matrix
- [ ] Deploy over HTTPS, run the smoke test, add the live URL
- [ ] Lighthouse accessibility ≥ 90 on the Interview and Report pages
