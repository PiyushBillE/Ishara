"""Evaluation runner. The ONLY code allowed to read eval/queries_*.csv (CLAUDE.md rule 6).

  python eval/run_eval.py --check   validate the human-written query files; prints counts and query_ids only,
                                    never query text
  python eval/run_eval.py           full evaluation (T10, not built yet)
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))
from ishara import config  # noqa: E402
from ishara.script_detect import detect_script  # noqa: E402
from leakage import leakage_report, summary_line  # noqa: E402

QUERY_COLUMNS = ["query_id", "query", "lang", "script", "expected_sign_ids", "author", "split"]
LANG_SCRIPT = {"en": "Latn", "hi": "Deva", "hi-Latn": "Latn", "mr": "Deva", "ta": "Taml", "bn": "Beng"}
FILES = {"signs": "queries_signs.csv", "none": "queries_none.csv", "phrases": "queries_phrases.csv"}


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
    if len(q):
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
            (warns if name == "phrases" else errs).append(f"{FILES[name]} not found")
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


if __name__ == "__main__":
    if "--check" in sys.argv:
        sys.exit(run_check())
    raise SystemExit("Full evaluation is T10 and not built yet. Use --check to validate the query files.")
