"""Ishara Setu: type what you mean in an Indian language, see the Indian Sign Language sign for it.

Every text shown comes from data files or the fixed strings below. The only model is Param 2 Embedding,
called through ishara/embed.py.
"""
import re

import pandas as pd

import streamlit as st

from ishara import config
from ishara.embed import EmbedError, NotCached, api_recently_down
from ishara.clusters import groups
from ishara.index import load_index, load_signs
from ishara.keyideas import key_ideas
from ishara.phrases import load_phrase_index, search_phrases
from ishara.search import is_confident, search

st.set_page_config(page_title="Ishara Setu · ISL sign finder", page_icon="🤟", layout="centered")

EXAMPLES = ["पानी", "doctor ko bulao", "मुझे भूख लगी है", "पाऊस", "where is the toilet", "मदद करो"]
PHRASE_EXAMPLES = ["bus stop kahan milega", "मुझे तेज़ बुखार है", "पोलिसांना फोन करा", "how much does this cost",
                   "pet mein dard hai", "please close the door"]
ORDER_NOTE = ("Key signs for this sentence, one after another. ISL word order not certified: ISL has its own "
              "grammar, and no ISL expert has checked these sequences yet.")
KEY_EXAMPLES = ["mujhe kal subah doctor ke paas jaana hai", "मेरी माँ को बुखार है और दवाई चाहिए", "मला आज शाळेत जायचं नाही",
                "where can I buy cheap vegetables in the market", "बाहर बहुत ठंड है, खिड़की बंद करो",
                "my brother lost his phone in the train"]
KEY_NOTE = ("Beta. Key ideas only, not ISL grammar: each sign matches some of your words, shown in the order you "
            "typed. Words with no sign here are left out, and some matches may be wrong.")
CONTEXTS = {"home": "At home", "school": "At school", "hospital": "At the hospital", "shop": "At a shop",
            "travel": "Travel", "emergency": "Emergency"}
CREDIT = ("Sign videos © Indian Sign Language Research and Training Centre (ISLRTC), Govt. of India, "
          "played from ISLRTC's public ISL Dictionary on Google Drive.")
LANG_NAMES = {"en": "English", "hi": "Hindi", "hi-Latn": "Hinglish", "mr": "Marathi",
              "ta": "Tamil (not verified)", "bn": "Bengali (not verified)"}
KIND_NAMES = {"gloss": "sign label", "meaning": "meaning", "example": "example"}
CONFIDENCE = {"high": ("High confidence", "green"), "medium": ("Medium confidence: check the meaning", "orange"),
              "low": ("Low confidence", "gray")}


@st.cache_resource(show_spinner=False)
def warm() -> int:
    load_index()
    groups()
    load_phrase_index()
    return len(load_signs())


@st.cache_data(show_spinner=False, ttl=3600)
def cached_search(q: str) -> list[dict]:
    return search(q, call_site="app")


@st.cache_data(show_spinner=False)
def demo_queries(mode: str) -> list[tuple[str, str]]:
    d = pd.read_csv(config.DEMO_QUERIES_CSV, keep_default_na=False, dtype=str)
    return [(r.query, r.lang) for r in d[d["mode"] == mode].itertuples(index=False)]


def live_search_off() -> bool:
    return config.OFFLINE or api_recently_down()


def saved_queries(mode: str, target: str) -> None:
    """Banner + searchable picker of prewarmed queries. Their results come from saved vectors, computed as in live mode."""
    opts = demo_queries(mode)
    total = sum(len(demo_queries(m)) for m in ("sign", "phrase", "keyideas"))
    if config.OFFLINE:
        st.warning(f"Offline demo mode: live search is switched off. Pick any of the {total} saved queries below. "
                   "Their results are computed exactly as in live mode, from saved vectors.")
    else:
        st.warning(f"Live search is not reachable right now (the Param 2 service did not answer). Pick any of the "
                   f"{total} saved queries below. Their results are computed exactly as in live mode, from saved vectors.")
    labels = {q: f"{q}  ·  {LANG_NAMES.get(lang, lang)}" for q, lang in opts}
    st.selectbox("Saved queries", list(labels), index=None, key=f"pick_{mode}", format_func=labels.get,
                 placeholder="Type to search the saved queries…",
                 on_change=lambda: st.session_state.update({target: st.session_state[f"pick_{mode}"] or ""}))


@st.cache_data(show_spinner=False, ttl=3600)
def cached_keyideas(q: str) -> list[dict]:
    return key_ideas(q, call_site="app_keyideas")


