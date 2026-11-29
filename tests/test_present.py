"""The on-screen layout: a short headline, evidence per word form, the gloss note last."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag import pipeline, present  # noqa: E402


def test_database_answer_has_one_section_per_root_and_a_form_per_word_form():
    view = pipeline.answer("How many times does the root q-w-l appear in this Surah")["view"]
    assert view["headline"].startswith("The root قول") and "12 times" in view["headline"]
    (sec,) = view["sections"]
    assert sec["summary"] == "12 times in 2 word forms"
    forms = {f["arabic"]: f for f in sec["forms"]}
    assert sum(f["count"] for f in forms.values()) == 12
    big = max(sec["forms"], key=lambda f: f["count"])
    assert big["count"] == 11 and len(big["ayahs"]) == 10    # two of the 11 are both in ayah 9
    assert all(a["translation"] for a in big["ayahs"])
    assert view["note"] is None                              # the gloss note belongs to "meaning" answers


def test_meaning_answer_carries_the_note_for_the_bottom():
    view = pipeline.answer("what does sab'a mean")["view"]
    assert "word-by-word glosses" in view["note"]


def test_headline_does_not_repeat_the_evidence_block():
    res = pipeline.answer("how many times does the root خلق appear")
    assert "Evidence:" not in res["view"]["headline"]
    assert "[67:" not in res["view"]["headline"]


def test_refusals_have_no_view():
    assert pipeline.answer("Is it haram to disbelieve?")["view"] is None


def test_tidy_fixes_occurrence_s():
    assert present.tidy("The root appears 12 occurrence(s).") == "The root appears 12 occurrences."
    assert present.tidy("It has 1 occurrence(s).") == "It has 1 occurrence."


def test_llm_answer_shows_only_its_cited_verses_for_a_meaning_search():
    res = {"intent": "semantic", "refused": False, "generated_by": "llm", "citations": [7],
           "answer": "The surah describes a dreadful inhaling [67:7].\n\nEvidence:\nNo root was named...",
           "evidence": [{"ayah": 6, "translation": "six"}, {"ayah": 7, "translation": "seven"}]}
    view = present.build_view(res)
    assert view["headline"] == "The surah describes a dreadful inhaling [67:7]."
    assert [v["ayah"] for v in view["verses"]] == [7]


def test_llm_headline_replaces_the_database_sentence_for_root_answers():
    res = pipeline.answer("how many times does the root خلق appear")
    res = {**res, "generated_by": "llm", "answer": "It occurs 4 occurrence(s).\n\nEvidence:\n" + res["answer"]}
    view = present.build_view(res)
    assert view["headline"] == "It occurs 4 occurrences."
    assert view["sections"]                                  # the database evidence is still shown
