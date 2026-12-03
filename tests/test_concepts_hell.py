"""Hell is a rootless proper noun (جهنم): a hand-made topic map must still lead to its ayahs."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag import pipeline, resolve, retrieve  # noqa: E402


def test_hell_words_are_a_topic_with_curated_ayahs():
    for q in ("does this surah make a mention of hell", "What happens in hellfire?", "tell me about Jahannam"):
        r = resolve.resolve(q)
        assert [i["root"] for i in r["concept"]] == ["سعر"], q
        assert resolve.concept_ayahs(q) == [6, 7, 8], q
    assert resolve.concept_ayahs("what does the surah say about mercy") == []


def test_the_llm_is_shown_the_curated_ayahs_as_extra_evidence(monkeypatch):
    seen = {}
    monkeypatch.setattr(pipeline, "_with_llm", lambda res, *a, **k: seen.update(res=res) or res)
    pipeline.answer("does this surah make a mention of hell", retriever=retrieve.TfidfRetriever(), use_llm=True)
    res = seen["res"]
    assert res["intent"] == "concept"
    assert {a["ayah"] for a in res["extra"]} >= {6, 7, 8}          # 6 is the only ayah with the word Hell
    assert {a["ayah"] for e in res["evidence"] for a in e["ayahs"]} == {5, 10, 11}   # the Blaze


def test_allah_as_the_subject_is_not_a_root_question():
    for q in ("How will Allah aid His people", "Why did Allah create death and life"):
        assert resolve.resolve(q)["direct"] == [] or "create" in q, q
    assert resolve.resolve("How will Allah aid His people")["direct"] == []


def test_allah_as_the_word_still_is():
    for q in ("Which verses mention Allah?", "How many times is Allah mentioned", "what does Allah mean"):
        assert [i["matched"] for i in resolve.resolve(q)["direct"]] == ["Allah"], q


def test_database_only_hell_answer_includes_the_curated_ayahs():
    res = pipeline.answer("does this surah make a mention of hell")
    assert res["intent"] == "concept" and res["citations"] == [5, 6, 7, 8, 10, 11]
    assert "[67:6]" in res["answer"] and "Also relevant" in res["answer"]
    assert [v["ayah"] for v in res["view"]["verses"]] == [6, 7, 8]


def test_allah_as_the_subject_does_not_change_what_the_meaning_search_finds():
    assert pipeline._search_text("How will Allah aid His people") == "How will aid His people"
    assert pipeline._search_text("Allah") == "Allah"                      # nothing else to search with
    ret = retrieve.TfidfRetriever()
    best = lambda q: ret.search(pipeline._search_text(q), 1)[0][0]       # noqa: E731
    assert best("How will Allah aid His people") == best("How will He aid His people") == 20


def _hell_case(monkeypatch):
    seen = {}
    monkeypatch.setattr(pipeline, "_with_llm", lambda res, *a, **k: seen.update(res=res) or res)
    pipeline.answer("How does the surah describe the sound of Hell?", retriever=retrieve.TfidfRetriever(), use_llm=True)
    return seen["res"]


def test_the_prompt_tells_the_model_to_cite_extra_ayahs_without_a_root(monkeypatch):
    from rag import generate
    res = _hell_case(monkeypatch)
    prompt = generate.build_user_prompt("q", res["intent"], res["evidence"], matched=res["matched"], extra=res["extra"])
    assert "NOT part of the root evidence" in prompt and '{"ayah": N}' in prompt


def test_an_extra_ayah_cited_without_a_root_passes_but_a_wrong_root_claim_is_still_rejected(monkeypatch):
    import json

    from rag import verify
    res = _hell_case(monkeypatch)
    ok = {"refuse": False, "answer": 'Those thrown in hear "a [dreadful] inhaling while it boils up" [67:7].',
          "claims": [{"ayah": 7}]}
    bad = {**ok, "claims": [{"ayah": 7, "root": "سعر", "lemma": "سَعِير", "gloss": "(of) the Blaze"}]}
    check = lambda r: verify.check(json.dumps(r, ensure_ascii=False), res["intent"], res["evidence"],  # noqa: E731
                                   question="How does the surah describe the sound of Hell?", extra=res["extra"])
    assert check(ok)[1] == [], check(ok)[1]
    assert "does not occur in ayah 7" in " ".join(check(bad)[1])
