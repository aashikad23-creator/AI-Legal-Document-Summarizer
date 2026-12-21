"""Split a contract into clauses.

Strategy, in order:
1. Numbered / "Section N" / "Article N" headings (and ALL-CAPS heading lines).
2. Blank-line separated paragraphs.
3. Fixed-size sentence groups, for unstructured text.
"""
from __future__ import annotations

import re
from typing import Dict, List

from .models import Clause

_KEYWORD_LABEL = r"(?:section|article|clause)\s+(?:\d{1,2}(?:\.\d{1,2})*|[ivxlc]{1,6})"
HEADING_RE = re.compile(
    r"^\s*(?P<label>" + _KEYWORD_LABEL + r"|\d{1,2}(?:\.\d{1,2})+|\d{1,2}(?=[.)]))"
    r"(?:[.):\-–—]+)?\s+(?P<rest>\S.*)$",
    re.IGNORECASE,
)
_HEADING_WITH_BODY_RE = re.compile(r"^(?P<h>[A-Z][^.:;]{1,55}?)\s*[.:]\s+(?P<b>\S.*)$")
_ABBREVIATIONS = {"pvt", "ltd", "inc", "co", "corp", "no", "mr", "ms", "mrs", "dr", "vs", "st", "llc", "llp", "plc"}
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"“(])")


def _rest_looks_valid(rest: str) -> bool:
    """A heading's text should not start in lower case ("Section 5 of this agreement ...")."""
    first = rest[0]
    return not first.islower()


def _is_caps_heading(line: str) -> bool:
    return (
        3 <= len(line) <= 70
        and any(ch.isalpha() for ch in line)
        and line == line.upper()
        and not line.endswith((".", ",", ";", ":"))
        and len(line.split()) <= 8
    )


def _split_heading_body(rest: str):
    """Split "Termination. Either party may..." into ("Termination", "Either party may...")."""
    match = _HEADING_WITH_BODY_RE.match(rest)
    if match:
        heading = match.group("h").strip()
        words = heading.split()
        if len(words) <= 6 and words[-1].lower().rstrip(".") not in _ABBREVIATIONS:
            return heading, match.group("b").strip()
    if len(rest) <= 60 and not re.search(r"[.;:,]$", rest) and len(rest.split()) <= 7:
        return rest, ""
    return "", rest


def _split_by_headings(text: str) -> List[Dict]:
    blocks: List[Dict] = []
    current = None
    for line in text.split("\n"):
        stripped = line.strip()
        if not stripped:
            continue
        match = HEADING_RE.match(stripped)
        if match and _rest_looks_valid(match.group("rest")):
            heading, body = _split_heading_body(match.group("rest").strip())
            current = {"label": match.group("label").strip(), "heading": heading, "lines": [body] if body else []}
            blocks.append(current)
        elif _is_caps_heading(stripped):
            current = {"label": "", "heading": stripped.title(), "lines": []}
            blocks.append(current)
        else:
            if current is None:
                current = {"label": "Preamble", "heading": "", "lines": []}
                blocks.append(current)
            current["lines"].append(stripped)
    return blocks


def _blocks_to_clauses(blocks: List[Dict]) -> List[Clause]:
    clauses: List[Clause] = []
    pending_heading = ""
    for block in blocks:
        body = " ".join(block["lines"]).strip()
        heading = block["heading"]
        if not body:
            # Heading-only line such as "1. DEFINITIONS": carry it to the next clause.
            if heading:
                pending_heading = heading
            continue
        if not heading and pending_heading:
            heading = pending_heading
        pending_heading = ""
        clauses.append(Clause(index=len(clauses) + 1, label=block["label"], heading=heading, text=body))
    return clauses


def _fallback_paragraphs(text: str) -> List[Clause]:
    paragraphs = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n", text)]
    paragraphs = [p for p in paragraphs if len(p) >= 15]

    if len(paragraphs) <= 1 and paragraphs:
        # One wall of text: group sentences so findings still point somewhere useful.
        sentences = [s.strip() for s in _SENTENCE_SPLIT.split(paragraphs[0]) if s.strip()]
        paragraphs = [" ".join(sentences[i : i + 4]) for i in range(0, len(sentences), 4)]

    return [Clause(index=i, label=f"¶{i}", heading="", text=p) for i, p in enumerate(paragraphs, start=1)]


def segment(text: str) -> List[Clause]:
    """Split normalised contract text into clauses."""
    clauses = _blocks_to_clauses(_split_by_headings(text))
    if len(clauses) <= 1:
        fallback = _fallback_paragraphs(text)
        if len(fallback) > len(clauses):
            return fallback
    return clauses
