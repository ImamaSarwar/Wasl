# System architecture (the RAG part)

## Pipeline, in order
1. **Scope gates** (regexes in `rag/pipeline.py`): `OUT_OF_SCOPE` (personal and theological questions), `OTHER_SURAH` (other surahs, ayat al-kursi, ayat an-nur, the throne verse), `TAFSIR` (hidden/secret/symbolic meaning, scholar names, "what do scholars say"). A hit means refuse.
2. **Resolver** (`rag/resolve.py`): maps the question to an Arabic or Latin root, lemma, or concept (`rag/concepts.json`, `rag/aliases.json`). Rules, in order of trust:
   - Arabic tokens: the token, then without a clitic prefix (و/ف/ب/ل/ك/ال), then with a trailing alif dropped (tanween spelling, `سحقا` -> `سحق`). Dashed Arabic letters (`س-م-و`) are joined first.
   - Dashed Latin roots (`kh-l-q`), bare Latin roots, exact word-form spelling index `_LAT_EXACT` (ayn/hamza kept), loose lemma index, `_COMMON_SPELLINGS` (`hayat`/`hayah` -> life root; the data writes the word as "hayawah").
   - **Approximate spelling** (`_approx_root`, `FUZZY = True`): only after every exact rule failed, only when the word is quoted or asked about ("does X mean", "root of X"); strips clitics (bi-/wa-/al-... and -ih/-hu...), folds q->k and vowels, accepts edit distance 1 with a unique-root guard; `rag/english_block.txt` blocks English words (made by `scripts/make_english_block.py`).
   - **"Allah" guard:** if "Allah" is the only direct hit (via lemma) and a concept word is present and the question is not about the word itself (root/word/form/meaning/appear/how often...), the direct hit is dropped so the concept route runs (`_WORD_FOCUS`).
3. **Intent:** one of `single_root`, `meaning`, `compare`, `concept`, `semantic` (2+ direct roots = compare; 1 direct = meaning/single_root; concept words only = concept; nothing = semantic).
4. **Evidence** from SQLite for the resolved root/lemma/forms.
5. **Optional LLM generation** (Gemini REST) using the evidence only.
6. **Verifier** checks the answer against the evidence.
7. **Fallback:** if the LLM fails, refuses wrongly, or the verifier rejects twice, show the database-only answer.

## Semantic retrieval
- Retrievers: TF-IDF baseline and MiniLM (`all-MiniLM-L6-v2` over the ayah translations). MiniLM is the default for Wasl.
- Thresholds (`rag/retrieve.py`): `THRESHOLDS = {"tfidf": 0.18, "minilm": 0.38}`, `THRESHOLDS_LOW = {"tfidf": 0.18, "minilm": 0.28}`, `threshold_low(name)`.
- **Three zones for meaning questions:** best score below 0.28 means refuse; 0.28 to 0.38 is borderline (Gemini judges; refused if the LLM is unavailable); 0.38 or above means answer. TF-IDF has no borderline band.
- **`TOP_K = 3`** candidates for the database-only answer and for all retriever metrics. **`TOP_K_LLM = 5`**: when the LLM is on, `_semantic` sends up to 5 candidates (each still has to clear the low threshold). Reason: on the 45 meaning questions hit@3 is 40/45 and hit@5 is 43/45, and the model can discard unrelated ayahs.
- Retriever comparison (see `04`): translation-only ranking beat +glosses, RRF with TF-IDF, and both combined. Keep translation-only.

## Concept-path hijack and its fix
Topic words like "disbelievers" routed to root evidence and hid the real answer. Fix: for intent `concept` with the LLM on, attach `extra` ayahs from meaning search (score >= low threshold, top 3), shown to the model as "ALSO CLOSE IN MEANING TO THE QUESTION".

