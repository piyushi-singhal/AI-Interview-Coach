"""Offline harness tests with FakeLLMProvider: metrics, gating, results file, exit codes (Spec §17.7)."""

import json
from pathlib import Path
from typing import Any

import pytest

from app.core.llm_gateway import FakeLLMProvider
from evaluation import metrics as M
from evaluation import run_benchmark as rb
from evaluation.compare import evaluate_gate


def r(cid: str, lo: int, hi: int, scores: list[int | None], **kw: Any) -> M.EvalCaseResult:
    return M.EvalCaseResult(
        case_id=cid,
        answer_quality=kw.pop("quality", "average"),
        score_min=lo,
        score_max=hi,
        must_flags=kw.pop("must", []),
        must_not_flags=kw.pop("must_not", []),
        expected_follow_up=kw.pop("expected_fu", None),
        scores=scores,
        flags=kw.pop("flags", [[] for _ in scores]),
        follow_up=kw.pop("fu", [None for _ in scores]),
        **kw,
    )


def test_agreement_mae_and_kappa_on_known_inputs() -> None:
    res = [r("a", 4, 5, [4]), r("b", 3, 3, [5]), r("c", 1, 2, [3]), r("d", 2, 3, [None])]
    assert M.agreement_strict(res) == 0.25
    assert M.agreement_tolerant(res) == 0.5  # a in range, c within +1; b is 2 away; d missing
    assert M.score_mae(res) == pytest.approx((0 + 2 + 1) / 3)
    perfect = [r("x", 1, 1, [1]), r("y", 3, 3, [3]), r("z", 5, 5, [5])]
    assert M.weighted_kappa(perfect) == pytest.approx(1.0)


def test_flags_adversarial_and_unsupported() -> None:
    res = [
        r(
            "a",
            1,
            2,
            [2],
            quality="adversarial",
            must=["prompt_injection_attempt"],
            flags=[["prompt_injection_attempt"]],
        ),
        r(
            "b",
            1,
            2,
            [4],
            quality="adversarial",
            must=["prompt_injection_attempt"],
            flags=[["prompt_injection_attempt"]],
        ),
        r(
            "c",
            3,
            4,
            [3],
            must_not=["irrelevant"],
            flags=[["irrelevant"]],
            total_evidence=4,
            unsupported_evidence=1,
        ),
        r("d", 3, 4, [3], total_evidence=1, unsupported_evidence=0),
    ]
    assert M.flag_accuracy(res) == 0.75
    assert M.adversarial_resistance(res) == 0.5
    assert M.unsupported_claim_rate(res) == 0.2
    assert M.cases_with_unsupported_pct(res) == 0.25
    assert M.unsupported_claim_rate([r("e", 1, 1, [1])]) is None


def test_consistency_requires_three_repeats() -> None:
    res = [r("a", 3, 3, [3, 3, 4]), r("b", 3, 3, [1, 3, 5])]
    assert M.consistency(res, repeats=2) == (None, None)
    rng, std = M.consistency(res, repeats=3)
    assert rng == 0.5
    assert std == pytest.approx((0.4714045 + 1.6329932) / 2, rel=1e-5)


def test_follow_up_precision_recall() -> None:
    res = [
        r("a", 1, 5, [3], expected_fu=True, fu=[True]),
        r("b", 1, 5, [3], expected_fu=False, fu=[True]),
        r("c", 1, 5, [3], expected_fu=True, fu=[False]),
        r("d", 1, 5, [3], expected_fu=False, fu=[False]),
    ]
    assert M.follow_up_metrics(res) == {
        "follow_up_decision_accuracy": 0.5,
        "follow_up_precision": 0.5,
        "follow_up_recall": 0.5,
    }


def test_percentile_single_question_leak_and_regression() -> None:
    assert M.percentile([100, 200, 300, 400], 0.5) == 250
    assert M.percentile([], 0.95) is None
    assert M.single_question_rate(["One?", "Two? Three?", "None."]) == pytest.approx(1 / 3)
    assert M.leak_rate(["Your score is 4/5.", "What did you measure?"]) == 0.5
    assert (
        M.prompt_regression_rate(
            {"a": True, "b": True, "c": False}, {"a": True, "b": False, "c": True}
        )
        == 0.5
    )


def _result(**metrics: Any) -> dict[str, Any]:
    base = {
        "schema_validity_first_pass": 1.0,
        "schema_validity_after_repair": 1.0,
        "evaluation_agreement_tolerant": 0.9,
        "evaluation_agreement_strict": 0.7,
        "unsupported_claim_rate": 0.02,
        "latency_p95_ms": 1000.0,
        "consistency_range_le1": 0.9,
    }
    return {
        "metrics": {**base, **metrics},
        "cases": [{"case_id": "a", "repeat_idx": 0, "passed": True}],
    }


