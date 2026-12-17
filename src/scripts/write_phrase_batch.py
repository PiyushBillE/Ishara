"""Helper: write data/phrase_anchors/batch_NN.csv from a dict {phrase_id: (hi, hi_latn, mr)}.
The en row is text_en from phrases.csv. All rows author=ai_draft. Usage: imported by one-off drafting snippets."""
import csv
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from ishara import config  # noqa: E402


def write_batch(n: int, rows: dict[str, tuple[str, str, str]]) -> Path:
    en = pd.read_csv(config.PHRASES_CSV, keep_default_na=False, dtype=str).set_index("phrase_id").text_en
    out = config.PHRASE_ANCHORS_DIR / f"batch_{n:02d}.csv"
    out.parent.mkdir(exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["phrase_id", "lang", "script", "text", "author", "reviewed_by"])
        for pid, (hi, hl, mr) in rows.items():
            for lang, script, text in (("hi", "Deva", hi), ("hi-Latn", "Latn", hl), ("mr", "Deva", mr), ("en", "Latn", en[pid])):
                w.writerow([pid, lang, script, text, "ai_draft", ""])
    return out
