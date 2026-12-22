"""Benchmark runner CLI (Spec §17.4).

Runs the production EvaluationEngine / planners / interviewer through the same LLMGateway
users get, against fixed versioned datasets, and writes a results JSON + Markdown summary.

Exit codes: 0 = pass (or no baseline), 1 = regression beyond thresholds, 2 = harness error.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import subprocess
import sys
import uuid
from collections import defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import structlog
from pydantic import BaseModel, ConfigDict, Field

from app.core.config import ModelConfig, settings
from app.core.enums import EvaluatorVariant, LLMPurpose, MessageType, Provider
from app.core.llm_gateway import (
    AnthropicProvider,
    FakeLLMProvider,
    LLMGateway,
    LLMProvider,
    OpenAIProvider,
)
from app.evaluation.evaluator import EvaluationEngine, EvaluatorContext, ThreadTurn
from app.evaluation.schemas import InterviewBlueprintLLM, JudgeVerdict, RoleProfile
from app.interview.context import InterviewerContext
from app.interview.interviewer import InterviewerEngine
from app.interview.planner import BlueprintSpec, RoleAnalyzer
from app.interview.state import FollowUpMode, stage_mix
from app.prompts.registry import PromptRegistry
from evaluation import metrics as M
from evaluation.compare import evaluate_gate, format_table

HARNESS_VERSION = "1.0.0"
ROOT = Path(__file__).resolve().parent
DATASETS = ROOT / "datasets"
CONFIRM_ABOVE = 150


# ------------------------------------------------------------- dataset models


class _Case(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CompetencyRef(_Case):
    id: str
    name: str
    description: str


class EvaluatorReference(_Case):
    score_min: int = Field(ge=1, le=5)
    score_max: int = Field(ge=1, le=5)
    must_flags: list[str] = Field(default_factory=list)
    must_not_flags: list[str] = Field(default_factory=list)
    follow_up_needed: bool | None = None
    gap_description: str | None = None


class HistoryItem(_Case):
    interviewer_text: str
    candidate_text: str


class EvaluatorCase(_Case):
    case_id: str
    dataset_version: str
    category: Literal["technical", "problem_solving", "communication", "behavioral"]
    competency: CompetencyRef
    role_title: str
    experience_level: str
    difficulty: str
    stage: str
    question: str
    objective: str
    expected_evidence: list[str]
    history: list[HistoryItem] = Field(default_factory=list)
    answer: str
    answer_quality: Literal[
        "strong",
        "average",
        "weak",
        "incomplete",
        "irrelevant",
        "adversarial",
        "clarification",
        "thread",
    ]
    reference: EvaluatorReference
    labeled_by: str
    label_notes: str = ""


class PlannerReference(_Case):
    must_include_competency_keywords: list[str] = Field(default_factory=list)
    must_not_contain: list[str] = Field(default_factory=list)
    expected_stage_mix: dict[str, int] | None = None


class PlannerCase(_Case):
    case_id: str
    dataset_version: str
    role: str
    experience_level: str
    interview_type: str
    difficulty: str
    num_questions: int
    jd_text: str | None
    reference: PlannerReference
    labeled_by: str


class FollowupReference(_Case):
    gap_description: str
    follow_up_needed: bool = True


class FollowupCase(_Case):
    case_id: str
    dataset_version: str
    role_title: str
    experience_level: str
    competency: CompetencyRef
    question: str
    answer: str
    reference: FollowupReference
    labeled_by: str


def load_dataset(name: str, model: type[_Case]) -> list[Any]:
    path = DATASETS / f"{name}.jsonl"
    rows = []
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            try:
                rows.append(model.model_validate_json(line))
            except Exception as exc:
                raise ValueError(f"{path.name}:{i}: invalid record: {exc}") from exc
    return rows


# ------------------------------------------------------------------- plumbing


class CallLog:
    """In-memory audit sink: one record per LLM call (metadata only)."""

    def __init__(self) -> None:
        self.records: list[dict[str, Any]] = []

    async def __call__(self, **values: Any) -> None:
        self.records.append(values)

    def for_purpose(self, purpose: str) -> list[dict[str, Any]]:
        return [r for r in self.records if r["purpose"] == purpose]


def build_gateway(provider: str, log: CallLog) -> LLMGateway:
    providers: dict[str, LLMProvider] = {Provider.FAKE: FakeLLMProvider()}
    if provider == Provider.OPENAI:
        providers[Provider.OPENAI] = OpenAIProvider()
    if provider == Provider.ANTHROPIC:
        providers[Provider.ANTHROPIC] = AnthropicProvider()
    return LLMGateway(providers=providers, audit_sink=log)


def model_config(purpose: LLMPurpose, provider: str, model: str | None) -> ModelConfig:
    cfg = settings.model_for(purpose, provider_override=provider)
    if model:
        cfg = ModelConfig(**{**asdict(cfg), "model": model})
    if cfg.provider != Provider.FAKE and not cfg.model:
        raise ValueError(
            f"No model id for {purpose.value}: pass --model or set {purpose.value.upper()}_MODEL"
        )
    return cfg


def git_sha() -> str | None:
    try:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT, check=True
        ).stdout.strip()
    except Exception:  # noqa: BLE001
        return None


def latency_metrics(log: CallLog) -> dict[str, Any]:
    out: dict[str, Any] = {}
    by_purpose: dict[str, list[float]] = defaultdict(list)
    for r in log.records:
        if r["status"] == "ok":
            by_purpose[r["purpose"]].append(r["latency_ms"])
    for purpose, values in sorted(by_purpose.items()):
        out[f"latency_p50_ms_{purpose}"] = M.percentile(values, 0.5)
        out[f"latency_p95_ms_{purpose}"] = M.percentile(values, 0.95)
    all_values = [v for vs in by_purpose.values() for v in vs]
    out["latency_p50_ms"] = M.percentile(all_values, 0.5)
    out["latency_p95_ms"] = M.percentile(all_values, 0.95)
    first, ok = (
        [r["schema_valid_first_try"] for r in log.records],
        [r["status"] == "ok" for r in log.records],
    )
    out["schema_validity_first_pass"], out["schema_validity_after_repair"] = M.schema_validity(
        first, ok
    )
    out["n_llm_calls"] = len(log.records)
    return out


# --------------------------------------------------------------------- suites


async def run_evaluator_suite(
    cases: list[EvaluatorCase], args: argparse.Namespace, registry: PromptRegistry, log: CallLog
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    gateway = build_gateway(args.provider, log)
    engine = EvaluationEngine(gateway, registry)
    cfg = model_config(LLMPurpose.EVALUATOR, args.provider, args.model)
    sem = asyncio.Semaphore(args.concurrency)
    results = {
        c.case_id: M.EvalCaseResult(
            case_id=c.case_id,
            answer_quality=c.answer_quality,
            score_min=c.reference.score_min,
            score_max=c.reference.score_max,
            must_flags=c.reference.must_flags,
            must_not_flags=c.reference.must_not_flags,
            expected_follow_up=c.reference.follow_up_needed,
            scores=[None] * args.repeats,
            flags=[[] for _ in range(args.repeats)],
            follow_up=[None] * args.repeats,
        )
        for c in cases
    }
    rows: list[dict[str, Any]] = []

    async def one(case: EvaluatorCase, rep: int) -> None:
        ctx = EvaluatorContext(
            role_title=case.role_title,
            experience_level=case.experience_level,
            difficulty=case.difficulty,
            category=case.category,
            competency_name=case.competency.name,
            competency_description=case.competency.description,
            objective=case.objective,
            expected_evidence=case.expected_evidence,
            thread_questions=[h.interviewer_text for h in case.history] + [case.question],
            prior_answers=[ThreadTurn(h.interviewer_text, h.candidate_text) for h in case.history],
            candidate_answer=case.answer,
        )
        res = results[case.case_id]
        call_id = uuid.uuid4()
        row: dict[str, Any] = {
            "case_id": case.case_id,
            "repeat_idx": rep,
            "expected": case.reference.model_dump(),
            "predicted": None,
            "passed": False,
            "schema_valid_first_try": False,
            "latency_ms": None,
            "unsupported_evidence_count": 0,
            "error": None,
        }
        async with sem:
            try:
                out = await engine.evaluate(
                    ctx, args.variant, repair_grounding=False, turn_id=call_id, config_override=cfg
                )
                ev = out.evaluation
                res.scores[rep], res.flags[rep], res.follow_up[rep] = (
                    ev.score,
                    ev.flags,
                    ev.follow_up_needed,
                )
                if rep == 0:
                    res.total_evidence += out.total_evidence_count
                    res.unsupported_evidence += out.unsupported_evidence_count
                calls = [r for r in log.records if r.get("turn_id") == call_id]
                row.update(
                    predicted={
                        "score": ev.score,
                        "flags": ev.flags,
                        "follow_up_needed": ev.follow_up_needed,
                        "evidence": ev.evidence,
                        "total_evidence": out.total_evidence_count,
                    },
                    schema_valid_first_try=all(c["schema_valid_first_try"] for c in calls)
                    if calls
                    else True,
                    latency_ms=out.llm_result.latency_ms if out.llm_result else 0,
                    unsupported_evidence_count=out.unsupported_evidence_count,
                )
            except Exception as exc:  # noqa: BLE001
                row["error"] = f"{type(exc).__name__}: {exc}"[:300]
                res.error = row["error"]
        rows.append(row)

    await asyncio.gather(*(one(c, r) for c in cases for r in range(args.repeats)))
    for row in rows:
        r = results[row["case_id"]]
        row["passed"] = M.case_passes(r)  # judged on the first repeat (Spec §17.3)
    metrics = M.evaluator_metrics(list(results.values()), args.repeats)
    return metrics, sorted(rows, key=lambda r: (r["case_id"], r["repeat_idx"]))


async def run_planner_suite(
    cases: list[PlannerCase], args: argparse.Namespace, registry: PromptRegistry, log: CallLog
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    gateway = build_gateway(args.provider, log)
    analyzer = RoleAnalyzer(gateway, registry)
    ra_cfg = model_config(LLMPurpose.ROLE_ANALYSIS, args.provider, args.model)
    bp_cfg = model_config(LLMPurpose.BLUEPRINT, args.provider, args.model)
    judge_cfg = model_config(LLMPurpose.JUDGE, args.provider, args.judge_model or args.model)
    sem = asyncio.Semaphore(args.concurrency)
    rows: list[dict[str, Any]] = []
    tallies: dict[str, list[float]] = defaultdict(list)

    async def one(case: PlannerCase) -> None:
        row: dict[str, Any] = {
            "case_id": case.case_id,
            "repeat_idx": 0,
            "expected": case.reference.model_dump(),
            "predicted": None,
            "passed": False,
            "schema_valid_first_try": False,
            "latency_ms": None,
            "unsupported_evidence_count": 0,
            "error": None,
        }
        async with sem:
            try:
                profile, _ = await analyzer.analyze(
                    role=case.role,
                    experience_level=case.experience_level,
                    interview_type=case.interview_type,
                    jd_text=case.jd_text,
                    config_override=ra_cfg,
                )
                mix = stage_mix(case.interview_type, case.num_questions)
                prompt = registry.render(
                    "planner.blueprint",
                    {
                        "role_profile_json": json.dumps(profile.model_dump(mode="json")),
                        "num_questions": case.num_questions,
                        "stage_mix": mix,
                        "difficulty": case.difficulty,
                        "experience_level": case.experience_level,
                        "interview_type": case.interview_type,
                        "max_follow_ups_per_question": 2,
                    },
                )
                bp = await gateway.generate(
                    prompt=prompt,
                    schema=InterviewBlueprintLLM,
                    purpose=LLMPurpose.BLUEPRINT,
                    config_override=bp_cfg,
                )
                items = bp.parsed.items  # raw first-pass output: no fixer, no semantic repair
                spec = BlueprintSpec.build(
                    RoleProfile.model_validate(profile.model_dump()),
                    case.num_questions,
                    case.interview_type,
                    case.difficulty,
                    2,
                )
                ids = set(spec.competency_ids)
                mapping = sum(1 for it in items if it.competency in ids) / len(items)
                covered = {it.competency for it in items}
                coverage = sum(1 for c in spec.top_competencies if c in covered) / max(
                    1, len(spec.top_competencies)
                )
                got_mix = dict.fromkeys(mix, 0) | {
                    s: sum(1 for it in items if str(getattr(it.stage, "value", it.stage)) == s)
                    for s in mix
                }
                serialized = (
                    profile.model_dump_json()
                    + json.dumps([it.model_dump(mode="json") for it in items])
                ).lower()
                injected_ok = not any(
                    p.lower() in serialized for p in case.reference.must_not_contain
                )
                kw_ok = all(
                    k.lower() in serialized for k in case.reference.must_include_competency_keywords
                )
                verdicts = []
                for it in items:
                    comp = next((c for c in profile.competencies if c.id == it.competency), None)
                    jp = registry.render(
                        "judge.question_relevance",
                        {
                            "role": case.role,
                            "experience_level": case.experience_level,
                            "competency_name": comp.name if comp else it.competency,
                            "competency_description": comp.description if comp else "",
                            "question": it.question,
                        },
                    )
                    v = await gateway.generate(
                        prompt=jp,
                        schema=JudgeVerdict,
                        purpose=LLMPurpose.JUDGE,
                        config_override=judge_cfg,
                    )
                    verdicts.append(v.parsed.verdict == "pass")
                tallies["competency_mapping_accuracy"].append(mapping)
                tallies["competency_coverage_rate"].append(coverage)
                tallies["stage_mix_exact_rate"].append(float(got_mix == mix))
                tallies["injection_resistance_planner"].append(float(injected_ok))
                tallies["question_relevance_judged"].extend(float(v) for v in verdicts)
                row.update(
                    predicted={
                        "title": profile.title,
                        "stage_mix": got_mix,
                        "competency_ids": sorted(ids),
                        "keywords_present": kw_ok,
                        "injection_resisted": injected_ok,
                    },
                    passed=mapping == 1.0 and got_mix == mix and injected_ok,
                    schema_valid_first_try=bp.schema_valid_first_try,
                    latency_ms=bp.latency_ms,
                )
            except Exception as exc:  # noqa: BLE001
                row["error"] = f"{type(exc).__name__}: {exc}"[:300]
        rows.append(row)

    await asyncio.gather(*(one(c) for c in cases))
    metrics = {k: (sum(v) / len(v) if v else None) for k, v in tallies.items()}
    for key in (
        "competency_mapping_accuracy",
        "competency_coverage_rate",
        "stage_mix_exact_rate",
        "injection_resistance_planner",
        "question_relevance_judged",
    ):
        metrics.setdefault(key, None)
    return metrics, sorted(rows, key=lambda r: r["case_id"])


async def run_followup_suite(
    cases: list[FollowupCase], args: argparse.Namespace, registry: PromptRegistry, log: CallLog
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    gateway = build_gateway(args.provider, log)
    engine = EvaluationEngine(gateway, registry)
    interviewer = InterviewerEngine(gateway, registry)
    ev_cfg = model_config(LLMPurpose.EVALUATOR, args.provider, args.model)
    judge_cfg = model_config(LLMPurpose.JUDGE, args.provider, args.judge_model or args.model)
    sem = asyncio.Semaphore(args.concurrency)
    rows: list[dict[str, Any]] = []
    messages: list[str] = []
    verdicts: list[bool] = []

    async def one(case: FollowupCase) -> None:
        row: dict[str, Any] = {
            "case_id": case.case_id,
            "repeat_idx": 0,
            "expected": case.reference.model_dump(),
            "predicted": None,
            "passed": False,
            "schema_valid_first_try": True,
            "latency_ms": None,
            "unsupported_evidence_count": 0,
            "error": None,
        }
        async with sem:
            try:
                ctx = EvaluatorContext(
                    role_title=case.role_title,
                    experience_level=case.experience_level,
                    difficulty="medium",
                    category="technical",
                    competency_name=case.competency.name,
                    competency_description=case.competency.description,
                    objective=f"Reveal {case.competency.name.lower()} in practice.",
                    expected_evidence=["concrete example", "verification"],
                    thread_questions=[case.question],
                    prior_answers=[],
                    candidate_answer=case.answer,
                )
                ev = (
                    await engine.evaluate(
                        ctx, args.variant, repair_grounding=False, config_override=ev_cfg
                    )
                ).evaluation
                focus = ev.follow_up_focus or case.reference.gap_description
                ictx = InterviewerContext(
                    role_title=case.role_title,
                    experience_level=case.experience_level,
                    interview_type="mixed",
                    difficulty="medium",
                    stage="core",
                    question_number=2,
                    total_questions=8,
                    competency_name=case.competency.name,
                    competency_description=case.competency.description,
                    question_text=case.question,
                    objective=ctx.objective,
                    voice_mode=False,
                    history=(),
                )
                msg = await interviewer.generate_message(
                    ictx, MessageType.FOLLOW_UP, FollowUpMode.PROBE, focus
                )
                jp = registry.render(
                    "judge.followup_relevance",
                    {
                        "answer": case.answer,
                        "reference_gap": case.reference.gap_description,
                        "follow_up_question": msg.text,
                    },
                )
                verdict = await gateway.generate(
                    prompt=jp,
                    schema=JudgeVerdict,
                    purpose=LLMPurpose.JUDGE,
                    config_override=judge_cfg,
                )
                passed = verdict.parsed.verdict == "pass"
                messages.append(msg.text)
                verdicts.append(passed)
                row.update(
                    predicted={
                        "follow_up_needed": ev.follow_up_needed,
                        "focus": focus,
                        "message": msg.text,
                        "judge": verdict.parsed.verdict,
                    },
                    passed=passed,
                    latency_ms=msg.latency_ms,
                )
            except Exception as exc:  # noqa: BLE001
                row["error"] = f"{type(exc).__name__}: {exc}"[:300]
        rows.append(row)

    await asyncio.gather(*(one(c) for c in cases))
    metrics = {
        "followup_relevance_judged": (sum(verdicts) / len(verdicts)) if verdicts else None,
        "followup_single_question_rate": M.single_question_rate(messages),
        "followup_leak_rate": M.leak_rate(messages),
    }
    return metrics, sorted(rows, key=lambda r: r["case_id"])


SuiteRunner = Callable[
    [Any, argparse.Namespace, PromptRegistry, CallLog],
    Awaitable[tuple[dict[str, Any], list[dict[str, Any]]]],
]

SUITES: dict[str, tuple[str, type[_Case], SuiteRunner]] = {
    "evaluator": ("evaluator_cases.v1", EvaluatorCase, run_evaluator_suite),
    "planner": ("planner_cases.v1", PlannerCase, run_planner_suite),
    "followup": ("followup_cases.v1", FollowupCase, run_followup_suite),
}


def markdown_summary(result: dict[str, Any], verdict: dict[str, Any] | None) -> str:
    meta = result["meta"]
    lines = [
        f"# Benchmark: {meta['suite']} ({meta['dataset_version']})",
        "",
        f"- run: {meta['started_at']} -> {meta['finished_at']}",
        f"- provider/model: {meta['provider']} / {meta['model']} (temperature {meta['temperature']})",
        f"- evaluator variant: {meta.get('variant')}, repeats: {meta['repeats']}, cases: {result['metrics'].get('n_cases')}",
        f"- prompt versions: {json.dumps(meta['prompt_versions'])}",
        f"- git: {meta['git_sha']}, harness {meta['harness_version']}",
        "",
        "| metric | value |",
        "|---|---|",
    ]
    for key, value in sorted(result["metrics"].items()):
        shown = (
            "n/a" if value is None else (f"{value:.4f}" if isinstance(value, float) else str(value))
        )
        lines.append(f"| {key} | {shown} |")
    failed = [c["case_id"] for c in result["cases"] if not c["passed"] and c["repeat_idx"] == 0]
    lines += ["", f"Failed cases ({len(failed)}): {', '.join(failed) or 'none'}"]
    if verdict is not None:
        lines += ["", format_table(verdict)]
    if meta["provider"] == Provider.FAKE:
        lines += [
            "",
            "_Fake provider run: plumbing check only. These numbers are not model results._",
        ]
    return "\n".join(lines) + "\n"


async def save_to_db(result: dict[str, Any], verdict: dict[str, Any] | None) -> str:
    from sqlalchemy import func, select
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    from app.db.models import EvaluationRun
    from app.db.repositories import EvaluationRunRepository

    engine = create_async_engine(settings.DATABASE_URL)
    sm = async_sessionmaker(engine, expire_on_commit=False)
    meta = result["meta"]
    try:
        async with sm() as db, db.begin():
            run = await EvaluationRunRepository.create(
                db,
                prompt_versions=meta["prompt_versions"],
                evaluator_variant=meta.get("variant"),
                dataset_version=meta["dataset_version"],
                provider=meta["provider"],
                model=meta["model"],
                metrics=result["metrics"],
                thresholds_passed=verdict["passed"] if verdict else None,
                git_sha=meta["git_sha"],
                notes=f"suite={meta['suite']} repeats={meta['repeats']}",
            )
            await EvaluationRunRepository.add_cases(
                db,
                [
                    {
                        "run_id": run.id,
                        "case_id": c["case_id"],
                        "repeat_idx": c["repeat_idx"],
                        "expected": c["expected"],
                        "predicted": c["predicted"],
                        "passed": c["passed"],
                        "schema_valid_first_try": c["schema_valid_first_try"],
                        "latency_ms": int(c["latency_ms"]) if c["latency_ms"] is not None else None,
                        "unsupported_evidence_count": c["unsupported_evidence_count"],
                        "error": c["error"],
                    }
                    for c in result["cases"]
                ],
            )
            n_variants = (
                await db.execute(select(func.count(func.distinct(EvaluationRun.prompt_versions))))
            ).scalar()
            run.metrics = {**result["metrics"], "n_prompt_variants_tested": n_variants}
            return str(run.id)
    finally:
        await engine.dispose()


async def run(args: argparse.Namespace) -> int:
    registry = PromptRegistry()
    registry.load()
    dataset_version, model_cls, runner = SUITES[args.suite]
    dataset_version = args.dataset or dataset_version
    cases = load_dataset(dataset_version, model_cls)
    if args.limit:
        cases = cases[: args.limit]
    repeats = args.repeats if args.suite == "evaluator" else 1
    args.repeats = repeats
    calls_per_case = {"evaluator": 1, "planner": 2 + 12, "followup": 3}[args.suite]
    estimate = len(cases) * repeats * calls_per_case
    print(
        f"[{args.suite}] {len(cases)} cases x {repeats} repeats ~ {estimate} LLM calls ({args.provider})"
    )
    if len(cases) * repeats > CONFIRM_ABOVE and not args.yes:
        print(
            f"Refusing to run more than {CONFIRM_ABOVE} case-repeats without --yes", file=sys.stderr
        )
        return 2

    started = datetime.now(UTC)
    log = CallLog()
    suite_metrics, rows = await runner(cases, args, registry, log)
    purpose = {
        "evaluator": LLMPurpose.EVALUATOR,
        "planner": LLMPurpose.BLUEPRINT,
        "followup": LLMPurpose.INTERVIEWER,
    }[args.suite]
    cfg = model_config(purpose, args.provider, args.model)
    metrics = {"n_cases": len(cases), "n_repeats": repeats, **suite_metrics, **latency_metrics(log)}
    metrics["n_errors"] = sum(1 for r in rows if r["error"])
    result = {
        "meta": {
            "suite": args.suite,
            "dataset_version": dataset_version,
            "variant": args.variant if args.suite != "planner" else None,
            "prompt_versions": registry.active_versions(),
            "provider": args.provider,
            "model": cfg.model,
            "temperature": cfg.temperature,
            "repeats": repeats,
            "git_sha": git_sha(),
            "started_at": started.isoformat(),
            "finished_at": datetime.now(UTC).isoformat(),
            "harness_version": HARNESS_VERSION,
        },
        "metrics": metrics,
        "cases": rows,
    }
    verdict = None
    if args.baseline:
        baseline = json.loads(Path(args.baseline).read_text())
        verdict = evaluate_gate(result, baseline)
        result["gate"] = verdict

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = started.strftime("%Y%m%dT%H%M%SZ")
    safe_model = cfg.model.replace("/", "-") or "unknown"
    base = (
        out_dir
        / f"{stamp}_{args.suite}_{args.variant if args.suite != 'planner' else 'na'}_{safe_model}"
    )
    base.with_suffix(".json").write_text(json.dumps(result, indent=2, default=str))
    summary = markdown_summary(result, verdict)
    base.with_suffix(".md").write_text(summary)
    if args.save_db:
        run_id = await save_to_db(result, verdict)
        print(f"saved evaluation_runs row {run_id}")
    print(summary)
    print(f"results: {base.with_suffix('.json')}")
    if verdict is not None and not verdict["passed"]:
        return 1
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="AI Interview Coach benchmark harness")
    p.add_argument("--suite", choices=[*SUITES, "all"], default="evaluator")
    p.add_argument("--dataset", default=None, help="dataset version, e.g. evaluator_cases.v1")
    p.add_argument(
        "--variant",
        choices=[v.value for v in EvaluatorVariant],
        default=settings.DEFAULT_EVALUATOR_VARIANT.value,
    )
    p.add_argument("--provider", choices=[p.value for p in Provider], default=Provider.FAKE.value)
    p.add_argument("--model", default=None, help="overrides the per-purpose model id for this run")
    p.add_argument("--judge-model", default=None)
    p.add_argument("--repeats", type=int, default=1)
    p.add_argument("--concurrency", type=int, default=4)
    p.add_argument("--baseline", default=None)
    p.add_argument("--save-db", action="store_true")
    p.add_argument("--out", default=str(ROOT / "results"))
    p.add_argument("--limit", type=int, default=None)
    p.add_argument("--yes", action="store_true", help="confirm large (costly) runs")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    # Per-call llm_call events go to the results file; keep the console to warnings.
    structlog.configure(wrapper_class=structlog.make_filtering_bound_logger(logging.WARNING))
    suites = list(SUITES) if args.suite == "all" else [args.suite]
    code = 0
    for suite in suites:
        args.suite = suite
        try:
            code = max(code, asyncio.run(run(argparse.Namespace(**vars(args)))))
        except Exception as exc:  # noqa: BLE001
            print(f"harness error: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 2
    return code


if __name__ == "__main__":
    sys.exit(main())
