import pytest
from fastapi.testclient import TestClient

from legal_analyzer import api

client = TestClient(api.app)


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200 and response.json()["status"] == "ok"


def test_index_page_is_served():
    response = client.get("/")
    assert response.status_code == 200
    assert "Legal Document Analyzer" in response.text


def test_rules_endpoint_lists_the_catalogue():
    body = client.get("/api/rules").json()
    assert len(body["rules"]) >= 20
    assert len(body["missing_protection_checks"]) >= 5
    assert {"id", "title", "category", "severity", "why"} <= set(body["rules"][0])


def test_sample_endpoint(sample_text):
    response = client.get("/api/sample")
    assert response.status_code == 200
    assert response.text == sample_text


def test_analyze_pasted_text(sample_text):
    response = client.post("/api/analyze/text", json={"text": sample_text})
    assert response.status_code == 200
    body = response.json()
    assert body["risk_level"] == "Critical"
    assert body["filename"] == "pasted-text.txt"
    assert body["findings"] and body["clauses"] and body["summary"]


def test_markdown_format(sample_text):
    response = client.post("/api/analyze/text?format=md", json={"text": sample_text})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/markdown")
    assert response.text.startswith("# Legal document analysis")
    assert "## Risk findings" in response.text


def test_invalid_format_is_rejected(sample_text):
    assert client.post("/api/analyze/text?format=xml", json={"text": sample_text}).status_code == 422


def test_pasted_text_validation():
    assert client.post("/api/analyze/text", json={"text": "short"}).status_code == 422
    assert client.post("/api/analyze/text", json={}).status_code == 422


def test_upload_txt(sample_text):
    response = client.post("/api/analyze", files={"file": ("contract.txt", sample_text.encode(), "text/plain")})
    assert response.status_code == 200
    assert response.json()["filename"] == "contract.txt"


def test_upload_docx(make_docx):
    data = make_docx(["1. Termination", "The Company may terminate this agreement at any time without cause."])
    response = client.post("/api/analyze", files={"file": ("c.docx", data, "application/octet-stream")})
    assert response.status_code == 200
    assert "unilateral_termination" in {f["rule_id"] for f in response.json()["findings"]}


def test_upload_pdf(make_pdf):
    data = make_pdf("The Company may terminate this agreement at any time without cause")
    response = client.post("/api/analyze", files={"file": ("c.pdf", data, "application/pdf")})
    assert response.status_code == 200
    assert "unilateral_termination" in {f["rule_id"] for f in response.json()["findings"]}


def test_upload_rejects_unsupported_type():
    response = client.post("/api/analyze", files={"file": ("virus.exe", b"MZ" * 20, "application/octet-stream")})
    assert response.status_code == 415


def test_upload_rejects_oversized_file(monkeypatch, sample_text):
    monkeypatch.setattr(api, "MAX_UPLOAD_BYTES", 100)
    response = client.post("/api/analyze", files={"file": ("big.txt", sample_text.encode(), "text/plain")})
    assert response.status_code == 413


def test_upload_rejects_empty_and_unreadable_files():
    empty = client.post("/api/analyze", files={"file": ("a.txt", b"", "text/plain")})
    assert empty.status_code == 422 and "empty" in empty.json()["detail"]
    corrupt = client.post("/api/analyze", files={"file": ("a.pdf", b"not a pdf", "application/pdf")})
    assert corrupt.status_code == 422


def test_upload_filename_path_is_stripped(sample_text):
    response = client.post("/api/analyze", files={"file": ("../../etc/passwd.txt", sample_text.encode(), "text/plain")})
    assert response.status_code == 200
    assert response.json()["filename"] == "passwd.txt"


def test_missing_file_field():
    assert client.post("/api/analyze").status_code == 422
