"""Shared test setup: no test may write to the real call log (logs/llm_calls.jsonl)."""
import pytest

from rag import llm


@pytest.fixture(autouse=True)
def _private_llm_log(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "LOG_FILE", tmp_path / "llm_calls.jsonl")
    monkeypatch.delenv("WASL_LLM_LOG", raising=False)
