"""eval/fresh.jsonl must stay a clean, untouched test set: valid labels, no overlap with the tuning sets."""
import json
from pathlib import Path

from backend import queries

EVAL = Path(__file__).resolve().parent.parent / "eval"


def _load(name):
    return [json.loads(l) for l in (EVAL / name).read_text(encoding="utf-8").splitlines() if l.strip()]


FRESH = _load("fresh.jsonl")


def test_ids_are_unique_and_the_split_is_fresh():
    assert len({q["id"] for q in FRESH}) == len(FRESH) >= 30
    assert {q["split"] for q in FRESH} == {"fresh"}


def test_no_question_is_also_in_the_dev_test_or_generated_sets():
    old = {q["question"].strip().lower() for f in ("questions.jsonl", "generated.jsonl") for q in _load(f)}
    assert not [q["id"] for q in FRESH if q["question"].strip().lower() in old]


def test_labels_point_at_real_roots_and_ayahs():
    roots = {r["root"] for r in queries._rows("SELECT DISTINCT root FROM words WHERE root IS NOT NULL")}
    for q in FRESH:
        e = q["expect"]
        for r in e.get("roots", []) + e.get("roots_include", []):
            assert r in roots, (q["id"], r)
        for a in e.get("relevant", []):
            assert 1 <= a <= 30, q["id"]


def test_the_default_runs_never_include_the_fresh_set():
    from eval import run_baselines  # noqa: F401  (import only: --fresh must be opt-in)
    src = (EVAL / "run_baselines.py").read_text(encoding="utf-8")
    assert 'if a.fresh else' in src and '"fresh.jsonl",) if a.with_generated' not in src
