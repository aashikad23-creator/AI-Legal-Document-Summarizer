import json
from pathlib import Path

from legal_analyzer.cli import main

SAMPLE = Path(__file__).resolve().parent.parent / "samples" / "sample_contract.txt"


def test_text_report(capsys):
    assert main(["analyze", str(SAMPLE)]) == 0
    out = capsys.readouterr().out
    assert "Risk score" in out and "Critical" in out
    assert "Unlimited liability" in out


def test_json_report_is_valid(capsys):
    assert main(["analyze", str(SAMPLE), "--format", "json"]) == 0
    body = json.loads(capsys.readouterr().out)
    assert body["clause_count"] == 16


def test_markdown_report_written_to_file(tmp_path, capsys):
    target = tmp_path / "report.md"
    assert main(["analyze", str(SAMPLE), "-f", "md", "-o", str(target)]) == 0
    assert target.read_text(encoding="utf-8").startswith("# Legal document analysis")
    assert "Report written" in capsys.readouterr().out


def test_fail_above_threshold_sets_exit_code(capsys):
    assert main(["analyze", str(SAMPLE), "--fail-above", "50"]) == 3
    assert main(["analyze", str(SAMPLE), "--fail-above", "99"]) == 0


def test_missing_file_exit_code(capsys):
    assert main(["analyze", "does-not-exist.pdf"]) == 2
    assert "cannot read" in capsys.readouterr().err


def test_unsupported_file_exit_code(tmp_path, capsys):
    bad = tmp_path / "notes.exe"
    bad.write_bytes(b"not a document at all, really")
    assert main(["analyze", str(bad)]) == 1
    assert "Unsupported file type" in capsys.readouterr().err
