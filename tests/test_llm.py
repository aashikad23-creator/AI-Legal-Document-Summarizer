"""The optional LLM step is tested with a fake `anthropic` module, so no network or key is needed."""
import sys
from types import SimpleNamespace

import pytest

from legal_analyzer import analyze_text, llm


class FakeMessages:
    def __init__(self, behaviour):
        self.behaviour = behaviour
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if isinstance(self.behaviour, Exception):
            raise self.behaviour
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=self.behaviour)])


def install_fake_anthropic(monkeypatch, behaviour):
    messages = FakeMessages(behaviour)
    module = SimpleNamespace(Anthropic=lambda: SimpleNamespace(messages=messages))
    monkeypatch.setitem(sys.modules, "anthropic", module)
    return messages


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    monkeypatch.delenv("ENABLE_LLM", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("LEGAL_ANALYZER_LLM_MODEL", raising=False)


def test_disabled_by_default(sample_text):
    assert llm.llm_enabled() is False
    assert analyze_text(sample_text, use_llm=True).executive_summary is None


def test_needs_both_flag_and_key(monkeypatch):
    monkeypatch.setenv("ENABLE_LLM", "1")
    assert llm.llm_enabled() is False
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    assert llm.llm_enabled() is True


def test_happy_path_and_what_is_sent(monkeypatch, sample_text):
    monkeypatch.setenv("ENABLE_LLM", "1")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    messages = install_fake_anthropic(monkeypatch, "  A services contract with several one-sided terms.  ")

    result = analyze_text(sample_text, use_llm=True)

    assert result.executive_summary == "A services contract with several one-sided terms."
    sent = messages.calls[0]["messages"][0]["content"]
    assert "Key sentences" in sent and "Flagged clauses" in sent
    assert "Schedule A" not in sent, "only extracted sentences and findings should be sent, not the whole document"
    assert len(sent) < len(sample_text)


def test_model_can_be_overridden(monkeypatch, sample_text):
    monkeypatch.setenv("ENABLE_LLM", "1")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setenv("LEGAL_ANALYZER_LLM_MODEL", "my-model")
    messages = install_fake_anthropic(monkeypatch, "ok")
    analyze_text(sample_text, use_llm=True)
    assert messages.calls[0]["model"] == "my-model"


def test_api_failure_falls_back_to_offline_result(monkeypatch, sample_text):
    monkeypatch.setenv("ENABLE_LLM", "1")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    install_fake_anthropic(monkeypatch, RuntimeError("rate limited"))

    result = analyze_text(sample_text, use_llm=True)

    assert result.executive_summary is None
    assert result.risk_score >= 70  # the rest of the analysis is unaffected


def test_missing_anthropic_package_falls_back(monkeypatch, sample_text):
    monkeypatch.setenv("ENABLE_LLM", "1")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setitem(sys.modules, "anthropic", None)  # makes `import anthropic` raise ImportError
    assert analyze_text(sample_text, use_llm=True).executive_summary is None
