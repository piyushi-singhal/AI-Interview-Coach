"""Loads the versioned rubric (`app/prompts/rubrics/rubric.v1.yaml`, Spec §13.1)."""

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

RUBRIC_PATH = Path(__file__).resolve().parent.parent / "prompts" / "rubrics" / "rubric.v1.yaml"

_LEVEL_KEYS = {
    "intern": "intern_junior",
    "junior": "intern_junior",
    "mid": "mid",
    "senior": "senior_lead",
    "lead": "senior_lead",
}


@lru_cache(maxsize=1)
def load_rubric() -> dict[str, Any]:
    data: dict[str, Any] = yaml.safe_load(RUBRIC_PATH.read_text(encoding="utf-8"))
    return data


def rubric_version() -> str:
    return str(load_rubric()["rubric_version"])


def rubric_text(category: str, experience_level: str | None = None) -> str:
    """Render the scale anchors, level calibration and category dimensions as plain text."""
    rubric = load_rubric()
    lines = ["Score anchors:"]
    for score in sorted(rubric["scale"], reverse=True):
        lines.append(f"{score}: {rubric['scale'][score]}")
    if experience_level:
        key = _LEVEL_KEYS.get(experience_level)
        if key and key in rubric.get("level_calibration", {}):
            lines.append(
                f"Level calibration ({experience_level}): {rubric['level_calibration'][key]}"
            )
    dims = rubric["categories"][category]["dimensions"]
    lines.append(f"Dimensions for {category}:")
    lines.extend(f"- {d}" for d in dims)
    return "\n".join(lines)
