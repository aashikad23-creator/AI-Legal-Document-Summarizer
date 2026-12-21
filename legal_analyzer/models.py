"""Data models shared across the analysis pipeline."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional

SEVERITY_ORDER = ["low", "medium", "high", "critical"]
SEVERITY_WEIGHT = {"low": 1, "medium": 3, "high": 6, "critical": 10}


def lower_severity(severity: str) -> str:
    """Return the next severity level down (low stays low)."""
    return SEVERITY_ORDER[max(0, SEVERITY_ORDER.index(severity) - 1)]


def highest_severity(severities: List[str]) -> Optional[str]:
    if not severities:
        return None
    return max(severities, key=SEVERITY_ORDER.index)


@dataclass
class Clause:
    index: int
    label: str  # e.g. "5.1" or "Section 4"; empty when the document has none
    heading: str  # e.g. "Termination"; may be empty
    text: str

    @property
    def title(self) -> str:
        combined = f"{self.label} {self.heading}".strip()
        return combined or f"Clause {self.index}"

    @property
    def full_text(self) -> str:
        return f"{self.heading}. {self.text}" if self.heading else self.text


@dataclass
class Finding:
    rule_id: str
    title: str
    category: str
    severity: str
    clause_index: Optional[int]  # None for document-level findings
    clause_label: str
    excerpt: str
    explanation: str
    recommendation: str
    mitigated: bool = False


@dataclass
class ClauseSummary:
    index: int
    label: str
    heading: str
    topic: str
    summary: str
    risk_count: int = 0
    max_severity: Optional[str] = None


@dataclass
class KeyFacts:
    parties: List[str] = field(default_factory=list)
    effective_date: Optional[str] = None
    term: Optional[str] = None
    governing_law: Optional[str] = None
    amounts: List[str] = field(default_factory=list)
    notice_periods: List[str] = field(default_factory=list)


@dataclass
class AnalysisResult:
    filename: str
    doc_type: str
    word_count: int
    clause_count: int
    risk_score: int
    risk_level: str
    severity_counts: Dict[str, int]
    summary: List[str]
    executive_summary: Optional[str]
    key_facts: KeyFacts
    clauses: List[ClauseSummary]
    findings: List[Finding]
    disclaimer: str

    def to_dict(self) -> dict:
        return asdict(self)
