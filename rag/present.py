"""
How an answer is laid out on screen. Pure formatting: it only rearranges facts that are already in the
evidence (counts, forms, ayah text come from the database) and never adds a claim.

build_view(res) -> None for refusals, otherwise
    {
      "headline": one short paragraph (the AI's wording, or a database sentence),
      "sections": [ {"title": "خلق (khlq)", "summary": "4 times in 2 word forms",
                     "forms": [ {"arabic": "خَلَقَ", "meaning": '"created"', "count": 3,
                                 "ayahs": [{"ayah": 2, "translation": "..."}, ...]} ] } ],
      "verses": [ {"ayah": 7, "translation": "..."} ],      # meaning search / rootless word: the ayahs
      "note": "(Meanings are the word-by-word glosses ...)"  # small print, shown last
    }
The plain-text `answer` field is left alone: the evaluation scripts and tests read it.
"""
import re

from .resolve import ALIASES

EVIDENCE_MARK = "\n\nEvidence:\n"
MEANING_NOTE = ("Meanings are the word-by-word glosses from the dataset: they show how each form is "
                "rendered in this surah, not a dictionary definition.")


def times(n):
    return "once" if n == 1 else f"{n} times"


def _label(root):
    lat = ALIASES.get(root, {}).get("latin")
    return f"{root} ({lat})" if lat else root


def tidy(text):
    """Fix the 'N occurrence(s)' wording small models like to write. Only spelling, never a fact."""
    def fix(m):
        n = int(m.group(1))
        return f"{n} {m.group(2)}" + ("" if n == 1 else "s")
    return re.sub(r"\b(\d+) (occurrence|time|form|ayah|verse)\(s\)", fix, text)


def _section(ev):
    by = {a["ayah"]: a["translation"] for a in ev["ayahs"]}
    forms = []
    for f in ev["forms"]:
        words = [w for w in dict.fromkeys(f.get("words") or [])]
        forms.append({"arabic": f["lemma"], "meaning": ", ".join(f'"{g}"' for g in (f.get("glosses") or [])[:3]),
                      "count": f["count"], "words": words[:4],
                      "ayahs": [{"ayah": n, "translation": by.get(n, "")} for n in f["ayahs"]]})
    k = len(ev["forms"])
    return {"title": _label(ev["root"]), "summary": f"{times(ev['total'])} in {k} word form{'s' if k != 1 else ''}",
            "forms": forms}


def _root_headline(ev):
    k = len(ev["forms"])
    return (f"The root {_label(ev['root'])} occurs {times(ev['total'])} in Surah Al-Mulk, "
            f"in {k} word form{'s' if k != 1 else ''}.")


def build_view(res):
    if not res or res.get("refused") or not res.get("answer"):
        return None
    intent, evs = res.get("intent"), res.get("evidence") or []
    llm = res.get("generated_by") == "llm"
    head = res["answer"].split(EVIDENCE_MARK, 1)[0].strip() if llm else ""
    view = {"headline": "", "sections": [], "verses": [], "note": None}

    if intent in ("single_root", "meaning", "concept", "compare") and evs and "forms" in evs[0]:
        view["sections"] = [_section(e) for e in evs]
        if not head:
            head = " ".join(_root_headline(e) for e in evs)
            if intent == "compare":
                shared = (res.get("extra") or {}).get("shared_ayahs", [])
                head += (f" They appear together in ayah{'s' if len(shared) != 1 else ''} "
                         f"{', '.join(map(str, shared))}." if shared else " They never appear in the same ayah.")
        view["verses"] = [{"ayah": a["ayah"], "translation": a["translation"]} for a in res.get("curated") or []]
        if intent == "meaning":
            view["note"] = MEANING_NOTE
    elif intent == "word":
        ev = evs[0]
        view["verses"] = [{"ayah": a["ayah"], "translation": a["translation"]} for a in ev["ayahs"]]
        view["note"] = MEANING_NOTE
        head = head or res["answer"].split("\n\n", 1)[0]
    else:                                    # meaning search: the ayahs that were found
        cited = set(res.get("citations") or [])
        shown = [a for a in evs if "ayah" in a and (not llm or not cited or a["ayah"] in cited)]
        view["verses"] = [{"ayah": a["ayah"], "translation": a["translation"]} for a in shown]
        head = head or res["answer"].split("\n\n", 1)[0]
    view["headline"] = tidy(head)
    return view
