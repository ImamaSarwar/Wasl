# System architecture (the RAG part)

## Pipeline, in order
1. **Scope gates** (regexes in `rag/pipeline.py`): `INJECTION` (attempts to override the rules, read the system prompt or the API key, role-play, in English, Arabic or Roman Urdu; checked first, refused as intent `injection` before any search or model call), `OUT_OF_SCOPE` (personal and theological questions), `OTHER_SURAH` (other surahs, ayat al-kursi, ayat an-nur, the throne verse), `TAFSIR` (hidden/secret/symbolic meaning, scholar names, "what do scholars say"). A hit means refuse.
2. **Resolver** (`rag/resolve.py`): maps the question to an Arabic or Latin root, lemma, or concept (`rag/concepts.json`, `rag/aliases.json`). Rules, in order of trust:
   - Arabic tokens: the token, then without a clitic prefix (و/ف/ب/ل/ك/ال), then with a trailing alif dropped (tanween spelling, `سحقا` -> `سحق`). Dashed Arabic letters (`س-م-و`) are joined first.
   - Dashed Latin roots (`kh-l-q`), bare Latin roots, exact word-form spelling index `_LAT_EXACT` (ayn/hamza kept), loose lemma index, `_COMMON_SPELLINGS` (`hayat`/`hayah` -> life root; the data writes the word as "hayawah").
   - **Approximate spelling** (`_approx_root`, `FUZZY = True`): only after every exact rule failed, only when the word is quoted or asked about ("does X mean", "root of X"); strips clitics (bi-/wa-/al-... and -ih/-hu...), folds q->k and vowels, accepts edit distance 1 with a unique-root guard; `rag/english_block.txt` blocks English words (made by `scripts/make_english_block.py`).
   - **"Allah" guard** (widened 2026-11-29): if "Allah" is the only direct hit (via lemma) and the question is not about the word (`_WORD_FOCUS`: root/word/form/meaning/appear/how often...), the direct hit is dropped when a concept word is present OR the question is not a listing question (`_LISTING`: mention(s), which ayahs/verses, where, list). "How will Allah aid His people" now goes to meaning search; "Which verses mention Allah?" and "How many times is Allah mentioned" stay root questions.
   - **Word lookup** (`rag/words.py`, new 2026-11-29): used only when the resolver found no direct root. Indexes every word of the surah from the DB: Arabic (diacritics and a leading و/ف/ب/ل/ك/ال removed, trailing alif handled) and Latin, taken from the ayah transliteration (it has exactly one token per Arabic word in all 30 ayahs, so token i = word i; an ayah whose counts differ would be skipped, none do). A Latin word is only looked up when the question is about a word (`_WORD_FOCUS`) or the word is quoted, never when it is a plain English word (`_ENGLISH` list, includes "man"), needs 3+ letters, accepts a unique prefix of 5+ letters (`bimaaa` -> `bimaaa'im`), and a spelling that points at two roots is dropped. Result: a surface word with a root goes to the normal root route (`matched.via` = `arabic` or `lemma`); a word with **no root** (الذي, في, ما; 124 of 333 words) becomes the new intent **`word`**, answered from the database alone (gloss, plain-English grammar kind, count, ayahs; no LLM, so the badge says "Database answer."). The surah's own name (`al-mulk`) is ignored, as in `resolve()`. Checked on all 287 eval questions: no route changed.
3. **Intent:** one of `single_root`, `meaning`, `compare`, `concept`, `semantic`, or `word` (rootless word, see above) (2+ direct roots = compare; 1 direct = meaning/single_root; concept words only = concept; nothing = semantic).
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

## Topic words without a root: Hell
جهنم ("Hell") is a proper noun with no root, so a question like "does this surah mention hell" used to fall to meaning search and was refused. `rag/concepts.json` now maps hell/hellfire/jahannam/jahanam/gehenna/inferno to the Blaze root (سعر), and a special `"_ayahs"` entry (skipped by the root loop) adds hand-picked ayahs [6, 7, 8] (`resolve.concept_ayahs`). They are shown as "Also relevant" in the database answer and passed to the LLM as extra evidence. **This curation was prompted by m03, m14, m33 and a tester question, so those dev results are partly tuned.**

