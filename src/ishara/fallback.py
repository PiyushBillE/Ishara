"""Spelling-only fallback for when Param 2 cannot be reached (API down, network drop, or after the event).

No model: rapidfuzz `ratio` between the typed text and the sign LABELS only (gloss anchors in English, Hindi,
Hinglish and Marathi). It needs a near-exact spelling (FALLBACK_MIN), so it answers single words like
"pani", "पाणी" or "doctor" and declines sentences and other languages. The app shows these results with their
own label ("Spelling match"), never as Param 2 results.
"""
import numpy as np
from rapidfuzz import fuzz, process

from ishara.index import load_index, load_signs
from ishara.normalize import normalize

FALLBACK_MIN = 88   # rapidfuzz ratio (0-100) a label must reach
FALLBACK_K = 3
FALLBACK_GAP = 5    # also show other labels within this many points of the best ("kal": yesterday, tomorrow)


def spelling_match(query: str, k: int = FALLBACK_K) -> list[dict]:
    q = normalize(query)
    if len(q) < 2:
        return []
    ix = load_index()
    rows = np.flatnonzero(ix["kind"] == "gloss")
    texts = ix["text"][rows].tolist()
    best: dict[int, tuple[float, int]] = {}  # sign index -> (score, anchor row)
    for _, score, j in process.extract(q, texts, scorer=fuzz.ratio, limit=40, score_cutoff=FALLBACK_MIN):
        a = int(rows[j])
        si = int(ix["sign_idx"][a])
        if score > best.get(si, (-1.0, 0))[0]:
            best[si] = (float(score), a)
    signs = load_signs().set_index("sign_id")
    out = []
    ranked = sorted(best.items(), key=lambda kv: -kv[1][0])
    top = ranked[0][1][0] if ranked else 0
    for si, (score, a) in [x for x in ranked if x[1][0] >= top - FALLBACK_GAP][:k]:  # near-ties only
        sid = str(ix["signs"][si])
        s = signs.loc[sid]
        out.append({
            "sign_id": sid, "score": score / 100,
            "why_text": str(ix["text"][a]), "why_lang": str(ix["lang"][a]), "why_kind": "gloss",
            "gloss_en": s.gloss_en, "gloss_hi": s.gloss_hi, "meaning_en": s.meaning_en, "category": s.category,
            "drive_file_id": s.drive_file_id, "file_name": s.file_name, "local_clip": s.local_clip,
            "confidence": "spelling", "close": [],
        })
    return out


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    for r in spelling_match(" ".join(sys.argv[1:]) or "pani"):
        print(f"{r['gloss_en']:20} {r['score']:.2f}  via {r['why_lang']} “{r['why_text']}”")
