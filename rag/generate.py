"""
Grounded generation: the LLM writes the answer, but ONLY from the evidence we hand it.

The evidence (counts, forms, word meanings, ayah translations) comes from the database. The model is
asked for JSON with a short answer plus a list of `claims`, so rag/verify.py can check every claim
against the database instead of trusting prose.
"""
import json
import re

from . import llm
from .resolve import ALIASES

SYSTEM = """You answer questions about the vocabulary of Surah Al-Mulk (Quran 67) for a Quranic Arabic learning tool.

RULES
1. Use ONLY the EVIDENCE block in the user message. Never use outside knowledge about the Quran, tafsir, history, or Arabic grammar. If the evidence contains something relevant to the question (even only part of the answer), answer from it and say what it covers. Refuse only when the evidence contains nothing relevant, or the question asks for rulings, theology or tafsir.
2. Cite the ayah for every statement about how a word is used, written exactly like [67:3]. Only cite ayahs that appear in the evidence.
3. Describe a word's meaning only with the 'meaning' glosses or the ayah translations in the evidence. When you quote a gloss or a translation, copy it exactly, inside double quotes.
4. Never give rulings (halal/haram), theology, personal interpretation, or tafsir. If the question asks for them, refuse.
5. If you state a count, it must be exactly a number given in the evidence.
6. Be brief: at most 4 sentences. Plain English.
7. If the QUESTION TYPE is semantic, the evidence is the few ayahs closest in meaning to the question, found by search, and some of them may be unrelated. Answer from the ayahs that relate to the question and cite them. Refuse only when none of the listed ayahs relates to the question at all.
8. Always cite at least one ayah like [67:3] in the answer text.
9. Some questions also list "ALSO CLOSE IN MEANING" ayahs, found by search. Use them when they answer the question; ignore them when they do not.
10. Match by meaning, not by exact words. The question and the translation often use different words for the same thing: "God", "Allah" and the names used in the translation ("the Most Merciful", "the Exalted in Might") all refer to the One God; "the promised event" and "this promise" are the same thing. If an ayah in the evidence speaks to the topic of the question, answer from it, say what it states, and say plainly what it does not cover. Do not refuse just because the ayah does not answer every detail. This does not relax rule 4: still refuse rulings, theology and tafsir, such as what an event really is or why something happens beyond what the ayah says.

Reply with JSON only, in this shape:
{"refuse": false,
 "answer": "text with [67:N] citations",
 "claims": [{"ayah": 3, "root": "خلق", "lemma": "خَلْق", "gloss": "(the) creation"}]}
Each claim describes one word from the evidence: ayah, root and lemma exactly as listed there, and gloss exactly as listed (or null). For questions with no root in the evidence, claims may be [] .
To refuse, reply {"refuse": true, "answer": "", "claims": [], "reason": "one short sentence: what the evidence lacks"}.
If a MATCHED line says a word in the question was matched to a root, the evidence is about that root: use it."""


def _label(root):
    lat = ALIASES.get(root, {}).get("latin")
    return f"{root} ({lat})" if lat else root


def _extra_lines(extra):
    if not extra:
        return []
    return ["ALSO CLOSE IN MEANING TO THE QUESTION (found by search; some may be unrelated). These ayahs are NOT part "
            "of the root evidence above: if you cite one, its claim is just {\"ayah\": N}, with no root, lemma or gloss:"] + \
        [f"[67:{a['ayah']}] translation: {a['translation']}" for a in extra]


def format_evidence(intent, evidence, extra=None):
    """Plain-text evidence block. `evidence` = list of root evidences, or list of ayah dicts (semantic).
    `extra` = ayahs found by meaning search that go with a root-based answer (topic-word questions)."""
    if intent == "semantic":
        lines = ["AYAHS (closest in meaning to the question; no root was named):"]
        lines += [f"[67:{a['ayah']}] translation: {a['translation']}" for a in evidence]
        return "\n".join(lines)

    lines = []
    for ev in evidence:
        lines.append(f"ROOT {_label(ev['root'])}: {ev['total']} occurrence(s) in the surah, {len(ev['forms'])} form(s)")
        for f in ev["forms"]:
            g = "; ".join(f'"{x}"' for x in f.get("glosses", [])) or "none"
            lines.append(f"  FORM {f['lemma']} | count {f['count']} | meanings: {g} | "
                         f"ayahs: {', '.join(map(str, f['ayahs']))}")
    by_ayah = {}
    for ev in evidence:
        for a in ev["ayahs"]:
            slot = by_ayah.setdefault(a["ayah"], {"translation": a["translation"], "hits": []})
            slot["hits"] += [(ev["root"], h) for h in a["hits"]]
    lines.append("AYAHS:")
    for n in sorted(by_ayah):
        lines.append(f"[67:{n}] translation: {by_ayah[n]['translation']}")
        for root, h in by_ayah[n]["hits"]:
            lines.append(f'    word {h["word"]} | root {root} | lemma {h["lemma"]} | meaning "{h.get("gloss") or ""}"')
    return "\n".join(lines + _extra_lines(extra))


def _matched_line(matched):
    """'MATCHED: "shaa" -> root شيأ (word form)' - how the resolver read the question (not model output)."""
    via = {"arabic": "Arabic word", "latin": "root spelling", "lemma": "word form", "concept": "topic word"}
    items = [f'"{m["matched"]}" -> root {_label(m["root"])} ({via.get(m["via"], m["via"])})' for m in matched or []]
    return ("MATCHED: " + "; ".join(items)) if items else None


def build_user_prompt(question, intent, evidence, previous_errors=None, matched=None, extra=None):
    parts = [f"QUESTION: {question}", f"QUESTION TYPE: {intent}"]
    if _matched_line(matched):
        parts.append(_matched_line(matched))
    parts += ["", "EVIDENCE (the only facts you may use):", format_evidence(intent, evidence, extra)]
    if previous_errors:
        parts += ["", "YOUR PREVIOUS ANSWER FAILED AUTOMATIC CHECKS. Fix every problem and answer again:"]
        parts += [f"- {e}" for e in previous_errors]
    return "\n".join(parts)


def ask(question, intent, evidence, previous_errors=None, matched=None, extra=None, **llm_kwargs):
    """Returns the model's raw reply text (JSON as a string). Raises llm.LLMError on failure."""
    llm_kwargs.setdefault("purpose", "assistant")
    return llm.generate_json(SYSTEM, build_user_prompt(question, intent, evidence, previous_errors, matched, extra),
                             **llm_kwargs)


def parse(raw):
    """Parse the model's reply into a dict, tolerating ```json fences. Returns None if it is not JSON."""
    text = raw.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None
