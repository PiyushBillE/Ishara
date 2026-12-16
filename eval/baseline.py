"""Lexical baselines over the SAME anchor texts the semantic index uses, so the only difference from
Param 2 is lexical vs semantic matching. No model is called here.

- fuzzy_scores: rapidfuzz token_set_ratio(query, anchor), best anchor per sign (0-100).
- exact_gloss: how ISL dictionaries are searched today: the query must equal a sign label (weak reference line).
"""
import numpy as np
from rapidfuzz import fuzz, process

from ishara.normalize import normalize


def fuzzy_scores(queries: list[str], ix: dict) -> np.ndarray:
    """(n_queries, n_signs) best token_set_ratio per sign. Ties are broken later by sign order (stable sort)."""
    qs = [normalize(q) for q in queries]
    m = process.cdist(qs, ix["text"].tolist(), scorer=fuzz.token_set_ratio, dtype=np.float32, workers=-1)
    out = np.full((len(qs), len(ix["signs"])), -1.0, dtype=np.float32)
    for j in range(len(qs)):
        np.maximum.at(out[j], ix["sign_idx"], m[j])
    return out


def exact_gloss_scores(queries: list[str], ix: dict) -> np.ndarray:
    """(n_queries, n_signs): 1 where the normalised query equals one of the sign's gloss texts, else 0."""
    gloss = ix["kind"] == "gloss"
    lookup: dict[str, set[int]] = {}
    for t, si in zip(ix["text"][gloss].tolist(), ix["sign_idx"][gloss].tolist()):
        lookup.setdefault(t, set()).add(si)
    out = np.zeros((len(queries), len(ix["signs"])), dtype=np.float32)
    for j, q in enumerate(queries):
        for si in lookup.get(normalize(q), ()):
            out[j, si] = 1.0
    return out