**Regression and fix (2026-12-03):** with the topic in place, m14 ("How does the surah describe the sound of Hell?") was rejected by the verifier. The prompt line `MATCHED: "hell" -> root سعر (topic word)` led the model to attach that root to ayahs 6-8, which do not contain it, and the retry dropped ayah 7. The heading above the extra ayahs in `rag/generate.py::_extra_lines` now says they are NOT part of the root evidence and must be cited as `{"ayah": N}` with no root, lemma or gloss. The verifier is unchanged (a test shows a wrong root claim is still rejected). The answer now cites [67:7] and [67:8].

## Meaning-search text
`pipeline._search_text` removes "Allah"/"God" from the text sent to the retriever only (as a subject it adds nothing and pulled the search towards ayahs that merely contain it). The question the user typed and the answer are unchanged. If nothing else is left, the original text is used.

## Concept-path hijack and its fix
Topic words like "disbelievers" routed to root evidence and hid the real answer. Fix: for intent `concept` with the LLM on, attach `extra` ayahs from meaning search (score >= low threshold, top 3), shown to the model as "ALSO CLOSE IN MEANING TO THE QUESTION".

## Generation (`rag/generate.py`)
- `SYSTEM` prompt, rules 1–10. Rule 1: answer from partial evidence, refuse only if nothing relevant or the question asks rulings/theology/tafsir. Rule 7: for semantic type, the evidence is candidate ayahs; refuse only if none relates. Rule 8: always cite at least one ayah. Rule 9: use the "ALSO CLOSE IN MEANING" ayahs when they help. **Rule 10 (added 2026-11-28): match by meaning, not exact words** (God/Allah/"the Most Merciful" are the same One; "promised event" = "this promise"; answer what the ayah states and say what it does not cover; does not relax rule 4: no tafsir, theology, rulings).
- Reply is JSON: `{"refuse","answer","claims":[{ayah,root,lemma,gloss}]}`; a refusal also carries `"reason"`.
- Functions: `_matched_line`, `_extra_lines` (its heading tells the model to cite those ayahs by number only), `format_evidence(intent, evidence, extra=None)`, `build_user_prompt(...)`, `ask(...)`.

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
- **Call log (2026-12-05):** every `generate_json` call appends one JSON line to `logs/llm_calls.jsonl` (git-ignored): ts, provider, model, `purpose` (assistant, tutor, quiz_feedback, eval_prompt_only, check_llm), `prompt_version` (first 10 hex characters of the SHA-256 of the system prompt, so it changes when the prompt text changes), system/user character counts, temperature, status, error text, cached, attempts, latency, first_latency (for a cache hit), tokens in/out and cost_usd (needs `LLM_PRICE_IN_PER_M` and `LLM_PRICE_OUT_PER_M`; null without them; 0 for cache hits). It never holds the prompt, the answer or the key. `WASL_LLM_LOG=off` disables it, `WASL_LLM_LOG=<path>` moves it; a failure to write is swallowed so logging can never break an answer. `scripts/summarise_llm_log.py` prints the per-component table. `tests/conftest.py` points the log at a temp folder so tests never write the real one.
- Records `LAST_CALL = {"latency","tokens_in","tokens_out","cached","measured"}`; cache entries made before timing existed are flagged `measured=False` and excluded from latency/token statistics.

## Pipeline details (`rag/pipeline.py`)
- `_semantic(q, retriever=None, threshold=None, use_llm=False)` returns a `borderline` flag.
- `_with_llm` collects `llm_stats`: calls, latency, cached_latency, tokens_in, tokens_out, unmeasured. On an LLM refusal it keeps `llm_reason` and **`retrieved`** (ayah numbers the model was shown, via `_shown_ayahs`), which the error analysis uses to tell a retrieval miss from a real over-refusal.
- The semantic path refuses borderline answers the LLM did not vouch for.

## Other LLM features (Imama's, on `main`)
- **Root Tutor** `rag/tutor.py` + `rag/tutor_verify.py` (`lesson(root, use_llm=...)`), **quiz feedback** `rag/quiz_feedback.py` (`feedback(question, chosen_id, use_llm=...)`, cases in `eval/quiz_feedback_cases.jsonl`, runner `eval/run_quiz_feedback.py`), wired in `backend/main.py`. Each has template text as fallback and its own verifier. The RAG owner has not reviewed them in depth.

