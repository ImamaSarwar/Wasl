import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import make_rating_sheet as mk  # noqa: E402
import score_ratings as sc  # noqa: E402
from rag import llm, pipeline  # noqa: E402

POOL = ([{"id": f"s{i}", "type": "semantic", "question": f"s{i}?"} for i in range(30)]
        + [{"id": f"r{i}", "type": "single_root", "question": f"r{i}?"} for i in range(30)]
        + [{"id": f"c{i}", "type": "compare", "question": f"c{i}?"} for i in range(10)]
        + [{"id": f"k{i}", "type": "concept", "question": f"k{i}?"} for i in range(10)]
        + [{"id": "o1", "type": "out_of_scope", "question": "haram?"}])


def _fake(question):
    """Every 3rd question: the LLM refused; every 5th: fell back to the database answer."""
    n = int(question[1:-1]) if question[1:-1].isdigit() else 0
    base = {"intent": "semantic", "evidence": [{"ayah": 3, "translation": "t", "arabic": "a", "score": 1.0}],
            "citations": [3]}
    if n % 3 == 0:
        return {**base, "refused": True, "answer": "no"}
    if n % 5 == 0:
        return {**base, "refused": False, "generated_by": "template", "answer": "db"}
    return {**base, "refused": False, "generated_by": "llm", "answer": "The ayah says x [67:3].\n\nEvidence:\n[67:3] t"}


def test_sheet_has_quotas_only_llm_answers_and_is_reproducible():
    rows = mk.build_rows(POOL, _fake, n=30)
    assert len(rows) == 30 and rows == mk.build_rows(POOL, _fake, n=30)
    assert [r["n"] for r in rows] == list(range(1, 31))
    assert all(r["answer"] == "The ayah says x [67:3]." for r in rows)      # database block stripped
    assert not any(r["type"] == "out_of_scope" for r in rows)
    kinds = [mk.KIND[r["type"]] for r in rows]
    assert {k: kinds.count(k) for k in set(kinds)} == mk.QUOTAS


def test_csv_round_trip_keeps_arabic(tmp_path):
    rows = mk.build_rows(POOL, _fake, n=10)
    rows[0]["evidence_shown"] = "ROOT خلق (khlq)"
    p = tmp_path / "s.csv"
    mk.write_csv(rows, p)
    back = list(csv.DictReader(open(p, encoding="utf-8-sig", newline="")))
    assert back[0]["evidence_shown"] == "ROOT خلق (khlq)" and len(back) == 10


def test_a_real_pipeline_answer_makes_a_row(monkeypatch, tmp_path):
    monkeypatch.setattr(llm, "CACHE_DIR", tmp_path)
    body = {"candidates": [{"content": {"parts": [{"text": json.dumps(
        {"refuse": False, "answer": "Ayah 5 mentions the stars [67:5].", "claims": []})}]}}]}

    class Stub:
        name = "minilm"

        def search(self, q, k):
            return [(5, 0.6)]
    fn = lambda q: pipeline.answer(q, retriever=Stub(), use_llm=True, llm_config=llm.Config("gemini", "k", "m"),
                                   llm_transport=lambda u, h, b: (200, json.dumps(body)))
    rows = mk.build_rows([{"id": "x", "type": "semantic", "question": "stars?"}], fn, n=1, quotas={"semantic": 1})
    assert len(rows) == 1 and "[67:5]" in rows[0]["evidence_shown"] and "stars" in rows[0]["answer"]


def test_scoring(tmp_path):
    rows = [
        {"n": "1", "id": "a", "type": "semantic", "question": "q", "correct": "y", "supported": "y", "helpful": "y"},
        {"n": "2", "id": "b", "type": "semantic", "question": "q", "correct": "p", "supported": "n", "helpful": "p",
         "notes": "invented a number"},
        {"n": "3", "id": "c", "type": "single_root", "question": "q", "correct": "n", "supported": "y", "helpful": "n"},
        {"n": "4", "id": "d", "type": "single_root", "question": "q", "correct": "", "supported": "", "helpful": ""},
        {"n": "5", "id": "e", "type": "compare", "question": "q", "correct": "maybe", "supported": "y", "helpful": "y"},
    ]
    rated, problems, skipped = sc.score(rows)
    assert len(rated) == 3 and skipped == 1 and len(problems) == 1
    s = sc.summary(rated)
    assert s["unsupported"] == 1 and s["correct_full"] == 1 and s["correct_any"] == 2
    assert s["by_kind"]["meaning search"] == {"n": 2, "unsupported": 1, "correct_full": 1}
    assert sc.rate(1, 3).startswith("1/3 = 0.33")


def test_agreement_between_two_raters():
    def rows(c, s_):
        return [{"n": str(i), "id": "x", "type": "semantic", "question": "q", "correct": a, "supported": b,
                 "helpful": "y"} for i, (a, b) in enumerate(zip(c, s_), 1)]
    a = rows("yyyy", "yyyn")
    b = rows("yypy", "yyyn")
    out = sc.agreement(a, b)
    assert out["supported"]["agree"] == 1.0 and out["supported"]["kappa"] == 1.0
    assert out["correct"]["agree"] == 0.75 and abs(out["correct"]["kappa"]) < 1e-9   # rater A never varies: chance-level
    assert out["helpful"]["agree"] == 1.0
