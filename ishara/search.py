"""Find signs for a query: embed the query (with instruction), dot product against all anchors,
best anchor per sign (max), top-K signs with the winning anchor as the "why".

CLI: python -m ishara.search "pani"
"""
import sys

import numpy as np

from ishara import config
from ishara.embed import embed
from ishara.index import load_index, load_signs
from ishara.normalize import normalize


def search(query: str, k: int = config.TOP_K, call_site: str = "search") -> list[dict]:
    q = normalize(query)
    if not q:
        return []
    ix = load_index()
    qv = embed([q], "query", call_site=call_site)[0]
    scores = ix["vectors"] @ qv
    best = np.full(len(ix["signs"]), -np.inf, dtype=np.float32)
    np.maximum.at(best, ix["sign_idx"], scores)
    top = np.argsort(-best)[:k]
    signs = load_signs().set_index("sign_id")
    out = []
    for si in top:
        rows = np.flatnonzero(ix["sign_idx"] == si)
        a = rows[np.argmax(scores[rows])]
        sid = str(ix["signs"][si])
        s = signs.loc[sid]
        out.append({
            "sign_id": sid, "score": float(best[si]),
            "why_text": str(ix["text"][a]), "why_lang": str(ix["lang"][a]), "why_kind": str(ix["kind"][a]),
            "gloss_en": s.gloss_en, "gloss_hi": s.gloss_hi, "meaning_en": s.meaning_en, "category": s.category,
            "drive_file_id": s.drive_file_id, "file_name": s.file_name, "local_clip": s.local_clip,
        })
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    query = " ".join(sys.argv[1:]) or "pani"
    for i, r in enumerate(search(query), 1):
        print(f"{i}. {r['gloss_en']} / {r['gloss_hi']}  score {r['score']:.3f}  "
              f"(why: {r['why_kind']} '{r['why_text']}' [{r['why_lang']}])")
