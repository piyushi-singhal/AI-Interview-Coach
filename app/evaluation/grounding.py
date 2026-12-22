"""Deterministic verification that evidence quotes appear in the candidate's answers (D7)."""

import re
import unicodedata
from dataclasses import dataclass

from rapidfuzz import fuzz

_TRANSLATE = str.maketrans(
    {
        "‘": "'",
        "’": "'",
        "“": '"',
        "”": '"',
        "–": "-",
        "—": "-",
        "…": "...",
    }
)
_ZERO_WIDTH = re.compile(r"[​‌‍⁠﻿]")
_WS = re.compile(r"\s+")


def normalize(s: str) -> str:
    s = unicodedata.normalize("NFKC", s).lower().translate(_TRANSLATE)
    s = _ZERO_WIDTH.sub("", s)
    return _WS.sub(" ", s).strip()


def is_grounded(quote: str, sources: list[str], threshold: int = 90) -> bool:
    q = normalize(quote)
    if len(q) < 8 or len(q.split()) > 60:
        return False
    for src in sources:
        s = normalize(src)
        if q in s:
            return True
        if fuzz.partial_ratio(q, s) >= threshold:
            return True
    return False


@dataclass(frozen=True)
class GroundingResult:
    grounded: list[str]
    total: int
    unsupported: int


def ground_evidence(quotes: list[str], sources: list[str], threshold: int = 90) -> GroundingResult:
    grounded = [q for q in quotes if is_grounded(q, sources, threshold)]
    return GroundingResult(
        grounded=grounded, total=len(quotes), unsupported=len(quotes) - len(grounded)
    )
