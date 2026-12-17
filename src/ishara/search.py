"""Find signs for a query: embed the query (with instruction), dot product against all anchors,
best anchor per sign (max), top-K signs with the winning anchor as the "why".
Each result also gets a confidence level (High / Medium / Low, thresholds in config) and up to
CLOSE_MAX "close but different" signs (nearest other signs by anchor centroid, not already shown).

CLI: python -m ishara.search "pani"
"""
import sys

import numpy as np

from ishara import config
from ishara.embed import embed
from ishara.index import load_index, load_signs, sign_similarity
from ishara.normalize import normalize
from ishara.script_detect import detect_script


def confidence(score: float) -> str:
    if score >= config.HIGH_THRESHOLD:
        return "high"
    return "medium" if score >= config.LOW_THRESHOLD else "low"


def is_confident(results: list[dict]) -> bool:
    """False means the app should abstain: no confident match for this query."""
    return bool(results) and results[0]["confidence"] != "low"


def close_signs(si: int, exclude: set[int], signs) -> list[dict]:
    ix = load_index()
    sims = sign_similarity()[si]
    out = []
    for j in np.argsort(-sims):
        if sims[j] < config.CLOSE_SIM or len(out) >= config.CLOSE_MAX:
            break
        if j in exclude:
            continue
        s = signs.loc[str(ix["signs"][j])]
        out.append({"sign_id": str(ix["signs"][j]), "gloss_en": s.gloss_en, "gloss_hi": s.gloss_hi,
                    "meaning_en": s.meaning_en, "sim": float(sims[j])})
    return out


def search(query: str, k: int = config.TOP_K, call_site: str = "search") -> list[dict]:
    q = normalize(query)
    if not q:
        return []
    ix = load_index()
    qv = embed([q], "query", call_site=call_site)[0]
    scores = ix["vectors"] @ qv
    best = np.full(len(ix["signs"]), -np.inf, dtype=np.float32)
    np.maximum.at(best, ix["sign_idx"], scores)
    # Same-script preference: names written in the query's own script rank slightly ahead, so a Hindi query is not
    # pulled to a near-identical-scoring name in another script. Shown scores and confidence stay raw cosine.
    ranked = scores + config.SCRIPT_BONUS * (ix["script"] == detect_script(q))
    rbest = np.full(len(ix["signs"]), -np.inf, dtype=np.float32)
    np.maximum.at(rbest, ix["sign_idx"], ranked)
    top = np.argsort(-rbest)[:k]
    signs = load_signs().set_index("sign_id")
    out = []
    for si in top:
        rows = np.flatnonzero(ix["sign_idx"] == si)
        a = rows[np.argmax(ranked[rows])]
        sid = str(ix["signs"][si])
        s = signs.loc[sid]
        out.append({
            "sign_id": sid, "score": float(best[si]),
            "why_text": str(ix["text"][a]), "why_lang": str(ix["lang"][a]), "why_kind": str(ix["kind"][a]),
            "gloss_en": s.gloss_en, "gloss_hi": s.gloss_hi, "meaning_en": s.meaning_en, "category": s.category,
            "drive_file_id": s.drive_file_id, "file_name": s.file_name, "local_clip": s.local_clip,
            "confidence": confidence(float(best[si])), "close": close_signs(si, set(top.tolist()), signs),
        })
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    query = " ".join(sys.argv[1:]) or "pani"
    for i, r in enumerate(search(query), 1):
        print(f"{i}. {r['gloss_en']} / {r['gloss_hi']}  score {r['score']:.3f}  "
              f"{r['confidence'].upper()}  (why: {r['why_kind']} '{r['why_text']}' [{r['why_lang']}])"
              + (f"  close: {', '.join(c['sign_id'] for c in r['close'])}" if r["close"] else ""))
