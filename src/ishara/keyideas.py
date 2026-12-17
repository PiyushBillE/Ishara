"""Sentence -> key signs (beta). For a free sentence that is not in the phrase library:
take every 1-3-word span, embed ALL spans in one batched query call, score each span against the sign anchors
(best anchor per sign), then greedily keep the strongest non-overlapping spans above KEY_THRESHOLD, one per sign
(longer spans rank slightly lower: KEY_LEN_PENALTY per extra word).
Results are returned in the order the user typed them. This is key ideas only, NOT ISL grammar.

Spans made only of function words (a small fixed list per language) are skipped: rules, not a model.
CLI: python -m ishara.keyideas "mujhe kal doctor ke paas jaana hai"
"""
import re
import sys

import numpy as np

from ishara import config
from ishara.embed import embed
from ishara.index import load_index, load_signs
from ishara.normalize import normalize

STOPWORDS = set("""
a an the is am are was were be to of in on at for and or but my me i you your he she it we they this that
do does did have has had will can please
hai hain tha thi the ho hoon hun ka ki ke ko mein me se par aur ya bhi to toh na nahi kya
mujhe main mera meri mere hum tum aap uska uski usko ye yeh wo woh
है हैं था थी थे हो हूँ हूं का की के को में से पर और या भी तो न ना
मुझे मैं मेरा मेरी मेरे हम तुम आप उसका उसकी उसको यह ये वह वो
आहे आहेत होता होती मी मला माझा माझी माझे तू तुला तुझा आम्ही ते ती हे ला ना चा ची चे आणि पण
""".split())
TOKEN = re.compile(r"[^\s,.;:!?।॥\"'()]+")
CLAUSE = re.compile(r"[,.;:!?।॥]+")  # pieces never cross these, so "अरेच्चा! उद्या" is not one piece


def spans(text: str, max_tokens: int = config.KEY_MAX_TOKENS) -> list[tuple[int, int, str]]:
    """All 1-3-word pieces inside each clause, as (start, end, text) with token positions in the whole text."""
    out, base = [], 0
    for clause in CLAUSE.split(text):
        toks = TOKEN.findall(clause)[:max(0, max_tokens - base)]
        for n in (1, 2, 3):
            for i in range(len(toks) - n + 1):
                words = toks[i:i + n]
                if all(w in STOPWORDS for w in words):
                    continue
                out.append((base + i, base + i + n, " ".join(words)))
        base += len(toks)
    return out


# Grammar words left out of the "no sign for" list only (matching is unchanged): pronouns, case markers, conjunctions.
NOT_LISTED = set("""
unko usko inko isko unhe use ise kyunki kyonki kyuki bahut bhi tha thi the le ne se ka ki ke ko
उनको उसको इनको इसको उन्हें उसे इसे क्योंकि बहुत भी था थी थे ले ने से का की के को
त्यांना त्याला तिला आणि पण खूप पण की का च ने ला
his her their its our your my me he she they we you it because and or but so very also the a an of to in on
""".split())


def uncovered(sentence: str, results: list[dict]) -> tuple[list[str], bool]:
    """Content words that got no sign (filler words don't count), and whether the sentence was cut at KEY_MAX_TOKENS."""
    toks = TOKEN.findall(normalize(sentence))
    used = {i for r in results for i in range(r["start"], r["end"])}
    used_words = {toks[i] for i in used if i < len(toks)}  # a repeated word already shown is not "missing"
    missing = [w for i, w in enumerate(toks[:config.KEY_MAX_TOKENS]) if i not in used and w not in used_words
               and w not in STOPWORDS
               and w.lower() not in NOT_LISTED and len(w) > 1]
    return list(dict.fromkeys(missing)), len(toks) > config.KEY_MAX_TOKENS


def key_ideas(sentence: str, call_site: str = "keyideas") -> list[dict]:
    text = normalize(sentence)
    sp = spans(text)
    if not sp:
        return []
    ix = load_index()
    qv = embed([s for _, _, s in sp], "query", call_site=call_site)  # one batched call for all spans
    scores = qv @ ix["vectors"].T                                     # (n_spans, n_anchors)
    best = np.full((len(sp), len(ix["signs"])), -np.inf, dtype=np.float32)
    for j in range(len(sp)):
        np.maximum.at(best[j], ix["sign_idx"], scores[j])
    top_sign = best.argmax(1)
    top_score = best.max(1)
    used_tok, used_sign, chosen = set(), set(), []
    # strongest first, with a small penalty per extra word so a long span can't swallow a better single word
    # ("खिड़की बंद करो" -> DOOR loses to "बंद करो" -> CLOSE + "खिड़की" -> WINDOW); the threshold uses the raw score
    rank = top_score - config.KEY_LEN_PENALTY * np.array([e - s - 1 for s, e, _ in sp])
    for j in np.argsort(-rank, kind="stable"):
        if top_score[j] < config.KEY_THRESHOLD:
            continue
        toks = set(range(sp[j][0], sp[j][1]))
        if toks & used_tok or top_sign[j] in used_sign:
            continue
        used_tok |= toks
        used_sign.add(top_sign[j])
        chosen.append(j)
    signs = load_signs().set_index("sign_id")
    out = []
    for j in sorted(chosen, key=lambda j: sp[j][0]):
        sid = str(ix["signs"][top_sign[j]])
        s = signs.loc[sid]
        rows = np.flatnonzero(ix["sign_idx"] == top_sign[j])
        a = rows[np.argmax(scores[j, rows])]
        out.append({"span": sp[j][2], "start": sp[j][0], "end": sp[j][1], "sign_id": sid, "score": float(top_score[j]), "gloss_en": s.gloss_en,
                    "gloss_hi": s.gloss_hi, "meaning_en": s.meaning_en, "drive_file_id": s.drive_file_id,
                    "local_clip": s.local_clip, "why_text": str(ix["text"][a]), "why_lang": str(ix["lang"][a])})
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for r in key_ideas(" ".join(sys.argv[1:]) or "mujhe kal doctor ke paas jaana hai"):
        print(f"'{r['span']}' -> {r['gloss_en'].upper()} {r['score']:.3f} (why '{r['why_text']}' [{r['why_lang']}])")
