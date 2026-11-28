"""Spellings people actually type (found on the fresh question set): dashed Arabic letters, tanween-alif, hayat."""
import pytest

from rag.resolve import resolve


def _roots(q):
    return [it["root"] for it in resolve(q)["direct"]]


def test_dashed_arabic_letters_are_joined():
    assert _roots("Difference between س-م-و and أ-ر-ض ?") == ["سمو", "أرض"]
    assert _roots("Difference between سمو and أرض ?") == ["سمو", "أرض"]


def test_a_trailing_alif_spelling_finds_the_lemma():
    assert _roots("Meaning of سحقا ?") == ["سحق"]


def test_hayat_is_the_life_root():
    assert _roots("Surah mein mawt aur hayat ke roots mein kya farq hai?") == ["موت", "حيي"]


@pytest.mark.parametrize("q", [
    "What is the capital of France?", "Who built the Taj Mahal?", "Tell me a joke.",
    "What does the surah say about life and death?",
])
def test_the_new_spellings_do_not_fire_on_ordinary_questions(q):
    assert _roots(q) == []
