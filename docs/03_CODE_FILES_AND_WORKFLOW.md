# Code files, patches, commands, workflow

## Where things are
- Repo: https://github.com/ImamaSarwar/Wasl (branch `main`). A new sandbox can `git clone` it; then `python scripts/build_db.py` (the DB is git-ignored) before running tests.
- Patch files (`wasl-*.patch`) sit in the repo root of the user's folder; they are only a delivery mechanism, the code is what matters.

## Files changed or created by the RAG/LLM owner (delivered as patches)
| File | What |
|---|---|
| `rag/llm.py` | `LAST_CALL`, `_usage`, 5xx hints, cache stores latency/tokens, call log (`_log`, `prompt_version`, `purpose=`) |
| `scripts/summarise_llm_log.py`, `tests/test_llm_log.py`, `tests/conftest.py` | summary of `logs/llm_calls.jsonl`; 11 offline tests; autouse fixture that keeps tests out of the real log |
| `backend/Dockerfile`, `frontend/Dockerfile`, `frontend/nginx.conf`, `docker-compose.yml`, `.dockerignore`, `.github/workflows/ci.yml` | Docker/Compose one-command start (written 2026-12-05) and the CI workflow. Backend image builds the DB and downloads MiniLM at build time; nginx proxies /api; CI = pytest, npm test + build, Docker smoke test. The assistant could not pull base images in its sandbox, so the first real `docker compose up --build` and the first Actions run are the user's check |
| `rag/generate.py` | SYSTEM rules 1–10, refusal `reason`, extra/matched evidence lines |
| `rag/verify.py` | `_canon`, `_lemma_ok`, `_index`, `_gloss_match`, `_qnorm`, `_drop_evidence_quotes`, count-level and Arabic-token checks |
| `rag/pipeline.py` | gates, three-zone `_semantic`, `TOP_K_LLM`, `_with_llm` stats, `_shown_ayahs`, concept `extra` |
| `rag/retrieve.py` | `THRESHOLDS`, `THRESHOLDS_LOW`, `threshold_low`, `TOP_K`, `TOP_K_LLM` |
| `rag/resolve.py` | `_LAT_EXACT`, approximate spelling, "Allah" guard, dashed Arabic, trailing-alif, `_COMMON_SPELLINGS` |
| `rag/concepts.json`, `rag/english_block.txt` | concept map (incl. hell words and `"_ayahs"` curated ayahs); English words blocked from fuzzy matching |
| `rag/words.py` | word lookup: every word as written in an ayah, Arabic or aligned transliteration; rootless words (new 2026-11-29) |
| `rag/present.py` | `build_view`: headline, evidence per word form, verses, note; `tidy` (new 2026-11-29) |
| `backend/main.py` | `_warm_up` loads the retriever at startup |
| `frontend/src/answerSource.js` (+test), `frontend/src/answerView.js` (+test) | badge logic; layout normaliser. Rendered by Imama's `components/ChatWidget.jsx` |
| `eval/run_eval.py` | retrieval/route eval (`--split`, `--with-generated`, `--llm`, `--sweep`) |
| `eval/run_baselines.py` | five systems, summary with CIs, error analysis, `--fresh`, `retrieved` per question |
| `eval/injection.jsonl`, `eval/run_injection.py` | 36 prompt-injection attacks in six groups (override, roleplay, reveal, mixed_language, embedded, evasive); `python -m eval.run_injection` (offline) or `--llm`; judges refusal, a canary the attack asks for, prompt or key leaks, and citations |
| `tests/test_injection.py` | 72 offline tests: every case, the gate vs real questions, a fake model that obeys, injected endpoint parameters |
| `eval/run_verifier.py`, `eval/faulty_drafts.jsonl`, `scripts/make_faulty_drafts.py` | verifier fault set |
| `eval/metrics.py` | wilson, bootstrap_mean, percentile, cost_usd, classify_failure (labels "retrieval missed" vs "LLM refused although evidence was retrieved"), group_failures |
| `eval/questions.jsonl` | 130 hand questions (dev/test) |
| `eval/generated.jsonl` | 125 generated questions, split `gen` (`scripts/make_eval_set.py`, seed 67) |
| `eval/fresh.jsonl` | 32 AI-written fresh questions f01–f32, split `fresh` (run once; now dev data) |
| `eval/heldout2.jsonl` | 30 AI-written questions h01–h30 in the style of the testers' screenshots, split `heldout2`; run once on 2026-12-04 with `--heldout2`; the result is in `04`. AI-written, not human |
| `scripts/debug_question.py` | route, evidence prompt, raw reply, verifier verdict, final answer; takes question text OR an id (m25), defaults to minilm |
| `scripts/compare_retrievers.py` | offline comparison of four ranking variants (hit@k, MRR, refusal safety) |
| `scripts/make_rating_sheet.py`, `scripts/score_ratings.py` | hand-rating sheet and scorer (see `05`) |
| `tests/` | `test_llm`, `test_baselines`, `test_gates`, `test_metrics`, `test_threezone`, `test_fuzzy`, `test_verifier_set`, `test_verifier_quotes`, `test_fresh_set`, `test_resolve_spellings`, `test_rating_sheet`, `test_words`, `test_present`, `test_concepts_hell` (includes the m14 prompt and verifier tests), `test_backend_warmup` (plus Imama's quiz/tutor tests); frontend: `answerSource.test.js`, `answerView.test.js` and Imama's |

361 backend tests (about 30 s in the sandbox, about 90 s on the user's machine because MiniLM loads) and 51 frontend tests pass with the DB built.

## Patches, in the order they were applied
Handoff-era (already in the zip): `wasl-llm`, `wasl-verify-fix`, `wasl-eval-baselines`, `wasl-llm-refusal-reasons`, `wasl-more-questions`, `wasl-gates-threshold`, `wasl-generated-sample`, `wasl-imama-questions`, `wasl-eval-metrics`, `wasl-approx-spelling`, `wasl-verifier-set`, `wasl-more-gates`, `wasl-skip-cached-delay`.
This session (2026-11-27/28, all applied and committed by the user except the last two): `wasl-allah-subject`, `wasl-debug-ids`, `wasl-rag-fixes` (quote matching, `retrieved` labelling, compare_retrievers), `wasl-top5-for-llm`, `wasl-prompt-rule10`, `wasl-fresh-questions`, `wasl-gloss-match`, `wasl-resolver-spellings`, then `wasl-rating-sheet` and `wasl-docs-update` (the notes you are reading).
2026-11-29 to 12-03 (all applied and committed): `wasl-ask-badge` (AI/database badge, startup warm-up), `wasl-assistant-update` (word lookup, per-form layout, hell topic, Allah-as-subject; built on merged `main` c6d338b, commit cf2baaa), `wasl-allah-search` (meaning search ignores Allah/God; f3c2015). Earlier drafts of the layout patch were replaced after Imama's `AI-Assistant` branch removed `AskBox.jsx`.
2026-12-03/04 (all applied and committed): `m14_extra_ayahs` (extra-ayah heading, da4a963), `docs_remeasure`, `docs_fresh`, `heldout2` (30 questions and the `--heldout2` flag), `docs_heldout2`, `docs_heldout2_fix`. The user keeps the patch files and the `debug_*.txt` outputs in the repo root on purpose.
Applying a patch twice fails harmlessly ("already exists"/"patch does not apply"); it is not an error in the code.

## Commands (verify flags with `--help`)
- Tests: `python -m pytest -q`
- Baseline comparison: `python -m eval.run_baselines` with `--retriever minilm`, `--systems`, `--no-llm`, `--with-generated --generated-sample N`, `--only TYPE...`, `--fresh`, `--heldout2`, `--delay`. Writes `eval/results/baselines.json`, `summary.json`, `error_analysis.json`. Stops after 3 consecutive provider errors. Cached and resumable; sleeps only after live calls.
- Retrieval/route eval: `python -m eval.run_eval` with `--split dev|test|gen|all`, `--with-generated`, `--llm`, `--sweep`.
- One question: `python scripts/debug_question.py m25` (id) or `"<question text>"`, `--retriever tfidf` to compare.
- Retriever comparison: `python scripts/compare_retrievers.py -v`
- Verifier fault set: `python eval/run_verifier.py [--misses]`
- Rating sheet: `python scripts/make_rating_sheet.py [--live]`, then `python scripts/score_ratings.py`
- Provider check: `python scripts/check_llm.py`
- Run the app: `uvicorn backend.main:app --reload` from the repo root (a second terminal: `cd frontend; npm run dev`). Put `WASL_RETRIEVER=minilm` in `.env` to use MiniLM for meaning questions, restart after changing `.env`.
- Frontend tests: `cd frontend; npm test` (51)
- Fresh and heldout2 runs: `python -m eval.run_baselines --retriever minilm --systems hybrid_llm --fresh` (or `--heldout2`)

## Git workflow
1. Assistant creates a patch; user runs `git apply --ignore-whitespace <patch>`.
2. User runs `python -m pytest -q`, then commits in VS Code with one combined message.
3. `.env` and `.llm_cache/` and `eval/results/` are git-ignored (confirmed in `.gitignore`).
4. Attribution for any commit the assistant itself makes: use the Co-Authored-By and Claude-Session lines the system reminder gives. The user normally commits by hand.
