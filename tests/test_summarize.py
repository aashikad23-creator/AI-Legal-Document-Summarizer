from legal_analyzer.extract import normalize_text
from legal_analyzer.models import Clause
from legal_analyzer.segment import segment
from legal_analyzer.summarize import (
    classify_clause,
    detect_doc_type,
    extract_key_facts,
    split_sentences,
    summarize_clause,
    summarize_document,
)


def test_split_sentences_keeps_abbreviations_together():
    sentences = split_sentences("Nimbus Cloud Pvt. Ltd. shall pay Rs. 500 to the Client. The Client agrees.")
    assert sentences == ["Nimbus Cloud Pvt. Ltd. shall pay Rs. 500 to the Client.", "The Client agrees."]


def test_document_summary_is_ordered_unique_and_drawn_from_the_text(sample_text):
    text = normalize_text(sample_text)
    clauses = segment(text)
    summary = summarize_document(clauses)
    assert 5 <= len(summary) <= 8
    assert len(set(summary)) == len(summary)
    positions = [text.index(sentence) for sentence in summary]
    assert positions == sorted(positions)


def test_document_summary_covers_several_clauses(sample_text):
    clauses = segment(normalize_text(sample_text))
    summary = summarize_document(clauses)
    covered = {c.index for c in clauses for s in summary if s in c.text}
    assert len(covered) >= 4


def test_short_document_returns_all_eligible_sentences():
    clauses = [Clause(1, "1", "", "The supplier shall deliver the goods on time every month. The buyer shall pay promptly.")]
    # The second sentence is under 7 words, so only the first qualifies.
    assert summarize_document(clauses) == ["The supplier shall deliver the goods on time every month."]


def test_summary_of_nothing_is_empty():
    assert summarize_document([]) == []


def test_clause_summary_prefers_the_obligation_sentence():
    clause = Clause(1, "1", "Fees", "This section covers money matters. The Client shall pay the fees within thirty days.")
    assert summarize_clause(clause) == "The Client shall pay the fees within thirty days."


def test_clause_topics():
    assert classify_clause(Clause(1, "5", "Termination", "Either party may end this agreement on notice.")) == "Termination"
    assert classify_clause(Clause(2, "6", "", "The Client shall pay all invoices and fees within 30 days.")) == "Payment & Fees"
    assert classify_clause(Clause(3, "7", "Confidentiality", "Keep proprietary information secret.")) == "Confidentiality"
    assert classify_clause(Clause(4, "8", "", "Lorem ipsum dolor sit amet.")) == "General Provisions"
    assert classify_clause(Clause(1, "Preamble", "", "This agreement is between A and B.")) == "Parties & Preamble"


def test_doc_type_detection(sample_text):
    assert detect_doc_type(sample_text) == "Service / SaaS Agreement"
    nda = "Non-Disclosure Agreement. The Disclosing Party shares information. The Receiving Party shall protect it."
    assert detect_doc_type(nda) == "Non-Disclosure Agreement"
    assert detect_doc_type("Hello there, nothing legal here.") == "General Agreement"


def test_key_facts_on_sample(sample_text):
    facts = extract_key_facts(normalize_text(sample_text))
    assert facts.parties == ["Nimbus Cloud Services Pvt. Ltd. (Provider)", "Orchid Retail Ltd. (Client)"]
    assert facts.effective_date == "1 December 2026"
    assert facts.term == "12 months"
    assert facts.governing_law == "India"
    assert facts.amounts == ["INR 1,200,000"]
    assert {"90 days", "60 days", "15 days"} <= set(facts.notice_periods)


def test_key_facts_formats():
    text = "This Agreement is dated as of December 1, 2026 and is governed by the laws of the State of New York."
    facts = extract_key_facts(text)
    assert facts.effective_date == "December 1, 2026"
    assert facts.governing_law == "New York"


def test_notice_periods_handle_words_digits_and_qualifiers():
    text = "Either party may terminate on thirty (30) days written notice, or forty-five days for cause, or 5 business days for non-payment."
    assert extract_key_facts(text).notice_periods == ["30 days", "45 days", "5 business days"]


def test_key_facts_missing_values_are_none_or_empty():
    facts = extract_key_facts("Just a short note with nothing structured in it.")
    assert facts.parties == [] and facts.amounts == [] and facts.notice_periods == []
    assert facts.effective_date is None and facts.term is None and facts.governing_law is None
