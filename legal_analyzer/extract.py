"""Text extraction from PDF, DOCX and plain-text uploads."""
from __future__ import annotations

import io
import re
from pathlib import Path

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}
MIN_TEXT_CHARS = 20


class ExtractionError(ValueError):
    """Raised when a document cannot be turned into usable text."""


def normalize_text(text: str) -> str:
    """Normalise whitespace while keeping paragraph breaks."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace(" ", " ").replace("​", "").replace("﻿", "")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" ?\n ?", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _from_pdf(data: bytes) -> str:
    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            raise ExtractionError("The PDF is password-protected.")
        pages = [(page.extract_text() or "") for page in reader.pages]
    except ExtractionError:
        raise
    except Exception as exc:  # pypdf raises many different error types
        raise ExtractionError(f"Could not read the PDF: {exc}") from exc
    return "\n\n".join(pages)


def _from_docx(data: bytes) -> str:
    import docx
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    try:
        document = docx.Document(io.BytesIO(data))
    except Exception as exc:
        raise ExtractionError(f"Could not read the Word document: {exc}") from exc

    parts = []
    # Walk the body in order so tables stay next to the paragraphs around them.
    for child in document.element.body.iterchildren():
        if child.tag.endswith("}p"):
            parts.append(Paragraph(child, document).text)
        elif child.tag.endswith("}tbl"):
            for row in Table(child, document).rows:
                cells = [cell.text.strip() for cell in row.cells]
                parts.append(" | ".join(c for c in cells if c))
    return "\n".join(parts)


def _from_text(data: bytes) -> str:
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1", errors="replace")


def extract_text(data: bytes, filename: str) -> str:
    """Extract normalised text from an uploaded file's bytes."""
    extension = Path(filename or "").suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        allowed = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise ExtractionError(f"Unsupported file type '{extension or 'unknown'}'. Use one of: {allowed}.")
    if not data:
        raise ExtractionError("The file is empty.")

    if extension == ".pdf":
        raw = _from_pdf(data)
    elif extension == ".docx":
        raw = _from_docx(data)
    else:
        raw = _from_text(data)

    text = normalize_text(raw)
    if len(text) < MIN_TEXT_CHARS:
        raise ExtractionError(
            "No readable text found. If this is a scanned PDF, it needs OCR first (not supported)."
        )
    return text
