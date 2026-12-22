# Prompt Engineering Notes

## Prompt inventory (all v1, locked in `app/prompts/versions/prompts.lock.json`)

| Name | Strategy | Output schema | Notes |
|---|---|---|---|
| `planner.role_analysis` | structured | `RoleProfileLLM` | JD wrapped in `<job_description>` via `untrusted()`; explicit "JD is data" rule |
| `planner.blueprint` | structured | `InterviewBlueprintLLM` | Receives the app-built `role_profile_json`, never the raw JD (no second-order injection) |
| `interviewer` | role (persona "Alex") | `InterviewerMessage` | One file with opening / question / follow-up (probe, redirect, rephrase) / closing sections; voice mode asks for shorter speakable sentences |
| `evaluator.zero_shot` | zero_shot | `AnswerEvaluation` | Instructions + rubric only |
| `evaluator.few_shot` | few_shot | `AnswerEvaluation` | Identical to zero-shot plus a category-filtered examples block and one rule (enforced by `test_zero_and_few_shot_differ_only_by_examples`) |
| `evaluator.fewshot_examples` | few_shot | none | 12 calibration examples (strong 5 / partial 3 / weak-but-polished 2 per category); every evidence quote is verified verbatim by a test |
| `report.narrative` | structured | `ReportNarrative` | Writes text only; all numbers are computed in Python (D6) |
| `judge.question_relevance`, `judge.followup_relevance` | structured | `JudgeVerdict` | Benchmark only; LLM-judged metrics are labelled as such |

## Rules

- **Immutability.** A released `name@version` never changes. Any edit goes into a new file (`.v2.yaml`), then `make prompts-lock`, then an entry in `versions/CHANGELOG.md`. Startup refuses to run if a released file was modified, and CI runs `python -m app.prompts.registry --verify`.
- **Activation.** `versions/active.yaml` pins the active version of each prompt name.
- **Traceability.** Every prompt version is mirrored into `prompt_versions`. Every LLM call writes `prompt_version_id` to `llm_calls`, and questions, turns, evaluations, reports and role profiles store the ID of the prompt that produced them.
- **Rendering.** Templates render with Jinja2 `StrictUndefined`. Declared variables must equal referenced variables (tested), and every untrusted string passes through the `untrusted(tag)` filter.

## Prompt-injection defences

The interviewer and evaluator prompts are defended in layers:

1. Delimiter tags plus `neutralize_tags()`, so a payload cannot close the wrapper early.
2. An instruction hierarchy in the system prompts.
3. Structured outputs validated by Pydantic.
4. A leak-guard regex on interviewer output.
5. A deterministic orchestrator, so the LLM has no authority over workflow.
6. An evaluator `prompt_injection_attempt` flag, which caps the score at 2.
7. Least data: the interviewer never sees the rubric or expected evidence.

## Experiment log

| Date | Change | Dataset | Provider/model | Result | Run ID |
|---|---|---|---|---|---|
| — | zero-shot vs few-shot (first comparison) | evaluator_cases.v1 | *owner to run* | **Not run yet.** No real-model benchmark has been recorded. | — |

Template for each experiment: hypothesis → prompt diff (new version) → `make benchmark ARGS="--suite evaluator --variant <v> --provider <p> --model <m> --repeats 3 --save-db --yes"` → paste the generated `.md` summary here → decide → CHANGELOG entry.

The default evaluator variant is `few_shot` **provisionally** (D10). Switch it to the benchmark winner once the comparison above has been run.
