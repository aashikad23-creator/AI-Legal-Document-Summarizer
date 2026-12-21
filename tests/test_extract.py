import pytest

from legal_analyzer.extract import ExtractionError, extract_text, normalize_text


def test_normalize_text_collapses_whitespace_and_keeps_paragraphs():
    raw = "Line  one here \r\n\r\n\r\n\r\nSecond\t\tpara   \n"
    assert normalize_text(raw) == "Line one here\n\nSecond para"


def test_plain_text_utf8():
    assert "Fees are due monthly." in extract_text("Fees are due monthly. Thank you.".encode("utf-8"), "a.txt")


def test_plain_text_falls_back_to_cp1252():
    data = "The café agreement is binding on both parties.".encode("cp1252")
    assert "café" in extract_text(data, "a.txt")


def test_docx_paragraphs_and_tables_stay_in_order(make_docx):
    data = make_docx(
        ["1. Fees", "The client pays the amounts in the table below."],
        table_rows=[["Item", "Price"], ["Licence", "INR 5,000"]],
    )
    text = extract_text(data, "contract.docx")
    assert "The client pays the amounts in the table below." in text
    assert "Licence | INR 5,000" in text
    assert text.index("1. Fees") < text.index("Licence | INR 5,000")


def test_pdf_text_is_extracted(make_pdf):
    text = extract_text(make_pdf("Either party may terminate this agreement on notice"), "contract.pdf")
    assert "terminate this agreement" in text


def test_corrupt_pdf_raises_extraction_error():
    with pytest.raises(ExtractionError):
        extract_text(b"%PDF-1.4 this is not really a pdf at all, just some bytes", "bad.pdf")


def test_unsupported_extension():
    with pytest.raises(ExtractionError, match="Unsupported file type"):
        extract_text(b"hello world, this is long enough", "malware.exe")


def test_empty_file():
    with pytest.raises(ExtractionError, match="empty"):
        extract_text(b"", "a.txt")


def test_whitespace_only_text_is_rejected():
    with pytest.raises(ExtractionError, match="No readable text"):
        extract_text(b"    \n\n   ", "a.txt")