@st.cache_data(show_spinner=False, ttl=3600)
def cached_phrases(q: str) -> list[dict]:
    return search_phrases(q, call_site="app_phrases")


def video(r: dict) -> None:
    if r["local_clip"]:
        st.video(r["local_clip"], loop=True, autoplay=True, muted=True)
        return
    fid = r["drive_file_id"]
    if re.fullmatch(r"[A-Za-z0-9_-]+", fid):  # Drive ids only: never pass anything else to an iframe
        st.iframe(f"https://drive.google.com/file/d/{fid}/preview", height=300)


def result_card(rank: int, r: dict) -> None:
    with st.container(border=True):
        st.markdown(f"### {rank}. {r['gloss_en'].capitalize()} · {r['gloss_hi']}")
        st.caption(r["meaning_en"])
        video(r)
        st.markdown(f"[Open in Google Drive](https://drive.google.com/file/d/{r['drive_file_id']}/view)")
        score = max(0.0, min(1.0, r["score"]))
        label, color = CONFIDENCE[r["confidence"]]
        st.badge(label, color=color)
        st.progress(score, text=f"Match {score:.0%}")
        lang = LANG_NAMES.get(r["why_lang"], r["why_lang"])
        kind = KIND_NAMES.get(r["why_kind"], r["why_kind"])
        st.caption(f"Why this sign: your words matched the {lang} {kind} “{r['why_text']}”.")
        if r["close"]:
            st.caption("Close but different. Make sure you mean this sign and not:")
            for c in r["close"]:
                left, right = st.columns([4, 1], vertical_alignment="center")
                left.markdown(f"**{c['gloss_en'].capitalize()}** · {c['gloss_hi']}: {c['meaning_en']}")
                right.button("See it", key=f"close_{rank}_{c['sign_id']}", width="stretch",
                             on_click=st.session_state.update, kwargs={"q": c["gloss_en"]})


def find_tab() -> None:
    st.write("Type what you mean in Hindi, Hinglish, Marathi or English. See the Indian Sign Language sign.")
    if "q" not in st.session_state:
        st.session_state.q = ""
    cols = st.columns(3)
    for i, ex in enumerate(EXAMPLES):
        cols[i % 3].button(ex, key=f"ex{i}", width="stretch",
                           on_click=st.session_state.update, kwargs={"q": ex})
    off = live_search_off()
    if off:
        saved_queries("sign", "q")
    q = st.text_input("What do you want to say?", key="q", placeholder="e.g. पानी, bhookh lagi hai, आई")
    if not q.strip():
        return
    try:
        with st.spinner("Finding the sign…"):
            results = cached_search(q.strip())
    except (NotCached, EmbedError):
        st.error("This search could not run: it needs the live Param 2 service, and it was not saved in advance.")
        if not off:
            saved_queries("sign", "q")
        return
    if not results:
        st.info("Type a word or a short sentence.")
        return
    if not is_confident(results):
        st.warning("No confident match. Try a simpler word, a different spelling, or one of the examples above.")
        with st.expander("Closest guesses (not confident)"):
            for i, r in enumerate(results, 1):
                result_card(i, r)
        return
    shown = [r for r in results if r["confidence"] != "low"]
    for i, r in enumerate(shown, 1):
        result_card(i, r)


def phrase_card(r: dict) -> None:
    seq = r["sequence"]
    with st.container(border=True):
        st.markdown(f"### “{r['text_en']}”")
        st.caption(CONTEXTS.get(r["context"], r["context"]))
        label, color = CONFIDENCE[r["confidence"]]
        st.badge(label, color=color)
        score = max(0.0, min(1.0, r["score"]))
        st.progress(score, text=f"Match {score:.0%}")
        lang = LANG_NAMES.get(r["why_lang"], r["why_lang"])
        st.caption(f"Why this phrase: your words matched the {lang} version “{r['why_text']}”.")
        st.info(ORDER_NOTE)
        sign_player(seq, "ph")


