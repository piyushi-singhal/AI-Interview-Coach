# Prompt Version Changelog

> **Registry Policy:** Once a prompt is released and recorded in `prompts.lock.json`, its content is immutable. Any modification requires incrementing the version number and adding an entry below.

---

## 2026-10-06 — Initial v1 Release (Phase 1)

### All v1 Prompts Released
- `planner.role_analysis.v1`: Initial role analysis prompt converting job role/JD into structured RoleProfile.
- `planner.blueprint.v1`: Deterministic question blueprint generator covering configured stage mix.
- `interviewer.v1`: Alex persona conducting multi-stage interview with strict turn rules.
- `evaluator.zero_shot.v1`: Zero-shot rubric-based evaluation without few-shot demonstrations.
- `evaluator.few_shot.v1`: Few-shot calibrated evaluation prompt using demonstration examples.
- `report.narrative.v1`: Narrative feedback report synthesis from pre-computed scores and grounded gaps.
- `judge.followup_relevance.v1`: Benchmark LLM-as-a-judge for follow-up relevance.
- `judge.question_relevance.v1`: Benchmark LLM-as-a-judge for question-to-competency alignment.

---

## 2026-12-27 — Resume-aware interviews (addendum E1)

- `planner.candidate_profile.v1` (new): extracts a CandidateProfile (projects, experience, skills, verbatim metrics) from one resume,
  wrapped in `<resume>` as untrusted data. Code grounds every project name, organisation, skill and metric against the resume text
  and drops anything that is not written there.
- `planner.blueprint.v2`: adds resume anchoring (between `min_anchored` and `max_anchored` core/scenario questions tied to a named
  project or organisation, `anchor` field on each item) and an explicit rule against generic textbook questions, after user feedback
  that v1 plans were too basic. Without a profile it behaves like v1 with `anchor: null` everywhere.
- `interviewer.v2`: the redirect follow-up now states plainly, in one neutral sentence, that the reply did not answer the question
  before restating it, after user feedback that gibberish answers were silently accepted. All other text is identical to v1.
- No benchmark comparison yet: the next real benchmark run must compare blueprint v1 vs v2 on planner_cases (owner action).
