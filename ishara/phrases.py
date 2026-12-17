"""Everyday phrases: a whole sentence is matched as a whole to one of the curated phrases in data/phrases.csv,
which carries a fixed sign sequence. Nothing is generated: the sequence is the curated one.

Phrase anchors (data/phrase_anchors/*.csv: the phrase in hi, hi-Latn, mr, en) are embedded as DOCUMENTS
(no instruction) -> cache/phrase_vectors.npz. The query gets the same query instruction as sign search.
CLI: python -m ishara.phrases "pani pilao"
"""
import sys
from functools import lru_cache

import numpy as np
import pandas as pd

from ishara import config
from ishara.embed import embed
from ishara.index import load_signs
from ishara.normalize import normalize


def load_phrases() -> pd.DataFrame:
    return pd.read_csv(config.PHRASES_CSV, keep_default_na=False, dtype=str)


def load_phrase_anchors() -> pd.DataFrame:
    files = sorted(config.PHRASE_ANCHORS_DIR.glob("*.csv"))
    pa = pd.concat([pd.read_csv(f, keep_default_na=False, dtype=str) for f in files], ignore_index=True)
    pa = pa[pa.phrase_id.isin(set(load_phrases().phrase_id))]
    pa["text"] = pa.text.map(normalize)
    return pa[pa.text != ""].drop_duplicates(["phrase_id", "text"]).reset_index(drop=True)


def build() -> dict:
    pa = load_phrase_anchors()
    vecs = embed(pa.text.tolist(), "document", call_site="build_phrase_index")
    np.savez_compressed(config.PHRASE_VECTORS_NPZ, vectors=vecs.astype(np.float16),
                        phrase_id=pa.phrase_id.to_numpy(str), lang=pa.lang.to_numpy(str),
                        text=pa.text.to_numpy(str), dims=np.array(vecs.shape[1]))
    _load_phrase_index.cache_clear()
    return {"anchors": len(pa), "phrases": pa.phrase_id.nunique()}


def load_phrase_index() -> dict:
    return _load_phrase_index(config.PHRASE_VECTORS_NPZ.stat().st_mtime)


@lru_cache(maxsize=1)
def _load_phrase_index(_mtime: float) -> dict:
    z = np.load(config.PHRASE_VECTORS_NPZ, allow_pickle=False)
    uniq, idx = np.unique(z["phrase_id"], return_inverse=True)
    return {"vectors": z["vectors"].astype(np.float32), "lang": z["lang"], "text": z["text"],
            "phrases": uniq, "phrase_idx": idx}


def confidence(score: float) -> str:
    if score >= config.PHRASE_HIGH:
        return "high"
    return "medium" if score >= config.PHRASE_LOW else "low"


def search_phrases(query: str, k: int = config.PHRASE_TOP_K, call_site: str = "phrases") -> list[dict]:
    q = normalize(query)
    if not q:
        return []
    ix = load_phrase_index()
    scores = ix["vectors"] @ embed([q], "query", call_site=call_site)[0]
    best = np.full(len(ix["phrases"]), -np.inf, dtype=np.float32)
    np.maximum.at(best, ix["phrase_idx"], scores)
    phrases = load_phrases().set_index("phrase_id")
    signs = load_signs().set_index("sign_id")
    out = []
    for pi in np.argsort(-best)[:k]:
        rows = np.flatnonzero(ix["phrase_idx"] == pi)
        a = rows[np.argmax(scores[rows])]
        pid = str(ix["phrases"][pi])
        p = phrases.loc[pid]
        seq = []
        for sid in p.sign_sequence.split("|"):
            s = signs.loc[sid]
            seq.append({"sign_id": sid, "gloss_en": s.gloss_en, "gloss_hi": s.gloss_hi, "meaning_en": s.meaning_en,
                        "drive_file_id": s.drive_file_id, "local_clip": s.local_clip})
        out.append({"phrase_id": pid, "context": p.context, "text_en": p.text_en, "score": float(best[pi]),
                    "confidence": confidence(float(best[pi])), "why_text": str(ix["text"][a]),
                    "why_lang": str(ix["lang"][a]), "sequence": seq,
                    "sequence_reviewed": p.sequence_reviewed_by != ""})
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for i, r in enumerate(search_phrases(" ".join(sys.argv[1:]) or "pani pilao"), 1):
        print(f"{i}. {r['text_en']} [{r['phrase_id']}] {r['score']:.3f} {r['confidence'].upper()} "
              f"why '{r['why_text']}' [{r['why_lang']}] -> {' · '.join(s['gloss_en'].upper() for s in r['sequence'])}")
