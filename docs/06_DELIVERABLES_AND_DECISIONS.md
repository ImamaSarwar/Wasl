# Deliverables, decisions, and bugs already fixed

## Deliverables made in earlier chats
1. **Revised proposal** `Wasl_Project_Proposal_Revised_v2.docx`: statuses marked planned/built, Table 13 counts, a preliminary results paragraph, an honest test-split statement, Table 11 S2/S3 wording, a "Known gaps" sentence, an AI declaration about question authorship, a cost assumption note, a risk-table quota note. Needs updating with final numbers later (deferred by the user). Note: the proposal's statement about question authorship must now also cover the 32 AI-written fresh questions.
2. **Evaluation decks** (Slides artifacts): "Wasl AI Evaluation" (https://claude.ai/artifact/ShSVeMtKpv1kYwXEihAQo3) and the template-look "Wasl AI Evaluation (Template)" (https://claude.ai/artifact/MgQpWGwPs7QwW9npKvJWTt, Bungee stands in for Cheddar). Assignment 3 is submitted with the cost slide; the decks show older numbers and will need refreshing before the final.
3. This handoff (`docs/00`–`06`), updated 2026-12-04 together with the README and the Word deliverables in `docs/` (Evaluation Report, AI Card, Architecture, API Documentation, PRD, User Guide, AI Tool Declaration). The proposal docx, paper and slide PDFs were not updated.

## Key decisions and why
- **Three-zone threshold** so borderline meaning matches go to the LLM to judge.
- **Database-only fallback** so a Gemini failure or verifier rejection never leaves the user without an answer.
- **Verifier before display:** an unverifiable LLM answer is dropped.
- **Wilson intervals and bootstrap** because groups are small.
- **Cost never assumed:** only from user-supplied prices.
- **Imama's questions** were held-out until tuning consumed them.
- **Prompt-only baseline kept honest:** its strength on meaning search is reported.
- **Keep the translation-only retriever** (2026-11-28 comparison); send 5 candidates to the LLM instead of changing the ranking.
- **Prompt rule 10** kept because refusals correct stayed 58/58 and false refusals fell to 5%.
- **No phrase hacks for m22/m33**; report them as limitations.
- **Hand-rating with two raters:** the user rated all 30 answers (primary); Claude rated them independently as a second rater and agreement was reported with kappa. The honest headline is the user's 1/30 with the strict-reading range (up to 3/30), not a single clean number.
- **Fresh set is dev data after the first run + fixes;** a human-written held-out batch is still wanted.

## Bugs found and fixed (do not reintroduce)
- Gemini 503/429 and an overloaded `gemini-3.8-flash`: use flash-lite; evals cached and resumable.
- Verifier too strict, in layers: gloss wrapping quotes, lemma spelling, quoted Arabic, counts of forms (earlier); **nested/re-quoted translations** (i07: model's `'...'` vs evidence `"..."`, plus quote mis-pairing) fixed by `_qnorm` and `_drop_evidence_quotes`; **"(of)"/"(is)" in stored glosses** (k02) fixed by `_gloss_match`.
- Slicing bug `OTHER_SURAH.pattern[:-0]` made every question refuse; fixed by concatenating the pattern.
- A test assumed an ayn/hamza lemma collision that does not exist; replaced with `ʿaliym` and `aajr` assertions.
- Docx edit: first row matcher hit multiple rows; multi-`w:t` runs broke replacement; fixed with exact first-cell matching.
- Old cache entries reported 0 ms and 0 tokens; flagged `measured=False`.
- Over-refusal root cause (concept-route hijack) fixed with `extra` ayahs.
- **"Allah" as subject hijacked the root route** (i10): `_WORD_FOCUS` guard.
- **Error analysis mislabelled retrieval misses as LLM over-refusals** (m14, m22): `retrieved` is now recorded and `classify_failure` uses it.
- **Resolver misses found on the fresh set:** dashed Arabic letters, trailing-alif spelling, "hayat".
- `eval/run_baselines.py` slept after cached calls (40+ min runs): now sleeps only after live calls.
- `vite` missing: the user ran `npm install`.
- `build_rows` in the rating script crashed on refusal-type questions: now skipped (test added).

- **Tester feedback round (2026-11-29/12-03):** per-form layout; word lookup (`rag/words.py`); hell topic with curated ayahs [6,7,8] (hand-made, partly tuned on m03/m14/m33: say so in the paper); "Allah" guard widened; `_search_text` drops Allah/God from the retriever text; the AI/database badge; the assistant moved into Imama's floating chat panel.
- **No prompt change in that round** on purpose, to keep the reply cache and the measured numbers valid. "how" answers and a shorter headline are left as optional prompt work.
- **m14 regression (2026-12-03):** the hell topic made the prompt say "hell -> root سعر", the model attached that root to ayahs 6-8, and the verifier (correctly) rejected the claim. Fixed by changing only the heading above the extra ayahs, not the verifier.
- Decision for the demo flow: rootless words are answered from the database (no AI), which is why their badge says "Database answer."

## Lessons from this project (process)
- A prompt line that names a root for a topic word makes the model attach that root to every ayah it cites. Keep root evidence and "also close" ayahs clearly separate in the prompt.
- Label metrics correctly: the root-question precision/recall in the eval are **ayah** precision and recall, not root accuracy (the heldout2 write-up first said "root precision" and was corrected).
- A label can be incomplete rather than the answer wrong (heldout2 h10: ayahs 10 and 11 are correct for "punishment" but not in the label).
- `scripts/debug_question.py` originally took question text only and defaulted to TF-IDF. An old note said "or by id", which was wrong; the assistant gave commands that searched for the literal text "m18". Now ids work and minilm is the default. Always check a script's arguments before giving a command.
- A careless `git checkout -- .` in the assistant's scratch clone reverted its own work once; everything was rebuilt from the patch files. Never run destructive git commands on a working copy that holds uncommitted work.
- When the assistant ran an offline system on the fresh set to test a flag, it saw failures before the real run. Do not peek at a test set you are about to run once.
- Redirecting PowerShell output with `*>` fails on Arabic (cp1252) and writes UTF-16; use `PYTHONUTF8=1` and `Out-File -Encoding utf8`.

- The user opened the rating sheet in Google Sheets and Excel: CSV must be saved as "CSV UTF-8" or the Arabic breaks. The scorer reads columns by header name, so do not rename or reorder them.
- **Check `main` and the other branches before building a patch.** Imama's unmerged `AI-Assistant` branch deleted `AskBox.jsx` while a patch for it was in flight; the frontend part was redone on her branch, and the final patch was rebuilt on merged `main`, verified with `git apply --check` on a fresh clone and with the full test suites. A fresh clone has no `data/quran.db` (git-ignored): copy or build it before running pytest, or six tests error with "no such table".
- A collapsed `<details>` box copies as empty bullets; this looked like a bug to the user. Forms with 3 verses or fewer start open.
- Hand-rating found two things automatic checks missed (Arabic vowel marks; a loosely paraphrased ayah). Automatic metrics alone overstate answer quality.

## Things the assistant must not do
- Claim the held-out or fresh numbers support the proposal targets without stating the caveats (dev data, n, intervals).
- Invent prices, costs or statistics.
- Paste or request the API key in chat.
- Commit or push without being asked.
- Update the proposal, paper or slides unless the user asks (the README, `docs/` notes and Word deliverables were updated on request on 2026-12-04).
