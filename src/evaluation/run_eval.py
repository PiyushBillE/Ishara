"""Evaluation runner. The ONLY code allowed to read evaluation/queries_*.csv (test-set rule: the queries stay unseen by the rest of the code).

  python src/evaluation/run_eval.py --check   validate the human-written query files; prints counts and query_ids only,
                                    never query text
  python src/evaluation/run_eval.py           full evaluation -> evaluation/results.md + evaluation/charts/ (reports the TEST split;
                                    thresholds are suggested from the DEV split only)
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ishara import config  # noqa: E402
from ishara.script_detect import detect_script  # noqa: E402
from leakage import leakage_report, summary_line  # noqa: E402

QUERY_COLUMNS = ["query_id", "query", "lang", "script", "expected_sign_ids", "author", "split"]
LANG_SCRIPT = {"en": "Latn", "hi": "Deva", "hi-Latn": "Latn", "mr": "Deva", "ta": "Taml", "bn": "Beng",
               # the other scheduled languages (queries_languages.csv: the test split translated)
               "as": "Beng", "brx": "Deva", "doi": "Deva", "gu": "Gujr", "kn": "Knda", "ks": "Arab", "kok": "Deva",
               "mai": "Deva", "ml": "Mlym", "mni": "Mtei", "ne": "Deva", "or": "Orya", "pa": "Guru", "sa": "Deva",
               "sat": "Olck", "sd": "Arab", "te": "Telu", "ur": "Arab"}
FILES = {"signs": "queries_signs.csv", "none": "queries_none.csv", "phrases": "queries_phrases.csv",
         "languages": "queries_languages.csv"}
OPTIONAL = {"phrases", "languages"}


def read_queries(name: str) -> pd.DataFrame | None:
    path = config.EVAL_DIR / FILES[name]
    if not path.exists():
        return None
    try:
        return pd.read_csv(path, keep_default_na=False, dtype=str, encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise SystemExit(f"ERROR: {path.name} is not UTF-8. In Excel use 'Save as → CSV UTF-8'.")


def ids(df: pd.DataFrame, n: int = 8) -> str:
    v = df.query_id.tolist()
    return f"{v[:n]}{' …' if len(v) > n else ''} ({len(v)})"


def check(name: str, q: pd.DataFrame, known_signs: set, known_phrases: set, errs: list, warns: list):
    where = FILES[name]
    if list(q.columns) != QUERY_COLUMNS:
        errs.append(f"{where}: columns {list(q.columns)} != {QUERY_COLUMNS}")
        return
    q = q.apply(lambda c: c.str.strip())
    for col in ("query_id", "query", "lang", "script", "author", "split"):
        bad = q[q[col] == ""]
        if len(bad):
            errs.append(f"{where}: empty {col} in rows {[int(i) + 2 for i in bad.index[:8]]}")
    dup = q[q.query_id.duplicated(keep=False) & (q.query_id != "")]
    if len(dup):
        errs.append(f"{where}: duplicate query_id {ids(dup.drop_duplicates('query_id'))}")
    bad = q[~q.lang.isin(LANG_SCRIPT) & (q.lang != "")]
    if len(bad):
        errs.append(f"{where}: lang must be one of {list(LANG_SCRIPT)}: {ids(bad)}")
    ok = q[q.lang.isin(LANG_SCRIPT)]
    bad = ok[ok.script != ok.lang.map(LANG_SCRIPT)]
    if len(bad):
        errs.append(f"{where}: script does not fit lang (hi/mr → Deva, hi-Latn/en → Latn): {ids(bad)}")
    bad = q[(q["query"] != "") & (q["query"].map(detect_script) != q.script)]
    if len(bad):
        errs.append(f"{where}: query text is not written in the stated script: {ids(bad)}")
    bad = q[~q.split.isin(["dev", "test"]) & (q.split != "")]
    if len(bad):
        errs.append(f"{where}: split must be dev or test: {ids(bad)}")
    exp = q.expected_sign_ids.map(lambda s: [x.strip() for x in s.split("|") if x.strip()])
    if name == "none":
        bad = q[exp.map(len) > 0]
        if len(bad):
            errs.append(f"{where}: expected_sign_ids must be empty for none queries: {ids(bad)}")
    else:
        known = known_phrases if name == "phrases" else known_signs
        bad = q[exp.map(len) == 0]
        if len(bad):
            errs.append(f"{where}: empty expected_sign_ids: {ids(bad)}")
        unknown = q[exp.map(lambda xs: any(x not in known for x in xs))]
        if len(unknown):
            names = sorted({x for xs in exp[unknown.index] for x in xs if x not in known})
            errs.append(f"{where}: unknown ids {names[:8]} in {ids(unknown)}")
    norm_dup = q[q["query"].str.lower().duplicated(keep=False) & (q["query"] != "")]
    if len(norm_dup):
        warns.append(f"{where}: same query text appears more than once: {ids(norm_dup)}")
    if len(q) and name != "languages":  # the translated set is test-only by design
        dev = (q.split == "dev").mean()
        if not 0.2 <= dev <= 0.4:
            warns.append(f"{where}: dev share is {dev:.0%} (aim for ~30%)")
    print(f"{where}: {len(q)} queries | by lang {q.lang.value_counts().to_dict()} | "
          f"split {q.split.value_counts().to_dict()} | authors {q.author.nunique()}"
          + (f" | distinct expected signs {len({x for xs in exp for x in xs})}" if name != "none" else ""))


def run_check() -> int:
    from ishara.index import load_anchors
    sys.stdout.reconfigure(encoding="utf-8")
    signs = pd.read_csv(config.SIGNS_CSV, keep_default_na=False, dtype=str)
    known_phrases = set()
    if config.PHRASES_CSV.exists():
        known_phrases = set(pd.read_csv(config.PHRASES_CSV, keep_default_na=False, dtype=str).phrase_id)
    anchors = load_anchors()
    examples = anchors[anchors.kind != "gloss"].text.tolist()  # copying a sentence = leakage
    glosses = anchors[anchors.kind == "gloss"].text.tolist()   # typing a bare dictionary word is normal use
    errs, warns, seen = [], [], []
    for name in FILES:
        q = read_queries(name)
        if q is None:
            (warns if name in OPTIONAL else errs).append(f"{FILES[name]} not found")
            continue
        check(name, q, set(signs.sign_id), known_phrases, errs, warns)
        if "query_id" in q and "query" in q:
            seen.append(q[["query_id", "query"]].drop_duplicates("query_id"))
            leak = leakage_report(q, examples)
            print("  " + summary_line(leak, FILES[name]) + " (example/meaning anchors)")
            if leak["exact"] or leak["near"]:
                warns.append(f"{FILES[name]}: rewrite these in your own words (they copy an anchor sentence): "
                             f"{(leak['exact'] + leak['near'])[:10]}")
            g = leakage_report(q, glosses)
            print(f"  {len(g['exact'])} queries are exactly a dictionary word (gloss) — fine, but keep it under ~40%")
    if len(seen) > 1:
        allq = pd.concat(seen)
        dup = allq[allq.query_id.duplicated(keep=False)]
        if len(dup):
            errs.append(f"query_id reused across files: {sorted(set(dup.query_id))[:8]}")
    for w in warns:
        print("WARN:", w)
    for e in errs:
        print("ERROR:", e)
    print("OK" if not errs else f"FAILED: {len(errs)} error(s)")
    return 1 if errs else 0


# ---------------------------------------------------------------- full evaluation (T10)
VERIFIED = ["hi", "hi-Latn", "mr", "en"]
LANG_LABEL = {"hi": "Hindi (Devanagari)", "hi-Latn": "Hinglish (Latin)", "mr": "Marathi (Devanagari)",
              "en": "English", "ta": "Tamil", "bn": "Bengali", "as": "Assamese", "brx": "Bodo", "doi": "Dogri",
              "gu": "Gujarati", "kn": "Kannada", "ks": "Kashmiri", "kok": "Konkani", "mai": "Maithili",
              "ml": "Malayalam", "mni": "Manipuri (Meitei Mayek)", "ne": "Nepali", "or": "Odia", "pa": "Punjabi",
              "sa": "Sanskrit", "sat": "Santali (Ol Chiki)", "sd": "Sindhi", "te": "Telugu", "ur": "Urdu"}


def embed_queries(texts: list[str]):
    """Query vectors via the one model gateway, in small chunks (query timeouts are short) with retries."""
    import time
    import numpy as np
    from ishara.embed import EmbedError, embed
    from ishara.normalize import normalize
    out = []
    for i in range(0, len(texts), 4):
        chunk = [normalize(x) for x in texts[i:i + 4]]
        for attempt in range(5):
            try:
                out.append(embed(chunk, "query", call_site="eval"))
                break
            except EmbedError:
                if attempt == 4:
                    raise
                time.sleep(3 * (attempt + 1))
    return np.vstack(out) if out else np.zeros((0, config.EMBED_DIM), dtype="float32")


def sem_scores(qv, ix, mask=None, queries=None, bonus=None):
    """(n_queries, n_signs) best cosine per sign, using only anchors in mask (signs with none get -inf).
    With queries, anchors in each query's own script get the same-script ranking bonus (config.SCRIPT_BONUS)."""
    import numpy as np
    from ishara.normalize import normalize
    mask = np.ones(len(ix["text"]), bool) if mask is None else mask
    s = qv @ ix["vectors"][mask].T
    bonus = config.SCRIPT_BONUS if bonus is None else bonus
    if queries is not None and bonus:
        scr = ix["script"][mask]
        s = s + bonus * (scr[None, :] == np.array([detect_script(normalize(q)) for q in queries])[:, None])
    out = np.full((len(qv), len(ix["signs"])), -np.inf, dtype=np.float32)
    idx = ix["sign_idx"][mask]
    for j in range(len(qv)):
        np.maximum.at(out[j], idx, s[j])
    return out