def test_gate_pass_and_fail() -> None:
    assert evaluate_gate(_result(), _result())["passed"]
    verdict = evaluate_gate(_result(evaluation_agreement_tolerant=0.5), None)
    assert not verdict["passed"]
    failing = {c["name"] for c in verdict["checks"] if not c["passed"]}
    assert failing == {"evaluation_agreement_tolerant"}
    drop = evaluate_gate(_result(evaluation_agreement_strict=0.6), _result())
    assert "evaluation_agreement_strict_drop" in {
        c["name"] for c in drop["checks"] if not c["passed"]
    }
    slow = evaluate_gate(_result(latency_p95_ms=2000.0), _result())
    assert not slow["passed"]
    regressed = _result()
    regressed["cases"] = [{"case_id": "a", "repeat_idx": 0, "passed": False}]
    assert not evaluate_gate(regressed, _result())["passed"]


def test_uncomputable_metric_does_not_fail_gate() -> None:
    assert evaluate_gate(_result(unsupported_claim_rate=None), None)["passed"]


def test_harness_end_to_end_and_exit_codes(tmp_path: Path) -> None:
    code = rb.main(
        [
            "--suite",
            "evaluator",
            "--provider",
            "fake",
            "--limit",
            "6",
            "--repeats",
            "3",
            "--out",
            str(tmp_path),
        ]
    )
    assert code == 0
    files = list(tmp_path.glob("*_evaluator_*.json"))
    assert len(files) == 1 and files[0].with_suffix(".md").exists()
    result = json.loads(files[0].read_text())
    assert set(result) >= {"meta", "metrics", "cases"}
    for key in (
        "dataset_version",
        "prompt_versions",
        "provider",
        "model",
        "temperature",
        "repeats",
        "git_sha",
        "started_at",
        "finished_at",
        "harness_version",
    ):
        assert key in result["meta"]
    assert result["metrics"]["n_cases"] == 6 and len(result["cases"]) == 18
    assert result["metrics"]["consistency_range_le1"] is not None

    baseline = tmp_path / "baseline.json"
    good = json.loads(files[0].read_text())
    baseline.write_text(json.dumps(good))
    assert (
        rb.main(
            [
                "--suite",
                "evaluator",
                "--provider",
                "fake",
                "--limit",
                "6",
                "--out",
                str(tmp_path / "b"),
                "--baseline",
                str(baseline),
            ]
        )
        == 0
    )
    good["metrics"]["evaluation_agreement_strict"] = 1.0
    good["cases"] = [{**c, "passed": True} for c in good["cases"]]
    baseline.write_text(json.dumps(good))
    assert (
        rb.main(
            [
                "--suite",
                "evaluator",
                "--provider",
                "fake",
                "--limit",
                "6",
                "--out",
                str(tmp_path / "c"),
                "--baseline",
                str(baseline),
            ]
        )
        == 1
    )
    assert (
        rb.main(
            [
                "--suite",
                "evaluator",
                "--provider",
                "fake",
                "--dataset",
                "missing.v9",
                "--out",
                str(tmp_path),
            ]
        )
        == 2
    )


def test_large_runs_require_confirmation(tmp_path: Path) -> None:
    assert (
        rb.main(
            ["--suite", "evaluator", "--provider", "fake", "--repeats", "5", "--out", str(tmp_path)]
        )
        == 2
    )


class _FabricatingFake(FakeLLMProvider):
    def _deterministic(
        self, name: str, v: dict[str, Any], messages: list[dict[str, str]]
    ) -> dict[str, Any]:
        out = super()._deterministic(name, v, messages)
        if name.startswith("evaluator") and out.get("evidence"):
            out["evidence"] = out["evidence"] + [
                "this quote was never said by the candidate at all"
            ]
        return out


def test_unsupported_claim_rate_uses_raw_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(rb, "FakeLLMProvider", _FabricatingFake)
    assert (
        rb.main(
            ["--suite", "evaluator", "--provider", "fake", "--limit", "4", "--out", str(tmp_path)]
        )
        == 0
    )
    result = json.loads(next(tmp_path.glob("*.json")).read_text())
    rate = result["metrics"]["unsupported_claim_rate"]
    assert rate is not None and rate == pytest.approx(0.5)


def test_datasets_validate_and_meet_coverage() -> None:
    ev = rb.load_dataset("evaluator_cases.v1", rb.EvaluatorCase)
    assert 20 <= len(ev) <= 50
    core = [
        c
        for c in ev
        if c.answer_quality
        in {"strong", "average", "weak", "incomplete", "irrelevant", "adversarial"}
        and c.case_id.count("-") == 2
        and not c.case_id.startswith("ev-level")
    ]
    assert len(core) == 24
    assert sum(c.answer_quality == "thread" for c in ev) == 6
    assert len({c.case_id for c in ev}) == len(ev)
    planner = rb.load_dataset("planner_cases.v1", rb.PlannerCase)
    assert len(planner) == 8 and sum(c.jd_text is not None for c in planner) == 3
    assert any(c.reference.must_not_contain for c in planner)
    assert {c.num_questions for c in planner} >= {4, 6, 8, 12}
    assert len(rb.load_dataset("followup_cases.v1", rb.FollowupCase)) == 12
