import pytest

from legal_analyzer.models import Clause, Finding
from legal_analyzer.risk import analyze_clauses, find_missing, score_findings, sentence_around
from legal_analyzer.risk_rules import MISSING_CHECKS, RULES


def hits(text: str, heading: str = ""):
    return {f.rule_id: f for f in analyze_clauses([Clause(1, "1", heading, text)])}


def make_finding(severity: str) -> Finding:
    return Finding("x", "t", "c", severity, 1, "1", "", "", "")


@pytest.mark.parametrize(
    "text, rule_id",
    [
        ("The Client shall have unlimited liability for all losses.", "unlimited_liability"),
        ("Supplier shall indemnify Customer against any and all claims, losses and damages.", "broad_indemnity"),
        ("The Company may terminate this agreement at any time without cause.", "unilateral_termination"),
        ("The Provider reserves the right to amend these terms at any time.", "unilateral_modification"),
        ("We reserve the right to change these terms from time to time.", "unilateral_modification"),
        ("This agreement shall automatically renew for one year.", "auto_renewal"),
        ("The Employee shall not compete with the Company for two years.", "non_compete"),
        ("The Contractor agrees not to solicit employees of the Company.", "non_solicit"),
        ("The Supplier shall be the exclusive supplier of all goods.", "exclusivity"),
        ("The Contractor assigns to the Company all right, title and interest in the work.", "ip_assignment"),
        ("The deliverable shall be a work made for hire.", "ip_assignment"),
        ("Licensee grants a perpetual, irrevocable licence to use the data.", "broad_license"),
        ("Disputes shall be settled by binding arbitration.", "arbitration"),
        ("The user waives the right to a jury trial.", "rights_waiver"),
        ("The parties shall keep all Confidential Information secret in perpetuity.", "perpetual_confidentiality"),
        ("A penalty of 10% applies to late delivery.", "penalty_clauses"),
        ("Late payments carry interest of 3% per month.", "payment_terms"),
        ("All fees are non-refundable.", "payment_terms"),
        ('The software is provided "as is" and "as available".', "warranty_disclaimer"),
        ("The Vendor disclaims all warranties, express or implied.", "warranty_disclaimer"),
        ("The Vendor may assign this agreement without the Customer's consent.", "assignment_without_consent"),
        ("We may share your personal data with third-party partners.", "data_sharing"),
        ("The directors give a personal guarantee for the loan.", "personal_guarantee"),
        ("The courts of Delhi shall have exclusive jurisdiction.", "exclusive_jurisdiction"),
        ("The Company may decide this in its sole discretion.", "broad_discretion"),
    ],
)
def test_rule_triggers(text, rule_id):
    assert rule_id in hits(text)


def test_every_rule_is_covered_by_a_trigger_test():
    # Guards against adding a rule with no test: the parametrised cases above must cover all rule ids.
    covered = {
        "unlimited_liability", "broad_indemnity", "unilateral_termination", "unilateral_modification", "auto_renewal",
        "non_compete", "non_solicit", "exclusivity", "ip_assignment", "broad_license", "arbitration", "rights_waiver",
        "perpetual_confidentiality", "penalty_clauses", "payment_terms", "warranty_disclaimer",
        "assignment_without_consent", "data_sharing", "personal_guarantee", "exclusive_jurisdiction", "broad_discretion",
    }
    assert {r.id for r in RULES} == covered


def test_benign_text_has_no_findings():
    text = "The Supplier will deliver the goods within 30 days of the order and the Buyer will pay the invoice."
    assert hits(text) == {}


def test_penalty_of_perjury_is_not_flagged():
    assert "penalty_clauses" not in hits("The signatory declares under penalty of perjury that this is true.")


def test_severity_values():
    assert hits("The Company may terminate this agreement at any time without cause.")["unilateral_termination"].severity == "high"
    assert hits("The Client shall have unlimited liability.")["unlimited_liability"].severity == "critical"


