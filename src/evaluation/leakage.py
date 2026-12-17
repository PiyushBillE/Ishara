"""Test-set leakage check: is any human test query (nearly) identical to an anchor text?

If a query is copied from an anchor, search finds it trivially and the score is inflated.
Called ONLY by src/evaluation/run_eval.py (test-set rule: no other code reads the queries). It reports counts and query_ids, never query text.
"""
import sys
from pathlib import Path

import pandas as pd
from rapidfuzz import fuzz, process

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ishara.normalize import normalize  # noqa: E402

NEAR = 95  # rapidfuzz ratio (0-100) at or above which a query counts as a near copy


def leakage_report(queries: pd.DataFrame, anchor_texts: list[str]) -> dict:
    """queries needs columns query_id, query. Returns {'exact': [ids], 'near': [ids], 'n': len(queries)}."""
    anchors = sorted({normalize(t) for t in anchor_texts})
    anchor_set = set(anchors)
    exact, near = [], []
    for qid, q in zip(queries.query_id, queries["query"]):
        nq = normalize(q)
        if nq in anchor_set:
            exact.append(qid)
            continue
        hit = process.extractOne(nq, anchors, scorer=fuzz.ratio, score_cutoff=NEAR)
        if hit:
            near.append(qid)
    return {"n": len(queries), "exact": exact, "near": near}


def summary_line(rep: dict, name: str) -> str:
    return (f"Leakage ({name}): {len(rep['exact'])} exact and {len(rep['near'])} near-copies "
            f"of anchor texts out of {rep['n']} queries")
