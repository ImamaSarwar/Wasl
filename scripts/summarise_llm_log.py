"""
Summarise the AI call log (logs/llm_calls.jsonl, written by rag/llm.py on every model call).

    python scripts/summarise_llm_log.py                 # whole log
    python scripts/summarise_llm_log.py --since 2026-12-05
    python scripts/summarise_llm_log.py --file path/to/llm_calls.jsonl

Shows, per purpose (assistant, tutor, quiz_feedback ...): live calls, cache hits, errors, median and 95th
percentile latency of the live calls, tokens, cost (needs LLM_PRICE_IN_PER_M / LLM_PRICE_OUT_PER_M when the
calls were made), the models and prompt versions seen, and the most recent errors. Prompts and answers are
never logged, so this file holds no questions and no secrets.
"""
import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT = ROOT / "logs" / "llm_calls.jsonl"


def load(path, since=None):
    rows = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue                                   # a half-written line is skipped, not fatal
        if since and r.get("ts", "") < since:
            continue
        rows.append(r)
    return rows


def percentile(xs, q):
    if not xs:
        return None
    xs = sorted(xs)
    k = (len(xs) - 1) * q
    lo = int(k)
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def summarise(rows):
    """-> dict with 'total' and 'by_purpose' (each: calls, live, cached, errors, latency p50/p95, tokens, cost)."""
    def block(rs):
        live = [r for r in rs if not r.get("cached")]
        ok_live = [r for r in live if r.get("status") == "ok"]
        costs = [r["cost_usd"] for r in live if r.get("cost_usd") is not None]
        return {"calls": len(rs), "live": len(live), "cached": len(rs) - len(live),
                "errors": sum(r.get("status") == "error" for r in rs),
                "retried": sum((r.get("attempts") or 0) > 1 for r in live),
                "p50_s": percentile([r["latency_s"] for r in ok_live], 0.5),
                "p95_s": percentile([r["latency_s"] for r in ok_live], 0.95),
                "tokens_in": sum(r.get("tokens_in", 0) for r in live),
                "tokens_out": sum(r.get("tokens_out", 0) for r in live),
                "cost_usd": round(sum(costs), 6) if costs and len(costs) == len(live) else None,
                "cost_per_live_call": round(sum(costs) / len(live), 6) if costs and len(costs) == len(live) and live else None,
                "models": dict(Counter(r.get("model") for r in rs)),
                "prompt_versions": dict(Counter(r.get("prompt_version") for r in rs))}
    by = defaultdict(list)
    for r in rows:
        by[r.get("purpose", "unknown")].append(r)
    return {"total": block(rows), "by_purpose": {k: block(v) for k, v in sorted(by.items())}}


def _fmt(x, nd=2):
    return "-" if x is None else f"{x:.{nd}f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default=str(DEFAULT))
    ap.add_argument("--since", default=None, help="only calls at or after this date/time, e.g. 2026-12-05")
    a = ap.parse_args()
    if not Path(a.file).exists():
        sys.exit(f"No call log at {a.file}. It is created the first time the app or an eval calls the model.")
    rows = load(a.file, a.since)
    if not rows:
        sys.exit("The call log has no calls in that range.")
    sm = summarise(rows)
    t = sm["total"]
    print(f"AI call log: {t['calls']} calls ({t['live']} live, {t['cached']} from cache), "
          f"{t['errors']} errors, {t['retried']} live calls needed a retry")
    print(f"{'purpose':<18}| {'live':>5} {'cache':>5} {'err':>4} | {'p50 s':>6} {'p95 s':>6} | "
          f"{'tok in':>8} {'tok out':>8} | {'USD':>8} {'USD/call':>9}")
    for name, b in list(sm["by_purpose"].items()) + [("ALL", t)]:
        print(f"{name:<18}| {b['live']:>5} {b['cached']:>5} {b['errors']:>4} | {_fmt(b['p50_s']):>6} "
              f"{_fmt(b['p95_s']):>6} | {b['tokens_in']:>8} {b['tokens_out']:>8} | "
              f"{_fmt(b['cost_usd'], 4):>8} {_fmt(b['cost_per_live_call'], 5):>9}")
    if t["cost_usd"] is None:
        print("(cost needs LLM_PRICE_IN_PER_M and LLM_PRICE_OUT_PER_M set when the calls are made)")
    print("models:          ", ", ".join(f"{k} x{v}" for k, v in t["models"].items()))
    print("prompt versions: ", ", ".join(f"{k} x{v}" for k, v in t["prompt_versions"].items()))
    errs = [r for r in rows if r.get("status") == "error"][-5:]
    if errs:
        print("\nlast errors:")
        for r in errs:
            print(f"  {r['ts']}  {r.get('purpose')}  {r.get('error')}")


if __name__ == "__main__":
    main()
