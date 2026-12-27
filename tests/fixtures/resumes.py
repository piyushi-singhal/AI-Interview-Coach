"""Synthetic resumes for tests (fictional candidate; never a real person's data).

PDF and DOCX files are generated in memory so no binary fixtures live in the repository.
"""

import io

RESUME_TEXT = """Asha Verma
Final-year Computer Science student

Projects
Ledgerline: event-sourced payments API in Go handling 4,200+ rps with p95 under 40 ms
Tidepool: Kafka-free job queue on PostgreSQL SKIP LOCKED, cut retry storms by 35%

Experience
Backend Intern, Northwind Logistics

Skills: Go, PostgreSQL, Docker, Redis, Python

Education
B.Tech Computer Science, 2027
Sentinel phrase that must never be stored: violet-harbour-1729
"""


def make_docx(text: str = RESUME_TEXT) -> bytes:
    from docx import Document

    doc = Document()
    for line in text.splitlines():
        doc.add_paragraph(line)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def make_pdf(text: str = RESUME_TEXT) -> bytes:
    """A minimal one-page text PDF (Helvetica, one line per row) that pypdf can read."""

    def esc(s: str) -> str:
        return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    rows = [f"({esc(line)}) Tj 0 -14 Td" for line in text.splitlines()]
    stream = ("BT /F1 10 Tf 40 800 Td " + " ".join(rows) + " ET").encode("latin-1")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
    ]
    out = io.BytesIO()
    out.write(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objects, start=1):
        offsets.append(out.tell())
        out.write(b"%d 0 obj\n" % i + body + b"\nendobj\n")
    xref = out.tell()
    out.write(b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1))
    for off in offsets:
        out.write(b"%010d 00000 n \n" % off)
    out.write(
        b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, xref)
    )
    return out.getvalue()


def make_blank_pdf() -> bytes:
    """An image-only/scanned stand-in: a valid PDF page with no extractable text."""
    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(width=595, height=842)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()
