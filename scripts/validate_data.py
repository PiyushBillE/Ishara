"""Validate the data files. Exit code 1 on any error. (T4 minimal version; T8 adds anchors, phrases, leakage.)

Usage: python scripts/validate_data.py
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from ishara import config  # noqa: E402

SIGNS_COLUMNS = ["sign_id", "gloss_en", "sense_note", "gloss_hi", "category", "meaning_en", "drive_file_id",
                 "file_name", "size_mb", "local_clip", "source", "credit"]
REQUIRED = ["sign_id", "gloss_en", "gloss_hi", "category", "meaning_en", "drive_file_id", "file_name", "credit"]
MIN_SIGNS = 150


def check_signs(errors: list[str]) -> pd.DataFrame | None:
    if not config.SIGNS_CSV.exists():
        errors.append("data/signs.csv is missing")
        return None
    s = pd.read_csv(config.SIGNS_CSV, keep_default_na=False, dtype=str)
    if list(s.columns) != SIGNS_COLUMNS:
        errors.append(f"signs.csv columns {list(s.columns)} != {SIGNS_COLUMNS}")
        return s
    for col in REQUIRED:
        n = (s[col].str.strip() == "").sum()
        if n:
            errors.append(f"signs.csv: {n} empty {col}")
    for col in ("sign_id", "drive_file_id"):
        d = s[s[col].duplicated()][col].tolist()
        if d:
            errors.append(f"signs.csv: duplicate {col}: {d[:5]}")
    bad_id = s[~s.sign_id.str.fullmatch(r"[a-z0-9_]+")].sign_id.tolist()
    if bad_id:
        errors.append(f"signs.csv: bad sign_id format: {bad_id[:5]}")
    drive_csv = config.RAW_DIR / "drive_files.csv"
    if drive_csv.exists():
        known = set(pd.read_csv(drive_csv, usecols=["file_id"]).file_id)
        unknown = s[~s.drive_file_id.isin(known)].sign_id.tolist()
        if unknown:
            errors.append(f"signs.csv: drive_file_id not in drive_files.csv: {unknown[:5]}")
    if len(s) < MIN_SIGNS:
        errors.append(f"signs.csv: only {len(s)} signs (minimum {MIN_SIGNS})")
    return s


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    errors: list[str] = []
    s = check_signs(errors)
    if s is not None and not errors:
        print(f"signs.csv OK: {len(s)} signs, {s.category.nunique()} categories")
    for e in errors:
        print("ERROR:", e)
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
