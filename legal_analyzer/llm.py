"""Optional LLM polish for the executive summary.

Off by default. Enabled only when BOTH `ENABLE_LLM=1` and `ANTHROPIC_API_KEY` are set and the
`anthropic` package is installed. When enabled, only the extracted key sentences and the
titles/excerpts of flagged clauses are sent, never the full document. Any failure falls back
to the offline result, so the rest of the pipeline never depends on this module.
"""
from __future__ import annotations

import logging
import os
from typing import List, Optional, Sequence

from .models import Finding

logger = logging.getLogger(__name__)
DEFAULT_MODEL = "claude-sonnet-5-5"


def llm_enabled() -> bool:
    return os.getenv("ENABLE_LLM", "").lower() in {"1", "true", "yes"} and bool(os.getenv("ANTHROPIC_API_KEY"))


def executive_summary(doc_type: str, summary: Sequence[str], findings: Sequence[Finding]) -> Optional[str]:
    """Return a short plain-English overview, or None when the LLM is disabled or unavailable."""
    if not llm_enabled():
        return None
    try:
        import anthropic
    except ImportError:
        logger.warning("ENABLE_LLM is set but the 'anthropic' package is not installed.")
        return None

    top_findings: List[str] = [
        f"- [{f.severity}] {f.title} ({f.clause_label}): {f.excerpt}" for f in list(findings)[:8]
    ]
    prompt = (
        f"You are helping a non-lawyer understand a {doc_type}. Below are key sentences extracted from it "
        "and the clauses an automated checker flagged. Write a 3-4 sentence plain-English overview: what the "
        "agreement is for, and the 2-3 things the reader should look at first. Do not give legal advice and do "
        "not invent facts that are not in the text.\n\n"
        "Key sentences:\n" + "\n".join(f"- {s}" for s in summary) + "\n\nFlagged clauses:\n" + "\n".join(top_findings)
    )
    try:
        client = anthropic.Anthropic()
        message = client.messages.create(
            model=os.getenv("LEGAL_ANALYZER_LLM_MODEL", DEFAULT_MODEL),
            max_tokens=400,
            messages=[{"role": "user", "content": prompt}],
        )
        text = "".join(block.text for block in message.content if getattr(block, "type", "") == "text").strip()
        return text or None
    except Exception:  # network, auth, rate limit... never break the offline analysis
        logger.warning("LLM summary failed; falling back to the offline summary.", exc_info=True)
        return None