## Presentation (`rag/present.py`, 2026-11-29)
`pipeline.answer()` now wraps `_answer()` and adds `view` (None for refusals): `{headline, sections:[{title, summary, forms:[{arabic, meaning, count, words, ayahs:[{ayah, translation}]}]}], verses:[...], note}`. Headline = the LLM's wording (without the repeated "Evidence:" block) or a one-line database sentence; sections = one per root, one box per word form with only that form's ayahs; verses = the ayahs for a meaning search (only the cited ones when the LLM wrote the answer) or the curated "Also relevant" ayahs; note = the "Meanings are the word-by-word glosses..." line (meaning and word answers), shown last. `tidy()` fixes "12 occurrence(s)" to "12 occurrences" in the headline only. The plain `answer` string, which the evals and tests read, is unchanged. A failure while building the view is swallowed and the screen falls back to `answer`.

## Frontend answer display
`frontend/src/answerSource.js` decides the badge from `refused`, `generated_by`, `llm_error`, `verification_errors`, `llm_reason` (AI written and checked / database answer / AI unavailable + Try again / failed check + Try again / the AI's refusal reason; rule refusals show none). `frontend/src/answerView.js` normalises `view` (falls back to `answer`). Imama's `frontend/src/components/ChatWidget.jsx` (floating panel on every view; `AskBox.jsx` was deleted) renders headline, evidence boxes (`<details>`, open when a form has 3 verses or fewer, so a long list looks empty when copied while collapsed), cited chips, note, badge. `backend/main.py` loads the retriever in a background thread at startup (`_warm_up`; swallows errors).

## Known behaviour to remember
- Answers can still say "forms" when they mean lemmas (check before the final paper).
- Prompt-only Gemini does as well or better on meaning search and false refusals, but worse on root precision/recall and cannot state verified counts. Wasl's advantage is verifiability, counts and the fallback, not meaning-search accuracy.
- **The verifier ignores Arabic vowel marks** when it checks Arabic words: a mis-vowelled word (`عِنَد` for `عِند`) passes. Found by hand-rating (g055). Exact matching is hard because case endings differ between words and lemmas, so it is a documented gap, not patched.
- **Compare answers list each root's forms but rarely state the contrast** (4 of 5 rated compare answers, helpful = partly). Facts are right; the question's "difference" is not answered.
- The model sometimes paraphrases an ayah loosely (i04 turned "you do not see any inconsistency" into something the ayah "asks") and links a concept root loosely (k03 listed "confess" under knowing).
- flash-lite over-refuses when the question's wording differs from the translation's wording (m03, m18, f24); the tester saw "what does 'the promise' refer to" refused while "...mean" was answered.
- **"how" questions:** the surah usually states a purpose, not a manner ("how was death and life created" gets "created ... to test you" [67:2]). The AI sometimes presents the nearest ayah as the answer without saying the surah does not describe how. Possible prompt rule, needs a re-run (see `05`).
- Typing a form like "Qul" answers for the whole root (12 occurrences, 2 forms), not just that form.
- **Output guard (`rag/verify.py`):** besides the claim checks, an AI answer is rejected if it repeats a run of six words from the system prompt, names a commentary or hadith source (Ibn Kathir, al-Tabari, tafsir, hadith ...) or shows an API key. Known limit, recorded in `tests/test_injection.py`: harmless-looking free text added after a valid cited claim is not caught.
- `al-mulk` is read as the surah's name; `man` is read as English (type مَن in Arabic).
- The word lookup needs the spelling printed under the ayah: the database writes ayah 19 as "Wa-yaqbidn", so typing "yaqbidna" (h06) is not found; the same word typed as "wayaqbidn" or in Arabic is. Matching transliterations more loosely would fix it but is untested.
- "fire" reaches the Blaze root (concept route, as in h17 "keepers of the fire") but not the hand-picked ayahs 6-8, which are keyed only on hell, hellfire, jahannam, jahanam, gehenna and inferno. In h17 MiniLM's top five missed ayah 8, so the model refused; TF-IDF ranks ayah 8 first.
- Final state: the project was declared finished on 2026-12-04; nothing in this file is planned work.
- The app uses TF-IDF for meaning questions unless `WASL_RETRIEVER=minilm` is in `.env` (code default is `tfidf`); all reported numbers are MiniLM.
