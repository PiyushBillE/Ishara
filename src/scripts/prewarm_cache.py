"""Embed every saved demo query (data/demo_queries.csv; it includes the app's example chips) into the cache, so
they work instantly and with no API (OFFLINE=1, or when the API is down). Prints a quality summary.

Eval queries are NOT read here (test-set rule: only src/evaluation/run_eval.py reads them): src/evaluation/run_eval.py caches them itself when it runs.
Usage: python src/scripts/prewarm_cache.py
"""
import sys
import time
from collections import Counter
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ishara import cache, config  # noqa: E402
from ishara.embed import EmbedError  # noqa: E402
from ishara.keyideas import key_ideas  # noqa: E402
from ishara.phrases import search_phrases  # noqa: E402
from ishara.router import route  # noqa: E402
from ishara.script_detect import detect_script  # noqa: E402
from ishara.search import search  # noqa: E402


FUNCS = {"sign": search, "phrase": search_phrases, "keyideas": key_ideas}


def with_retries(fn, q, **kw):
    for attempt in range(5):
        try:
            return fn(q, call_site="prewarm", **kw)
        except EmbedError:
            if attempt == 4:
                raise
            time.sleep(3 * (attempt + 1))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    d = pd.read_csv(config.DEMO_QUERIES_CSV, keep_default_na=False, dtype=str)
    bad = d[(d["query"].map(detect_script) != d.script) | ~d["mode"].isin(list(FUNCS))]
    if len(bad):
        raise SystemExit(f"demo_queries.csv: {len(bad)} rows with wrong script or mode, e.g. {bad.iloc[0].tolist()}")
    if d.duplicated(["query", "mode"]).any():
        raise SystemExit("demo_queries.csv: duplicate (query, mode) rows")
    t0, before = time.perf_counter(), cache.count()
    conf, flagged, routes = Counter(), [], Counter()
    for row in d.itertuples(index=False):
        routes[(row.mode, with_retries(route, row.query, mode="auto")["mode"])] += 1  # what the one search box shows
        r = with_retries(FUNCS[row.mode], row.query)
        if row.mode == "keyideas":
            conf[("keyideas", f"{min(len(r), 4)}+ signs" if len(r) >= 4 else f"{len(r)} signs")] += 1
            if len(r) < 2:
                flagged.append(f"keyideas: '{row.query}' -> {[x['sign_id'] for x in r]}")
            continue
        c = r[0]["confidence"] if r else "low"
        conf[(row.mode, c)] += 1
        expect_low = row.note == "no-match demo"
        if (c == "low") != expect_low:
            flagged.append(f"{row.mode}: '{row.query}' -> {c} ({r[0].get('sign_id') or r[0].get('phrase_id')} {r[0]['score']:.3f})")
    print(f"prewarmed {len(d)} demo queries | newly embedded {cache.count() - before} | {time.perf_counter() - t0:.0f}s")
    print("confidence:", dict(sorted(conf.items())))
    print("search box (auto) shows:", dict(sorted(routes.items())))
    for f in flagged:
        print("CHECK:", f)


if __name__ == "__main__":
    main()
