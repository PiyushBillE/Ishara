"""Dictionary expansion: data/raw/new_signs_*.txt -> data/raw/target_words.csv rows + data/anchors/batch_NN.csv.

Each line: word|category|gloss_hi|meaning_en|mr gloss|hinglish gloss|hi example|hinglish example|mr example|en example[|match]
(optional match: ISLRTC file-name glosses to try, e.g. "buy|purchase"; a word already listed without a video is replaced)
(the same 6 anchors per sign as the first 324). Signs already in target_words.csv are skipped, so it can be re-run.
Then run src/scripts/select_signs.py (matches the ISLRTC video), src/scripts/validate_data.py and src/scripts/build_index.py.
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from ishara import config  # noqa: E402

TARGETS = config.RAW_DIR / "target_words.csv"
ANCHORS = config.DATA_DIR / "anchors"
ROWS_PER_BATCH = 45


def sign_id(word: str) -> str:
    import re
    return re.sub(r"[^a-z0-9]+", "_", word.lower()).strip("_")


def main() -> None:
    targets = pd.read_csv(TARGETS, keep_default_na=False, dtype=str)
    known = set(targets.word_en.str.lower())
    anchored = set(pd.concat(pd.read_csv(f, keep_default_na=False, dtype=str) for f in ANCHORS.glob("batch_*.csv")).sign_id)
    new_t, new_a = [], []
    for f in sorted(config.RAW_DIR.glob("new_signs_*.txt")):
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip() or line.startswith("#"):
                continue
            p = [x.strip() for x in line.split("|", 10)]
            if len(p) not in (10, 11) or not all(p[:10]):
                sys.exit(f"{f.name}:{n}: need 10 non-empty fields (+ optional match), got {len(p)}")
            word, cat, ghi, meaning, mr_g, hl_g, hi_ex, hl_ex, mr_ex, en_ex = p[:10]
            match = p[10].replace(" | ", "|") if len(p) == 11 else ""
            if word.lower() in known:
                if not (len(p) == 11 and word.lower() not in anchored):
                    continue
                targets = targets[targets.word_en.str.lower() != word.lower()]  # re-add with its match list
            known.add(word.lower())
            new_t.append({"word_en": word, "match": match, "category": cat, "gloss_hi": ghi, "meaning_en": meaning})
            sid = sign_id(word)
            for lang, script, kind, text in [("mr", "Deva", "gloss", mr_g), ("hi-Latn", "Latn", "gloss", hl_g),
                                             ("hi", "Deva", "example", hi_ex), ("hi-Latn", "Latn", "example", hl_ex),
                                             ("mr", "Deva", "example", mr_ex), ("en", "Latn", "example", en_ex)]:
                new_a.append({"sign_id": sid, "lang": lang, "script": script, "kind": kind, "text": text,
                              "author": "ai_draft", "reviewed_by": ""})
    if not new_t:
        print("nothing new")
        return
    pd.concat([targets, pd.DataFrame(new_t)]).to_csv(TARGETS, index=False, encoding="utf-8")
    nums = [int(p.stem.split("_")[1]) for p in ANCHORS.glob("batch_*.csv")]
    nxt = max(nums) + 1
    a = pd.DataFrame(new_a)
    for i in range(0, len(a), ROWS_PER_BATCH):
        a.iloc[i:i + ROWS_PER_BATCH].to_csv(ANCHORS / f"batch_{nxt:02d}.csv", index=False, encoding="utf-8")
        nxt += 1
    print(f"added {len(new_t)} target words, {len(a)} anchors in {-(-len(a) // ROWS_PER_BATCH)} batch files")


if __name__ == "__main__":
    main()
