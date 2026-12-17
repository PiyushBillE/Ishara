"""Write data/raw/sign_list.csv, a lookup sheet of every sign by category. Writes no queries.
Re-run after signs.csv changes.

Usage: python src/scripts/make_sign_list.py
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from ishara import config  # noqa: E402

s = pd.read_csv(config.SIGNS_CSV, keep_default_na=False, dtype=str)
out = s[["category", "sign_id", "gloss_en", "gloss_hi", "sense_note", "meaning_en"]].sort_values(["category", "gloss_en"])
out.to_csv(config.RAW_DIR / "sign_list.csv", index=False, encoding="utf-8-sig")  # -sig so Excel shows Devanagari
print(f"sign_list.csv: {len(out)} signs in {out.category.nunique()} categories")
