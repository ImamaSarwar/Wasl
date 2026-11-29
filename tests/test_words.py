"""Words exactly as written in an ayah (Arabic or the printed transliteration) must resolve."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag import pipeline, words  # noqa: E402


def _root(q):
    r = words.find(q)
    return r and r["kind"] == "root" and r["root"]


def test_transliterated_words_resolve_to_their_root():
    assert _root("what does sab'a mean") == "سبع"
    assert _root("what does bimaaa mean") == "موه"          # the start of bimaaa'im
    assert _root("what does ansha-a mean") == "نشأ"         # the start of ansha-akum
    assert _root("how many times Qul appear in this Surah") == "قول"


def test_arabic_word_with_suffix_resolves():
    assert _root("what does أنشأكم mean") == "نشأ"
    assert _root("what does بِمَاءٍ mean") == "موه"


def test_rootless_word_is_a_word_answer():
    for q in ("What does Allazee mean", "what does الذي mean", 'what does "fee" mean'):
        r = words.find(q)
        assert r and r["kind"] == "word", q


def test_pipeline_answers_a_rootless_word_from_the_database():
    res = pipeline.answer("What does Allazee mean")
    assert res["intent"] == "word" and not res["refused"]
    assert "no root" in res["answer"] and res["citations"] == [2, 3]
    assert res["view"]["verses"] and res["view"]["note"]


def test_pipeline_routes_a_surface_word_to_the_root():
    res = pipeline.answer("what does أنشأكم mean")
    assert res["intent"] == "meaning" and res["roots"] == ["نشأ"]
    assert res["matched"][0]["via"] == "arabic"


def test_unknown_root_and_plain_english_are_not_matched():
    assert words.find("how many times k-w-l appear in this Surah") is None
    assert words.find("Which verses talk about mercy and seeing?") is None
    assert words.find("what does man mean") is None        # English "man", not مَن
    assert words.find("what does al-mulk mean") is None    # the surah's own name


def test_a_latin_word_needs_a_word_question_or_quotes():
    assert words.find("tell me about sab'a") is None
    assert words.find('tell me about "sab\'a"') is not None
