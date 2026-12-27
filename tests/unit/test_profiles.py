"""Resume extraction, profile grounding, removal-only edits and anchored blueprints (addendum E1 §1.7)."""

from typing import Any

import pytest

from app.core.errors import PayloadTooLargeError
from app.core.llm_gateway import _fake_blueprint, _fake_role_profile
from app.evaluation.schemas import (
    CandidateProfile,
    QuestionAnchor,
    QuestionPlanItem,
    RoleProfileLLM,
)
from app.interview.planner import (
    BlueprintSpec,
    fix_blueprint,
    postprocess_profile,
    validate_blueprint,
)
from app.interview.state import stage_mix
from app.profiles.extract import (
    ResumeUnreadableError,
    UnsupportedResumeTypeError,
    extract_resume_text,
    normalise_text,
)
from app.profiles.service import ground_profile, is_removal_only
from tests.fixtures.resumes import RESUME_TEXT, make_blank_pdf, make_docx, make_pdf


@pytest.mark.parametrize(
    ("data", "name", "ctype"),
    [
        (make_pdf(), "cv.pdf", "application/pdf"),
        (make_docx(), "cv.docx", None),
        (RESUME_TEXT.encode(), "cv.txt", "text/plain"),
    ],
)
async def test_extracts_text_from_each_format(data: bytes, name: str, ctype: str | None) -> None:
    text = await extract_resume_text(data, name, ctype)
    assert "Ledgerline" in text and "4,200+ rps" in text and "Northwind Logistics" in text


async def test_image_only_pdf_is_rejected() -> None:
    with pytest.raises(ResumeUnreadableError):
        await extract_resume_text(make_blank_pdf(), "scan.pdf", "application/pdf")


async def test_unsupported_type_and_size_limits() -> None:
    with pytest.raises(UnsupportedResumeTypeError):
        await extract_resume_text(b"GIF89a", "photo.gif", "image/gif")
    with pytest.raises(PayloadTooLargeError):
        await extract_resume_text(b"x" * (2 * 1024 * 1024 + 1), "cv.txt", "text/plain")


def test_normalise_text_collapses_whitespace_and_truncates() -> None:
    assert normalise_text("a\t\t b\r\n\n\n\nc") == "a b\n\nc"
    assert len(normalise_text("x" * 50_000)) == 20_000


def _profile(**overrides: Any) -> CandidateProfile:
    data: dict[str, Any] = {
        "headline": None,
        "skills": ["Go", "PostgreSQL", "Kubernetes"],
        "projects": [
            {
                "name": "Ledgerline",
                "summary": "Payments API.",
                "technologies": ["Go"],
                "claimed_metrics": ["4,200+ rps", "99.999% uptime"],
            },
            {"name": "Skyforge", "summary": "Invented.", "technologies": [], "claimed_metrics": []},
        ],
        "experience": [
            {"organisation": "Northwind Logistics", "title": "Backend Intern"},
            {"organisation": "Globex Corp", "title": "Staff Engineer"},
        ],
    }
    data.update(overrides)
    return CandidateProfile.model_validate(data)


def test_grounding_drops_invented_projects_metrics_orgs_and_skills() -> None:
    grounded, dropped = ground_profile(_profile(), RESUME_TEXT)
    assert [p.name for p in grounded.projects] == ["Ledgerline"]
    assert grounded.projects[0].claimed_metrics == ["4,200+ rps"]
    assert [e.organisation for e in grounded.experience] == ["Northwind Logistics"]
    assert grounded.skills == ["Go", "PostgreSQL"]
    # Skyforge, the 99.999% claim, Globex Corp and Kubernetes are not in the resume.
    assert dropped == 4


