"""Explore by meaning: group the signs by their Param 2 vectors with spherical k-means, written in numpy
(no scikit-learn). Uses the cached sign vectors only: no model call. Each group is named after its most
central sign (closest to the group centre). Deterministic: fixed seed, best of N_INIT restarts.
CLI: python -m ishara.clusters
"""
import sys
from functools import lru_cache

import numpy as np

from ishara import config
from ishara.index import load_index, load_signs, sign_centroids


def spherical_kmeans(x: np.ndarray, k: int, seed: int = 0, n_init: int = 10, iters: int = 100):
    """x: (n, d) L2-normalised rows. Returns (labels, centres, total cosine similarity to own centre)."""
    rng = np.random.default_rng(seed)
    best = None
    for _ in range(n_init):
        # k-means++ start, using cosine distance (1 - similarity)
        centres = [x[rng.integers(len(x))]]
        for _ in range(1, k):
            d = 1 - np.max(x @ np.array(centres).T, axis=1)
            d = np.clip(d, 0, None) ** 2
            centres.append(x[rng.choice(len(x), p=d / d.sum())])
        c = np.array(centres)
        labels = None
        for _ in range(iters):
            new = np.argmax(x @ c.T, axis=1)
            if labels is not None and np.array_equal(new, labels):
                break
            labels = new
            for j in range(k):
                members = x[labels == j]
                if len(members):  # empty group: keep its old centre
                    m = members.sum(0)
                    c[j] = m / np.linalg.norm(m)
        score = float(np.sum(np.max(x @ c.T, axis=1)))
        if best is None or score > best[2]:
            best = (labels, c, score)
    return best


def purity(labels: np.ndarray, truth: np.ndarray) -> float:
    """Share of signs whose group's most common hand-made topic is their own topic."""
    hit = 0
    for j in np.unique(labels):
        _, counts = np.unique(truth[labels == j], return_counts=True)
        hit += counts.max()
    return hit / len(labels)


def groups(k: int = config.EXPLORE_K) -> dict:
    return _groups(k, config.VECTORS_NPZ.stat().st_mtime)


@lru_cache(maxsize=1)
def _groups(k: int, _mtime: float) -> dict:
    ix = load_index()
    x = sign_centroids()
    labels, centres, _ = spherical_kmeans(x, k)
    signs = load_signs().set_index("sign_id").loc[ix["signs"]]
    sim = x @ centres.T
    out = []
    for j in range(k):
        idx = np.flatnonzero(labels == j)
        if not len(idx):
            continue
        order = idx[np.argsort(-sim[idx, j])]  # most central first
        out.append({"name": signs.gloss_en.iloc[order[0]], "name_hi": signs.gloss_hi.iloc[order[0]],
                    "sign_ids": [str(ix["signs"][i]) for i in order]})
    out.sort(key=lambda g: -len(g["sign_ids"]))
    rng = np.random.default_rng(0)
    shuffled = np.mean([purity(rng.permutation(labels), signs.category.to_numpy()) for _ in range(20)])
    return {"groups": out, "k": k, "purity": purity(labels, signs.category.to_numpy()),
            "purity_random": float(shuffled), "n_topics": signs.category.nunique()}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    g = groups()
    print(f"k={g['k']} purity vs hand-made topics {g['purity']:.0%} (random grouping {g['purity_random']:.0%})")
    for grp in g["groups"]:
        print(f"{grp['name'].upper():>14} ({len(grp['sign_ids'])}): {' '.join(grp['sign_ids'][:12])}")
