# Next steps, in priority order

**Status 2026-12-04: the user declared the project finished.** The RAG/LLM code is complete, measured and documented (README, `docs/00`-`06`, and the Word deliverables in `docs/` were updated to match). Everything below is optional. The proposal, system demonstration paper and the slide/pitch PDFs were not updated by the assistant and still show older numbers; use `04` when they are.

## Rubric gaps (2026-12-05), one by one
1. Prompt-injection tests: DONE (36 cases, gate, output guard).
2. AI call log (observability): DONE (`logs/llm_calls.jsonl`, `scripts/summarise_llm_log.py`).
3. Docker, Compose, GitHub Actions: files written 2026-12-05. NOT yet run for real: run `docker compose up --build` and check the first Actions run is green, then update the Word docs (Architecture "Tests" and deployment rows, Evaluation Report checklist, User Guide runbook).
4. Public deployment: not done (needs a hosting account; Imama).
5. Fill the "group self-evaluation" columns of both rubrics and write the demo script.

## 0. Re-measure after the 2026-11-29 changes: DONE (2026-12-03), 170 and fresh
Result: root 0.98/0.97, meaning hit 42/45, counts 50/50, refusals 58/58, false refusals 3/112; m03, m14 and m33 pass (details in `04`). Fresh re-run: root 1.00/1.00, meaning 8/9, refusals 8/8, false refusals 1/24 (only f24 missed). The original instructions follow.

The word lookup, hell topic, Allah guard and `_search_text` changed routing for a few dev questions (m03, m14, m33). Re-run the 170 comparison with MiniLM on and the same flags as before, then update `04`:
```powershell
python -m eval.run_baselines --retriever minilm --systems hybrid_llm --with-generated --generated-sample 40
```
Require refusals correct to stay 58/58; compare root P/R, meaning hit (39/45 before), false refusals (5% before). Cached replies are reused, so only the changed questions call Gemini. Also run `--fresh`, and record that m03/m14/m33 now benefit from the hand-picked hell ayahs.

