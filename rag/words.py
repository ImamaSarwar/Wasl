"""
Look a word up exactly as it is written in an ayah (Arabic, or the transliteration printed under the ayah).

rag/resolve.py only knows the lemmas listed in aliases.json. People type the words they see on screen:
أَنشَأَكُم, بِمَاء, "Allazee", "sab'a", "Qul". This module builds its own index from the database:

  * every word of the surah in Arabic (diacritics and a leading و/ف/ب/ل/ال removed);
  * every word's Latin spelling, taken from the ayah transliteration. The transliteration has exactly
    one token per Arabic word in all 30 ayahs, so token i belongs to word i (an ayah where the counts
    differ is skipped, never guessed).

find(question) returns None, or one of:
    {"kind": "root", "root": "نشا", "matched": "أنشأكم", "via": "word"}
    {"kind": "word", "words": [<word rows>], "matched": "الذي"}     # a word with no root (pronouns, particles)

Rules that keep it from hijacking ordinary questions:
  * a Latin word is only looked up when the question is about a word (mean / appear / how many times /
    word / form ...) or the word is in quotes, and never when it is a plain English word;
  * a spelling that points at two different roots is dropped, not guessed.
"""
import re
import unicodedata
from functools import lru_cache

from backend import queries

from .resolve import _ARABIC_TOKEN, _QUOTES, _SURAH_NAME, _WORD, _WORD_FOCUS, _norm_latin, _norm_lemma, strip_arabic

_PREFIX = re.compile(r"^(?:[وفبلك])?(?:ال)?")

# Plain English words that must never be read as a transliterated word. "man" is here because it is far more
# likely to be the English word than مَن ("who"); type it in Arabic script to ask about that one.
_ENGLISH = set("""
a an and are as at be but by can could did do does for from had has have how i if in into is it its me
my no not of on or our she so than that the their them then there these they this those to was we were
what when where which who why will with would you your he him his her us am been being also just
many much times time often word words form forms mean means meaning meanings appear appears appeared
occur occurs occurred count surah sura ayah ayat verse verses root roots say said quran man
""".split())


def _latin_keys(token):
    """Comparison keys for one transliteration token: wa-huwa -> wahuwa, Allazee -> allazi."""
    base = _norm_latin(token)
    plain = re.sub(r"['`^]", "", base)
    return {plain, _norm_lemma(token)} - {""}


@lru_cache(maxsize=1)
def _index():
    ayahs = {a["ayah"]: a for a in queries.get_ayahs()}
    rows = queries._rows("SELECT word_id, ayah, pos, arabic, root, lemma, pos_tag, grammar, gloss "
                         "FROM words ORDER BY ayah, pos")
    by_ayah = {}
    for r in rows:
        by_ayah.setdefault(r["ayah"], []).append(r)
    ar, lat = {}, {}
    for ayah, ws in by_ayah.items():
        toks = (ayahs[ayah].get("transliteration") or "").split()
        aligned = len(toks) == len(ws)
        for i, w in enumerate(ws):
            a = strip_arabic("".join(c for c in w["arabic"] if unicodedata.category(c)[0] in "LM"))
            ar.setdefault(a, []).append(w)
            if aligned:
                for k in _latin_keys(toks[i]):
                    if len(k) >= 3:
                        lat.setdefault(k, []).append(w)
    return ar, lat


def _verdict(hits, matched):
    """One answer from the words a spelling points at, or None if it is ambiguous."""
    if not hits:
        return None
    roots = {h["root"] for h in hits if h["root"]}
    if len(roots) == 1 and all(h["root"] for h in hits):
        return {"kind": "root", "root": next(iter(roots)), "matched": matched, "via": "word"}
    if not roots:
        # one Arabic spelling (e.g. الذي) - a word with no root. Keep it only if every hit is the same word.
        if len({strip_arabic(h["arabic"]) for h in hits}) == 1:
            return {"kind": "word", "words": sorted(hits, key=lambda h: (h["ayah"], h["pos"])), "matched": matched}
    return None


def _arabic(question):
    ar, _ = _index()
    for m in _ARABIC_TOKEN.finditer(question):
        tok = strip_arabic("".join(c for c in m.group() if unicodedata.category(c)[0] in "LM"))
        bare = _PREFIX.sub("", tok)
        for cand in (tok, bare, tok[:-1] if len(tok) >= 4 and tok.endswith("ا") else "",
                     bare[:-1] if len(bare) >= 4 and bare.endswith("ا") else ""):
            hit = _verdict(ar.get(cand), m.group()) if cand else None
            if hit:
                return hit
    return None


def _latin(question):
    _, lat = _index()
    about_a_word = bool(_WORD_FOCUS.search(question))
    for m in _WORD.finditer(question):
        w = m.group()
        quoted = (m.start() > 0 and question[m.start() - 1] in _QUOTES) or \
                 (m.end() < len(question) and question[m.end()] in _QUOTES)
        if not (about_a_word or quoted):
            continue
        plain = re.sub(r"['`^]", "", _norm_latin(w))
        if len(plain) < 3 or plain in _ENGLISH or w.lower() in _ENGLISH:
            continue
        for key in (plain, _norm_lemma(w)):
            hit = _verdict(lat.get(key), w)
            if hit:
                return hit
        if len(plain) >= 5:                      # typed the start of a longer word: bimaaa -> bimaaa'im
            near = [x for k, ws in lat.items() if k.startswith(plain) for x in ws]
            hit = _verdict(near, w)
            if hit:
                return hit
    return None


def find(question):
    """See the module docstring. The surah's own name ('Al-Mulk') is ignored, as in resolve()."""
    q = _SURAH_NAME.sub(lambda m: " " * len(m.group()), question)
    return _arabic(q) or _latin(q)


def word_evidence(words):
    """Facts about a rootless word, in the same shape the rest of the pipeline uses for ayahs."""
    by = {a["ayah"]: a for a in queries.get_ayahs()}
    first = words[0]
    glosses = []
    for w in words:
        g = (w["gloss"] or "").strip()
        if g and g.lower() not in [x.lower() for x in glosses]:
            glosses.append(g)
    ayahs = sorted({w["ayah"] for w in words})
    return {"arabic": first["arabic"], "glosses": glosses, "count": len(words), "ayah_numbers": ayahs,
            "kind": queries.describe(first["pos_tag"], first["grammar"]).get("kind", ""),
            "ayahs": [{"id": f"67:{n}", "ayah": n, "arabic": by[n]["arabic"], "translation": by[n]["translation"]}
                      for n in ayahs]}
