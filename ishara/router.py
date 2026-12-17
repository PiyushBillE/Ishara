"""One search box: decide, by fixed rules, whether to show single signs, an everyday phrase or key signs.

No model is involved in the decision. It only uses the existing modes (each evaluated on its own):
  search()         word -> top signs                 (eval: signs table)
  search_phrases() sentence -> curated phrase         (eval: phrase table)
  key_ideas()      any sentence -> signs for its words (beta)
search() and search_phrases() embed the same text with the same instruction, so they share one cached vector:
"auto" costs one Param 2 call, plus one batched call only when it falls through to key signs.

Rules for mode="auto":
  1. The text matches one of the 120 everyday phrases with High confidence          -> phrase.
  2. One or two content words (filler words like "hai", "ko", "the" don't count)  -> signs.
  3. Longer text with a Medium phrase match, unless a single sign matches better
     with High confidence ("aaj bahut garmi hai": HOT 0.89 beats "I have a fever" 0.78) -> phrase.
  4. Otherwise key signs, if they find two or more signs                           -> keys.
  5. Otherwise single signs if confident, else "none" (the app says it found no confident match).

CLI: python -m ishara.router "mujhe kal subah doctor ke paas jaana hai"
"""
from ishara.embed import NotCached
from ishara.keyideas import STOPWORDS, TOKEN, key_ideas
from ishara.normalize import normalize
from ishara.phrases import search_phrases
from ishara.search import is_confident, search

MODES = ("auto", "signs", "phrase", "keys")


def content_words(text: str) -> int:
    return sum(w not in STOPWORDS for w in TOKEN.findall(normalize(text)))


def route(query: str, mode: str = "auto", call_site: str = "app") -> dict:
    """Return {"mode": signs|phrase|keys|none, "signs", "phrases", "keys", "auto": bool}. Raises NotCached/EmbedError
    only when the first (sign) search can't run; a missing key-signs vector in auto mode just skips that step."""
    out = {"mode": "none", "signs": [], "phrases": [], "keys": [], "auto": mode == "auto"}
    if mode == "keys":
        out["keys"] = key_ideas(query, call_site=call_site + "_keyideas")
        out["mode"] = "keys" if out["keys"] else "none"
        return out
    out["signs"] = search(query, call_site=call_site)
    if mode == "signs":
        out["mode"] = "signs" if is_confident(out["signs"]) else "none"
        return out
    if mode == "phrase" or len(TOKEN.findall(normalize(query))) > 1:  # same cached vector: no extra call
        out["phrases"] = search_phrases(query, call_site=call_site + "_phrases")
    top_phrase = out["phrases"][0]["confidence"] if out["phrases"] else "low"
    if mode == "phrase":
        out["mode"] = "phrase" if top_phrase != "low" else "none"
        return out
    if top_phrase == "high":
        out["mode"] = "phrase"
        return out
    if content_words(query) <= 2:
        out["mode"] = "signs" if is_confident(out["signs"]) else "none"
        return out
    sign_beats_phrase = bool(out["signs"]) and out["signs"][0]["confidence"] == "high" \
        and out["signs"][0]["score"] > out["phrases"][0]["score"]
    if top_phrase == "medium" and not sign_beats_phrase:
        out["mode"] = "phrase"
        return out
    try:
        out["keys"] = key_ideas(query, call_site=call_site + "_keyideas")
    except NotCached:
        out["keys"] = []
    if len(out["keys"]) >= 2:
        out["mode"] = "keys"
    elif is_confident(out["signs"]):
        out["mode"] = "signs"
    return out


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    r = route(" ".join(sys.argv[1:]) or "pani", call_site="router_cli")
    print("mode:", r["mode"])
    if r["mode"] == "signs":
        print([(s["gloss_en"], s["confidence"]) for s in r["signs"] if s["confidence"] != "low"])
    elif r["mode"] == "phrase":
        print(r["phrases"][0]["text_en"], [s["gloss_en"] for s in r["phrases"][0]["sequence"]])
    elif r["mode"] == "keys":
        print([(k["span"], k["gloss_en"]) for k in r["keys"]])
