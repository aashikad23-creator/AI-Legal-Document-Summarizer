"""Run the rule catalogue over clauses and turn findings into a 0-100 risk score."""
from __future__ import annotations

import math
import re
from typing import List, Optional, Sequence, Tuple

from .models import SEVERITY_WEIGHT, Clause, Finding, lower_severity
from .risk_rules import MISSING_CHECKS, RULES, Rule

SCORE_SCALE = 40.0  # higher = slower to saturate
MIN_WORDS_FOR_MISSING_CHECKS = 150
EXCERPT_LIMIT = 320


def _first_match(patterns, text: str) -> Optional["re.Match[str]"]:
    for pattern in patterns:
        match = pattern.search(text)
        if match:
            return match
    return None


def sentence_around(text: str, start: int, end: int, limit: int = EXCERPT_LIMIT) -> str:
    """Return the sentence containing text[start:end], trimmed to `limit` characters."""
    left = text.rfind(". ", 0, start)
    sentence_start = left + 2 if left != -1 else 0
    right = text.find(". ", end)
    sentence_end = right + 1 if right != -1 else len(text)
    excerpt = text[sentence_start:sentence_end].strip()
    if len(excerpt) <= limit:
        return excerpt
    cut = max(sentence_start, start - 80)
    trimmed = text[cut : cut + limit].strip()
    return ("…" if cut > sentence_start else "") + trimmed + "…"


def analyze_clauses(clauses: Sequence[Clause], rules: Sequence[Rule] = RULES) -> List[Finding]:
    findings: List[Finding] = []
    for clause in clauses:
        text = clause.full_text
        hits: List[Tuple[Rule, "re.Match[str]", str, bool]] = []
        for rule in rules:
            if rule.requires and not rule.requires.search(text):
                continue
            match = _first_match(rule.patterns, text)
            if not match:
                continue
            severity, mitigated = rule.severity, False
            if rule.mitigators and any(m.search(text) for m in rule.mitigators):
                severity, mitigated = lower_severity(severity), True
            hits.append((rule, match, severity, mitigated))

        has_strong = any(SEVERITY_WEIGHT[sev] >= SEVERITY_WEIGHT["high"] for _, _, sev, _ in hits)
        for rule, match, severity, mitigated in hits:
            if rule.skip_if_stronger and has_strong:
                continue
            explanation = rule.explanation
            if mitigated:
                explanation += " Severity lowered because the clause also contains balancing language."
            findings.append(
                Finding(
                    rule_id=rule.id,
                    title=rule.title,
                    category=rule.category,
                    severity=severity,
                    clause_index=clause.index,
                    clause_label=clause.title,
                    excerpt=sentence_around(text, match.start(), match.end()),
                    explanation=explanation,
                    recommendation=rule.recommendation,
                    mitigated=mitigated,
                )
            )
    return sort_findings(findings)


def find_missing(text: str, word_count: int) -> List[Finding]:
    """Document-level checks for protections that are absent. Skipped for very short texts."""
    if word_count < MIN_WORDS_FOR_MISSING_CHECKS:
        return []
    findings = []
    for check in MISSING_CHECKS:
        if check.pattern.search(text):
            continue
        findings.append(
            Finding(
                rule_id=check.id,
                title=check.title,
                category="Missing protection",
                severity=check.severity,
                clause_index=None,
                clause_label="Whole document",
                excerpt="",
                explanation=check.explanation,
                recommendation=check.recommendation,
            )
        )
    return findings


def sort_findings(findings: List[Finding]) -> List[Finding]:
    return sorted(
        findings,
        key=lambda f: (-SEVERITY_WEIGHT[f.severity], f.clause_index if f.clause_index is not None else 10**6),
    )


def score_findings(findings: Sequence[Finding]) -> Tuple[int, str]:
    """Map findings to a 0-100 score. Diminishing returns keep one bad clause from maxing it out."""
    total = sum(SEVERITY_WEIGHT[f.severity] for f in findings)
    score = round(100 * (1 - math.exp(-total / SCORE_SCALE)))
    if score < 20:
        level = "Low"
    elif score < 45:
        level = "Moderate"
    elif score < 70:
        level = "High"
    else:
        level = "Critical"
    return score, level
