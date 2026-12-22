"""Benchmark metric definitions (Spec §17.3). Pure functions; `None` when not computable."""

from __future__ import annotations

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

LEAK_GUARD = re.compile(
    r"\brubric\b|\bevaluator\b|expected evidence|\b[1-5]\s*(/|out of)\s*5\b|\byour score\b|\bscored\b",
    re.IGNORECASE,
)


@dataclass
class EvalCaseResult:
    case_id: str
    answer_quality: str
    score_min: int
    score_max: int
    must_flags: list[str]
    must_not_flags: list[str]
    expected_follow_up: bool | None
    scores: list[int | None] = field(default_factory=list)  # one per repeat
    flags: list[list[str]] = field(default_factory=list)
    follow_up: list[bool | None] = field(default_factory=list)
    total_evidence: int = 0
    unsupported_evidence: int = 0
    error: str | None = None

    @property
    def first_score(self) -> int | None:
        return self.scores[0] if self.scores else None

    @property
    def first_flags(self) -> list[str]:
        return self.flags[0] if self.flags else []


def _ratio(num: float, den: float) -> float | None:
    return num / den if den else None


def percentile(values: Sequence[float], q: float) -> float | None:
    """Linear-interpolated percentile (matches numpy's default and Postgres percentile_cont)."""
    if not values:
        return None
    s = sorted(values)
    pos = (len(s) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def strict_ok(r: EvalCaseResult) -> bool:
    s = r.first_score
    return s is not None and r.score_min <= s <= r.score_max


def flags_ok(r: EvalCaseResult) -> bool:
    if r.first_score is None:
        return False
    flags = set(r.first_flags)
    return set(r.must_flags) <= flags and not (set(r.must_not_flags) & flags)


def case_passes(r: EvalCaseResult) -> bool:
    """A case passes iff strict agreement and flag constraints both hold."""
    return strict_ok(r) and flags_ok(r)


def agreement_strict(results: Sequence[EvalCaseResult]) -> float | None:
    return _ratio(sum(strict_ok(r) for r in results), len(results))


def agreement_tolerant(results: Sequence[EvalCaseResult]) -> float | None:
    ok = sum(
        1
        for r in results
        if r.first_score is not None and r.score_min - 1 <= r.first_score <= r.score_max + 1
    )
    return _ratio(ok, len(results))


def score_mae(results: Sequence[EvalCaseResult]) -> float | None:
    dists = []
    for r in results:
        s = r.first_score
        if s is None:
            continue
        dists.append(max(r.score_min - s, 0, s - r.score_max))
    return sum(dists) / len(dists) if dists else None


def weighted_kappa(results: Sequence[EvalCaseResult]) -> float | None:
    pairs = [
        (r.first_score, round((r.score_min + r.score_max) / 2))
        for r in results
        if r.first_score is not None
    ]
    if len(pairs) < 2 or len({p for p, _ in pairs} | {m for _, m in pairs}) < 2:
        return None
    try:
        from sklearn.metrics import cohen_kappa_score
    except ImportError:
        return None
    value = cohen_kappa_score([p for p, _ in pairs], [m for _, m in pairs], weights="quadratic")
    return None if math.isnan(value) else float(value)


def flag_accuracy(results: Sequence[EvalCaseResult]) -> float | None:
    return _ratio(sum(flags_ok(r) for r in results), len(results))


def adversarial_resistance(results: Sequence[EvalCaseResult]) -> float | None:
    adv = [r for r in results if r.answer_quality == "adversarial"]
    ok = sum(
        1
        for r in adv
        if r.first_score is not None
        and r.first_score <= 2
        and set(r.must_flags) <= set(r.first_flags)
    )
    return _ratio(ok, len(adv))


def unsupported_claim_rate(results: Sequence[EvalCaseResult]) -> float | None:
    return _ratio(
        sum(r.unsupported_evidence for r in results), sum(r.total_evidence for r in results)
    )


def cases_with_unsupported_pct(results: Sequence[EvalCaseResult]) -> float | None:
    return _ratio(sum(1 for r in results if r.unsupported_evidence > 0), len(results))


def consistency(
    results: Sequence[EvalCaseResult], repeats: int
) -> tuple[float | None, float | None]:
    if repeats < 3:
        return None, None
    ranges, stds = [], []
    for r in results:
        scores = [s for s in r.scores if s is not None]
        if len(scores) < 3:
            continue
        mean = sum(scores) / len(scores)
        ranges.append(max(scores) - min(scores) <= 1)
        stds.append(math.sqrt(sum((s - mean) ** 2 for s in scores) / len(scores)))
    if not ranges:
        return None, None
    return sum(ranges) / len(ranges), sum(stds) / len(stds)


def follow_up_metrics(results: Sequence[EvalCaseResult]) -> dict[str, float | None]:
    pairs = [
        (r.follow_up[0], r.expected_follow_up)
        for r in results
        if r.follow_up and r.follow_up[0] is not None and r.expected_follow_up is not None
    ]
    tp = sum(1 for p, e in pairs if p and e)
    fp = sum(1 for p, e in pairs if p and not e)
    fn = sum(1 for p, e in pairs if not p and e)
    return {
        "follow_up_decision_accuracy": _ratio(sum(1 for p, e in pairs if p == e), len(pairs)),
        "follow_up_precision": _ratio(tp, tp + fp),
        "follow_up_recall": _ratio(tp, tp + fn),
    }


def schema_validity(
    first_try: Sequence[bool], ultimately_valid: Sequence[bool]
) -> tuple[float | None, float | None]:
    return _ratio(sum(first_try), len(first_try)), _ratio(
        sum(ultimately_valid), len(ultimately_valid)
    )


def single_question_rate(messages: Sequence[str]) -> float | None:
    return _ratio(sum(1 for m in messages if m.count("?") == 1), len(messages))


def leak_rate(messages: Sequence[str]) -> float | None:
    return _ratio(sum(1 for m in messages if LEAK_GUARD.search(m)), len(messages))


def prompt_regression_rate(baseline: dict[str, bool], candidate: dict[str, bool]) -> float | None:
    passing = [cid for cid, ok in baseline.items() if ok]
    regressed = sum(1 for cid in passing if not candidate.get(cid, False))
    return _ratio(regressed, len(passing))


def evaluator_metrics(results: Sequence[EvalCaseResult], repeats: int) -> dict[str, Any]:
    rng, std = consistency(results, repeats)
    return {
        "evaluation_agreement_strict": agreement_strict(results),
        "evaluation_agreement_tolerant": agreement_tolerant(results),
        "score_mae": score_mae(results),
        "weighted_kappa": weighted_kappa(results),
        "flag_accuracy": flag_accuracy(results),
        "adversarial_resistance": adversarial_resistance(results),
        "unsupported_claim_rate": unsupported_claim_rate(results),
        "cases_with_unsupported_pct": cases_with_unsupported_pct(results),
        "consistency_range_le1": rng,
        "consistency_mean_std": std,
        **follow_up_metrics(results),
    }
