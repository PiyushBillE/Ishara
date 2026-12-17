"""Validate all data files. ERRORs exit with code 1; WARNs are printed but pass.

Checks: signs.csv, anchors/*.csv, phrases.csv + phrase_anchors/*.csv (if present), and whether
cache/vectors.npz matches the current anchors (stale index).
The test-set leakage check lives in src/evaluation/leakage.py and is run only by src/evaluation/run_eval.py
(test-set rule: nothing else reads evaluation/queries_*.csv).

Usage: python src/scripts/validate_data.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from ishara import config  # noqa: E402
from ishara.normalize import normalize  # noqa: E402
from ishara.script_detect import detect_script  # noqa: E402

SIGNS_COLUMNS = ["sign_id", "gloss_en", "sense_note", "gloss_hi", "category", "meaning_en", "drive_file_id",
                 "file_name", "size_mb", "local_clip", "source", "credit"]
SIGNS_REQUIRED = ["sign_id", "gloss_en", "gloss_hi", "category", "meaning_en", "drive_file_id", "file_name", "credit"]
ANCHOR_COLUMNS = ["sign_id", "lang", "script", "kind", "text", "author", "reviewed_by"]
PHRASE_COLUMNS = ["phrase_id", "context", "text_en", "sign_sequence", "sequence_reviewed_by"]
PHRASE_ANCHOR_COLUMNS = ["phrase_id", "lang", "script", "text", "author", "reviewed_by"]
LANG_SCRIPT = {"en": "Latn", "hi": "Deva", "hi-Latn": "Latn", "mr": "Deva", "ta": "Taml", "bn": "Beng",
               "brx": "Deva", "ks": "Arab", "mni": "Mtei", "mni-Beng": "Beng", "sat": "Olck", "sd": "Arab",
               "as": "Beng", "doi": "Deva", "gu": "Gujr", "kn": "Knda", "kok": "Deva", "mai": "Deva", "ml": "Mlym",
               "ne": "Deva", "or": "Orya", "pa": "Guru", "sa": "Deva", "te": "Telu", "ur": "Arab"}  # all 22 scheduled languages (17 Dec)
KINDS = {"gloss", "meaning", "example"}
AUTHORS = {"human", "ai_draft", "official"}
CORE_LANGS = ["hi", "hi-Latn", "mr", "en"]
MIN_SIGNS = 150
ALLOWED_SHARED = {"kal", "pata", "मुलगा", "मुलगी"}  # words that genuinely mean two signs


class Report:
    def __init__(self):
        self.errors: list[str] = []
        self.warns: list[str] = []

    def err(self, msg: str):
        self.errors.append(msg)

    def warn(self, msg: str):
        self.warns.append(msg)


def read_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, keep_default_na=False, dtype=str)


def head(items, n=5) -> str:
    items = list(items)
    return f"{items[:n]}{' …' if len(items) > n else ''} ({len(items)})"


def check_signs(r: Report) -> pd.DataFrame | None:
    if not config.SIGNS_CSV.exists():
        r.err("data/signs.csv is missing")
        return None
    s = read_csv(config.SIGNS_CSV)
    if list(s.columns) != SIGNS_COLUMNS:
        r.err(f"signs.csv columns {list(s.columns)} != {SIGNS_COLUMNS}")
        return None
    for col in SIGNS_REQUIRED:
        n = (s[col].str.strip() == "").sum()
        if n:
            r.err(f"signs.csv: {n} empty {col}")
    for col in ("sign_id", "drive_file_id"):
        d = s[s[col].duplicated()][col]
        if len(d):
            r.err(f"signs.csv: duplicate {col}: {head(d)}")
    bad = s[~s.sign_id.str.fullmatch(r"[a-z0-9_]+")].sign_id
    if len(bad):
        r.err(f"signs.csv: bad sign_id format: {head(bad)}")
    bad_hi = s[s.gloss_hi.map(detect_script) != "Deva"].sign_id
    if len(bad_hi):
        r.err(f"signs.csv: gloss_hi not Devanagari: {head(bad_hi)}")
    drive_csv = config.RAW_DIR / "drive_files.csv"
    if drive_csv.exists():
        known = set(pd.read_csv(drive_csv, usecols=["file_id"]).file_id)
        unknown = s[~s.drive_file_id.isin(known)].sign_id
        if len(unknown):
            r.err(f"signs.csv: drive_file_id not in drive_files.csv: {head(unknown)}")
    clips = s[s.local_clip != ""]
    missing = [c for c in clips.local_clip if not (ROOT / c).exists()]
    if missing:
        r.err(f"signs.csv: local_clip files missing: {head(missing)}")
    if len(s) < MIN_SIGNS:
        r.err(f"signs.csv: only {len(s)} signs (minimum {MIN_SIGNS})")
    return s


def check_lang_rows(r: Report, df: pd.DataFrame, where: str):
    bad_lang = df[~df.lang.isin(LANG_SCRIPT)]
    if len(bad_lang):
        r.err(f"{where}: unknown lang {head(set(bad_lang.lang))}")
    ok = df[df.lang.isin(LANG_SCRIPT)]
    bad_script = ok[ok.script != ok.lang.map(LANG_SCRIPT)]
    if len(bad_script):
        r.err(f"{where}: script column does not fit lang in {len(bad_script)} rows, e.g. "
              f"{bad_script.iloc[0].lang}/{bad_script.iloc[0].script}")
    detected = df.text.map(detect_script)
    wrong = df[(detected != df.script) & (df.text.str.strip() != "")]
    if len(wrong):
        r.err(f"{where}: text is not in its stated script in {len(wrong)} rows, e.g. '{wrong.iloc[0].text}' "
              f"marked {wrong.iloc[0].script}")
    bad_author = df[~df.author.isin(AUTHORS)]
    if len(bad_author):
        r.err(f"{where}: unknown author values {head(set(bad_author.author))}")
    empty = (df.text.str.strip() == "").sum()
    if empty:
        r.err(f"{where}: {empty} empty text")


def check_anchors(r: Report, signs: pd.DataFrame) -> pd.DataFrame | None:
    files = sorted(config.ANCHORS_DIR.glob("*.csv"))
    if not files:
        r.warn("no anchor files in data/anchors/")
        return None
    parts = []
    for f in files:
        a = read_csv(f)
        if list(a.columns) != ANCHOR_COLUMNS:
            r.err(f"{f.name}: columns {list(a.columns)} != {ANCHOR_COLUMNS}")
            continue
        if len(a) > 300:
            r.warn(f"{f.name}: {len(a)} rows (keep batch files small, ~45 signs)")
        parts.append(a.assign(file=f.name))
    if not parts:
        return None
    a = pd.concat(parts, ignore_index=True)
    known = set(signs.sign_id)
    unknown = a[~a.sign_id.isin(known)]
    if len(unknown):
        r.err(f"anchors: unknown sign_id {head(set(unknown.sign_id))}")
    bad_kind = a[~a.kind.isin(KINDS)]
    if len(bad_kind):
        r.err(f"anchors: unknown kind {head(set(bad_kind.kind))}")
    check_lang_rows(r, a, "anchors")
    key = a.sign_id + "\x1f" + a.text.map(normalize)
    dups = a[key.duplicated()]
    if len(dups):
        r.err(f"anchors: same text twice for one sign: {head(dups.sign_id + ':' + dups.text)}")
    norm = a.text.map(normalize)
    shared = a.assign(n=norm).groupby("n").sign_id.nunique()
    shared = [t for t in shared[shared > 1].index if t not in ALLOWED_SHARED]
    if shared:
        r.warn(f"anchors: text used for more than one sign (confuses search): {head(shared)}")
    for lang in CORE_LANGS:
        have = set(a[a.lang == lang].sign_id) | ({*signs.sign_id} if lang in ("en", "hi") else set())
        missing = known - have
        if missing:
            r.warn(f"anchors: {len(missing)} signs have no {lang} anchor, e.g. {head(sorted(missing))}")
    return a


def check_phrases(r: Report, signs: pd.DataFrame):
    if not config.PHRASES_CSV.exists():
        r.warn("data/phrases.csv not created yet (T13)")
        return
    p = read_csv(config.PHRASES_CSV)
    if list(p.columns) != PHRASE_COLUMNS:
        r.err(f"phrases.csv columns {list(p.columns)} != {PHRASE_COLUMNS}")
        return
    d = p[p.phrase_id.duplicated()].phrase_id
    if len(d):
        r.err(f"phrases.csv: duplicate phrase_id {head(d)}")
    known = set(signs.sign_id)
    for row in p.itertuples(index=False):
        seq = [x for x in row.sign_sequence.split("|") if x]
        if not seq:
            r.err(f"phrases.csv: {row.phrase_id} has an empty sign_sequence")
        bad = [x for x in seq if x not in known]
        if bad:
            r.err(f"phrases.csv: {row.phrase_id} uses unknown signs {bad}")
    files = sorted(config.PHRASE_ANCHORS_DIR.glob("*.csv"))
    if not files:
        r.warn("no phrase anchor files yet (T13)")
        return
    pa = pd.concat([read_csv(f) for f in files], ignore_index=True)
    if list(pa.columns) != PHRASE_ANCHOR_COLUMNS:
        r.err(f"phrase_anchors columns {list(pa.columns)} != {PHRASE_ANCHOR_COLUMNS}")
        return
    unknown = pa[~pa.phrase_id.isin(set(p.phrase_id))]
    if len(unknown):
        r.err(f"phrase_anchors: unknown phrase_id {head(set(unknown.phrase_id))}")
    check_lang_rows(r, pa, "phrase_anchors")
    dups = pa[(pa.phrase_id + "\x1f" + pa.text.map(normalize)).duplicated()]
    if len(dups):
        r.err(f"phrase_anchors: same text twice for one phrase: {head(dups.phrase_id)}")
    no_anchor = sorted(set(p.phrase_id) - set(pa.phrase_id))
    if no_anchor:
        r.warn(f"phrase_anchors: {len(no_anchor)} phrases have no anchors yet, e.g. {head(no_anchor)}")
    print(f"phrases: {len(p)} in {p.context.nunique()} contexts; phrase anchors: {len(pa)} rows in {len(files)} files")


def check_ui_strings(r: Report):
    import re
    if not config.UI_STRINGS_CSV.exists():
        r.err("data/ui_strings.csv is missing")
        return
    u = read_csv(config.UI_STRINGS_CSV)
    if list(u.columns) != ["key", "en", "hi", "author"]:
        r.err(f"ui_strings.csv columns {list(u.columns)} != ['key', 'en', 'hi', 'author']")
        return
    if u.key.duplicated().any():
        r.err(f"ui_strings.csv: duplicate keys {head(u[u.key.duplicated()].key)}")
    empty = u[(u.en.str.strip() == "") | (u.hi.str.strip() == "")].key
    if len(empty):
        r.err(f"ui_strings.csv: empty en or hi for {head(empty)}")
    ph = lambda s: sorted(re.findall(r"\{(\w+)\}", s))
    bad = [k for k, en, hi in zip(u.key, u.en, u.hi) if ph(en) != ph(hi)]
    if bad:
        r.err(f"ui_strings.csv: en and hi use different {{placeholders}} in {head(bad)}")
    no_deva = [k for k, hi in zip(u.key, u.hi) if hi and not re.search("[\u0900-\u097F]", hi)]
    if no_deva:
        r.err(f"ui_strings.csv: hi text has no Devanagari in {head(no_deva)}")
    print(f"ui strings: {len(u)} keys, en + hi")


def check_index(r: Report):
    if not config.VECTORS_NPZ.exists():
        r.warn("cache/vectors.npz missing: run src/scripts/build_index.py")
        return
    from ishara.index import load_anchors
    z = np.load(config.VECTORS_NPZ, allow_pickle=False)
    built = set(zip(z["sign_id"].tolist(), z["text"].tolist()))
    now = set(zip(*load_anchors()[["sign_id", "text"]].T.values))
    if built != now:
        r.warn(f"index is stale: {len(now - built)} new and {len(built - now)} removed anchor texts. "
               f"Run src/scripts/build_index.py")
    if int(z["dims"]) != config.EMBED_DIM:
        r.err(f"index dims {int(z['dims'])} != config.EMBED_DIM {config.EMBED_DIM}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    r = Report()
    signs = check_signs(r)
    anchors = None
    if signs is not None:
        anchors = check_anchors(r, signs)
        check_phrases(r, signs)
        check_index(r)
    check_ui_strings(r)
    if signs is not None:
        print(f"signs: {len(signs)} in {signs.category.nunique()} categories")
    if anchors is not None:
        by_lang = anchors.groupby("lang").size().to_dict()
        print(f"anchors: {len(anchors)} rows in {anchors.file.nunique()} files, {anchors.sign_id.nunique()} signs; "
              f"by lang {by_lang}; ai_draft {(anchors.author == 'ai_draft').mean():.0%}, "
              f"reviewed {(anchors.reviewed_by != '').mean():.0%}")
    for w in r.warns:
        print("WARN:", w)
    for e in r.errors:
        print("ERROR:", e)
    print("OK" if not r.errors else f"FAILED: {len(r.errors)} error(s)")
    sys.exit(1 if r.errors else 0)


if __name__ == "__main__":
    main()