## Generation (`rag/generate.py`)
- `SYSTEM` prompt, rules 1–10. Rule 1: answer from partial evidence, refuse only if nothing relevant or the question asks rulings/theology/tafsir. Rule 7: for semantic type, the evidence is candidate ayahs; refuse only if none relates. Rule 8: always cite at least one ayah. Rule 9: use the "ALSO CLOSE IN MEANING" ayahs when they help. **Rule 10 (added 2026-11-28): match by meaning, not exact words** (God/Allah/"the Most Merciful" are the same One; "promised event" = "this promise"; answer what the ayah states and say what it does not cover; does not relax rule 4: no tafsir, theology, rulings).
- Reply is JSON: `{"refuse","answer","claims":[{ayah,root,lemma,gloss}]}`; a refusal also carries `"reason"`.
- Functions: `_matched_line`, `_extra_lines`, `format_evidence(intent, evidence, extra=None)`, `build_user_prompt(...)`, `ask(...)`.

## Verifier (`rag/verify.py`)
- Checks cited ayahs, each claim's root/lemma/gloss, quoted text, counts (including count LEVEL: root/lemma/form/occurrence), Arabic words outside quotes, and rulings.
- `_canon` canonicalises lemmas (fatha before alif, dagger alif, alif maqsura/ya, tatweel) but keeps verb vs noun vowel distinctions.
- **Gloss matching** (`_gloss_match`): equal after `_gloss_norm`, or equal once the dataset's parenthesised function words are dropped from both ("(of) the Most Gracious" = "the Most Gracious"). A different meaning is still wrong.
- **Quote matching** (`_qnorm`, `_drop_evidence_quotes`): quote marks and JSON backslashes are ignored when comparing, and every full evidence translation (25+ chars) is blanked out of the answer before quotes are paired, so a translation that itself contains "quotes" cannot cause a false rejection. Fabricated quotes are still rejected.
- Quote allowlist: Arabic words/lemmas from the evidence plus the learner's own words. Allowed counts include `len(forms)` and `len(ayahs)`.
- Helpers: `_gloss_norm`, `_lemma_ok`, `_index`, `check(raw, intent, evidence, question=None, extra=None)`.
- Fault-set measurement: `eval/run_verifier.py` (480 drafts, see `04`).

## LLM client (`rag/llm.py`)
- Gemini REST with retries on 429/5xx, disk cache in `.llm_cache/` (checked BEFORE any network call), hints for 500/502/503/504.
- Records `LAST_CALL = {"latency","tokens_in","tokens_out","cached","measured"}`; cache entries made before timing existed are flagged `measured=False` and excluded from latency/token statistics.

## Pipeline details (`rag/pipeline.py`)
- `_semantic(q, retriever=None, threshold=None, use_llm=False)` returns a `borderline` flag.
- `_with_llm` collects `llm_stats`: calls, latency, cached_latency, tokens_in, tokens_out, unmeasured. On an LLM refusal it keeps `llm_reason` and **`retrieved`** (ayah numbers the model was shown, via `_shown_ayahs`), which the error analysis uses to tell a retrieval miss from a real over-refusal.
- The semantic path refuses borderline answers the LLM did not vouch for.

## Other LLM features (Imama's, on `main`)
- **Root Tutor** `rag/tutor.py` + `rag/tutor_verify.py` (`lesson(root, use_llm=...)`), **quiz feedback** `rag/quiz_feedback.py` (`feedback(question, chosen_id, use_llm=...)`, cases in `eval/quiz_feedback_cases.jsonl`, runner `eval/run_quiz_feedback.py`), wired in `backend/main.py`. Each has template text as fallback and its own verifier. The RAG owner has not reviewed them in depth.

## Known behaviour to remember
- Answers can still say "forms" when they mean lemmas (check before the final paper).
- Prompt-only Gemini does as well or better on meaning search and false refusals, but worse on root precision/recall and cannot state verified counts. Wasl's advantage is verifiability, counts and the fallback, not meaning-search accuracy.
- **The verifier ignores Arabic vowel marks** when it checks Arabic words: a mis-vowelled word (`عِنَد` for `عِند`) passes. Found by hand-rating (g055). Exact matching is hard because case endings differ between words and lemmas, so it is a documented gap, not patched.
- **Compare answers list each root's forms but rarely state the contrast** (4 of 5 rated compare answers, helpful = partly). Facts are right; the question's "difference" is not answered.
- The model sometimes paraphrases an ayah loosely (i04 turned "you do not see any inconsistency" into something the ayah "asks") and links a concept root loosely (k03 listed "confess" under knowing).
- flash-lite over-refuses when the question's wording differs from the translation's wording (m03, m18, f24).
