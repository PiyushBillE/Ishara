"""T2 probe: does Param 2 match short Hindi / Hinglish / Marathi queries to English glosses?

Go/no-go check before building; NOT part of the reported evaluation.
Compares 3 query instructions (documents never get one) and 1024 vs 2048 dims.
Usage: python src/scripts/probe_param2.py [--detail]
"""
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ishara.embed import embed  # noqa: E402  (the only model gateway)

INSTRUCTIONS = {
    "a_card": "Retrieve text based on user query.",
    "b_dict": "Given a word or short phrase in any Indian language or English, "
              "find the dictionary entry with the same meaning.",
    "c_none": None,
}

# 10 target glosses + 20 distractors (some deliberately close in meaning)
GLOSSES = ["water", "hungry", "mother", "doctor", "school", "pain", "where", "thank you", "bus", "tomorrow",
           "food", "father", "hospital", "teacher", "medicine", "when", "sorry", "train", "yesterday", "today",
           "milk", "thirsty", "sister", "house", "happy", "sick", "money", "car", "morning", "what"]

# concept -> (Hindi, Hinglish, Marathi)
WORDS = {
    "water": ("पानी", "pani", "पाणी"),
    "hungry": ("भूख", "bhookh", "भूक"),
    "mother": ("माँ", "maa", "आई"),
    "doctor": ("चिकित्सक", "daktar", "डॉक्टर"),
    "school": ("विद्यालय", "vidyalay", "शाळा"),
    "pain": ("दर्द", "dard", "दुखणे"),
    "where": ("कहाँ", "kahan", "कुठे"),
    "thank you": ("धन्यवाद", "shukriya", "आभार"),
    "bus": ("बस", "bas", "बस"),
    "tomorrow": ("कल", "kal", "उद्या"),
}

SENT_DOCS = ["I am very hungry", "Call the doctor", "Where is the bus stop?", "I have a headache",
             "School is closed tomorrow", "I am thirsty", "Where is the hospital?", "My mother is at home",
             "Thank you very much", "The train is late"]
SENT_QUERIES = [("मुझे बहुत भूख लगी है", 0), ("डॉक्टर को बुलाओ", 1), ("बस स्टॉप कहाँ है?", 2),
                ("मेरे सिर में दर्द है", 3), ("कल स्कूल बंद है", 4)]


def build_items():
    items = []  # (query, lang, doc_set, gold_index)
    for concept, forms in WORDS.items():
        for lang, q in zip(("hi", "hi-Latn", "mr"), forms):
            items.append((q, lang, "gloss", GLOSSES.index(concept)))
    for q, gold in SENT_QUERIES:
        items.append((q, "hi-sent", "sent", gold))
    return items


def run(instr_name, dims, docs, items):
    instr = INSTRUCTIONS[instr_name]
    qv = embed([q for q, *_ in items], "query", call_site="probe_param2", instruction=instr, dims=dims)
    ranks, golds = [], []
    for v, (q, lang, ds, gold) in zip(qv, items):
        s = docs[ds] @ v
        ranks.append(int((s > s[gold]).sum()) + 1)
        golds.append(float(s[gold]))
    return np.array(ranks), np.array(golds)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    detail = "--detail" in sys.argv
    items = build_items()
    langs = np.array([it[1] for it in items])
    rows, results = [], {}
    for dims in (1024, 2048):
        t0 = time.perf_counter()
        docs = {"gloss": embed(GLOSSES, "document", call_site="probe_param2", dims=dims),
                "sent": embed(SENT_DOCS, "document", call_site="probe_param2", dims=dims)}
        for name in INSTRUCTIONS:
            if dims == 2048 and name == "c_none":
                continue
            ranks, gs = run(name, dims, docs, items)
            results[(name, dims)] = (ranks, gs)
            per = {l: f"{(ranks[langs == l] == 1).mean():.0%}" for l in ("hi", "hi-Latn", "mr", "hi-sent")}
            rows.append((name, dims, (ranks == 1).mean(), (ranks <= 3).mean(), (1 / ranks).mean(), per))
        print(f"[dims={dims}] done in {time.perf_counter() - t0:.1f}s (includes cache hits)")

    print(f"\n{len(items)} probes (30 words vs 30 English glosses, 5 sentences vs 10 English sentences)")
    print(f"{'instruction':<8} {'dims':>5} {'top1':>5} {'top3':>5} {'MRR':>5}  top1 by lang")
    for name, dims, t1, t3, mrr, per in rows:
        print(f"{name:<8} {dims:>5} {t1:>5.0%} {t3:>5.0%} {mrr:>5.2f}  {per}")
    best = max((r for r in rows if r[1] == 1024), key=lambda r: (r[2], r[4]))
    print(f"\nBest at 1024: {best[0]}  (top1 {best[2]:.0%}, top3 {best[3]:.0%})")

    if detail:
        ranks, gs = results[(best[0], 1024)]
        for (q, lang, ds, gold), r, g in zip(items, ranks, gs):
            target = GLOSSES[gold] if ds == "gloss" else SENT_DOCS[gold]
            print(f"  {lang:<8} {q:<22} -> {target:<26} rank {r:>2}  score {g:.3f}")


if __name__ == "__main__":
    main()
