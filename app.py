"""Ishara Setu: type what you mean in an Indian language, see the Indian Sign Language sign for it.

Every text shown comes from data files: sign/phrase data and the UI strings in data/ui_strings.csv (English and
Hindi). The only model is Param 2 Embedding, called through ishara/embed.py.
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

# Example buttons are user-style queries in several languages, so they are the same in both UI languages.
EXAMPLES = ["पानी", "doctor ko bulao", "मुझे भूख लगी है", "पाऊस", "where is the toilet", "मदद करो"]
PHRASE_EXAMPLES = ["bus stop kahan milega", "मुझे तेज़ बुखार है", "पोलिसांना फोन करा", "how much does this cost",
                   "pet mein dard hai", "please close the door"]
KEY_EXAMPLES = ["mujhe kal subah doctor ke paas jaana hai", "मेरी माँ को बुखार है और दवाई चाहिए", "मला आज शाळेत जायचं नाही",
                "where can I buy cheap vegetables in the market", "बाहर बहुत ठंड है, खिड़की बंद करो",
                "my brother lost his phone in the train"]
CONFIDENCE_COLOR = {"high": "green", "medium": "orange", "low": "gray"}
UI_LANGS = {"English": "en", "हिन्दी": "hi"}
TAB_KEYS = ["tab_find", "tab_phrases", "tab_keys", "tab_explore", "tab_about"]
# Captions carry real content (meanings, "why this sign"): Streamlit fades them (grey at opacity 0.6, 3.9:1 on white),
# below WCAG AA. #4B5060 is 7.9:1.
BASE_CSS = """<style>.stApp [data-testid="stCaptionContainer"] { color: #4B5060 !important; opacity: 1 !important; }</style>"""
LARGE_TEXT_CSS = """<style>
.stApp p, .stApp li, .stApp label, .stApp input, .stApp button p, .stApp [data-testid="stCaptionContainer"] p
  { font-size: 1.25rem !important; line-height: 1.6 !important; }
.stApp h3 { font-size: 1.9rem !important; }
.stApp button[role="tab"] p { font-size: 1.15rem !important; }
</style>"""


@st.cache_data(show_spinner=False)
def _ui_strings(mtime: float) -> dict[str, dict[str, str]]:
    d = pd.read_csv(config.UI_STRINGS_CSV, keep_default_na=False, dtype=str)
    return {r.key: {"en": r.en, "hi": r.hi} for r in d.itertuples(index=False)}


def ui_strings() -> dict[str, dict[str, str]]:
    return _ui_strings(config.UI_STRINGS_CSV.stat().st_mtime)  # re-read when the file changes


def ui_lang() -> str:
    return UI_LANGS.get(st.session_state.get("ui_lang") or "English", "en")


def T(key: str, **kw) -> str:
    """UI text in the chosen language (falls back to English), with {placeholders} filled in."""
    s = ui_strings()[key]
    text = s[ui_lang()] or s["en"]
    return text.format(**kw) if kw else text


def lang_name(code: str) -> str:
    return T(f"lang_{code}") if f"lang_{code}" in ui_strings() else code


@st.cache_data(show_spinner=False)
def phrase_text_hi() -> dict[str, str]:
    """The Hindi wording of each phrase (first hi row in data/phrase_anchors), shown as the title in Hindi mode."""
    pa = pd.concat([pd.read_csv(f, keep_default_na=False, dtype=str) for f in sorted(config.PHRASE_ANCHORS_DIR.glob("*.csv"))])
    hi = pa[pa.lang == "hi"].drop_duplicates("phrase_id")
    return dict(zip(hi.phrase_id, hi.text))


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
    st.warning(T("offline_banner" if config.OFFLINE else "down_banner", total=total))
    labels = {q: f"{q}  ·  {lang_name(lang)}" for q, lang in opts}
    st.selectbox(T("saved_label"), list(labels), index=None, key=f"pick_{mode}", format_func=labels.get,
                 placeholder=T("saved_placeholder"),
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


def confidence_badge(level: str, score: float) -> None:
    st.badge(T(f"conf_{level}"), color=CONFIDENCE_COLOR[level])
    score = max(0.0, min(1.0, score))
    st.progress(score, text=T("match", score=f"{score:.0%}"))


def result_card(rank: int, r: dict) -> None:
    with st.container(border=True):
        st.markdown(f"### {rank}. {r['gloss_en'].capitalize()} · {r['gloss_hi']}")
        st.caption(r["meaning_en"])
        video(r)
        st.markdown(f"[{T('open_drive')}](https://drive.google.com/file/d/{r['drive_file_id']}/view)")
        confidence_badge(r["confidence"], r["score"])
        st.caption(T("why_sign", lang=lang_name(r["why_lang"]), kind=T(f"kind_{r['why_kind']}"), text=r["why_text"]))
        if r["close"]:
            st.caption(T("close_head"))
            for c in r["close"]:
                left, right = st.columns([4, 1], vertical_alignment="center")
                left.markdown(f"**{c['gloss_en'].capitalize()}** · {c['gloss_hi']}: {c['meaning_en']}")
                right.button(T("see_it"), key=f"close_{rank}_{c['sign_id']}", width="stretch",
                             on_click=st.session_state.update, kwargs={"q": c["gloss_en"]})


def examples(opts: list[str], target: str) -> None:
    """Example queries as compact chips that wrap on a phone. Picking one fills the input `target`."""
    pk = f"{target}_ex"

    def pick():
        st.session_state.update({target: st.session_state[pk] or st.session_state.get(target, ""), pk: None})
    st.pills(T("try_example"), opts, key=pk, on_change=pick)


def find_tab() -> None:
    st.write(T("find_intro"))
    if "q" not in st.session_state:  # a shared link like ?q=kal opens with that search filled in
        st.session_state.q = str(st.query_params.get("q", ""))[:100]
    off = live_search_off()
    if off:
        saved_queries("sign", "q")
    q = st.text_input(T("find_label"), key="q", placeholder=T("find_placeholder"))
    examples(EXAMPLES, "q")
    if not q.strip():
        return
    try:
        with st.spinner(T("spinner_sign")):
            results = cached_search(q.strip())
    except (NotCached, EmbedError):
        st.error(T("err_sign"))
        if not off:
            saved_queries("sign", "q")
        return
    if not results:
        st.info(T("type_word"))
        return
    if not is_confident(results):
        st.warning(T("no_confident"))
        with st.expander(T("closest_guesses")):
            for i, r in enumerate(results, 1):
                result_card(i, r)
        return
    shown = [r for r in results if r["confidence"] != "low"]
    for i, r in enumerate(shown, 1):
        result_card(i, r)


def phrase_title(r: dict) -> str:
    return phrase_text_hi().get(r["phrase_id"], r["text_en"]) if ui_lang() == "hi" else r["text_en"]


def phrase_card(r: dict) -> None:
    with st.container(border=True):
        st.markdown(f"### “{phrase_title(r)}”")
        st.caption(T(f"ctx_{r['context']}") if f"ctx_{r['context']}" in ui_strings() else r["context"])
        confidence_badge(r["confidence"], r["score"])
        st.caption(T("why_phrase", lang=lang_name(r["why_lang"]), text=r["why_text"]))
        st.info(T("order_note"))
        sign_player(r["sequence"], "ph")


def sign_player(seq: list[dict], p: str) -> None:
    """Numbered sign chips + one video at a time with Previous/Next, or all at once. State: st.session_state[p_step]."""
    n = len(seq)
    step = min(st.session_state.get(f"{p}_step", 0), n - 1)
    cols = st.columns(n)
    for i, s in enumerate(seq):
        cols[i].button(f"{i + 1}. {s['gloss_en'].upper()}", key=f"{p}_chip_{i}", width="stretch",
                       type="primary" if i == step else "secondary",
                       on_click=st.session_state.update, kwargs={f"{p}_step": i})
    show_all = st.toggle(T("show_all"), key=f"{p}_all")
    for i, s in enumerate(seq):
        if not show_all and i != step:
            continue
        head = f"{i + 1}. " if show_all else T("sign_n_of", i=step + 1, n=n)
        st.markdown(f"**{head}{s['gloss_en'].capitalize()} · {s['gloss_hi']}**")
        st.caption(s["meaning_en"])
        if "span" in s:
            st.caption(T("from_words", span=s["span"], lang=lang_name(s["why_lang"]), text=s["why_text"],
                         score=f"{s['score']:.0%}"))
        video(s)
    if show_all:
        return
    prev, nxt = st.columns(2)
    prev.button(T("prev"), key=f"{p}_prev", width="stretch", disabled=step == 0,
                on_click=st.session_state.update, kwargs={f"{p}_step": step - 1})
    nxt.button(T("next"), key=f"{p}_next", width="stretch", disabled=step >= n - 1,
               on_click=st.session_state.update, kwargs={f"{p}_step": step + 1})


def phrases_tab() -> None:
    st.write(T("phr_intro"))
    if "pq" not in st.session_state:
        st.session_state.pq = ""
    off = live_search_off()
    if off:
        saved_queries("phrase", "pq")
    pq = st.text_input(T("your_sentence"), key="pq", placeholder=T("phr_placeholder")).strip()
    examples(PHRASE_EXAMPLES, "pq")
    if not pq:
        return
    try:
        with st.spinner(T("spinner_phrase")):
            results = cached_phrases(pq)
    except (NotCached, EmbedError):
        st.error(T("err_phrase"))
        if not off:
            saved_queries("phrase", "pq")
        return
    if not results:
        st.info(T("type_sentence"))
        return
    if results[0]["confidence"] == "low":
        st.warning(T("no_phrase"))
        with st.expander(T("closest_phrases")):
            for r in results:
                st.markdown(f"- “{phrase_title(r)}” ({r['score']:.0%})")
        return
    candidates = [r for r in results if r["confidence"] != "low"]
    if st.session_state.get("ph_q") != pq:  # new sentence: start at the best phrase, first sign
        st.session_state.update(ph_q=pq, ph_pick=candidates[0]["phrase_id"], ph_step=0)
    by_id = {r["phrase_id"]: r for r in candidates}
    if len(candidates) > 1:
        labels = {pid: f"“{phrase_title(r)}” ({r['score']:.0%})" for pid, r in by_id.items()}  # built in-run
        pick = st.radio(T("closest_everyday"), list(by_id), key="ph_pick", format_func=labels.get,
                        on_change=st.session_state.update, kwargs={"ph_step": 0})
    else:
        pick = candidates[0]["phrase_id"]
    phrase_card(by_id.get(pick, candidates[0]))


def keyideas_tab() -> None:
    st.write(T("key_intro"))
    if "kq" not in st.session_state:
        st.session_state.kq = ""
    off = live_search_off()
    if off:
        saved_queries("keyideas", "kq")
    kq = st.text_input(T("your_sentence"), key="kq", placeholder=T("key_placeholder")).strip()
    examples(KEY_EXAMPLES, "kq")
    if not kq:
        return
    try:
        with st.spinner(T("spinner_key")):
            results = cached_keyideas(kq)
    except (NotCached, EmbedError):
        st.error(T("err_key"))
        if not off:
            saved_queries("keyideas", "kq")
        return
    if not results:
        st.warning(T("no_key"))
        return
    if st.session_state.get("ki_q") != kq:
        st.session_state.update(ki_q=kq, ki_step=0)
    st.info(T("key_note"))
    st.markdown(" · ".join(f"“{r['span']}” → **{r['gloss_en'].upper()}**" for r in results))
    with st.container(border=True):
        sign_player(results, "ki")


def explore_tab() -> None:
    g = groups()
    signs = load_signs().set_index("sign_id")
    st.write(T("explore_intro", n=sum(len(x["sign_ids"]) for x in g["groups"]), k=g["k"]))
    st.caption(T("explore_caption", purity=f"{g['purity']:.0%}", rand=f"{g['purity_random']:.0%}"))
    sel = st.session_state.get("ex_sel")
    hi = ui_lang() == "hi"
    for grp in g["groups"]:
        top = [signs.loc[s] for s in grp["sign_ids"][:3]]
        names = " · ".join(s.gloss_hi if hi else s.gloss_en.capitalize() for s in top)
        with st.expander(T("group_label", names=names, n=len(grp["sign_ids"])), expanded=sel in grp["sign_ids"]):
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
    st.markdown(T("about_body", n_signs=n_signs))
    st.caption(T("credit"))


def main() -> None:
    head, opts = st.columns([3, 2], vertical_alignment="bottom")
    head.title("🤟 Ishara Setu")
    with opts:
        st.segmented_control(T("lang_label"), list(UI_LANGS), key="ui_lang", default="English",
                             label_visibility="collapsed")
        large = st.toggle(T("large_text"), key="large_text")
    st.markdown(BASE_CSS + (LARGE_TEXT_CSS if large else ""), unsafe_allow_html=True)
    if config.FAKE_EMBED:
        st.warning(T("fake_warn"))
    with st.spinner(T("loading")):
        n_signs = warm()
    # The open tab is kept as a language-independent key, so switching language keeps you on the same tab.
    labels = {T(k): k for k in TAB_KEYS}
    tkey = f"tabs_{ui_lang()}"
    tab_find, tab_phrases, tab_keys, tab_explore, tab_about = st.tabs(
        list(labels), key=tkey, default=T(st.session_state.get("active_tab", TAB_KEYS[0])),
        on_change=lambda: st.session_state.update(active_tab=labels.get(st.session_state[tkey], TAB_KEYS[0])))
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
    st.caption(T("credit"))


main()
