"""
Score the hand-rated sheet made by scripts/make_rating_sheet.py.

    python scripts/score_ratings.py                     # eval/results/rating_sheet.csv
    python scripts/score_ratings.py path/to/sheet.csv

Reports, with 95% Wilson intervals: unsupported-claim rate (answers rated supported = n), correct rate,
helpful rate, and the same by question kind. Lists every unsupported answer so you can see what the
verifier let through. Rows you have not rated yet are ignored, and counted.
"""
import csv
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "eval"))
from metrics import wilson  # noqa: E402

KIND = {"semantic": "meaning search", "single_root": "root / word", "meaning": "root / word",
        "compare": "compare", "concept": "concept"}
SCORE = {"y": 1.0, "p": 0.5, "n": 0.0}


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _val(row, col, allowed):
    v = (row.get(col) or "").strip().lower()
    return v if v in allowed else None


def score(rows):
    rated, problems, skipped = [], [], 0
    for r in rows:
        c, s, h = _val(r, "correct", "ypn"), _val(r, "supported", "yn"), _val(r, "helpful", "ypn")
        filled = [(r.get(k) or "").strip() for k in ("correct", "supported", "helpful")]
        if not any(filled):
            skipped += 1
        elif None in (c, s, h):
            problems.append(f"row {r.get('n')} ({r.get('id')}): use y/p/n for correct and helpful, y/n for supported")
        else:
            rated.append({**r, "c": c, "s": s, "h": h})
    return rated, problems, skipped


def rate(k, n):
    lo, hi = wilson(k, n)
    return f"{k}/{n} = {k / n:.2f} [{lo:.2f}-{hi:.2f}]" if n else "n/a"


def summary(rated):
    out = {"n": len(rated),
           "unsupported": sum(r["s"] == "n" for r in rated),
           "correct_full": sum(r["c"] == "y" for r in rated),
           "correct_any": sum(r["c"] in "yp" for r in rated),
           "helpful_full": sum(r["h"] == "y" for r in rated),
           "helpful_any": sum(r["h"] in "yp" for r in rated)}
    by = defaultdict(list)
    for r in rated:
        by[KIND.get(r["type"], r["type"])].append(r)
    out["by_kind"] = {k: {"n": len(v), "unsupported": sum(x["s"] == "n" for x in v),
                          "correct_full": sum(x["c"] == "y" for x in v)} for k, v in sorted(by.items())}
    return out


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "eval" / "results" / "rating_sheet.csv"
    rated, problems, skipped = score(read(path))
    for p in problems:
        print("PROBLEM:", p)
    if not rated:
        sys.exit(f"no rated rows yet in {path} ({skipped} still blank)")
    s = summary(rated)
    n = s["n"]
    print(f"{n} rated answers ({skipped} blank rows ignored, {len(problems)} rows with bad values)\n")
    print(f"unsupported-claim rate : {rate(s['unsupported'], n)}      (the proposal's metric: lower is better)")
    print(f"correct (fully)        : {rate(s['correct_full'], n)}")
    print(f"correct (fully/partly) : {rate(s['correct_any'], n)}")
    print(f"helpful (fully)        : {rate(s['helpful_full'], n)}")
    print(f"helpful (fully/partly) : {rate(s['helpful_any'], n)}\n")
    print(f"{'kind':<16}| n  | unsupported | correct (fully)")
    for k, v in s["by_kind"].items():
        print(f"{k:<16}| {v['n']:<2} | {v['unsupported']}/{v['n']:<9} | {v['correct_full']}/{v['n']}")
    bad = [r for r in rated if r["s"] == "n"]
    if bad:
        print("\nanswers rated unsupported (the verifier let these through):")
        for r in bad:
            print(f"  #{r['n']} {r['id']}: {r['question'][:80]}")
            if (r.get("notes") or "").strip():
                print(f"      note: {r['notes'].strip()}")


if __name__ == "__main__":
    main()
