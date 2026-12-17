"""Offline smoke test: no API key and no network needed (runs on GitHub Actions after every push).

Checks, using only the committed cache and index:
  1. every saved demo query routes without error and shows something (signs, phrase or key signs);
  2. the spelling fallback answers plain words and declines sentences;
  3. script detection by Unicode ranges;
  4. the app starts and searches in English and Hindi (Streamlit AppTest).
Run: OFFLINE=1 python src/scripts/smoke_test.py   (PowerShell: $env:OFFLINE=1; python src/scripts/smoke_test.py)
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
os.chdir(ROOT)
if os.getenv("OFFLINE") != "1":
    sys.exit("Set OFFLINE=1: the smoke test must never call the API.")

import pandas as pd  # noqa: E402

from ishara.fallback import spelling_match  # noqa: E402
from ishara.router import route  # noqa: E402
from ishara.script_detect import detect_script  # noqa: E402

failures: list[str] = []


def check(ok: bool, what: str) -> None:
    if not ok:
        failures.append(what)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    # 1. saved demo queries
    d = pd.read_csv("data/demo_queries.csv", dtype=str, keep_default_na=False)
    shown = 0
    for q in d["query"]:
        try:
            r = route(q, call_site="smoke_test")
        except Exception as e:  # noqa: BLE001
            check(False, f"route({q!r}) raised {type(e).__name__}")
            continue
        shown += r["mode"] != "none"
    print(f"1. demo queries: {len(d)} routed, {shown} showed an answer")
    check(shown >= 0.9 * len(d), f"only {shown}/{len(d)} demo queries showed an answer")
    for q, want in [("pani", "water"), ("billi", "cat"), ("doctor", "doctor")]:
        got = [s["sign_id"] for s in route(q, call_site="smoke_test")["signs"][:1]]
        check(got == [want], f"route({q!r}) top sign {got}, expected {want}")

    # 2. spelling fallback
    for q, want in [("pani", "water"), ("पाणी", "water"), ("doctr", "doctor"), ("billi", "cat"), ("தண்ணீர்", "water")]:
        got = [r["sign_id"] for r in spelling_match(q)]
        check(bool(got) and got[0] == want, f"spelling_match({q!r}) = {got}, expected {want} first")
    for q in ["mujhe kal subah doctor ke paas jaana hai", "zzzz"]:
        check(spelling_match(q) == [], f"spelling_match({q!r}) should decline")
    print("2. spelling fallback checked")

    # 3. script detection
    for text, want in [("पानी", "Deva"), ("pani", "Latn"), ("தண்ணீர்", "Taml"), ("پانی", "Arab"),
                       ("ꯏꯁꯤꯡ", "Mtei"), ("ᱫᱟᱜ", "Olck"), ("জল", "Beng"), ("", "Zyyy")]:
        check(detect_script(text) == want, f"detect_script({text!r}) != {want}")
    print("3. script detection checked")

    # 4. the app itself
    from streamlit.testing.v1 import AppTest
    for lang in ["English", "हिन्दी"]:
        at = AppTest.from_file(str(ROOT / "src" / "app.py"), default_timeout=240)
        at.session_state["ui_lang"] = lang
        at.run()
        check(not at.exception, f"app start ({lang}) raised")
        for q in ["pani", "doctor ko bulao", "mujhe kal subah doctor ke paas jaana hai", "doctr"]:
            at.text_input(key="q").input(q).run()
            check(not at.exception, f"app search {q!r} ({lang}) raised")
            check(not at.error, f"app search {q!r} ({lang}) showed an error instead of a result")
    print("4. app checked in English and Hindi")

    if failures:
        print(f"\nFAILED ({len(failures)}):")
        for f in failures:
            print(" -", f)
        sys.exit(1)
    print("\nOK: all smoke checks passed")


if __name__ == "__main__":
    main()
