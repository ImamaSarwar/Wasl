# Wasl handoff: start here

Updated 2026-12-03 so a new chat can pick the project up with nothing lost. It replaces the 2026-11-29 version.

## What this is
Wasl (Quran Root Explorer) for **Surah Al-Mulk (67)**. Course project for GenAI (AI-4009, FAST-NUCES). Pure Product track; the final deliverable is a system demonstration paper plus a live demo. Supervisor: Dr. Akhtar Jamil.

- **Huzaifa** (huzaifastarburst27@gmail.com, git `HuzaM1001`): owns the RAG / LLM part. This is the user in the chat.
- **Imama Sarwar**: owns data, backend, frontend, learning mode, quiz, Root Tutor, dashboard, deployment. Repo: https://github.com/ImamaSarwar/Wasl

Assignment 3 (the "AI Evaluation Slides or Dashboard") is **submitted**, including the cost slide. The main deadline is far away, so quality beats speed.

## Where things stand (one paragraph)
The RAG + LLM pipeline is functionally complete and tested (276 backend tests, 51 frontend tests): scope gates, a resolver with approximate spelling, root/concept/semantic evidence from SQLite, a three-zone MiniLM retriever, optional Gemini wording, a verifier, and a database-only fallback. The evaluation is done and committed: five-system comparison on 170 questions, a 32-question AI-written fresh set, a retriever comparison, and a 480-draft verifier fault set. The hand-rating of 30 answers is **done** (unsupported-claim rate 1/30 by the user, 2/30 by an AI second rater; see `04`). Since 2026-11-29 the assistant is also **in the app**: Imama's floating chat panel (`ChatWidget.jsx`) shows an AI/database badge, a headline with the evidence split per word form, and the note last; any word as written in an ayah (Arabic or transliteration) now resolves; Hell and Allah-as-subject questions were fixed after tester feedback (see `06`). The 170-question numbers in `04` were **not re-measured after this round** (one re-run is on the list in `05`). What is still missing is a **human-written fresh test batch** from Imama and the final proposal/paper/slide updates (deferred on purpose by the user).

## Files in this handoff
| File | What it holds |
|---|---|
| `01_PROJECT_AND_WORKING_STYLE.md` | Project, constraints, how the user wants to be helped |
| `02_SYSTEM_ARCHITECTURE.md` | How the RAG pipeline works, thresholds, verifier, LLM client |
| `03_CODE_FILES_AND_WORKFLOW.md` | Every file and patch, tests, commands, git workflow |
| `04_EVALUATION_RESULTS.md` | Test sets, all measured numbers, error analysis, targets |
| `05_NEXT_STEPS.md` | Prioritised roadmap, known issues, open questions |
| `06_DELIVERABLES_AND_DECISIONS.md` | Proposal, decks, decisions, bugs already fixed, lessons |

## Honest caveats
- Numbers in `04` were pasted by the user from real runs (the exact figures are in `eval/results/*.json` on the user's machine, which is git-ignored). Nothing was run against Gemini from the assistant's sandbox.
- Flags are listed from the code; run `python -m eval.run_baselines --help` (and the same for other scripts) before relying on one.
- The user keeps the applied `wasl-*.patch` files in the repo root on purpose; do not delete them or tell him to.
- Imama merges branches into `main` between sessions: **clone `main` and check `git log` before building any patch** (the Ask box was replaced by `ChatWidget.jsx` on 2026-11-29 and a patch built on the old state would have conflicted).
- The assistant has not reviewed Imama's Root Tutor (`rag/tutor.py`, `rag/tutor_verify.py`) or quiz feedback (`rag/quiz_feedback.py`) in depth; they exist with their own tests and verifier.

## Paste this as the first message in the new chat
> I am Huzaifa, continuing the Wasl project (Quran Root Explorer, Surah Al-Mulk, GenAI course AI-4009). I own the RAG/LLM part; Imama Sarwar owns data, backend, frontend and deployment (repo ImamaSarwar/Wasl). Assignment 3 is submitted. I am attaching handoff notes 00–06 and the current repo zip. Please read them all first, then confirm the state in five lines and start on the first item in `05_NEXT_STEPS.md`. I use PowerShell and VS Code, commit via VS Code in one combined message, and want plain English with copyable code blocks. Never put my API key in chat, commits or screenshots.
