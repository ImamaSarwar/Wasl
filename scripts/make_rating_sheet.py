"""
Make a sheet for hand-rating Wasl's answers (the unsupported-claim rate the proposal promises).

    python scripts/make_rating_sheet.py                 # 30 answers, from the reply cache (free, no quota)
    python scripts/make_rating_sheet.py --live          # allow live Gemini calls for questions not cached

It picks answerable questions (dev, test, fresh and generated sets) in a fixed random order, runs the real
pipeline with the LLM, keeps the answers the LLM actually wrote and the verifier accepted, and writes
eval/results/rating_sheet.csv. Open it in Excel, read each answer NEXT TO the evidence column (the exact
text the model was shown) and fill in the three blank columns:

    correct    y / p / n   is the answer right? (p = partly)
    supported  y / n       does EVERY statement in the answer come from the evidence shown? (one outside
                           fact, number or quote = n)
    helpful    y / p / n   would a learner be satisfied?

Then score it:  python scripts/score_ratings.py
Rate it yourself first, then ask a second person (Imama) to rate a subset blind, to report agreement.
"""
import argparse
import csv
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from rag import generate, llm, pipeline, retrieve  # noqa: E402

FILES = ("questions.jsonl", "fresh.jsonl", "generated.jsonl")
# how many answers of each kind to rate (30 in total)
QUOTAS = {"semantic": 10, "root": 10, "compare": 5, "concept": 5}
KIND = {"semantic": "semantic", "single_root": "root", "meaning": "root", "compare": "compare", "concept": "concept"}
COLUMNS = ["n", "id", "type", "question", "route", "answer", "evidence_shown", "correct", "supported", "helpful",
           "notes"]


def load_pool(root=ROOT):
    qs = []
    for f in FILES:
        p = Path(root) / "eval" / f
        if p.exists():
            qs += [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    return [q for q in qs if q["type"] in KIND]


def llm_part(text):
    """The model's own wording, without the database 'Evidence:' block that is appended after it."""
    return text.split("\n\nEvidence:\n", 1)[0].strip()


def build_rows(pool, answer_fn, n=30, seed=67, quotas=None):
    quotas = dict(quotas or QUOTAS)
    scale = n / sum(quotas.values())
    want = {k: max(1, round(v * scale)) for k, v in quotas.items()}
    got = {k: 0 for k in want}
    order = [q for q in pool if q["type"] in KIND]       # refusal-type questions have no answer to rate
    random.Random(seed).shuffle(order)
    rows = []
    for q in order:
        kind = KIND[q["type"]]
        if got[kind] >= want[kind]:
            continue
        r = answer_fn(q["question"])
        if r["refused"] or r.get("generated_by") != "llm":
            continue                                    # nothing written by the LLM to rate
        shown = generate.format_evidence(r["intent"], r["evidence"], r.get("extra"))
        rows.append({"id": q["id"], "type": q["type"], "question": q["question"], "route": r["intent"],
                     "answer": llm_part(r["answer"]), "evidence_shown": shown,
                     "correct": "", "supported": "", "helpful": "", "notes": ""})
        got[kind] += 1
        if sum(got.values()) >= sum(want.values()):
            break
    random.Random(seed + 1).shuffle(rows)               # do not rate in question-type blocks
    for i, row in enumerate(rows, 1):
        row["n"] = i
    return rows


def write_csv(rows, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:      # utf-8-sig: Excel shows the Arabic
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)


def _no_network(url, headers, body):
    raise llm.LLMError("not in the reply cache (run with --live to call the model)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", type=int, default=30)
    ap.add_argument("--seed", type=int, default=67)
    ap.add_argument("--retriever", default="minilm")
    ap.add_argument("--live", action="store_true", help="allow live LLM calls when a reply is not cached")
    ap.add_argument("--out", default=str(ROOT / "eval" / "results" / "rating_sheet.csv"))
    a = ap.parse_args()

    cfg = llm.get_config()
    if cfg is None:
        sys.exit("The LLM is not configured (.env).")
    ret = retrieve.get_retriever(a.retriever)

    def answer_fn(question):
        return pipeline.answer(question, retriever=ret, use_llm=True, llm_config=cfg,
                               llm_transport=None if a.live else _no_network)

    rows = build_rows(load_pool(), answer_fn, n=a.n, seed=a.seed)
    write_csv(rows, Path(a.out))
    print(f"wrote {len(rows)} answers to {a.out}")
    if len(rows) < a.n and not a.live:
        print(f"only {len(rows)} of {a.n}: the rest are not in the reply cache. Add --live to fill them up.")


if __name__ == "__main__":
    main()
