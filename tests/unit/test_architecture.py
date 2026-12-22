"""Dependency rule (Spec §5.2) and interviewer/evaluator barrier (R4, §14.8)."""

import ast
import dataclasses
from pathlib import Path

import yaml

from app.interview.context import HistoryTurn, InterviewerContext

APP = Path(__file__).resolve().parents[2] / "app"
FORBIDDEN_WORDS = ("score", "rubric", "evidence", "evaluation", "reason")


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    mods: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module)
    return mods


def _files(sub: str) -> list[Path]:
    return sorted((APP / sub).rglob("*.py"))


def test_core_and_db_never_import_api_or_services() -> None:
    for sub in ("core", "db"):
        for f in _files(sub):
            bad = {
                m
                for m in _imports(f)
                if m.startswith(("app.api", "app.interview", "app.evaluation", "app.voice"))
            }
            assert not bad, f"{f} imports {bad}"


def test_evaluation_never_imports_interviewer_and_vice_versa() -> None:
    for f in _files("evaluation"):
        assert "app.interview.interviewer" not in _imports(f), f
    for mod in ("interviewer.py",):
        assert not {
            m for m in _imports(APP / "interview" / mod) if m.startswith("app.evaluation.evaluator")
        }


def test_only_gateway_and_voice_import_provider_sdks() -> None:
    allowed = {APP / "core" / "llm_gateway.py", APP / "voice" / "stt.py", APP / "voice" / "tts.py"}
    for f in APP.rglob("*.py"):
        mods = _imports(f)
        if {"openai", "anthropic"} & {m.split(".")[0] for m in mods}:
            assert f in allowed, f"{f} imports a provider SDK"


def test_interviewer_context_has_no_evaluator_fields() -> None:
    for cls in (InterviewerContext, HistoryTurn):
        for field in dataclasses.fields(cls):
            assert not any(w in field.name for w in FORBIDDEN_WORDS), field.name


def test_interviewer_prompt_declares_no_evaluator_variables() -> None:
    spec = yaml.safe_load((APP / "prompts" / "interviewer" / "interviewer.v1.yaml").read_text())
    for var in spec["variables"]:
        assert not any(w in var for w in FORBIDDEN_WORDS), var


def test_no_prompt_text_inline_in_python() -> None:
    persona = 'You are "Alex"'
    for f in APP.rglob("*.py"):
        assert persona not in f.read_text(encoding="utf-8"), f