def test_removal_only_edits() -> None:
    old = _profile().model_dump(mode="json")
    removed = _profile(skills=["Go"], projects=old["projects"][:1]).model_dump(mode="json")
    assert is_removal_only(removed, old)
    nested = _profile().model_dump(mode="json")
    nested["projects"][0]["claimed_metrics"] = []
    assert is_removal_only(nested, old)
    added = _profile(skills=["Go", "PostgreSQL", "Kubernetes", "Rust"]).model_dump(mode="json")
    assert not is_removal_only(added, old)
    renamed = _profile().model_dump(mode="json")
    renamed["projects"][0]["name"] = "Ledgerline Pro"
    assert not is_removal_only(renamed, old)


def _role() -> Any:
    return postprocess_profile(
        RoleProfileLLM.model_validate(_fake_role_profile("Backend Engineer")), "role_only"
    )


def _candidate() -> CandidateProfile:
    return ground_profile(_profile(), RESUME_TEXT)[0]


def _spec(candidate: CandidateProfile | None, n: int = 8) -> BlueprintSpec:
    return BlueprintSpec.build(_role(), n, "mixed", "medium", 2, candidate)


def _items(candidate: CandidateProfile | None, spec: BlueprintSpec) -> list[QuestionPlanItem]:
    import json

    raw = _fake_blueprint(
        {
            "role_profile_json": json.dumps(_role().model_dump(mode="json")),
            "candidate_profile_json": json.dumps(candidate.model_dump(mode="json"))
            if candidate
            else None,
            "min_anchored": spec.min_anchored,
            "stage_mix": stage_mix("mixed", spec.num_questions),
            "difficulty": "medium",
            "max_follow_ups_per_question": 2,
        }
    )
    return [QuestionPlanItem.model_validate(i) for i in raw["items"]]


def test_spec_anchor_limits_follow_profile_and_stage_mix() -> None:
    spec = _spec(_candidate())
    assert spec.anchor_targets == (("project", "Ledgerline"), ("experience", "Northwind Logistics"))
    assert spec.min_anchored == 2 and spec.max_anchored == 3
    no_profile = _spec(None)
    assert no_profile.min_anchored == no_profile.max_anchored == 0


def test_anchored_fake_blueprint_validates() -> None:
    spec = _spec(_candidate())
    items = fix_blueprint(_items(_candidate(), spec), spec)
    validate_blueprint(items, spec)
    anchored = [it for it in items if it.anchor]
    assert len(anchored) == 2 and all(it.stage in ("core", "scenario") for it in anchored)
    assert anchored[0].anchor is not None and "Ledgerline" in anchored[0].question


def test_missing_anchors_fail_validation_when_profile_given() -> None:
    spec = _spec(_candidate())
    items = fix_blueprint(_items(None, _spec(None)), spec)
    with pytest.raises(ValueError, match="anchored"):
        validate_blueprint(items, spec)


def test_fixer_drops_bad_anchors_and_canonicalises_names() -> None:
    spec = _spec(_candidate())
    items = _items(_candidate(), spec)
    warm = items[0].model_copy(update={"anchor": QuestionAnchor(kind="project", name="Ledgerline")})
    typo = items[1].model_copy(
        update={"anchor": QuestionAnchor(kind="project", name="ledgerline ")}
    )
    ghost = items[2].model_copy(update={"anchor": QuestionAnchor(kind="project", name="Skyforge")})
    fixed = fix_blueprint([warm, typo, ghost, *items[3:]], spec)
    assert fixed[0].anchor is None  # warm-up may not be anchored
    assert fixed[1].anchor is not None and fixed[1].anchor.name == "Ledgerline"
    assert fixed[2].anchor is None  # names nothing in the profile


def test_anchor_count_is_capped_at_max() -> None:
    spec = _spec(_candidate())
    items = _items(_candidate(), spec)
    over = [
        it.model_copy(update={"anchor": QuestionAnchor(kind="project", name="Ledgerline")})
        if it.stage in ("core", "scenario")
        else it
        for it in items
    ]
    fixed = fix_blueprint(over, spec)
    assert sum(1 for it in fixed if it.anchor) == spec.max_anchored
