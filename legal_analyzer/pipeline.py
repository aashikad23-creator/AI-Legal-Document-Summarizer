"""End-to-end analysis: bytes/text in, AnalysisResult out."""
from __future__ import annotations

from collections import defaultdict
from typing import Dict, List

from .extract import MIN_TEXT_CHARS, ExtractionError, extract_text, normalize_text
from .llm import executive_summary
from .models import (
    SEVERITY_ORDER,
    AnalysisResult,
    ClauseSummary,
    Finding,
    highest_severity,
)
from .risk import analyze_clauses, find_missing, score_findings, sort_findings
from .segment import segment
from .summarize import (
    classify_clause,
    detect_doc_type,
    extract_key_facts,
    summarize_clause,
    summarize_document,
)

DISCLAIMER = (
    "Automated, rule-based analysis for information only. It can miss issues and flag harmless text. "
    "It is not legal advice; have a qualified lawyer review anything important."
)


def analyze_text(text: str, filename: str = "document.txt", use_llm: bool = False) -> AnalysisResult:
    text = normalize_text(text)
    if len(text) < MIN_TEXT_CHARS:
        raise ExtractionError("The text is too short to analyse.")

    clauses = segment(text)
    word_count = len(text.split())

    findings: List[Finding] = sort_findings(analyze_clauses(clauses) + find_missing(text, word_count))
    risk_score, risk_level = score_findings(findings)

    by_clause: Dict[int, List[Finding]] = defaultdict(list)
    for finding in findings:
        if finding.clause_index is not None:
            by_clause[finding.clause_index].append(finding)

    clause_summaries = [
        ClauseSummary(
            index=clause.index,
            label=clause.label,
            heading=clause.heading,
            topic=classify_clause(clause),
            summary=summarize_clause(clause),
            risk_count=len(by_clause[clause.index]),
            max_severity=highest_severity([f.severity for f in by_clause[clause.index]]),
        )
        for clause in clauses
    ]

    summary = summarize_document(clauses)
    doc_type = detect_doc_type(text)

    return AnalysisResult(
        filename=filename,
        doc_type=doc_type,
        word_count=word_count,
        clause_count=len(clauses),
        risk_score=risk_score,
        risk_level=risk_level,
        severity_counts={sev: sum(1 for f in findings if f.severity == sev) for sev in reversed(SEVERITY_ORDER)},
        summary=summary,
        executive_summary=executive_summary(doc_type, summary, findings) if use_llm else None,
        key_facts=extract_key_facts(text),
        clauses=clause_summaries,
        findings=findings,
        disclaimer=DISCLAIMER,
    )


def analyze_bytes(data: bytes, filename: str, use_llm: bool = False) -> AnalysisResult:
    return analyze_text(extract_text(data, filename), filename=filename, use_llm=use_llm)
