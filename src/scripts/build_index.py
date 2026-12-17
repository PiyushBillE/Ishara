"""Embed all sign anchors -> cache/vectors.npz and phrase anchors -> cache/phrase_vectors.npz
(cache-first: only new texts call the API).

Usage: python src/scripts/build_index.py
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ishara import cache, index, phrases  # noqa: E402

if __name__ == "__main__":
    t0 = time.perf_counter()
    before = cache.count()
    info = index.build()
    print(f"index: {info['anchors']} anchors for {info['signs']} signs, dims {info['dims']} | "
          f"newly embedded {cache.count() - before} | {time.perf_counter() - t0:.0f}s")
    p = phrases.build()
    print(f"phrases: {p['anchors']} anchors for {p['phrases']} phrases | total newly embedded {cache.count() - before} | "
          f"{time.perf_counter() - t0:.0f}s")