def test_mitigating_language_lowers_severity_by_one_level():
    termination = hits("Either party may terminate this agreement at any time on thirty (30) days' written notice.")
    finding = termination["unilateral_termination"]
    assert finding.severity == "medium" and finding.mitigated

    renewal = hits("This agreement shall automatically renew annually unless either party gives notice of non-renewal.")
    assert renewal["auto_renewal"].severity == "low" and renewal["auto_renewal"].mitigated

    indemnity = hits("Each party shall indemnify the other against all claims and losses arising from its breach.")
    assert indemnity["broad_indemnity"].severity == "medium"


def test_broad_discretion_is_suppressed_when_a_stronger_finding_exists():
    found = hits("The Provider may terminate this agreement at any time at its sole discretion.")
    assert "unilateral_termination" in found
    assert "broad_discretion" not in found


def test_perpetual_confidentiality_requires_confidentiality_context():
    assert "perpetual_confidentiality" not in hits("These obligations continue indefinitely after the sale closes.")
    assert "perpetual_confidentiality" in hits(
        "Each party shall keep the other's Confidential Information secret. These obligations continue indefinitely."
    )


def test_excerpt_is_just_the_matching_sentence():
    text = (
        "The parties are friendly. The Provider may terminate this agreement at any time for any reason. "
        "Fees are due monthly."
    )
    finding = hits(text)["unilateral_termination"]
    assert finding.excerpt == "The Provider may terminate this agreement at any time for any reason."


def test_long_excerpt_is_trimmed_but_still_contains_the_match():
    filler = "word " * 200
    text = f"{filler}The Company may terminate this agreement at any time {filler}"
    excerpt = sentence_around(text, text.index("may terminate"), text.index("at any time") + 11)
    assert len(excerpt) <= 330
    assert "may terminate" in excerpt


def test_findings_are_sorted_most_severe_first():
    text = "The Client shall have unlimited liability. All fees are non-refundable. The Company may decide in its sole discretion."
    severities = [f.severity for f in analyze_clauses([Clause(1, "1", "", text)])]
    order = ["critical", "high", "medium", "low"]
    assert severities == sorted(severities, key=order.index)


# ------------------------------------------------------------------ missing protections


def test_missing_checks_skipped_for_short_text():
    assert find_missing("A short note.", word_count=10) == []


def test_missing_checks_flag_absent_protections():
    text = "The parties agree to cooperate. " * 40
    ids = {f.rule_id for f in find_missing(text, len(text.split()))}
    assert ids == {c.id for c in MISSING_CHECKS}
    assert all(f.clause_index is None for f in find_missing(text, len(text.split())))


def test_missing_checks_pass_when_protections_present():
    text = (
        "The parties agree to cooperate. " * 40
        + "This agreement is governed by the laws of India. Either party may terminate on notice. "
        "Liability shall not exceed the fees paid. Disputes go to the courts. Neither party is liable for "
        "force majeure events. All information is confidential."
    )
    assert find_missing(text, len(text.split())) == []


# ------------------------------------------------------------------ scoring


def test_score_empty_is_zero_and_low():
    assert score_findings([]) == (0, "Low")


def test_score_increases_with_more_findings_and_stays_bounded():
    scores = [score_findings([make_finding("medium")] * n)[0] for n in (0, 1, 3, 8, 30, 200)]
    assert scores == sorted(scores)
    assert scores[-1] <= 100


def test_score_levels():
    assert score_findings([make_finding("critical")])[1] == "Moderate"
    assert score_findings([make_finding("medium")] * 20)[1] == "Critical"
    assert score_findings([make_finding("low")])[1] == "Low"


def test_severity_weighting():
    assert score_findings([make_finding("high")])[0] > score_findings([make_finding("medium")])[0]
    assert score_findings([make_finding("critical")])[0] > score_findings([make_finding("high")])[0]
