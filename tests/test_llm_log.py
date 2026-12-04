"""The AI call log: what is written, what is never written, and that logging cannot break an answer."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from rag import llm
from scripts import summarise_llm_log as summ
from tests.test_llm import CFG, FakeTransport, gemini_reply

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def _cache(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setenv("LLM_PRICE_IN_PER_M", "0.30")
    monkeypatch.setenv("LLM_PRICE_OUT_PER_M", "2.50")


def lines():
    return [json.loads(x) for x in llm.LOG_FILE.read_text(encoding="utf-8").splitlines()]


def ok_reply():
    body = {"candidates": [{"content": {"parts": [{"text": '{"ok": true}'}]}, "finishReason": "STOP"}],
            "usageMetadata": {"promptTokenCount": 1000, "totalTokenCount": 1100}}
    return 200, json.dumps(body)


def test_a_live_call_is_logged_with_model_prompt_version_tokens_and_cost():
    llm.generate_json("SYSTEM TEXT", "the user's secret question", config=CFG, transport=FakeTransport(ok_reply()),
                      purpose="assistant")
    (e,) = lines()
    assert e["status"] == "ok" and e["purpose"] == "assistant" and e["model"] == "test-model"
    assert e["prompt_version"] == llm.prompt_version("SYSTEM TEXT") and len(e["prompt_version"]) == 10
    assert (e["tokens_in"], e["tokens_out"], e["cached"], e["attempts"]) == (1000, 100, False, 1)
    assert e["cost_usd"] == pytest.approx(1000 * 0.30 / 1e6 + 100 * 2.50 / 1e6)
    assert e["latency_s"] >= 0 and e["ts"].endswith("+00:00")


def test_the_log_never_holds_the_prompt_the_answer_or_the_key():
    llm.generate_json("SYSTEM TEXT", "the user's secret question", config=CFG, transport=FakeTransport(ok_reply()))
    raw = llm.LOG_FILE.read_text(encoding="utf-8")
    for forbidden in ("SYSTEM TEXT", "secret question", '"ok": true', CFG.api_key):
        assert forbidden not in raw


def test_a_cache_hit_is_logged_as_cached_and_free():
    t = FakeTransport(ok_reply())
    llm.generate_json("S", "U", config=CFG, transport=t)
    llm.generate_json("S", "U", config=CFG, transport=t)
    first, second = lines()
    assert not first["cached"] and second["cached"] and second["cost_usd"] == 0.0 and len(t.calls) == 1
    assert second["tokens_in"] == 1000 and second["first_latency_s"] is not None


def test_retries_and_errors_are_logged_without_the_key():
    t = FakeTransport((503, "busy"), (503, "busy"), (503, "busy"))
    with pytest.raises(llm.LLMError):
        llm.generate_json("S", "U", config=CFG, transport=t, sleep=lambda s: None, purpose="tutor")
    (e,) = lines()
    assert e["status"] == "error" and e["attempts"] == 3 and e["purpose"] == "tutor"
    assert "503" in e["error"] and CFG.api_key not in e["error"] and e["cost_usd"] == 0.0


def test_a_retry_that_succeeds_logs_two_attempts():
    llm.generate_json("S", "U", config=CFG, transport=FakeTransport((429, "slow"), ok_reply()),
                      sleep=lambda s: None)
    assert lines()[0]["attempts"] == 2 and lines()[0]["status"] == "ok"


def test_cost_is_null_without_prices(monkeypatch):
    monkeypatch.delenv("LLM_PRICE_IN_PER_M")
    llm.generate_json("S", "U", config=CFG, transport=FakeTransport(ok_reply()))
    assert lines()[0]["cost_usd"] is None


def test_logging_can_be_switched_off(monkeypatch):
    monkeypatch.setenv("WASL_LLM_LOG", "off")
    llm.generate_json("S", "U", config=CFG, transport=FakeTransport(ok_reply()))
    assert not llm.LOG_FILE.exists()


def test_a_log_that_cannot_be_written_does_not_break_the_call(monkeypatch, tmp_path):
    monkeypatch.setattr(llm, "LOG_FILE", tmp_path / "file.txt" / "nested" / "log.jsonl")
    (tmp_path / "file.txt").write_text("x")            # a file where a folder is needed
    assert llm.generate_json("S", "U", config=CFG, transport=FakeTransport(ok_reply())) == '{"ok": true}'


def test_the_real_callers_name_themselves():
    from backend import quiz
    from rag.pipeline import answer
    from rag.quiz_feedback import feedback as quiz_feedback
    from rag.retrieve import TfidfRetriever
    from rag.tutor import lesson as root_lesson
    junk = FakeTransport(gemini_reply({"refuse": False, "answer": "x", "claims": []}))
    answer("Where does the root khalaqa appear?", retriever=TfidfRetriever(), use_llm=True, llm_config=CFG,
           llm_transport=junk)
    root_lesson("خلق", use_llm=True, llm_config=CFG, llm_transport=FakeTransport(gemini_reply({"title": "x"})))
    q = quiz.build_quiz("easy", 1)
    q = (q["questions"] if isinstance(q, dict) else q)[0]
    wrong = next(o["id"] for o in q["options"] if o["id"] != q["answer"])
    quiz_feedback(q, wrong, use_llm=True, llm_config=CFG, llm_transport=FakeTransport(gemini_reply({"x": 1})))
    assert {e["purpose"] for e in lines()} == {"assistant", "tutor", "quiz_feedback"}


def test_summary_numbers():
    rows = [
        {"ts": "2026-12-05T10:00:00+00:00", "purpose": "assistant", "status": "ok", "cached": False, "attempts": 1,
         "latency_s": 1.0, "tokens_in": 1000, "tokens_out": 100, "cost_usd": 0.0005, "model": "m", "prompt_version": "a"},
        {"ts": "2026-12-05T10:01:00+00:00", "purpose": "assistant", "status": "ok", "cached": False, "attempts": 2,
         "latency_s": 9.0, "tokens_in": 1000, "tokens_out": 300, "cost_usd": 0.001, "model": "m", "prompt_version": "a"},
        {"ts": "2026-12-05T10:02:00+00:00", "purpose": "assistant", "status": "ok", "cached": True, "attempts": 0,
         "latency_s": 0.0, "tokens_in": 1000, "tokens_out": 100, "cost_usd": 0.0, "model": "m", "prompt_version": "a"},
        {"ts": "2026-12-05T10:03:00+00:00", "purpose": "tutor", "status": "error", "cached": False, "attempts": 3,
         "latency_s": 12.0, "tokens_in": 0, "tokens_out": 0, "cost_usd": 0.0, "model": "m", "prompt_version": "b",
         "error": "HTTP 503"},
    ]
    s = summ.summarise(rows)
    a = s["by_purpose"]["assistant"]
    assert (a["calls"], a["live"], a["cached"], a["retried"], a["errors"]) == (3, 2, 1, 1, 0)
    assert a["p50_s"] == pytest.approx(5.0) and a["tokens_in"] == 2000 and a["cost_usd"] == pytest.approx(0.0015)
    assert s["by_purpose"]["tutor"]["errors"] == 1 and s["total"]["calls"] == 4


def test_the_summary_script_runs_and_skips_a_broken_line(tmp_path):
    f = tmp_path / "log.jsonl"
    f.write_text('{"ts":"2026-12-05T10:00:00+00:00","purpose":"assistant","status":"ok","cached":false,'
                 '"attempts":1,"latency_s":1.5,"tokens_in":10,"tokens_out":5,"cost_usd":null,"model":"m",'
                 '"prompt_version":"a"}\n{"ts": half a line', encoding="utf-8")
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "summarise_llm_log.py"), "--file", str(f)],
                         capture_output=True, text=True, env={**os.environ, "PYTHONUTF8": "1"})
    assert out.returncode == 0 and "1 calls (1 live, 0 from cache)" in out.stdout and "assistant" in out.stdout
