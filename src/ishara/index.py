"""Anchor index: every anchor text (gloss, meaning, examples) of every sign -> one row of a vector matrix.

Anchors come from data/signs.csv (gloss_en, gloss_hi, meaning_en) and data/anchors/*.csv (T7).
Anchors are embedded as DOCUMENTS (no instruction). Saved to cache/vectors.npz.
"""
from functools import lru_cache

import numpy as np
import pandas as pd

from ishara import config
from ishara.script_detect import detect_script
from ishara.embed import embed
from ishara.normalize import normalize

ANCHOR_COLUMNS = ["sign_id", "lang", "script", "kind", "text"]


def load_signs() -> pd.DataFrame:
    return pd.read_csv(config.SIGNS_CSV, keep_default_na=False, dtype=str)


def load_anchors() -> pd.DataFrame:
    signs = load_signs()
    rows = []
    for s in signs.itertuples(index=False):
        rows.append((s.sign_id, "en", "Latn", "gloss", s.gloss_en))
        rows.append((s.sign_id, "hi", "Deva", "gloss", s.gloss_hi))
        rows.append((s.sign_id, "en", "Latn", "meaning", f"{s.gloss_en}: {s.meaning_en}"))
    df = pd.DataFrame(rows, columns=ANCHOR_COLUMNS)
    files = sorted(config.ANCHORS_DIR.glob("*.csv"))
    if files:
        extra = pd.concat([pd.read_csv(f, keep_default_na=False, dtype=str) for f in files], ignore_index=True)
        extra = extra[extra.sign_id.isin(set(signs.sign_id))]
        df = pd.concat([df, extra[ANCHOR_COLUMNS]], ignore_index=True)
    df["text"] = df.text.map(normalize)
    df = df[df.text != ""].drop_duplicates(["sign_id", "text"]).reset_index(drop=True)
    return df


def build() -> dict:
    anchors = load_anchors()
    vecs = embed(anchors.text.tolist(), "document", call_site="build_index")
    config.CACHE_DIR.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        config.VECTORS_NPZ,
        vectors=vecs.astype(np.float16),
        sign_id=anchors.sign_id.to_numpy(str), lang=anchors.lang.to_numpy(str),
        kind=anchors.kind.to_numpy(str), text=anchors.text.to_numpy(str),
        dims=np.array(vecs.shape[1]),
    )
    _load_index.cache_clear()
    return {"anchors": len(anchors), "signs": anchors.sign_id.nunique(), "dims": vecs.shape[1]}


def index_version() -> float:
    """Changes when build_index.py rewrites the index, so caches reload after a deploy without a restart."""
    return config.VECTORS_NPZ.stat().st_mtime + config.PHRASE_VECTORS_NPZ.stat().st_mtime


def load_index() -> dict:
    return _load_index(config.VECTORS_NPZ.stat().st_mtime)


@lru_cache(maxsize=1)
def _load_index(_mtime: float) -> dict:
    z = np.load(config.VECTORS_NPZ, allow_pickle=False)
    sign_id = z["sign_id"]
    uniq, sign_idx = np.unique(sign_id, return_inverse=True)
    return {
        "vectors": z["vectors"].astype(np.float32), "sign_id": sign_id, "lang": z["lang"],
        "kind": z["kind"], "text": z["text"], "signs": uniq, "sign_idx": sign_idx, "dims": int(z["dims"]),
        "script": np.array([detect_script(str(t)) for t in z["text"]]),  # Unicode ranges, for the same-script preference
    }


def sign_centroids() -> np.ndarray:
    """One L2-normalised vector per sign: the mean of its anchor vectors (order = load_index()["signs"])."""
    return _sign_centroids(config.VECTORS_NPZ.stat().st_mtime)


@lru_cache(maxsize=1)
def _sign_centroids(_mtime: float) -> np.ndarray:  # keyed on the index file, like load_index
    ix = load_index()
    c = np.zeros((len(ix["signs"]), ix["vectors"].shape[1]), dtype=np.float32)
    np.add.at(c, ix["sign_idx"], ix["vectors"])
    return c / np.linalg.norm(c, axis=1, keepdims=True)


def sign_similarity() -> np.ndarray:
    """Sign x sign cosine of anchor centroids (order = load_index()["signs"]); diagonal set to -1."""
    return _sign_similarity(config.VECTORS_NPZ.stat().st_mtime)


@lru_cache(maxsize=1)
def _sign_similarity(_mtime: float) -> np.ndarray:
    c = sign_centroids()
    s = c @ c.T
    np.fill_diagonal(s, -1.0)
    return s
