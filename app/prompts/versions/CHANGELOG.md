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
