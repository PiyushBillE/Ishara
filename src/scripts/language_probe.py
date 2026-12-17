"""Spot check of the 22 scheduled Indian languages through the real search box (route, mode "auto").

Reads data/probe/languages_22.csv (6 words + 2 sentences per language, AI-drafted, NOT checked by native speakers),
writes evaluation/language_probe.md. A word counts as right if the top sign is the expected one and the app does not decline.
A sentence counts as right if the shown answer (phrase, key signs or signs) contains the expected idea.
Not part of src/evaluation/run_eval.py: these are not the test set, and nothing is tuned on them.
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ishara import config  # noqa: E402
from ishara.router import route  # noqa: E402
from ishara.script_detect import detect_script  # noqa: E402

WORDS = {"water": {"water", "drink"}, "mother": {"mother"}, "doctor": {"doctor"}, "rain": {"rain"},
         "house": {"house"}, "thank_you": {"thank_you"}}
SENTS = {"hungry_sentence": ("hungry", "food", "eat"), "hospital_sentence": ("hospital",)}


def shown(r: dict) -> tuple[str, list[str]]:
    """What the search box shows: (label for the report, list of sign ids / phrase words to match)."""
    if r["mode"] == "phrase":
        p = r["phrases"][0]
        return f"phrase “{p['text_en']}”", [p["text_en"].lower()]
    if r["mode"] == "keys":
        return "keys " + " · ".join(k["gloss_en"].upper() for k in r["keys"]), [k["sign_id"] for k in r["keys"]]
    if r["mode"] == "signs":
        return r["signs"][0]["gloss_en"].upper(), [r["signs"][0]["sign_id"]]
    return "declined", []


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    d = pd.read_csv("data/probe/languages_22.csv", dtype=str, keep_default_na=False)
    rows, tot = [], {"word": [0, 0, 0], "sent": [0, 0, 0]}  # right, declined, wrong
    for x in d.itertuples(index=False):
        cells, w_ok, s_ok = [], 0, 0
        for col, want in WORDS.items():
            label, got = shown(route(getattr(x, col), call_site="lang_probe"))
            ok = bool(got) and got[0] in want
            w_ok += ok; tot["word"][0 if ok else 1 if not got else 2] += 1
            cells.append(("✓ " if ok else "· " if not got else "✗ ") + label.lower())
        for col, want in SENTS.items():
            label, got = shown(route(getattr(x, col), call_site="lang_probe"))
            ok = any(w in g for g in got for w in want)
            s_ok += ok; tot["sent"][0 if ok else 1 if not got else 2] += 1
            cells.append(("✓ " if ok else "· " if not got else "✗ ") + label)
        rows.append([x.lang, f"{x.script} ({detect_script(x.water)})", f"{w_ok}/6", f"{s_ok}/2"] + cells)
        print(f"{x.lang:10} words {w_ok}/6  sentences {s_ok}/2")
    cols = ["Language", "Script (detected)", "Words", "Sentences"] + list(WORDS) + ["“I am hungry”", "“Where is the hospital?”"]
    t = pd.DataFrame(rows, columns=cols)
    w, s = tot["word"], tot["sent"]
    md = ["# 22-language spot check", "",
          "The 22 scheduled languages of India, typed in their usual script, through the app's search box (mode auto). Manipuri is tested in both of its scripts.",
          "Words and sentences were **AI-drafted and not checked by native speakers**; a miss can be a bad translation.",
          "✓ right · ✗ wrong · · declined (the app said it found no confident match).", "",
          f"**Words:** {w[0]}/{sum(w)} right, {w[1]} declined, {w[2]} wrong. "
          f"**Sentences:** {s[0]}/{sum(s)} right, {s[1]} declined, {s[2]} wrong.", "",
          "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    md += ["| " + " | ".join(map(str, r)) + " |" for r in t.values.tolist()]
    (config.EVAL_DIR / "language_probe.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"words {w}  sentences {s}  (right, declined, wrong) -> evaluation/language_probe.md")


def heldout() -> None:
    """Held-out sentences for the weak languages (data/probe/weak_heldout.csv), written BEFORE their name anchors
    were added and never used to write them. Appends a table to evaluation/language_probe.md."""
    d = pd.read_csv("data/probe/weak_heldout.csv", dtype=str, keep_default_na=False)
    res = []
    for x in d.itertuples(index=False):
        label, got = shown(route(x.query, call_site="lang_probe"))
        want = x.expected.split("|")
        ok = any(w in g for g in got for w in want)
        res.append((x.lang, ok, bool(got), f"{'✓' if ok else '·' if not got else '✗'} {x.meaning} → {label}"))
    t = pd.DataFrame(res, columns=["lang", "ok", "answered", "cell"])
    md = ["", "## Weak languages: held-out sentences", "",
          "Written before the weak-language sign names were added, and not used to write them. ✓ right · ✗ wrong · · declined.", "",
          f"**{int(t.ok.sum())}/{len(t)} right**, {int((~t.answered).sum())} declined, {int((t.answered & ~t.ok).sum())} wrong.", "",
          "| Language | Right | Sentences |", "|---|---|---|"]
    for lang, g in t.groupby("lang", sort=False):
        md.append(f"| {lang} | {int(g.ok.sum())}/{len(g)} | " + "<br>".join(g.cell) + " |")
        print(f"{lang:26} {int(g.ok.sum())}/{len(g)}")
    with open(config.EVAL_DIR / "language_probe.md", "a", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")
    print(f"held-out: {int(t.ok.sum())}/{len(t)} right")


if __name__ == "__main__":
    main()
    heldout()
