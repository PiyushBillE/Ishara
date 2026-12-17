"""Pick one ISLRTC video per target word -> data/signs.csv (file name -> gloss + sense note, duplicate rules).

Inputs : data/raw/drive_files.csv (T3), data/raw/target_words.csv (word_en, match, category, gloss_hi, meaning_en)
Outputs: data/signs.csv
         data/raw/duplicates_to_review.csv  (every target with >1 candidate video, chosen one flagged; for Harshal)
         data/raw/unmatched_targets.csv     (targets with no video, plus closest Drive names)
File name -> label:  Hair_(Curly_Hair).mp4 -> gloss "hair", sense "curly hair";  Meat_(Sign_2).mp4 -> variant 2;
                     Numbers/10_Ten.mp4 -> gloss "ten", sense "10".
Preference among duplicates: matched on the main word, no sense note, no (Sign_N>1), not academic,
letter folders (Numbers folder for numbers), under 5 MB, then smallest.
"""
import re
import sys
from pathlib import Path

import pandas as pd
from rapidfuzz import process

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from ishara import config  # noqa: E402

DRIVE = config.RAW_DIR / "drive_files.csv"
TARGETS = config.RAW_DIR / "target_words.csv"
DUPES = config.RAW_DIR / "duplicates_to_review.csv"
UNMATCHED = config.RAW_DIR / "unmatched_targets.csv"
CREDIT = "ISLRTC, Govt. of India (ISL Dictionary, public Google Drive)"
ACADEMIC = re.compile(r"academic|math|science|physics|chemistry|biology|geograph|history|economics|computer|legal|law",
                      re.I)
DEVANAGARI = re.compile(r"[ऀ-ॿ]")
SIGNS_COLUMNS = ["sign_id", "gloss_en", "sense_note", "gloss_hi", "category", "meaning_en", "drive_file_id",
                 "file_name", "size_mb", "local_clip", "source", "credit"]


def norm(s: str) -> str:
    s = re.sub(r"[_\-]+", " ", str(s).lower())
    return re.sub(r"\s+", " ", s).strip()


def parse_name(file_name: str, collection: str) -> tuple[str, str, int]:
    """file name -> (gloss, sense_note, variant)."""
    stem = re.sub(r"\.[A-Za-z0-9]+$", "", file_name).strip()
    variant, senses = 1, []
    for p in re.findall(r"\(([^)]*)\)", stem):
        m = re.fullmatch(r"\s*sign[_ ]*(\d+)\s*", p, re.I)
        if m:
            variant = int(m.group(1))
        elif p.strip():
            senses.append(norm(p))
    gloss = norm(re.sub(r"\([^)]*\)", " ", stem))
    if collection == "Numbers":
        m = re.fullmatch(r"(\d+)\s+(.+)", gloss)
        if m:
            gloss, senses = m.group(2), [m.group(1)] + senses
    return gloss, "; ".join(senses), variant


def rank_key(c: dict, category: str, meaning: str) -> tuple:
    letter_folder = len(c["collection"]) == 1
    home = (c["collection"] == "Numbers") if category == "numbers" else letter_folder
    overlap = len(set(c["sense"].split()) & set(norm(meaning).split())) if c["sense"] else 0
    return (
        c["match_rank"],                       # main word before alternates
        c["sense"] != "",                      # plain entry first
        -overlap,                              # if sense notes, the one closest to our meaning
        c["variant"] > 1,                      # Sign_1 before Sign_2
        bool(ACADEMIC.search(c["sense"] + " " + c["collection"] + " " + c["folder_path"])),
        not home,
        c["size_mb"] >= 5,
        c["size_mb"],
    )


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    drive = pd.read_csv(DRIVE)
    targets = pd.read_csv(TARGETS, keep_default_na=False)

    parsed = drive.apply(lambda r: parse_name(r.file_name, r.collection), axis=1, result_type="expand")
    drive[["gloss", "sense", "variant"]] = parsed
    drive = drive[~drive.gloss.str.contains(DEVANAGARI)]  # Hindi-named files: not matched in this pass
    by_gloss = {g: grp.to_dict("records") for g, grp in drive.groupby("gloss")}

    used, signs, dupes, missing = set(), [], [], []
    for t in targets.itertuples(index=False):
        terms = [norm(x) for x in (t.match.split("|") if t.match else [])] or [norm(t.word_en)]
        if norm(t.word_en) not in terms:
            terms.insert(0, norm(t.word_en))
        cands = []
        for i, term in enumerate(terms):
            for c in by_gloss.get(term, []):
                if c["file_id"] not in used:
                    cands.append({**c, "match_rank": i})
        if not cands:
            missing.append(t)
            continue
        cands.sort(key=lambda c: rank_key(c, t.category, t.meaning_en))
        best = cands[0]
        used.add(best["file_id"])
        sign_id = re.sub(r"[^a-z0-9]+", "_", t.word_en.lower()).strip("_")
        signs.append({
            "sign_id": sign_id, "gloss_en": t.word_en, "sense_note": best["sense"], "gloss_hi": t.gloss_hi,
            "category": t.category, "meaning_en": t.meaning_en, "drive_file_id": best["file_id"],
            "file_name": best["file_name"], "size_mb": best["size_mb"], "local_clip": "",
            "source": f"ISLRTC Drive: {best['folder_path']}", "credit": CREDIT,
        })
        if len(cands) > 1:
            for j, c in enumerate(cands):
                dupes.append({"sign_id": sign_id, "chosen": "yes" if j == 0 else "", "collection": c["collection"],
                              "folder_path": c["folder_path"], "file_name": c["file_name"],
                              "sense": c["sense"], "size_mb": c["size_mb"], "file_id": c["file_id"],
                              "drive_link": f"https://drive.google.com/file/d/{c['file_id']}/view",
                              "harshal_decision": ""})

    pd.DataFrame(signs, columns=SIGNS_COLUMNS).to_csv(config.SIGNS_CSV, index=False, encoding="utf-8")
    pd.DataFrame(dupes).to_csv(DUPES, index=False, encoding="utf-8")

    all_glosses = sorted(set(drive.gloss))
    um = [{"word_en": t.word_en, "category": t.category,
           "closest_drive_glosses": " | ".join(g for g, s, _ in process.extract(norm(t.word_en), all_glosses, limit=4))}
          for t in missing]
    pd.DataFrame(um, columns=["word_en", "category", "closest_drive_glosses"]).to_csv(UNMATCHED, index=False,
                                                                                      encoding="utf-8")

    df = pd.DataFrame(signs)
    print(f"targets {len(targets)} -> signs {len(df)} | unmatched {len(missing)} | "
          f"targets with duplicates {df.sign_id.isin({d['sign_id'] for d in dupes}).sum()}")
    print("per category:", df.category.value_counts().to_dict())
    print(f"with sense note: {(df.sense_note != '').sum()} | over 5 MB: {(df.size_mb >= 5).sum()} | "
          f"median size {df.size_mb.median():.1f} MB")
    print("chosen from:", df.source.str.replace('ISLRTC Drive: ', '').value_counts().head(6).to_dict())
    if um:
        print("\nUnmatched (closest Drive names):")
        for u in um:
            print(f"  {u['word_en']:<16} -> {u['closest_drive_glosses']}")


if __name__ == "__main__":
    main()
