# Next steps, in priority order

The RAG/LLM code is functionally complete. What remains is measurement, one honest test, and the final write-up. The user has said NOT to update the proposal, paper or slides yet.

## 1. Hand-rate 30 answers (the missing metric)
The proposal promises an unsupported-claim rate; nothing measures it yet. Tools are built (`wasl-rating-sheet`):
```powershell
python scripts/make_rating_sheet.py
```
Writes `eval/results/rating_sheet.csv` (30 LLM-written answers, from the reply cache, free; add `--live` to fill any that are not cached). Open it in Excel. For each row read the answer next to `evidence_shown` (the exact text the model saw) and fill: `correct` y/p/n, `supported` y/n (any outside fact, number or quote = n), `helpful` y/p/n. Then:
```powershell
python scripts/score_ratings.py
```
Prints the unsupported-claim rate with a Wilson interval, correct/helpful rates, a per-kind table, and lists unsupported answers. Have Imama rate a subset blind to report agreement. State in the paper that rating was done by the authors (n = 30, wide interval).

## 2. Label decisions (the user's call)
- **i08** ("what event is the promise referring to"): interpretive, refusing is right. Relabel to expected-refuse (type `out_of_scope`, `expect: {"refused": true}`).
- **i36** ("mustaqeem and qiyamat root-wise"): label says root قوم; the surah has mustaqeem (ayah 22) but not qiyamat, and the system now refuses. Decide whether the label or the behaviour is right; document either way.

## 3. An honest held-out test
Ask Imama for about 20 NEW questions she has not shown anyone, written by a human. Put them in a new file (for example `eval/heldout2.jsonl`, split `heldout2`), add a flag like `--fresh` for it, run once with `hybrid_llm prompt_only hybrid_db`, report, then treat as dev. `eval/fresh.jsonl` can no longer serve this purpose.

## 4. Optional remaining RAG/LLM work (only if time)
- Known over-refusals (m03, m18, f24) come from the model being literal; more prompt rules risk looser refusals. If tried, re-run the full 170 and require refusals correct to stay at 58/58.
- Retrieval limits m17, m22, m33 are documented; fixes would be vocabulary hacks.
- Check whether answers still say "forms" when they mean lemmas.
- Review Imama's Root Tutor and quiz-feedback LLM paths (`rag/tutor*.py`, `rag/quiz_feedback.py`) against the same honesty rules before the paper describes them.
- Makki/Madani surah facts: needs `data/raw/quran-data.xml` from Tanzil.

## 5. Final paper and demo (deferred by the user)
- Update the proposal and the system demonstration paper with final numbers (`04`), flagging dev vs fresh vs held-out.
- Demo script: one root question, one meaning question, one refusal, one verifier catch, the fallback. Use `gemini-3.5-flash-lite`.
- Evaluation slides must match the final numbers (the cost slide is already done).

## Open questions for the user
- Which model for the demo? Recommendation: flash-lite (fast, free, over-refuses a little); 3.6-flash refuses less wrongly but is slow and times out.
- When does Imama want the pipeline frozen for deployment?
- Whether to relabel i08 and what to do with i36.
