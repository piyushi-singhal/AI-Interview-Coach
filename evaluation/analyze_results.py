"""Offline analysis of benchmark results with pandas (Spec §17.6).

Usage: python -m evaluation.analyze_results evaluation/results/<file>.json [more.json] [--plots]
Writes Markdown tables to stdout (paste into docs/EVALUATION.md).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import pandas as pd

DATASETS = Path(__file__).resolve().parent / "datasets"


def load(paths: list[Path]) -> list[dict[str, Any]]:
    return [json.loads(p.read_text()) for p in paths]


def case_frame(result: dict[str, Any]) -> pd.DataFrame:
    meta = result["meta"]
    dataset = {}
    path = DATASETS / f"{meta['dataset_version']}.jsonl"
    if path.exists():
        for line in path.read_text().splitlines():
            if line.strip():
                rec = json.loads(line)
                dataset[rec["case_id"]] = rec
    rows = []
    for c in result["cases"]:
        rec = dataset.get(c["case_id"], {})
        exp = c["expected"] or {}
        pred = c["predicted"] or {}
        rows.append(
            {
                "case_id": c["case_id"],
                "repeat": c["repeat_idx"],
                "category": rec.get("category"),
                "quality": rec.get("answer_quality"),
                "score": pred.get("score"),
                "ref_min": exp.get("score_min"),
                "ref_max": exp.get("score_max"),
                "passed": c["passed"],
                "question": rec.get("question", ""),
                "answer": (rec.get("answer") or "")[:80],
                "variant": meta.get("variant"),
                "model": meta.get("model"),
            }
        )
    return pd.DataFrame(rows)


def report(results: list[dict[str, Any]]) -> str:
    out: list[str] = []
    for res in results:
        meta = res["meta"]
        out.append(
            f"## {meta['suite']} · {meta['variant']} · {meta['provider']}/{meta['model']} · {meta['started_at'][:10]}\n"
        )
        df = case_frame(res)
        if meta["suite"] == "evaluator" and not df.empty:
            first = df[df.repeat == 0].copy()
            out.append("### Score distribution by category and quality\n")
            out.append(
                first.pivot_table(
                    index="category", columns="quality", values="score", aggfunc="mean"
                )
                .round(2)
                .to_markdown()
                + "\n"
            )
            first["ref_mid"] = ((first.ref_min + first.ref_max) / 2).round()
            out.append("### Predicted score vs reference midpoint\n")
            out.append(pd.crosstab(first.score, first.ref_mid).to_markdown() + "\n")
            failed = first[~first.passed][
                ["case_id", "question", "answer", "score", "ref_min", "ref_max"]
            ]
            out.append(f"### Failed cases ({len(failed)})\n")
            out.append((failed.to_markdown(index=False) if len(failed) else "none") + "\n")
    evaluator = [r for r in results if r["meta"]["suite"] == "evaluator"]
    if len(evaluator) >= 2:
        keys = [
            "evaluation_agreement_strict",
            "evaluation_agreement_tolerant",
            "score_mae",
            "unsupported_claim_rate",
            "consistency_range_le1",
            "latency_p95_ms",
        ]
        table = pd.DataFrame(
            {
                f"{r['meta']['variant']} ({r['meta']['model']})": {
                    k: r["metrics"].get(k) for k in keys
                }
                for r in evaluator
            }
        )
        out.append("## Variant comparison\n")
        out.append(table.to_markdown() + "\n")
    return "\n".join(out)


def plots(results: list[dict[str, Any]], out_dir: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    out_dir.mkdir(parents=True, exist_ok=True)
    for res in results:
        df = case_frame(res)
        if df.empty or res["meta"]["suite"] != "evaluator":
            continue
        ax = df[df.repeat == 0].groupby("quality").score.mean().plot(kind="bar")
        ax.set_ylabel("mean predicted score")
        name = Path(res["meta"]["started_at"].replace(":", "")).name
        plt.tight_layout()
        plt.savefig(out_dir / f"{name}_{res['meta']['variant']}_by_quality.png")
        plt.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--plots", action="store_true")
    args = parser.parse_args()
    results = load(args.files)
    print(report(results))
    if args.plots:
        plots(results, Path(__file__).resolve().parent / "results" / "plots")


if __name__ == "__main__":
    main()