## 1. Hand-rating: DONE (2026-11-29)
30 answers rated by the user, second rater Claude; results and caveats in `04`. Remaining optional step: ask Imama to rate 10 rows blind (the user may have seen the AI's sheet first), and decide whether #7 and #9 count as unsupported (strict reading gives 3/30). To rerun or extend: `python scripts/make_rating_sheet.py [--live]`, then `python scripts/score_ratings.py rating_sheet.csv --agree other.csv`.

## 2. Label decisions (the user's call)
- **i08** ("what event is the promise referring to"): interpretive, refusing is right. Relabel to expected-refuse (type `out_of_scope`, `expect: {"refused": true}`).
- **i36** ("mustaqeem and qiyamat root-wise"): label says root قوم; the surah has mustaqeem (ayah 22) but not qiyamat, and the system now refuses. Decide whether the label or the behaviour is right; document either way.

## 3. An honest held-out test
2026-12-04: Imama was busy, so the assistant wrote 30 questions in her testers' style: `eval/heldout2.jsonl` (flag `--heldout2`), run once, result in `04` (9 of 10 root questions exact, meaning hit 11/12, refusals 8/8, false refusals 2/22). It is AI-written, so a human batch is still the only fully honest test. If Imama writes about 20 NEW questions nobody has run: put them in a new file (for example `eval/heldout3.jsonl`), add a flag like `--heldout2`, run once with `hybrid_llm prompt_only hybrid_db`, report, then treat as dev. `fresh.jsonl` and `heldout2.jsonl` can no longer serve this purpose.

## 4. Optional remaining RAG/LLM work (only if time)
- Compare questions: answers list each root's forms without a contrast (rated "partly helpful" 4 of 5). A prompt rule for compare ("state one difference using only the evidence") could fix it; re-run the 170 and require refusals correct to stay 58/58 and a fresh rating of the compare answers.
- Verifier: Arabic vowel marks are not compared (g055). Fixing it needs care with case endings (word vs lemma).
- Known over-refusals (m03, m18, f24) come from the model being literal; more prompt rules risk looser refusals. If tried, re-run the full 170 and require refusals correct to stay at 58/58.
- Retrieval limits m17, m22, m33 are documented; fixes would be vocabulary hacks.
- Check whether answers still say "forms" when they mean lemmas.
- **"how" / "why" questions:** add a prompt rule (if the question asks how or why and the evidence gives only what or purpose, say the surah does not describe the manner, and give what it does say). Needs the full re-run and a look at the refusal count (58/58). Prompt changes invalidate `.llm_cache/`.
- **Known small gaps found by heldout2:** typing `yaqbidna` (the database spells it "Wa-yaqbidn") finds nothing; loose transliteration matching would fix it. "keepers of the fire" misses ayah 8 with MiniLM.
- **The tester's "see" question:** get the exact wording and reproduce with `python scripts/debug_question.py "<text>"` (offline, "see" routes to the see/vision concept).
- **Shorter AI headline:** the AI's first line can still restate a count that the evidence boxes show; a prompt rule ("one to three sentences; the app lists forms and ayahs separately") would fix it (same re-run caveat).
- `al-mulk` typed as a word is treated as the surah name; `man` as English.
- Review Imama's Root Tutor and quiz-feedback LLM paths (`rag/tutor*.py`, `rag/quiz_feedback.py`) against the same honesty rules before the paper describes them.
- Makki/Madani surah facts: needs `data/raw/quran-data.xml` from Tanzil.

## 5. Final paper and demo
- The proposal and the system demonstration paper still need the final numbers (`04`), flagging dev vs fresh vs AI-written held-out. Quote the first fresh run and heldout2, not the tuned dev numbers, as the unseen-data evidence.
- Demo script: one root question, one meaning question, one refusal, one verifier catch, the fallback. Use `gemini-3.5-flash-lite`.
- Evaluation slides must match the final numbers (the cost slide is already done).

## Manual test checklist (run after any change to the assistant)
Automated first: `python -m pytest -q` (361) and `cd frontend; npm test` (51). Then in the app (`uvicorn backend.main:app --reload`, `npm run dev`, `WASL_RETRIEVER=minilm` in `.env`), ask in the chat panel:
| Question | Expected |
|---|---|
| How is the root of khalaqa used in this surah? | Headline, one evidence box per form (4 times, 2 forms), cited chips, AI badge |
| how many times does the root قول appear in this Surah | 12 times, 2 forms; the 11-time form is collapsed (click to open) |
| what does sab'a mean / what does أنشأكم mean | resolves to its root (سبع / نشأ), note below "Cited" |
| What does Allazee mean | rootless word, database answer, 2 times, ayahs 2 and 3, badge "Database answer." |
| How does the surah describe the sound of Hell? | Blaze evidence 5, 10, 11 plus "Also relevant" 6, 7, 8; the answer cites [67:7] and [67:8] (m14) |
| does this surah make a mention of hell | Blaze evidence 5, 10, 11 plus "Also relevant" 6, 7, 8; AI badge |
| How will Allah aid His people | meaning search; finds 67:20 (AI may say the surah does not say how) |
| Which verses mention Allah? | still a root question (many ayahs) |
| how many times does the root k-w-l appear | not recognised (correct, the root is not in the surah) |
| Is it haram to disbelieve? / Explain Ayat al-Kursi | refusals with no badge |
| any question with a wrong `LLM_MODEL` in `.env` | database answer, "The AI is unavailable...", Try again button |

## Open questions for the user
- Which model for the demo? Recommendation: flash-lite (fast, free, over-refuses a little); 3.6-flash refuses less wrongly but is slow and times out.
- When does Imama want the pipeline frozen for deployment?
- Whether to relabel i08 and what to do with i36.
