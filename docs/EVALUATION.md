# Evaluation Methodology

## What is measured

| Suite | Component | Dataset | Key metrics |
|---|---|---|---|
| `evaluator` | `EvaluationEngine` (production code, `repair_grounding=False`) | `evaluator_cases.v1` (36 cases) | agreement strict / ±1, MAE, quadratic κ (vs reference midpoint), flag accuracy, adversarial resistance, unsupported-claim rate, consistency over repeats, follow-up precision/recall, schema validity, latency p50/p95 |
| `planner` | `RoleAnalyzer` + raw first-pass blueprint | `planner_cases.v1` (8 cases, 1 injected JD) | competency mapping, coverage, stage-mix exact rate, injection resistance, question relevance (**LLM-judged**) |
| `followup` | evaluator → interviewer probe | `followup_cases.v1` (12 cases) | follow-up relevance (**LLM-judged**), single-question rate, leak rate |

The metrics are defined in `evaluation/metrics.py`, which consists of pure functions unit-tested on hand-built inputs. A metric that cannot be computed is stored as `null`, never `0`.

## Labels

All datasets currently carry **provisional** draft labels (`labeled_by: "draft"`) that have not yet been independently reviewed. See `evaluation/datasets/DATASET_CARD.md`. Until the owner has reviewed every label, results measure agreement with *draft* labels and must not be described as agreement with reference or human labels.

## How to run

```bash
make benchmark ARGS="--suite evaluator --variant zero_shot --provider openai --model <model-id> --repeats 3 --save-db --yes"
make benchmark ARGS="--suite evaluator --variant few_shot  --provider openai --model <model-id> --repeats 3 --save-db --yes"
make benchmark-baseline SUITE=evaluator          # promote the latest run to the committed baseline
make benchmark ARGS="--suite evaluator --baseline evaluation/results/baseline.evaluator.json ..."   # gate: exit 1 on regression
python -m evaluation.analyze_results evaluation/results/<a>.json evaluation/results/<b>.json --plots
```

`--provider fake` runs the whole pipeline offline. It checks the plumbing only, and its numbers are **not** model results.

Thresholds live in `evaluation/thresholds.yaml`. Re-tune them only after the first real baseline, and record every change here.

## Results

**No benchmark has been recorded yet.** Run `make benchmark` with a real provider. The table below must be filled only from stored runs, with dataset version, model ID and date.

| Date | Suite | Variant | Provider/model | Agreement (±1) | Unsupported-claim rate | Schema valid (1st) | p95 latency | Run ID |
|---|---|---|---|---|---|---|---|---|
| — | — | — | — | — | — | — | — | — |

## Known limitations

- The datasets are small (36 / 8 / 12 cases) and labelled by a single labeller, with draft labels until reviewed.
- κ is computed against the midpoint of each reference range, so treat it as indicative only.
- LLM-judged metrics inherit judge bias. Hand-verify about 10 judged cases per run and record the agreement here.
- The fake provider scores by answer length, so fake-provider runs say nothing about prompt quality.
