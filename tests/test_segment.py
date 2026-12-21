from legal_analyzer.segment import segment


def test_numbered_clauses_with_headings():
    text = (
        '1. Definitions\n"Services" means the work described below.\n\n'
        "2. Payment. The client shall pay within 30 days.\n\n"
        "3. Term\nThis agreement lasts one year."
    )
    clauses = segment(text)
    assert [c.label for c in clauses] == ["1", "2", "3"]
    assert clauses[0].heading == "Definitions"
    assert clauses[1].heading == "Payment"
    assert clauses[1].text.startswith("The client shall pay")
    assert [c.index for c in clauses] == [1, 2, 3]


def test_keyword_headings():
    text = "Section 1 Scope of work\nThe provider delivers the work.\nSection 2 Fees\nThe client pays monthly."
    clauses = segment(text)
    assert [c.label for c in clauses] == ["Section 1", "Section 2"]
    assert clauses[0].heading == "Scope of work"


def test_cross_references_and_numbers_are_not_headings():
    text = (
        "1. Fees\nThe client pays fees as set out in\nSection 5 of this agreement.\n"
        "30 days after notice the contract ends.\n\n"
        "2. Term\nOne year."
    )
    clauses = segment(text)
    assert len(clauses) == 2
    assert "Section 5 of this agreement" in clauses[0].text
    assert "30 days after notice" in clauses[0].text


def test_heading_only_lines_carry_to_next_clause():
    text = (
        '1. DEFINITIONS\n1.1 "Services" means cloud software provided.\n1.2 "Fees" means the amounts due.\n'
        "2. TERM\n2.1 This agreement lasts one year."
    )
    clauses = segment(text)
    assert [c.label for c in clauses] == ["1.1", "1.2", "2.1"]
    assert clauses[0].heading == "DEFINITIONS"
    assert clauses[2].heading == "TERM"


def test_preamble_is_kept():
    clauses = segment("This agreement is between A and B.\n\n1. Fees\nPay on time.")
    assert clauses[0].label == "Preamble"
    assert clauses[1].heading == "Fees"


def test_caps_headings_without_numbers():
    clauses = segment("SERVICES\nThe provider delivers the work.\n\nPAYMENT\nThe client pays monthly.")
    assert [c.heading for c in clauses] == ["Services", "Payment"]


def test_company_abbreviation_is_not_treated_as_heading():
    clauses = segment("1. Nimbus Cloud Services Pvt. Ltd. shall deliver the services on time.")
    assert clauses[0].heading == ""
    assert "Pvt. Ltd." in clauses[0].text


def test_paragraph_fallback_for_unnumbered_text():
    text = (
        "The supplier will deliver the goods in March.\n\n"
        "The buyer will pay on delivery of the goods.\n\n"
        "Either side can raise a complaint in writing."
    )
    clauses = segment(text)
    assert len(clauses) == 3
    assert clauses[0].label == "¶1"


def test_sentence_group_fallback_for_one_big_paragraph():
    text = " ".join(f"Sentence number {i} says something about the arrangement." for i in range(12))
    clauses = segment(text)
    assert len(clauses) == 3
