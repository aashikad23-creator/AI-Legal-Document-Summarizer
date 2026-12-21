"""Extractive summarisation, clause topics, document type and key-fact extraction.

The summariser is a small TextRank: sentences are nodes, TF-IDF cosine similarity gives
edge weights, and PageRank scores centrality. A boost for obligation/risk vocabulary and
numbers pulls legally meaningful sentences above generic boilerplate. Pure Python, no models
to download, fully deterministic.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from typing import Dict, List, Optional, Sequence, Tuple

from .models import Clause, KeyFacts

# --------------------------------------------------------------------------- sentences

_ABBREVIATIONS = [
    "Pvt.", "Ltd.", "Inc.", "Corp.", "Co.", "No.", "Mr.", "Mrs.", "Ms.", "Dr.",
    "vs.", "St.", "e.g.", "i.e.", "etc.", "Rs.", "U.S.",
]
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"“(‘])")
_STOPWORDS = set(
    """the and for that this with shall will any all such may not are has have had been its their which from
    other upon under hereby herein thereof therein into these those than then them they who whom whose whether
    where when what also each both either per via our your you can must should would could one two""".split()
)
_IMPORTANT = re.compile(
    r"\b(shall|must|agrees?|obligat\w+|terminat\w+|pay\w*|fees?|liabilit\w+|indemnif\w+|confidential\w*|"
    r"renew\w*|warrant\w+|govern\w+|arbitrat\w+|assign\w*|breach\w*|damages|refund\w*)\b",
    re.IGNORECASE,
)
_OBLIGATION = re.compile(r"\b(shall|must|may not|agrees? to|will)\b", re.IGNORECASE)
MAX_RANKED_SENTENCES = 400


def split_sentences(text: str) -> List[str]:
    protected = text
    for abbreviation in _ABBREVIATIONS:
        protected = protected.replace(abbreviation, abbreviation.replace(".", "<DOT>"))
    parts = _SENTENCE_SPLIT.split(protected)
    return [p.replace("<DOT>", ".").strip() for p in parts if p.strip()]


def _tokens(sentence: str) -> List[str]:
    return [w for w in re.findall(r"[a-z][a-z'-]{2,}", sentence.lower()) if w not in _STOPWORDS]


def _truncate(text: str, limit: int) -> str:
    text = text.strip()
    if len(text) <= limit:
        return text
    return text[: limit - 1].rsplit(" ", 1)[0].rstrip(",;:") + "…"


# --------------------------------------------------------------------------- TextRank


def _pagerank(sentences: List[str]) -> List[float]:
    docs = [_tokens(s) for s in sentences]
    n = len(docs)
    document_frequency: Counter = Counter()
    for doc in docs:
        document_frequency.update(set(doc))
    idf = {w: math.log((n + 1) / (c + 0.5)) for w, c in document_frequency.items()}
    vectors = [{w: tf * idf[w] for w, tf in Counter(doc).items()} for doc in docs]
    norms = [math.sqrt(sum(v * v for v in vec.values())) or 1.0 for vec in vectors]

    neighbours: List[List[Tuple[int, float]]] = [[] for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            dot = sum(weight * vectors[j].get(word, 0.0) for word, weight in vectors[i].items())
            if dot > 0:
                similarity = dot / (norms[i] * norms[j])
                if similarity > 0.05:
                    neighbours[i].append((j, similarity))
                    neighbours[j].append((i, similarity))

    out_weight = [sum(s for _, s in row) or 1.0 for row in neighbours]
    damping = 0.85
    rank = [1.0 / n] * n
    for _ in range(40):
        updated = [
            (1 - damping) / n + damping * sum(rank[j] * s / out_weight[j] for j, s in neighbours[i])
            for i in range(n)
        ]
        converged = max(abs(a - b) for a, b in zip(rank, updated)) < 1e-7
        rank = updated
        if converged:
            break
    top = max(rank) or 1.0
    return [r / top for r in rank]


def _jaccard(a: Sequence[str], b: Sequence[str]) -> float:
    set_a, set_b = set(a), set(b)
    return len(set_a & set_b) / len(set_a | set_b) if set_a | set_b else 0.0


def summarize_document(clauses: Sequence[Clause], max_sentences: Optional[int] = None) -> List[str]:
    """Return the most informative sentences in document order."""
    # (sentence, is first sentence of its clause, clause index)
    candidates: List[Tuple[str, bool, int]] = []
    for clause in clauses:
        for position, sentence in enumerate(split_sentences(clause.text)):
            if 7 <= len(sentence.split()) <= 70:
                candidates.append((sentence, position == 0, clause.index))
    if not candidates:
        return []

    def cheap_score(item: Tuple[str, bool, int]) -> float:
        return min(1.0, len(_IMPORTANT.findall(item[0])) / 2) + (0.3 if re.search(r"\d", item[0]) else 0.0)

    if len(candidates) > MAX_RANKED_SENTENCES:
        keep = sorted(range(len(candidates)), key=lambda i: -cheap_score(candidates[i]))[:MAX_RANKED_SENTENCES]
        candidates = [candidates[i] for i in sorted(keep)]

    sentences = [c[0] for c in candidates]
    if max_sentences is None:
        max_sentences = max(5, min(8, round(len(sentences) / 5)))
    if len(sentences) <= max_sentences:
        return [_truncate(s, 400) for s in sentences]

    rank = _pagerank(sentences)
    scored = []
    for i, (sentence, is_lead, _) in enumerate(candidates):
        keyword = min(1.0, len(_IMPORTANT.findall(sentence)) / 2)
        number = 1.0 if re.search(r"\d", sentence) else 0.0
        scored.append((0.5 * rank[i] + 0.25 * keyword + 0.15 * number + (0.1 if is_lead else 0.0), i))
    scored.sort(reverse=True)

    # Prefer breadth: one sentence per clause first, then fill any remaining slots.
    chosen: List[int] = []
    used_clauses = set()
    for pass_number in (1, 2):
        for _, i in scored:
            if len(chosen) == max_sentences:
                break
            if i in chosen:
                continue
            if pass_number == 1 and candidates[i][2] in used_clauses:
                continue
            if any(_jaccard(_tokens(sentences[i]), _tokens(sentences[j])) > 0.6 for j in chosen):
                continue
            chosen.append(i)
            used_clauses.add(candidates[i][2])
    return [_truncate(sentences[i], 400) for i in sorted(chosen)]


# --------------------------------------------------------------------------- clause topics

_TOPICS: List[Tuple[str, re.Pattern]] = [
    (name, re.compile(pattern, re.IGNORECASE))
    for name, pattern in [
        ("Definitions & Scope", r"\b(means|definitions?|scope|interpretation|schedule)\b"),
        ("Payment & Fees", r"\b(fees?|pay\w*|invoice\w*|price\w*|refund\w*|interest|tax(?:es)?|rent|salary|compensation)\b"),
        ("Term & Renewal", r"\b(term|renew\w*|commenc\w+|duration|effective\s+date)\b"),
        ("Termination", r"\b(terminat\w+|expir\w+|cancel\w*|notice\s+period)\b"),
        ("Confidentiality", r"\b(confidential\w*|non-?disclosure|proprietary|trade\s+secrets?)\b"),
        ("Intellectual Property", r"\b(intellectual\s+property|copyright|patents?|trademarks?|licen[sc]e\w*|ownership)\b"),
        ("Liability & Indemnity", r"\b(liabilit\w+|indemnif\w+|hold\s+harmless|damages|losses)\b"),
        ("Warranties", r"\b(warrant\w+|as[\s-]is|represent\w*|merchantab\w+)\b"),
        ("Data & Privacy", r"\b(personal\s+(?:data|information)|privacy|data\s+protection|customer\s+data|user\s+data)\b"),
        ("Dispute Resolution", r"\b(arbitrat\w+|mediat\w+|disputes?|jurisdiction|court\w*|jury|class\s+action)\b"),
        ("Governing Law", r"\b(governed|governing\s+law|laws\s+of)\b"),
        ("Assignment", r"\b(assign\w*|subcontract\w*|novat\w+)\b"),
        ("Restrictive Covenants", r"\b(non-?\s?compet\w*|non-?\s?solicit\w*|exclusiv\w+|restrictive)\b"),
        ("Amendments & Notices", r"\b(amend\w*|modif\w+|changes?|entire\s+agreement|notices?|waiver|severab\w+)\b"),
    ]
]


def classify_clause(clause: Clause) -> str:
    if clause.label == "Preamble" or (clause.index == 1 and not clause.label):
        return "Parties & Preamble"
    best_topic, best_score = "General Provisions", 0
    for topic, pattern in _TOPICS:
        # The heading is the strongest signal of what a clause is about.
        score = len(pattern.findall(clause.text)) + 3 * len(pattern.findall(clause.heading))
        if score > best_score:
            best_topic, best_score = topic, score
    return best_topic


def summarize_clause(clause: Clause) -> str:
    sentences = [s for s in split_sentences(clause.text) if len(s.split()) >= 4]
    if not sentences:
        return _truncate(clause.text, 220)
    pick = next((s for s in sentences if _OBLIGATION.search(s)), sentences[0])
    return _truncate(pick, 220)


# --------------------------------------------------------------------------- document type

_DOC_TYPES: List[Tuple[str, re.Pattern]] = [
    (name, re.compile(pattern, re.IGNORECASE))
    for name, pattern in [
        ("Non-Disclosure Agreement", r"non-?disclosure|disclosing\s+party|receiving\s+party"),
        ("Employment Agreement", r"\bemployee\b|\bemployer\b|employment|probation|salary"),
        ("Lease / Rental Agreement", r"\blessor\b|\blessee\b|landlord|tenant|premises|\brent\b|\blease\b"),
        ("Service / SaaS Agreement", r"\bservices\b|subscription|\bprovider\b|\bclient\b|software|platform|deliverables"),
        ("Sales / Purchase Agreement", r"\bbuyer\b|\bseller\b|\bgoods\b|purchase\s+price|\bdelivery\b"),
        ("Loan Agreement", r"\bborrower\b|\blender\b|\bloan\b|\bprincipal\b|repayment"),
    ]
]


def detect_doc_type(text: str) -> str:
    best_type, best_hits = "General Agreement", 2
    for name, pattern in _DOC_TYPES:
        hits = len(pattern.findall(text))
        if hits > best_hits:
            best_type, best_hits = name, hits
    return best_type


# --------------------------------------------------------------------------- key facts

_MONTHS = (
    r"(?:January|February|March|April|May|June|July|August|September|October|November|December|"
    r"Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept|Sep|Oct|Nov|Dec)"
)
_DATE = (
    rf"(?:\d{{1,2}}(?:st|nd|rd|th)?\s+(?:day\s+of\s+)?{_MONTHS}\.?,?\s+\d{{4}}"
    rf"|{_MONTHS}\.?\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+\d{{4}}"
    r"|\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}-\d{2}-\d{2})"
)
_EFFECTIVE_RE = re.compile(
    r"(?:effective\s+(?:as\s+of|date|from)|dated(?:\s+as\s+of)?|"
    r"(?:made|entered\s+into|executed)(?:\s+and\s+entered\s+into)?\s+(?:on|as\s+of)|commenc\w+\s+on)"
    rf"\W{{0,4}}(?:the\s+)?(?P<d>{_DATE})",
    re.IGNORECASE,
)
_TERM_RE = re.compile(
    r"(?:(?:initial\s+)?term|period)\s+of\s+"
    r"(?P<t>(?:\w+\s*(?:\(\d+\)\s*)?|\d+\s*)(?:calendar\s+)?(?:years?|months?|weeks?|days?))",
    re.IGNORECASE,
)
_GOVERNING_RE = re.compile(
    r"[Gg]overn\w*[^.]{0,120}?[Ll]aws?\s+of\s+(?:the\s+)?(?:State\s+of\s+|Republic\s+of\s+)?"
    r"(?P<g>[A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+){0,2})"
)
_AMOUNT_RE = re.compile(
    r"(?:(?:USD|INR|EUR|GBP|AED|SGD|Rs\.?|₹|US\$|\$|€|£)\s?\d[\d,]*(?:\.\d+)?"
    r"(?:\s?(?:million|billion|lakhs?|crores?|thousand)\b)?"
    r"|\b\d[\d,]*(?:\.\d+)?\s?(?:USD|INR|EUR|GBP|dollars|rupees)\b)"
)
_DAYS_RE = re.compile(
    r"(?:(?P<w>seven|ten|fifteen|twenty|thirty|forty[- ]five|sixty|ninety)\s*(?:\(\s*\d+\s*\)\s*)?"
    r"|(?P<n>\d{1,3})\s*\)?\s*)(?P<q>calendar\s+|business\s+|working\s+)?days?\b",
    re.IGNORECASE,
)
_WORD_NUMBERS = {"seven": 7, "ten": 10, "fifteen": 15, "twenty": 20, "thirty": 30, "forty-five": 45, "sixty": 60, "ninety": 90}
_PARTY_RE = re.compile(
    r"(?P<name>[A-Z][A-Za-z0-9&.,'’\- ]{2,90}?)\s*\(\s*(?:hereinafter\s+)?(?:referred\s+to\s+as\s+)?(?:the\s+)?"
    r"[\"“'‘](?P<role>[A-Za-z ]{2,30}?)[\"”'’]\s*\)"
)
_PARTY_ROLES = {
    "provider", "client", "customer", "company", "vendor", "supplier", "buyer", "seller", "licensor",
    "licensee", "employer", "employee", "landlord", "tenant", "lessor", "lessee", "contractor",
    "consultant", "disclosing party", "receiving party", "borrower", "lender", "service provider", "party",
}
_PARTY_PREFIX_RE = re.compile(rf"^(.*?{_MONTHS}.*?\d{{4}})[,\s]+(.+)$")


def _extract_parties(text: str) -> List[str]:
    parties: List[str] = []
    for match in _PARTY_RE.finditer(text[:4000]):
        role = match.group("role").strip().lower()
        if role not in _PARTY_ROLES:
            continue
        name = re.split(r"\bbetween\b\s+", match.group("name"), flags=re.IGNORECASE)[-1].strip(" ,")
        prefixed = _PARTY_PREFIX_RE.match(name)
        if prefixed:
            name = prefixed.group(2).strip(" ,")
        label = f"{name} ({role.title()})"
        if label not in parties:
            parties.append(label)
    return parties[:4]


def _extract_notice_periods(text: str) -> List[str]:
    periods: List[str] = []
    for match in _DAYS_RE.finditer(text):
        if match.group("w"):
            number = _WORD_NUMBERS[match.group("w").lower().replace(" ", "-")]
        else:
            number = int(match.group("n"))
        qualifier = (match.group("q") or "").strip().lower()
        label = f"{number} {qualifier} days".replace("  ", " ")
        if label not in periods:
            periods.append(label)
    return periods[:8]


def extract_key_facts(text: str) -> KeyFacts:
    facts = KeyFacts()
    facts.parties = _extract_parties(text)

    effective = _EFFECTIVE_RE.search(text)
    facts.effective_date = effective.group("d").strip() if effective else None

    term = _TERM_RE.search(text)
    facts.term = re.sub(r"\s+", " ", term.group("t")).strip() if term else None

    governing = _GOVERNING_RE.search(text)
    facts.governing_law = governing.group("g").strip() if governing else None

    amounts: List[str] = []
    for match in _AMOUNT_RE.finditer(text):
        amount = match.group(0).strip().rstrip(",.")
        if amount not in amounts:
            amounts.append(amount)
    facts.amounts = amounts[:8]
    facts.notice_periods = _extract_notice_periods(text)
    return facts
