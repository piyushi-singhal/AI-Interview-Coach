"""Builds prompt contexts and enforces the interviewer/evaluator barrier (R4, Spec §14.8).

`InterviewerContext` deliberately has no field for scores, rubric text, expected
evidence or evaluation reasons; `test_architecture.py` checks this by reflection.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from app.db.models import Question, Session, Turn
from app.evaluation.evaluator import EvaluatorContext, ThreadTurn

HISTORY_WINDOW = 6
HISTORY_CHARS = 1200
TRUNCATION_MARKER = " …[truncated]"


@dataclass(frozen=True)
class HistoryTurn:
    turn_no: int
    interviewer_text: str
    candidate_text: str


@dataclass(frozen=True)
class InterviewerContext:
    role_title: str
    experience_level: str
    interview_type: str
    difficulty: str
    stage: str
    question_number: int
    total_questions: int
    competency_name: str
    competency_description: str
    question_text: str
    objective: str
    voice_mode: bool
    history: tuple[HistoryTurn, ...]


def competency_info(competencies: Sequence[dict[str, Any]], comp_id: str) -> tuple[str, str]:
    for c in competencies:
        if c.get("id") == comp_id:
            return str(c.get("name", comp_id)), str(c.get("description", ""))
    return comp_id, ""


def _truncate(text: str) -> str:
    if len(text) <= HISTORY_CHARS:
        return text
    return text[:HISTORY_CHARS] + TRUNCATION_MARKER


def build_interviewer_context(
    *,
    session: Session,
    role_title: str,
    competencies: Sequence[dict[str, Any]],
    question: Question | None,
    total_questions: int,
    answered_turns: Sequence[Turn],
    voice_mode: bool,
) -> InterviewerContext:
    history = tuple(
        HistoryTurn(t.turn_no, t.interviewer_text, _truncate(t.candidate_text or ""))
        for t in list(answered_turns)[-HISTORY_WINDOW:]
        if t.candidate_text is not None
    )
    if question is None:  # closing message
        return InterviewerContext(
            role_title=role_title,
            experience_level=session.experience_level,
            interview_type=session.interview_type,
            difficulty=session.difficulty,
            stage="closing",
            question_number=total_questions,
            total_questions=total_questions,
            competency_name="",
            competency_description="",
            question_text="",
            objective="",
            voice_mode=voice_mode,
            history=history,
        )
    name, description = competency_info(competencies, question.competency)
    return InterviewerContext(
        role_title=role_title,
        experience_level=session.experience_level,
        interview_type=session.interview_type,
        difficulty=question.difficulty,
        stage=question.stage,
        question_number=question.sequence_no,
        total_questions=total_questions,
        competency_name=name,
        competency_description=description,
        question_text=question.question_text,
        objective=question.objective,
        voice_mode=voice_mode,
        history=history,
    )


def build_evaluator_context(
    *,
    session: Session,
    role_title: str,
    competencies: Sequence[dict[str, Any]],
    question: Question,
    thread: Sequence[Turn],
) -> EvaluatorContext:
    """`thread` = all turns of this question in order; the last one is being evaluated."""
    if not thread or thread[-1].candidate_text is None:
        raise ValueError("thread must end with an answered turn")
    name, description = competency_info(competencies, question.competency)
    return EvaluatorContext(
        role_title=role_title,
        experience_level=session.experience_level,
        difficulty=question.difficulty,
        category=question.category,
        competency_name=name,
        competency_description=description,
        objective=question.objective,
        expected_evidence=list(question.expected_evidence),
        thread_questions=[t.interviewer_text for t in thread],
        prior_answers=[
            ThreadTurn(t.interviewer_text, t.candidate_text)
            for t in thread[:-1]
            if t.candidate_text is not None
        ],
        candidate_answer=thread[-1].candidate_text or "",
    )
