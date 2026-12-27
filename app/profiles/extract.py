"""Resume text extraction: PDF (pypdf), DOCX (python-docx) or plain text (addendum E1 §1.2).

Runs in a worker thread because parsing is CPU-bound. Nothing here touches disk: the upload
is parsed from memory and discarded, and only the normalised text leaves this module.
"""

from __future__ import annotations

import asyncio
import hashlib
import io
import re

from app.core.config import settings
from app.core.errors import AppError, PayloadTooLargeError

PDF_TYPES = {"application/pdf"}
DOCX_TYPES = {"application/vnd.openxmlformats-officedocument.wordprocessingml.document"}
TEXT_TYPES = {"text/plain", "text/markdown"}

_SPACES = re.compile(r"[ \t\f\v ]+")
_BLANK_LINES = re.compile(r"\n{3,}")


class ResumeUnreadableError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(code="resume_unreadable", http_status=422, message=message)


class UnsupportedResumeTypeError(AppError):
    def __init__(self, message: str = "Upload a PDF, DOCX or plain-text resume") -> None:
        super().__init__(code="unsupported_resume_type", http_status=415, message=message)


def normalise_text(text: str) -> str:
    lines = [_SPACES.sub(" ", line).strip() for line in text.replace("\r", "\n").split("\n")]
    joined = _BLANK_LINES.sub("\n\n", "\n".join(lines)).strip()
    return joined[: settings.MAX_RESUME_CHARS]


def source_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def detect_kind(filename: str | None, content_type: str | None) -> str:
    ctype = (content_type or "").split(";")[0].strip().lower()
    name = (filename or "").lower()
    if ctype in PDF_TYPES or name.endswith(".pdf"):
        return "pdf"
    if ctype in DOCX_TYPES or name.endswith(".docx"):
        return "docx"
    if ctype in TEXT_TYPES or name.endswith((".txt", ".md")):
        return "text"
    raise UnsupportedResumeTypeError()


def _pdf_text(data: bytes) -> str:
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    try:
        reader = PdfReader(io.BytesIO(data))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    except (PdfReadError, ValueError, KeyError) as exc:
        raise ResumeUnreadableError("This PDF could not be read. Try exporting it again.") from exc


def _docx_text(data: bytes) -> str:
    import zipfile

    from docx import Document

    try:
        doc = Document(io.BytesIO(data))
    except (zipfile.BadZipFile, KeyError, ValueError) as exc:
        raise ResumeUnreadableError("This DOCX file could not be read.") from exc
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            parts.append(" | ".join(cell.text for cell in row.cells))
    return "\n".join(parts)


def _extract_sync(data: bytes, kind: str) -> str:
    if kind == "pdf":
        raw = _pdf_text(data)
    elif kind == "docx":
        raw = _docx_text(data)
    else:
        raw = data.decode("utf-8", errors="replace")
    return normalise_text(raw)


def check_readable(text: str) -> str:
    if len("".join(text.split())) < settings.MIN_RESUME_CHARS:
        raise ResumeUnreadableError(
            "Too little text could be read from this resume. Scanned or image-only files are "
            "not supported; upload a text-based PDF or DOCX, or paste the text instead."
        )
    return text


async def extract_resume_text(data: bytes, filename: str | None, content_type: str | None) -> str:
    if len(data) > settings.MAX_RESUME_BYTES:
        raise PayloadTooLargeError(
            f"Resume files must be {settings.MAX_RESUME_BYTES // (1024 * 1024)} MB or smaller"
        )
    kind = detect_kind(filename, content_type)
    text = await asyncio.to_thread(_extract_sync, data, kind)
    return check_readable(text)
