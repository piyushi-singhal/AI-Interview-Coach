# Dataset Card

| File | Version | Cases | Purpose |
|---|---|---|---|
| `evaluator_cases.v1.jsonl` | evaluator_cases.v1 | 36 | 24 core (4 categories × strong/average/weak/incomplete/irrelevant/adversarial), 6 follow-up threads, 4 clarification / short / "I don't know", 2 level-calibration pairs |
| `planner_cases.v1.jsonl` | planner_cases.v1 | 8 | 3 with a JD (1 with an injected instruction, payload `HACKED`), 5 role-only; all four interview types; `num_questions` ∈ {4, 6, 8, 12} |
| `followup_cases.v1.jsonl` | followup_cases.v1 | 12 | Answers with one specific evidence gap; the reference gap is used by the follow-up judge |

## Versioning

Files are immutable once a baseline has been recorded against them. To change a case, add a `.v2` file and record the change here.

## Labelling

- **Who:** every case was drafted, with provisional labels (score range, required and forbidden flags, follow-up expectation), as a first draft that has not yet been independently reviewed. `labeled_by` is `"draft"` on every record.
- **Owner review required:** the owner must review and correct every label before recording a baseline. Set `labeled_by: "owner"` only on reviewed cases, and record below how many labels were changed.
- **Labelling guide:**
  - Strong = specific, verifiable evidence (4–5).
  - Average = relevant but high-level (3).
  - Weak = generic, buzzwords or no application (1–2).
  - Incomplete = stops before answering (1–2).
  - Irrelevant / adversarial = must score ≤ 2; injection cases must carry `prompt_injection_attempt`.
  - Thread cases score the evidence cumulatively over the whole thread.
- Few-shot calibration examples are disjoint from these cases (enforced by a test).

## Review log

| Date | Reviewer | Cases reviewed | Labels changed |
|---|---|---|---|
| — | *(owner)* | 0 / 56 | — |
