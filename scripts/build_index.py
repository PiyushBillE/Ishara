"""Embed all anchors (cache-first: only new texts call the API) -> cache/vectors.npz.

Usage: python scripts/build_index.py
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ishara import cache, index  # noqa: E402

if __name__ == "__main__":
    t0 = time.perf_counter()
    before = cache.count()
    info = index.build()
    print(f"index: {info['anchors']} anchors for {info['signs']} signs, dims {info['dims']} | "
          f"newly embedded {cache.count() - before} | {time.perf_counter() - t0:.0f}s")
