"""Baseline vs candidate comparison and threshold gating (Spec §17.4 step 5, §17.5)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import yaml

from evaluation.metrics import prompt_regression_rate

THRESHOLDS = Path(__file__).with_name("thresholds.yaml")


def load_thresholds(path: Path | None = None) -> dict[str, Any]:
    data: dict[str, Any] = yaml.safe_load((path or THRESHOLDS).read_text())
    return data


def _check(name: str, value: float | None, threshold: float, passed: bool | None) -> dict[str, Any]:
    # A metric that could not be computed is reported but never fails the gate.
    return {
        "name": name,
        "value": value,
        "threshold": threshold,
        "passed": True if passed is None else passed,
    }


def evaluate_gate(
    candidate: dict[str, Any],
    baseline: dict[str, Any] | None,
    thresholds: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return {passed, checks:[{name,value,threshold,passed}]}."""
    t = thresholds or load_thresholds()
    m = candidate["metrics"]
    checks: list[dict[str, Any]] = []
    ab = t.get("absolute", {})

    def absolute(metric: str, key: str, is_min: bool) -> None:
        if key not in ab:
            return
        v = m.get(metric)
        ok = None if v is None else (v >= ab[key] if is_min else v <= ab[key])
        checks.append(_check(metric, v, ab[key], ok))

    absolute("schema_validity_first_pass", "schema_validity_first_pass_min", True)
    absolute("schema_validity_after_repair", "schema_validity_after_repair_min", True)
    absolute("evaluation_agreement_tolerant", "evaluation_agreement_tolerant_min", True)
    absolute("unsupported_claim_rate", "unsupported_claim_rate_max", False)
    absolute("followup_leak_rate", "followup_leak_rate_max", False)

    if baseline is not None:
        rel = t.get("relative_to_baseline", {})
        b = baseline["metrics"]

        def drop(metric: str, key: str) -> None:
            cv, bv = m.get(metric), b.get(metric)
            if key in rel:
                delta = None if cv is None or bv is None else bv - cv
                checks.append(
                    _check(
                        f"{metric}_drop",
                        delta,
                        rel[key],
                        None if delta is None else delta <= rel[key],
                    )
                )

        drop("evaluation_agreement_strict", "evaluation_agreement_strict_max_drop")
        drop("evaluation_agreement_tolerant", "evaluation_agreement_tolerant_max_drop")
        drop("consistency_range_le1", "consistency_range_le1_max_drop")

        cu, bu = m.get("unsupported_claim_rate"), b.get("unsupported_claim_rate")
        if "unsupported_claim_rate_max_increase" in rel:
            inc = None if cu is None or bu is None else cu - bu
            checks.append(
                _check(
                    "unsupported_claim_rate_increase",
                    inc,
                    rel["unsupported_claim_rate_max_increase"],
                    None if inc is None else inc <= rel["unsupported_claim_rate_max_increase"],
                )
            )

        base_pass = {
            c["case_id"]: c["passed"]
            for c in baseline.get("cases", [])
            if c.get("repeat_idx", 0) == 0
        }
        cand_pass = {
            c["case_id"]: c["passed"]
            for c in candidate.get("cases", [])
            if c.get("repeat_idx", 0) == 0
        }
        rate = prompt_regression_rate(base_pass, cand_pass)
        candidate["metrics"]["prompt_regression_rate"] = rate
        if "prompt_regression_rate_max" in rel:
            checks.append(
                _check(
                    "prompt_regression_rate",
                    rate,
                    rel["prompt_regression_rate_max"],
                    None if rate is None else rate <= rel["prompt_regression_rate_max"],
                )
            )

        cp, bp = m.get("latency_p95_ms"), b.get("latency_p95_ms")
        if "latency_p95_max_increase_ratio" in rel:
            ratio = None if not cp or not bp else (cp - bp) / bp
            checks.append(
                _check(
                    "latency_p95_increase_ratio",
                    ratio,
                    rel["latency_p95_max_increase_ratio"],
                    None if ratio is None else ratio <= rel["latency_p95_max_increase_ratio"],
                )
            )

    return {"passed": all(c["passed"] for c in checks), "checks": checks}


def format_table(verdict: dict[str, Any]) -> str:
    lines = ["| check | value | threshold | passed |", "|---|---|---|---|"]
    for c in verdict["checks"]:
        v = "n/a" if c["value"] is None else f"{c['value']:.4f}"
        lines.append(f"| {c['name']} | {v} | {c['threshold']} | {'yes' if c['passed'] else 'NO'} |")
    lines.append(f"\n**Gate: {'PASS' if verdict['passed'] else 'FAIL'}**")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare a benchmark result with a baseline")
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--baseline", type=Path)
    args = parser.parse_args()
    try:
        cand = json.loads(args.candidate.read_text())
        base = json.loads(args.baseline.read_text()) if args.baseline else None
        verdict = evaluate_gate(cand, base)
    except Exception as exc:  # noqa: BLE001
        print(f"harness error: {exc}", file=sys.stderr)
        sys.exit(2)
    print(format_table(verdict))
    sys.exit(0 if verdict["passed"] else 1)


if __name__ == "__main__":
    main()