def sign_player(seq: list[dict], p: str) -> None:
    """Numbered sign chips + one video at a time with Previous/Next, or all at once. State: st.session_state[p_step]."""
    n = len(seq)
    step = min(st.session_state.get(f"{p}_step", 0), n - 1)
    cols = st.columns(n)
    for i, s in enumerate(seq):
        cols[i].button(f"{i + 1}. {s['gloss_en'].upper()}", key=f"{p}_chip_{i}", width="stretch",
                       type="primary" if i == step else "secondary",
                       on_click=st.session_state.update, kwargs={f"{p}_step": i})
    show_all = st.toggle("Show all signs at once", key=f"{p}_all")
    for i, s in enumerate(seq):
        if not show_all and i != step:
            continue
        head = f"{i + 1}. " if show_all else f"Sign {step + 1} of {n}: "
        st.markdown(f"**{head}{s['gloss_en'].capitalize()} · {s['gloss_hi']}**")
        st.caption(s["meaning_en"])
        if "span" in s:
            lang = LANG_NAMES.get(s["why_lang"], s["why_lang"])
            st.caption(f"From your words “{s['span']}” (matched the {lang} text “{s['why_text']}”, {s['score']:.0%}).")
        video(s)
    if show_all:
        return
    prev, nxt = st.columns(2)
    prev.button("← Previous sign", key=f"{p}_prev", width="stretch", disabled=step == 0,
                on_click=st.session_state.update, kwargs={f"{p}_step": step - 1})
    nxt.button("Next sign →", key=f"{p}_next", width="stretch", disabled=step >= n - 1,
               on_click=st.session_state.update, kwargs={f"{p}_step": step + 1})


def phrases_tab() -> None:
    st.write("Type a whole everyday sentence (at home, school, the hospital, a shop, while travelling or in an "
             "emergency). See its key signs one by one.")
    if "pq" not in st.session_state:
        st.session_state.pq = ""
    cols = st.columns(3)
    for i, ex in enumerate(PHRASE_EXAMPLES):
        cols[i % 3].button(ex, key=f"ph{i}", width="stretch", on_click=st.session_state.update, kwargs={"pq": ex})
    off = live_search_off()
    if off:
        saved_queries("phrase", "pq")
    pq = st.text_input("Your sentence", key="pq", placeholder="e.g. bus kahan rukti hai, मला ताप आला आहे").strip()
    if not pq:
        return
    try:
        with st.spinner("Finding the phrase…"):
            results = cached_phrases(pq)
    except (NotCached, EmbedError):
        st.error("This sentence could not be matched: it needs the live Param 2 service, and it was not saved in advance.")
        if not off:
            saved_queries("phrase", "pq")
        return
    if not results:
        st.info("Type a short everyday sentence.")
        return
    if results[0]["confidence"] == "low":
        st.warning("No matching everyday phrase. For single words, try the Find a sign tab; "
                   "for other sentences, try Key signs (beta).")
        with st.expander("Closest phrases (not confident)"):
            for r in results:
                st.markdown(f"- “{r['text_en']}” ({r['score']:.0%})")
        return
    candidates = [r for r in results if r["confidence"] != "low"]
    if st.session_state.get("ph_q") != pq:  # new sentence: start at the best phrase, first sign
        st.session_state.update(ph_q=pq, ph_pick=candidates[0]["phrase_id"], ph_step=0)
    by_id = {r["phrase_id"]: r for r in candidates}
    if len(candidates) > 1:
        pick = st.radio("Closest everyday phrases", list(by_id), key="ph_pick",
                        format_func=lambda pid: f"“{by_id[pid]['text_en']}” ({by_id[pid]['score']:.0%})",
                        on_change=st.session_state.update, kwargs={"ph_step": 0})
    else:
        pick = candidates[0]["phrase_id"]
    phrase_card(by_id.get(pick, candidates[0]))


def keyideas_tab() -> None:
    st.write("Type any sentence. The app picks out the words it has signs for and shows those signs in your order.")
    if "kq" not in st.session_state:
        st.session_state.kq = ""
    cols = st.columns(2)
    for i, ex in enumerate(KEY_EXAMPLES):
        cols[i % 2].button(ex, key=f"ki_ex{i}", width="stretch", on_click=st.session_state.update, kwargs={"kq": ex})
    off = live_search_off()
    if off:
        saved_queries("keyideas", "kq")
    kq = st.text_input("Your sentence", key="kq", placeholder="e.g. kal subah school jaana hai").strip()
    if not kq:
        return
    try:
        with st.spinner("Finding key signs…"):
            results = cached_keyideas(kq)
    except (NotCached, EmbedError):
        st.error("This sentence could not be searched: it needs the live Param 2 service, and it was not saved in advance.")
        if not off:
            saved_queries("keyideas", "kq")
        return
    if not results:
        st.warning("No key signs found in this sentence. Try single words in the Find a sign tab.")
        return
    if st.session_state.get("ki_q") != kq:
        st.session_state.update(ki_q=kq, ki_step=0)
    st.info(KEY_NOTE)
    st.markdown(" · ".join(f"“{r['span']}” → **{r['gloss_en'].upper()}**" for r in results))
    with st.container(border=True):
        sign_player(results, "ki")


