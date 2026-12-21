"""Render an AnalysisResult as Markdown or plain text."""
from __future__ import annotations

from .models import AnalysisResult

_SEVERITY_LABEL = {"critical": "Critical", "high": "High", "medium": "Medium", "low": "Low"}


def _cell(text: str) -> str:
    """Make text safe inside a Markdown table cell."""
    return (text or "").replace("|", "\\|").replace("\n", " ").strip()


def to_markdown(result: AnalysisResult) -> str:
    lines = [
        f"# Legal document analysis: {result.filename}",
        "",
        f"**Risk score:** {result.risk_score}/100 ({result.risk_level})  ",
        f"**Document type:** {result.doc_type}  ",
        f"**Length:** {result.word_count} words, {result.clause_count} clauses",
        "",
    ]

    counts = result.severity_counts
    lines.append(
        "**Findings:** "
        + ", ".join(f"{counts.get(sev, 0)} {sev}" for sev in ("critical", "high", "medium", "low"))
    )
    lines.append("")

    if result.executive_summary:
        lines += ["## Overview", "", result.executive_summary, ""]

    lines += ["## Key sentences", ""]
    lines += [f"- {sentence}" for sentence in result.summary] or ["- (none extracted)"]
    lines.append("")

    facts = result.key_facts
    lines += ["## Key facts", ""]
    lines.append(f"- **Parties:** {'; '.join(facts.parties) or 'not detected'}")
    lines.append(f"- **Effective date:** {facts.effective_date or 'not detected'}")
    lines.append(f"- **Term:** {facts.term or 'not detected'}")
    lines.append(f"- **Governing law:** {facts.governing_law or 'not detected'}")
    lines.append(f"- **Amounts:** {', '.join(facts.amounts) or 'none detected'}")
    lines.append(f"- **Notice / deadline periods:** {', '.join(facts.notice_periods) or 'none detected'}")
    lines.append("")

    lines += ["## Risk findings", ""]
    if not result.findings:
        lines.append("No risky patterns were detected.")
    for finding in result.findings:
        lines.append(f"### [{_SEVERITY_LABEL[finding.severity]}] {finding.title} ({finding.clause_label})")
        lines.append("")
        if finding.excerpt:
            lines += [f"> {finding.excerpt}", ""]
        lines.append(f"**Why it matters:** {finding.explanation}  ")
        lines.append(f"**Suggested ask:** {finding.recommendation}")
        lines.append("")

    lines += ["## Clause overview", "", "| Clause | Topic | Summary | Risk |", "|---|---|---|---|"]
    for clause in result.clauses:
        title = f"{clause.label} {clause.heading}".strip() or f"Clause {clause.index}"
        risk = f"{clause.risk_count} ({clause.max_severity})" if clause.risk_count else "-"
        lines.append(f"| {_cell(title)} | {_cell(clause.topic)} | {_cell(clause.summary)} | {risk} |")

    lines += ["", "---", f"*{result.disclaimer}*", ""]
    return "\n".join(lines)


def to_text(result: AnalysisResult) -> str:
    """Compact terminal-friendly report."""
    counts = result.severity_counts
    out = [
        f"Legal document analysis: {result.filename}",
        "=" * 60,
        f"Document type : {result.doc_type}",
        f"Length        : {result.word_count} words, {result.clause_count} clauses",
        f"Risk score    : {result.risk_score}/100 ({result.risk_level})",
        "Findings      : " + ", ".join(f"{counts.get(s, 0)} {s}" for s in ("critical", "high", "medium", "low")),
        "",
        "Key facts",
        "---------",
    ]
    facts = result.key_facts
    out.append(f"  Parties        : {'; '.join(facts.parties) or 'not detected'}")
    out.append(f"  Effective date : {facts.effective_date or 'not detected'}")
    out.append(f"  Term           : {facts.term or 'not detected'}")
    out.append(f"  Governing law  : {facts.governing_law or 'not detected'}")
    out.append(f"  Amounts        : {', '.join(facts.amounts) or 'none detected'}")
    out.append(f"  Notice periods : {', '.join(facts.notice_periods) or 'none detected'}")
    out += ["", "Summary", "-------"]
    out += [f"  * {s}" for s in result.summary] or ["  (none)"]
    out += ["", "Risk findings", "-------------"]
    for finding in result.findings:
        out.append(f"  [{finding.severity.upper():8}] {finding.title}  ({finding.clause_label})")
        if finding.excerpt:
            out.append(f"             \"{finding.excerpt[:110]}{'...' if len(finding.excerpt) > 110 else ''}\"")
    if not result.findings:
        out.append("  none detected")
    out += ["", result.disclaimer]
    return "\n".join(out)
