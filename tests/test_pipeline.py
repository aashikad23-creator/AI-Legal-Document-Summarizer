import json

import pytest

from legal_analyzer import ExtractionError, analyze_bytes, analyze_text


def test_sample_contract_end_to_end(sample_text):
    result = analyze_text(sample_text, "sample.txt")

    assert result.clause_count == 16
    assert result.doc_type == "Service / SaaS Agreement"
    assert result.risk_level == "Critical" and result.risk_score >= 70

    rule_ids = {f.rule_id for f in result.findings}
    assert {
        "unlimited_liability", "broad_indemnity", "unilateral_termination", "unilateral_modification",
        "non_compete", "auto_renewal", "ip_assignment", "arbitration", "data_sharing",
        "perpetual_confidentiality", "missing_limitation_of_liability", "missing_force_majeure",
    } <= rule_ids

    assert sum(result.severity_counts.values()) == len(result.findings)
    clause_level = [f for f in result.findings if f.clause_index is not None]
    assert sum(c.risk_count for c in result.clauses) == len(clause_level)


def test_findings_point_at_the_right_clauses(sample_text):
    result = analyze_text(sample_text)
    by_rule = {f.rule_id: f for f in result.findings}
    assert by_rule["unilateral_termination"].clause_label == "5 Termination"
    assert by_rule["non_compete"].clause_label == "11 Restrictive Covenants"
    assert by_rule["missing_force_majeure"].clause_label == "Whole document"


def test_result_is_json_serialisable(sample_text):
    payload = analyze_text(sample_text).to_dict()
    assert json.loads(json.dumps(payload))["risk_score"] == payload["risk_score"]


def test_balanced_contract_scores_low(fair_contract):
    result = analyze_text(fair_contract, "fair.txt")
    assert result.word_count >= 150, "needs to be long enough for the missing-protection checks to run"
    assert result.findings == []
    assert result.risk_score == 0 and result.risk_level == "Low"
    assert result.key_facts.governing_law == "India"


def test_analysis_is_deterministic(sample_text):
    assert analyze_text(sample_text).to_dict() == analyze_text(sample_text).to_dict()


def test_too_short_text_is_rejected():
    with pytest.raises(ExtractionError):
        analyze_text("too short")


def test_analyze_bytes_matches_analyze_text(sample_text):
    from_bytes = analyze_bytes(sample_text.encode("utf-8"), "sample.txt")
    from_text = analyze_text(sample_text, "sample.txt")
    assert from_bytes.to_dict() == from_text.to_dict()


def test_unstructured_text_still_works():
    text = "The supplier may terminate at any time for any reason. The buyer shall pay all fees which are non-refundable."
    result = analyze_text(text)
    assert {"unilateral_termination", "payment_terms"} <= {f.rule_id for f in result.findings}