def ranks(scores, expected: list[list[int]], zero_is_miss=False):
    """Rank (1-based) of the best-placed expected sign per query; inf if missing. Stable sort breaks ties by sign order."""
    import numpy as np
    r = np.full(len(expected), np.inf)
    for j, exp in enumerate(expected):
        order = np.argsort(-scores[j], kind="stable")
        pos = np.empty_like(order)
        pos[order] = np.arange(len(order))
        hits = [pos[e] + 1 for e in exp if not (zero_is_miss and scores[j, e] <= 0)]
        if hits:
            r[j] = min(hits)
    return r


def metrics(r) -> dict:
    import numpy as np
    if len(r) == 0:
        return {"n": 0, "top1": float("nan"), "top3": float("nan"), "mrr": float("nan")}
    return {"n": len(r), "top1": float(np.mean(r == 1)), "top3": float(np.mean(r <= 3)),
            "mrr": float(np.mean(np.where(np.isinf(r), 0, 1 / r)))}


def pct(x) -> str:
    return "–" if x != x else f"{x:.0%}"


def cell(s: str) -> str:
    return str(s).replace("|", " or ")


def mrr_s(m: dict) -> str:
    return "–" if m["n"] == 0 else f"{m['mrr']:.2f}"


def suggest_thresholds(top_dev, correct_dev, top_none_dev) -> dict:
    """HIGH: lowest score at which top-1 precision among dev queries at/above it is >= 90%.
    LOW: score that best separates correctly answered dev queries from dev none-queries (Youden's J)."""
    import numpy as np
    res = {"high": None, "low": None}
    cands = np.unique(np.concatenate([top_dev, top_none_dev]))
    for t in cands:
        m = top_dev >= t
        if m.sum() >= 5 and correct_dev[m].mean() >= 0.90:
            res["high"] = float(t)
            break
    if len(top_none_dev) and correct_dev.any():
        best = -1
        for t in cands:
            j = (top_dev[correct_dev] >= t).mean() + (top_none_dev < t).mean() - 1
            if j > best:
                best, res["low"] = j, float(t)
    return res


