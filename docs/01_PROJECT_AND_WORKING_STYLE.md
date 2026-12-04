# Project and working style

## Project
- **Name:** Wasl, also called Quran Root Explorer. Scope is one surah, Al-Mulk (67), 30 ayahs.
- **Idea:** a learner asks about Arabic roots, word forms, lemmas and meanings in the surah. Answers come from a SQLite database of the surah, with an LLM allowed only to phrase answers from retrieved evidence. Every claim is checked by a verifier. If the LLM fails or is unverifiable, a database-only answer is shown.
- **Course:** GenAI, AI-4009, FAST-NUCES. Pure Product track. Final deliverable: a system demonstration paper (plus live demo).
- **Assignment 3 requirement:** "AI Evaluation Slides or Dashboard" (test sets, metrics, baselines S1–S4, error analysis with at least 10 grouped failures, latency and cost). **Submitted**, cost slide included.

## People and split of work
- **Huzaifa (the user):** RAG, LLM generation, verifier, evaluation harness, question sets, baselines, metrics, proposal edits. Uses Windows PowerShell and VS Code.
- **Imama Sarwar:** data, backend, frontend, learning mode, quiz (with AI feedback), Root Tutor, dashboard, deployment. She wrote 46 held-out questions (ids i01–i46), now consumed by tuning.
- **Dr. Akhtar Jamil:** supervisor.

## Standing constraints (from the user)
1. API key lives only in the git-ignored `.env`. Never paste the key in chat, commits or screenshots. A Hugging Face token is NOT needed.
2. The user commits one combined message per round (VS Code or PowerShell `git add -A; git commit; git push`). The assistant delivers code as **patches** the user applies (`git apply --ignore-whitespace <patch>`), built against the **latest `main` on GitHub** and verified with `git apply --check` on a fresh clone. The user keeps patch files in the repo root, so `git add -A` commits them; that is fine. Do not commit or push unless asked.
3. Instructions: step by step, PowerShell-friendly, **plain English with copyable code blocks** (multi-line blocks are fine). Earlier chats used Hinglish; the user asked for normal English on 2026-11-27.
4. Keep held-out questions honest. Any question used for tuning, or whose failures were seen and then fixed, becomes dev data.
5. Never invent numbers. Costs need real token prices supplied by the user (already supplied and used for the cost slide; the user said to ignore the cost slide now).
6. Fix proposal overclaims; keep the proposal consistent with what is built. Earlier the user said not to update documents; **on 2026-12-04 he declared the project finished and asked for the README, `docs/00`-`06` and the Word deliverables in `docs/` to be brought up to date (done)**. The proposal, the system demonstration paper and the slide/pitch PDFs were not touched and still show older numbers.

## How the assistant should work with this user
- Quality over speed; the main deadline is far away, but the user has asked to finish the RAG/LLM work soon.
- Explain what a result means honestly, including misses and weak comparisons (small samples, wide intervals, dev vs fresh data). Do not claim differences that sit inside the intervals.
- The assistant's sandbox cannot call Gemini, and cannot download MiniLM (the proxy blocks Hugging Face). Anything needing either is run by the user locally; the user pastes the output (or attaches a txt file).
- The sandbox CAN `git clone https://github.com/ImamaSarwar/Wasl.git` (worked on 2026-11-28) and can build the SQLite DB (`python scripts/build_db.py`, then `python -I -m pytest -q`). The DB is git-ignored and must be rebuilt in every new sandbox.
- A stop hook sometimes asks to commit/push; decline, the user commits by hand.
- Testers (Imama's group) send screenshots of the running app with feedback, often in Hinglish; read every screenshot, reproduce the problem offline with `pipeline.answer(...)` before changing code, and say plainly which items are bugs and which are AI judgement.
- Before giving a command, check it against the code (`--help`, the script's arguments). Two wrong commands were given in this project from stale notes (see `06`).

## Environment on the user's machine
- `.env` holds the Gemini key and `LLM_MODEL=gemini-3.5-flash-lite` (free tier). `gemini-3.8-flash` timed out; `gemini-3.6-flash` is better at refusals but slow (median 12 s, p95 58 s in one run) and times out/503s. Demo recommendation: flash-lite.
- Override the model for one run: `$env:LLM_MODEL = "gemini-3.6-flash"`.
- Redirecting Python output to a file in PowerShell breaks on Arabic (cp1252). Use `$env:PYTHONUTF8 = "1"` and `... 2>&1 | Out-File -Encoding utf8 file.txt` (the user also ran `setx PYTHONUTF8 1`).
- The Hugging Face "unauthenticated requests" warning when MiniLM loads is harmless. `$env:HF_HUB_OFFLINE = "1"` silences it and makes retrieval work offline once the model is cached.
- The Gemini free-tier daily quota ran out repeatedly; evals are cached (`.llm_cache/`) and resumable. A retry loop is used for long runs:
```powershell
for ($i=1; $i -le 6; $i++) { python -m eval.run_baselines <flags>; if ($LASTEXITCODE -eq 0) { break }; Write-Host "Stopped, waiting 5 minutes (try $i of 6)..."; Start-Sleep -Seconds 300 }
```