def explore_tab() -> None:
    g = groups()
    signs = load_signs().set_index("sign_id")
    st.write(f"Param 2 grouped all {sum(len(x['sign_ids']) for x in g['groups'])} signs into {g['k']} groups by "
             "meaning alone (their vectors), without using our topic labels. Each group is named after its most "
             "central signs. Tap a sign to see it.")
    st.caption(f"{g['purity']:.0%} of signs land in a group whose most common hand-made topic is their own "
               f"(random grouping: {g['purity_random']:.0%}). Groups are computed with k-means on saved vectors: "
               "no extra model call.")
    sel = st.session_state.get("ex_sel")
    for gi, grp in enumerate(g["groups"]):
        names = " · ".join(signs.loc[s].gloss_en.capitalize() for s in grp["sign_ids"][:3])
        with st.expander(f"{names} … ({len(grp['sign_ids'])} signs)", expanded=sel in grp["sign_ids"]):
            cols = st.columns(4)
            for i, sid in enumerate(grp["sign_ids"]):
                s = signs.loc[sid]
                cols[i % 4].button(f"{s.gloss_en.capitalize()} · {s.gloss_hi}", key=f"ex_{sid}", width="stretch",
                                   type="primary" if sid == sel else "secondary",
                                   on_click=st.session_state.update, kwargs={"ex_sel": sid})
            if sel in grp["sign_ids"]:
                s = signs.loc[sel]
                st.markdown(f"**{s.gloss_en.capitalize()} · {s.gloss_hi}**")
                st.caption(s.meaning_en)
                video({"local_clip": s.local_clip, "drive_file_id": s.drive_file_id})


def about_tab(n_signs: int) -> None:
    st.markdown(
        f"""
**Ishara Setu** helps hearing people find the Indian Sign Language (ISL) sign for an everyday word,
typed in their own language. It covers **{n_signs} everyday signs** in 15 topics: family, food, health,
time, numbers, transport, emergencies and more.

**How it works.** Each sign has short texts: its English and Hindi label and a one-line meaning.
Param 2 Embedding (BharatGen) turns your words and these texts into vectors, and the app shows the signs
whose texts are closest in meaning. Param 2 is the only AI model used, and it never writes text.

**Confidence.** Each result shows how close the match is. If nothing is close enough, the app says
*No confident match* instead of guessing. "Close but different" lists signs with a nearby meaning,
so you can check you picked the right one (for example *yesterday* and *tomorrow*, both "kal").

**Everyday phrases.** 120 common sentences for home, school, the hospital, shops, travel and emergencies.
Your whole sentence is matched to the closest one, and the app shows that phrase's key signs one by one.
The sign order is **not certified**: ISL has its own grammar and no ISL expert has checked these sequences yet.

**Key signs (beta).** For any other sentence, the app tries every one-, two- and three-word piece of it, keeps the
pieces that clearly match a sign, and shows those signs in the order you typed. Key ideas only, not ISL grammar.

**Explore by meaning.** All signs grouped by their Param 2 vectors with k-means (no topic labels used), so you can
browse signs that are close in meaning.

**Limits.** This is a word-level aid, not a translator: ISL has its own grammar. Regional sign variants
exist. Hindi labels and meanings were drafted with an AI coding assistant.
Designed for Hindi, Hinglish, Marathi and English. Other Indian languages may work but are not verified.
"""
    )
    st.caption(CREDIT)


def main() -> None:
    st.title("🤟 Ishara Setu")
    if config.FAKE_EMBED:
        st.warning("FAKE_EMBED is on: results are random (development mode only).")
    with st.spinner("Loading signs…"):
        n_signs = warm()
    tab_find, tab_phrases, tab_keys, tab_explore, tab_about = st.tabs(
        ["Find a sign", "Everyday phrases", "Key signs (beta)", "Explore by meaning", "About"])
    with tab_find:
        find_tab()
    with tab_phrases:
        phrases_tab()
    with tab_keys:
        keyideas_tab()
    with tab_explore:
        explore_tab()
    with tab_about:
        about_tab(n_signs)
    st.divider()
    st.caption(CREDIT)


main()