def model_latency() -> str:
    import json
    import numpy as np
    if not config.MODEL_CALLS_LOG.exists():
        return "no model call log"
    ms = []
    for line in config.MODEL_CALLS_LOG.read_text(encoding="utf-8").splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("kind") == "query" and d.get("n_texts") == 1 and d.get("status") == "200" \
                and d.get("call_site") in ("app", "search"):
            ms.append(d["latency_ms"])
    if not ms:
        return "no single-query calls logged yet"
    return f"median {np.median(ms):.0f} ms, p90 {np.percentile(ms, 90):.0f} ms per live query (n = {len(ms)} logged calls)"


def chart(rows: list[tuple[str, float, float, float]], path: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    labels = [r[0] for r in rows]
    x = np.arange(len(rows))
    fig, ax = plt.subplots(figsize=(8, 3.6))
    for k, (name, color) in enumerate([("Param 2", "#2a6fdb"), ("Fuzzy lexical", "#9aa5b1"), ("Exact label", "#d9dee4")]):
        vals = [r[1 + k] * 100 for r in rows]
        bars = ax.bar(x + (k - 1) * 0.27, vals, 0.27, label=name, color=color)
        ax.bar_label(bars, fmt="%.0f", fontsize=8, padding=2)
    ax.set_xticks(x, labels)
    ax.set_ylim(0, 108)
    ax.set_ylabel("Top-1 accuracy (%)")
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, fontsize=8, ncol=3, loc="lower left", bbox_to_anchor=(0, 1.0))
    fig.tight_layout()
    path.parent.mkdir(exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def phrase_section(none: pd.DataFrame, nv) -> list[str]:
    """Phrase mode: whole sentence -> one of the curated phrases. Test split reported, thresholds suggested from dev."""
    import numpy as np
    from baseline import fuzzy_scores
    from ishara.phrases import load_phrase_index
    px = load_phrase_index()
    px = {**px, "signs": px["phrases"], "sign_idx": px["phrase_idx"]}  # same shape as the sign index
    pos = {s: i for i, s in enumerate(px["phrases"].tolist())}
    pq = read_queries("phrases").apply(lambda c: c.str.strip())
    exp = [[pos[x.strip()] for x in s.split("|") if x.strip()] for s in pq.expected_sign_ids]
    sem = sem_scores(embed_queries(pq["query"].tolist()), px)
    r_sem, r_fz = ranks(sem, exp), ranks(fuzzy_scores(pq["query"].tolist(), px), exp)
    top, correct = sem.max(1), r_sem == 1
    top_none = sem_scores(nv, px).max(1) if len(nv) else np.zeros(0)
    test, dev = (pq.split == "test").values, (pq.split == "dev").values
    ntest, ndev = (none.split == "test").values, (none.split == "dev").values
    L = [f"\n## Phrase mode, test split ({int(test.sum())} sentences → {len(px['phrases'])} curated phrases)\n",
         "| Language / script | n | Param 2 top-1 | top-3 | Fuzzy lexical top-1 | top-3 |", "|---|---|---|---|---|---|"]
    for lg in VERIFIED + ["ALL"]:
        m = test & (pq.lang.isin(VERIFIED).values if lg == "ALL" else (pq.lang == lg).values)
        a, f = metrics(r_sem[m]), metrics(r_fz[m])
        name = "**All 4 test-set languages**" if lg == "ALL" else LANG_LABEL[lg]
        L.append(f"| {name} | {a['n']} | {pct(a['top1'])} | {pct(a['top3'])} | {pct(f['top1'])} | {pct(f['top3'])} |")
    hi_t, lo_t = config.PHRASE_HIGH, config.PHRASE_LOW
    tt, tc = top[test], correct[test]
    ans = tt >= lo_t
    L.append(f"\nPhrase thresholds in use: High ≥ {hi_t:.3f}, abstain below {lo_t:.3f}. Answered {ans.mean():.0%} of test "
             f"sentences; top-1 precision among answered {pct(tc[ans].mean() if ans.any() else float('nan'))}.")
    tn = top_none[ntest]
    if len(tn):
        L.append(f"No-match queries (n={len(tn)}) in phrase mode: wrongly matched to a phrase {(tn >= lo_t).mean():.0%}, "
                 f"abstained {(tn < lo_t).mean():.0%}.")
    sug = suggest_thresholds(top[dev], correct[dev], top_none[ndev])
    fmt = lambda v: "n/a" if v is None else f"{v:.3f}"
    L.append(f"Suggested from the dev split: PHRASE_HIGH ≥ {fmt(sug['high'])}, PHRASE_LOW {fmt(sug['low'])}.")
    miss = np.flatnonzero(test & ~correct)
    if len(miss):
        order = np.argsort(-sem, axis=1)
        L.append("\n| query_id | lang | query | expected | got | score |\n|---|---|---|---|---|---|")
        for j in miss[:15]:
            L.append(f"| {pq.query_id.iat[j]} | {pq.lang.iat[j]} | {cell(pq['query'].iat[j])} | "
                     f"{cell(pq.expected_sign_ids.iat[j])} | {px['phrases'][order[j, 0]]} | {top[j]:.3f} |")
    a = metrics(r_sem[test & pq.lang.isin(VERIFIED).values])
    print(f"Phrases test n={a['n']}: top-1 {pct(a['top1'])} top-3 {pct(a['top3'])} | suggested PHRASE_HIGH {fmt(sug['high'])} "
          f"PHRASE_LOW {fmt(sug['low'])}")
    return L


def write_outputs(qs, none, ix, sem, fuz, exa, rank_p2, sem_none) -> None:
    """Per-query outputs: what Param 2 and the two keyword baselines returned, and whether it was right."""
    import numpy as np
    signs = ix["signs"]
    hi_t, lo_t = config.HIGH_THRESHOLD, config.LOW_THRESHOLD

    def conf(s):
        return "High" if s >= hi_t else ("Medium" if s >= lo_t else "No confident match")

    def first(scores, j, need_positive=False):
        k = int(np.argmax(scores[j]))
        return "" if (need_positive and scores[j, k] <= 0) else signs[k]

    rows = []
    for j in range(len(qs)):
        exp = set(qs.expected_sign_ids.iat[j].split("|"))
        order = np.argsort(-sem[j], kind="stable")[:3]
        p1, f1, e1 = signs[order[0]], first(fuz, j), first(exa, j, need_positive=True)
        rk = rank_p2[j]
        rows.append({"query_id": qs.query_id.iat[j], "split": qs.split.iat[j], "lang": qs.lang.iat[j],
                     "query": qs["query"].iat[j], "expected": qs.expected_sign_ids.iat[j],
                     "param2_top1": p1, "param2_top3": "|".join(signs[k] for k in order),
                     "param2_score": f"{sem[j, order[0]]:.3f}", "app_confidence": conf(sem[j, order[0]]),
                     "param2_right_top1": p1 in exp, "param2_rank_of_expected": "" if np.isinf(rk) else int(rk),
                     "fuzzy_top1": f1, "fuzzy_right_top1": f1 in exp,
                     "exact_top1": e1, "exact_right_top1": e1 in exp})
    pd.DataFrame(rows).to_csv(config.EVAL_DIR / "outputs_signs.csv", index=False, encoding="utf-8")
    if sem_none is not None:
        nrows = []
        for j in range(len(none)):
            k = int(np.argmax(sem_none[j])); s = float(sem_none[j, k])
            nrows.append({"query_id": none.query_id.iat[j], "split": none.split.iat[j], "lang": none.lang.iat[j],
                          "query": none["query"].iat[j], "param2_closest": signs[k], "param2_score": f"{s:.3f}",
                          "app_shows": conf(s), "right": s < lo_t})
        pd.DataFrame(nrows).to_csv(config.EVAL_DIR / "outputs_none.csv", index=False, encoding="utf-8")


def chart_languages(rows: list[tuple[str, float, float]], path: Path):
    """Horizontal bars, one row per language: Param 2 vs the fuzzy keyword baseline (top-1)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    y = np.arange(len(rows))
    fig, ax = plt.subplots(figsize=(7.5, 0.3 * len(rows) + 1.2))
    for k, (name, color) in enumerate([("Param 2", "#2a6fdb"), ("Fuzzy lexical", "#9aa5b1")]):
        bars = ax.barh(y + (k - 0.5) * 0.4, [r[1 + k] * 100 for r in rows], 0.4, label=name, color=color)
        ax.bar_label(bars, fmt="%.0f", fontsize=7, padding=2)
    ax.set_yticks(y, [r[0] for r in rows], fontsize=8)
    ax.invert_yaxis()
    ax.set_xlim(0, 108)
    ax.set_xlabel("Top-1 accuracy (%), 150 test queries per language")
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, fontsize=8, ncol=2, loc="lower left", bbox_to_anchor=(0, 1.0))
    fig.tight_layout()
    path.parent.mkdir(exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def languages_section(ix, sid_pos, qs, systems, top, test) -> list[str]:
    """The same 150 test queries in the 20 other scheduled languages (queries_languages.csv)."""
    import numpy as np
    from baseline import exact_gloss_scores, fuzzy_scores
    lq = read_queries("languages")
    if lq is None:
        return []
    lq = lq.apply(lambda c: c.str.strip())
    exp = [[sid_pos[x] for x in s.split("|") if x] for s in lq.expected_sign_ids]
    lv = embed_queries(lq["query"].tolist())
    sem = sem_scores(lv, ix, queries=lq["query"].tolist())
    sem_raw = sem_scores(lv, ix)
    fuz = fuzzy_scores(lq["query"].tolist(), ix)
    exa = exact_gloss_scores(lq["query"].tolist(), ix)
    rp, rf, re_ = ranks(sem, exp), ranks(fuz, exp), ranks(exa, exp, zero_is_miss=True)
    ltop = sem_raw[np.arange(len(sem)), sem.argmax(1)]
    lo_t = config.LOW_THRESHOLD
    P, F, E = "Param 2 (all anchors)", "Fuzzy lexical (same anchors)", "Exact label lookup"

    L = ["\n## All 22 scheduled languages, plus Hinglish and English (test split)\n",
         "The 150 test queries above, translated into each of the other 20 scheduled languages "
         "(`evaluation/queries_languages.csv`, 3,000 queries). The translations are AI-drafted and were not reviewed "
         "by native speakers, so treat these as indicative. The same expected signs are used, and nothing from this "
         "file was added to the anchors.\n",
         "| Language | n | Param 2 top-1 | top-3 | MRR | Answered (not abstained) | Fuzzy lexical top-1 | Exact label top-1 |",
         "|---|---|---|---|---|---|---|---|"]
    rows, chart_rows = [], []
    for lg in VERIFIED:
        m = test & (qs.lang == lg).values
        rows.append((LANG_LABEL[lg] + " (original)", metrics(systems[P][m]), metrics(systems[F][m]),
                     metrics(systems[E][m]), float((top[m] >= lo_t).mean())))
    for lg in sorted(lq.lang.unique(), key=lambda c: LANG_LABEL[c]):
        m = (lq.lang == lg).values
        rows.append((LANG_LABEL[lg], metrics(rp[m]), metrics(rf[m]), metrics(re_[m]), float((ltop[m] >= lo_t).mean())))
    for name, p, f, e, ans in rows:
        L.append(f"| {name} | {p['n']} | {pct(p['top1'])} | {pct(p['top3'])} | {mrr_s(p)} | {ans:.0%} | "
                 f"{pct(f['top1'])} | {pct(e['top1'])} |")
        chart_rows.append((name.replace(" (original)", "*"), p["top1"], f["top1"]))
    a, af, ae = metrics(rp), metrics(rf), metrics(re_)
    L.append(f"| **All 20 translated languages** | {a['n']} | {pct(a['top1'])} | {pct(a['top3'])} | {mrr_s(a)} | "
             f"{(ltop >= lo_t).mean():.0%} | {pct(af['top1'])} | {pct(ae['top1'])} |")
    per = [metrics(rp[(lq.lang == lg).values])["top1"] for lg in lq.lang.unique()]
    L.append(f"\nAcross the 20 translated languages Param 2 top-1 ranges from {min(per):.0%} to {max(per):.0%} "
             f"(median {np.median(per):.0%}); the fuzzy keyword baseline averages {af['top1']:.0%}, because "
             f"spelling cannot cross scripts and languages. * = original test queries.\n")
    chart_languages(chart_rows, config.EVAL_DIR / "charts" / "top1_all_languages.png")
    L.append("![Top-1 in every language](charts/top1_all_languages.png)\n")

    signs = ix["signs"]
    out = []
    for j in range(len(lq)):
        e = set(lq.expected_sign_ids.iat[j].split("|"))
        order = np.argsort(-sem[j], kind="stable")[:3]
        fk = int(np.argmax(fuz[j]))
        out.append({"query_id": lq.query_id.iat[j], "lang": lq.lang.iat[j], "query": lq["query"].iat[j],
                    "expected": lq.expected_sign_ids.iat[j], "param2_top1": signs[order[0]],
                    "param2_top3": "|".join(signs[k] for k in order), "param2_score": f"{sem[j, order[0]]:.3f}",
                    "param2_right_top1": signs[order[0]] in e,
                    "param2_rank_of_expected": "" if np.isinf(rp[j]) else int(rp[j]),
                    "fuzzy_top1": signs[fk], "fuzzy_right_top1": signs[fk] in e})
    pd.DataFrame(out).to_csv(config.EVAL_DIR / "outputs_languages.csv", index=False, encoding="utf-8")
    L.append("Every translated query with what each system returned: `evaluation/outputs_languages.csv`.")
    print(f"20 translated languages (n={a['n']}): Param 2 top-1 {pct(a['top1'])} top-3 {pct(a['top3'])} | "
          f"fuzzy {pct(af['top1'])} | per-language top-1 {min(per):.0%}-{max(per):.0%}")
    return L


def run_eval() -> int:
    import subprocess
    import time
    import numpy as np
    from baseline import exact_gloss_scores, fuzzy_scores
    from ishara.index import load_anchors, load_index
    sys.stdout.reconfigure(encoding="utf-8")
    if run_check() != 0:
        print("Fix the query files first (see above).")
        return 1
    t0 = time.time()
    ix = load_index()
    sid_pos = {s: i for i, s in enumerate(ix["signs"].tolist())}
    qs = read_queries("signs").apply(lambda c: c.str.strip())
    none = read_queries("none").apply(lambda c: c.str.strip())
    expected = [[sid_pos[x.strip()] for x in s.split("|") if x.strip()] for s in qs.expected_sign_ids]

    qv = embed_queries(qs["query"].tolist())
    nv = embed_queries(none["query"].tolist())
    sem = sem_scores(qv, ix, queries=qs["query"].tolist())
    sem_raw = sem_scores(qv, ix)
    fuz = fuzzy_scores(qs["query"].tolist(), ix)
    exa = exact_gloss_scores(qs["query"].tolist(), ix)
    systems = {
        "Param 2 (all anchors)": ranks(sem, expected),
        "Param 2, no same-script preference": ranks(sem_raw, expected),
        "Param 2, label anchors only": ranks(sem_scores(qv, ix, ix["kind"] == "gloss"), expected),
        "Param 2, no example anchors": ranks(sem_scores(qv, ix, ix["kind"] != "example"), expected),
        "Fuzzy lexical (same anchors)": ranks(fuz, expected),
        "Exact label lookup": ranks(exa, expected, zero_is_miss=True),
    }
    top = sem_raw[np.arange(len(sem)), sem.argmax(1)] if len(sem) else np.zeros(0)  # raw cosine of the top-ranked sign
    sn, snr = (sem_scores(nv, ix, queries=none["query"].tolist()), sem_scores(nv, ix)) if len(nv) else (None, None)
    top_none = snr[np.arange(len(sn)), sn.argmax(1)] if len(nv) else np.zeros(0)
    correct = systems["Param 2 (all anchors)"] == 1
    test, dev = (qs.split == "test").values, (qs.split == "dev").values
    ntest, ndev = (none.split == "test").values, (none.split == "dev").values

    L = []
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    L.append("# Samvaad: evaluation results\n")
    if config.FAKE_EMBED:
        L.append("> **FAKE_EMBED=1: these numbers are NOT valid. Re-run with real embeddings.**\n")
    L.append(f"Run {time.strftime('%Y-%m-%d %H:%M')} · commit `{commit}` · {len(ix['text'])} anchors for "
             f"{len(ix['signs'])} signs · Param 2 Embedding, {ix['dims']} dims · query instruction: "
             f"*{config.QUERY_INSTRUCTION}*\n")
    L.append(f"Reported numbers use the "
             f"**test split** ({int(test.sum())} sign queries, {int(ntest.sum())} no-match queries). Thresholds are chosen "
             f"on the dev split ({int(dev.sum())} + {int(ndev.sum())}) only.\n")

    def lang_rows(mask):
        rows = []
        for lg in VERIFIED + ["ALL"]:
            m = mask & (qs.lang.isin(VERIFIED).values if lg == "ALL" else (qs.lang == lg).values)
            rows.append((lg, m, {k: metrics(v[m]) for k, v in systems.items()}))
        return rows

    P, F, E = "Param 2 (all anchors)", "Fuzzy lexical (same anchors)", "Exact label lookup"
    L.append("## Sign search, test split\n")
    L.append("| Language / script | n | Param 2 top-1 | top-3 | MRR | Fuzzy lexical top-1 | top-3 | Exact label top-1 |")
    L.append("|---|---|---|---|---|---|---|---|")
    chart_rows = []
    for lg, m, r in lang_rows(test):
        name = "**All 4 test-set languages**" if lg == "ALL" else LANG_LABEL[lg]
        L.append(f"| {name} | {r[P]['n']} | {pct(r[P]['top1'])} | {pct(r[P]['top3'])} | "
                 f"{mrr_s(r[P])} | {pct(r[F]['top1'])} | "
                 f"{pct(r[F]['top3'])} | {pct(r[E]['top1'])} |")
        if r[P]["n"]:
            chart_rows.append(("All" if lg == "ALL" else lg, r[P]["top1"], r[F]["top1"], r[E]["top1"]))
    unv = [lg for lg in ("ta", "bn") if (test & (qs.lang == lg).values).any()]
    if unv:
        L.append("\nOther languages (single words, not checked by a native speaker): " + " · ".join(
            f"{LANG_LABEL[lg]} n={int((test & (qs.lang == lg).values).sum())}, top-1 "
            f"{pct(metrics(systems[P][test & (qs.lang == lg).values])['top1'])}" for lg in unv))
    dm = metrics(systems[P][dev & qs.lang.isin(VERIFIED).values])
    L.append(f"\nDev split, for reference (used for tuning): n={dm['n']}, top-1 {pct(dm['top1'])}, top-3 {pct(dm['top3'])}.\n")
    chart(chart_rows, config.EVAL_DIR / "charts" / "top1_by_language.png")
    L.append("![Top-1 by language](charts/top1_by_language.png)\n")

    L.extend(languages_section(ix, sid_pos, qs, systems, top, test))

    L.append("\n## Ablation (test split, the 4 test-set languages)\n")
    L.append("| System | top-1 | top-3 | MRR |")
    L.append("|---|---|---|---|")
    mv = test & qs.lang.isin(VERIFIED).values
    for k, v in systems.items():
        mm = metrics(v[mv])
        L.append(f"| {k} | {pct(mm['top1'])} | {pct(mm['top3'])} | {mrr_s(mm)} |")

    L.append("\n## Confidence gate and abstain (test split)\n")
    hi_t, lo_t = config.HIGH_THRESHOLD, config.LOW_THRESHOLD
    L.append(f"Thresholds in use: High ≥ {hi_t:.3f}, abstain below {lo_t:.3f}.\n")
    tt, tc = top[mv], correct[mv]
    if len(tt):
        ans = tt >= lo_t
        hi = tt >= hi_t
        L.append(f"- Sign queries answered (not abstained): {ans.mean():.0%}; top-1 precision among answered: "
                 f"{pct(tc[ans].mean() if ans.any() else float('nan'))}; among High: {pct(tc[hi].mean() if hi.any() else float('nan'))} "
                 f"({hi.mean():.0%} of queries are High).")
    tn = top_none[ntest]
    if len(tn):
        L.append(f"- No-match queries (n={len(tn)}): the app wrongly showed a confident answer for "
                 f"{(tn >= lo_t).mean():.0%} (High for {(tn >= hi_t).mean():.0%}); it abstained for {(tn < lo_t).mean():.0%}.")
    # Spelling fallback (shown only when Param 2 is unreachable): same test queries, no model.
    from ishara.fallback import spelling_match
    tq, te = qs["query"][mv].tolist(), [set(s.split("|")) for s in qs.expected_sign_ids[mv]]
    fb = [spelling_match(q) for q in tq]
    fb_ans = [bool(r) for r in fb]
    fb_ok = [bool(r) and r[0]["sign_id"] in e for r, e in zip(fb, te)]
    fb_none = sum(bool(spelling_match(q)) for q in none["query"][ntest])
    if tq:
        n_ans = sum(fb_ans)
        L.append(f"- Spelling fallback (only when Param 2 is unreachable): answers {n_ans / len(tq):.0%} of sign test queries, "
                 f"right on {pct(sum(fb_ok) / n_ans if n_ans else float('nan'))} of those it answers "
                 f"({sum(fb_ok) / len(tq):.0%} of all); shows something for {fb_none} of {int(ntest.sum())} no-match queries.")
    sug = suggest_thresholds(top[dev & qs.lang.isin(VERIFIED).values], correct[dev & qs.lang.isin(VERIFIED).values], top_none[ndev])
    fmt = lambda v: "n/a (not enough dev data)" if v is None else f"{v:.3f}"
    L.append(f"- Suggested from the dev split: High ≥ {fmt(sug['high'])}, abstain below {fmt(sug['low'])}. "
             f"(Copy into `src/ishara/config.py` and re-run if they differ.)")

    L.append("\n## Other\n")
    L.append(f"- Latency: {model_latency()}.")
    leak = leakage_report(pd.concat([qs[["query_id", "query"]], none[["query_id", "query"]]]),
                          load_anchors().query("kind != 'gloss'").text.tolist())
    L.append(f"- Leakage check: {len(leak['exact'])} exact and {len(leak['near'])} near-copies of anchor sentences "
             f"out of {leak['n']} queries.")
    if (config.EVAL_DIR / FILES["phrases"]).exists():
        L.extend(phrase_section(none, nv))
    else:
        L.append("- Phrase mode: not evaluated (no phrase queries).")

    L.append("\n## Error analysis (test split, Param 2 top-1 misses)\n")
    miss = np.flatnonzero(mv & ~correct)
    if len(miss):
        sem_order = np.argsort(-sem, axis=1)
        L.append("| query_id | lang | query | expected | got | score | rank of expected |")
        L.append("|---|---|---|---|---|---|---|")
        for j in miss[:25]:
            got = ix["signs"][sem_order[j, 0]]
            rk = systems[P][j]
            L.append(f"| {qs.query_id.iat[j]} | {qs.lang.iat[j]} | {cell(qs['query'].iat[j])} | {cell(qs.expected_sign_ids.iat[j])} | "
                     f"{got} | {top[j]:.3f} | {'–' if np.isinf(rk) else int(rk)} |")
        if len(miss) > 25:
            L.append(f"\n…and {len(miss) - 25} more.")
        L.append("\n*Do not add anchors to fix these test misses: that would leak the test set. Fix only from dev-split misses.*")
    else:
        L.append("None.")

    write_outputs(qs, none, ix, sem, fuz, exa, systems[P], sem_scores(nv, ix) if len(nv) else None)
    L.append("\nEvery query with what each system returned: `evaluation/outputs_signs.csv` (sign queries) and "
             "`evaluation/outputs_none.csv` (no-match queries).")

    out = config.EVAL_DIR / "results.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    allv = metrics(systems[P][mv])
    print(f"\nTest (4 test-set langs, n={allv['n']}): Param 2 top-1 {pct(allv['top1'])} top-3 {pct(allv['top3'])} | "
          f"fuzzy top-1 {pct(metrics(systems[F][mv])['top1'])} | exact {pct(metrics(systems[E][mv])['top1'])}")
    print(f"Suggested thresholds (dev): High {fmt(sug['high'])}, Low {fmt(sug['low'])}")
    print(f"Wrote {out.relative_to(ROOT) if out.is_relative_to(ROOT) else out} in {time.time() - t0:.0f}s")
    return 0


def run_sweep() -> int:
    """Same-script bonus sweep: prints top-1 per bonus value. Pick the value on the dev split only."""
    import numpy as np
    from ishara.index import load_index
    sys.stdout.reconfigure(encoding="utf-8")
    ix = load_index()
    sid_pos = {s: i for i, s in enumerate(ix["signs"].tolist())}
    sets = {}
    for name in ("signs", "languages"):
        q = read_queries(name).apply(lambda c: c.str.strip())
        sets[name] = (q, embed_queries(q["query"].tolist()),
                      [[sid_pos[x] for x in s.split("|") if x] for s in q.expected_sign_ids])
    q, v, e = sets["signs"]
    dev, test = (q.split == "dev").values, (q.split == "test").values
    lq, lv, le = sets["languages"]
    print("bonus | dev 4 langs top-1 | test 4 langs top-1 | 20 translated top-1")
    for b in (0.0, 0.005, 0.01, 0.015, 0.02, 0.03, 0.05):
        r = ranks(sem_scores(v, ix, queries=q["query"].tolist(), bonus=b), e) == 1
        rl = ranks(sem_scores(lv, ix, queries=lq["query"].tolist(), bonus=b), le) == 1
        print(f"{b:.3f} | {r[dev].mean():.1%} ({int(r[dev].sum())}/{int(dev.sum())}) | {r[test].mean():.1%} | {rl.mean():.1%}")
    return 0


if __name__ == "__main__":
    sys.exit(run_check() if "--check" in sys.argv else run_sweep() if "--sweep" in sys.argv else run_eval())
