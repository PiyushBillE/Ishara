"""Ishara Setu: type what you mean in an Indian language, see the Indian Sign Language sign for it.

Every text shown comes from data files: sign/phrase data and the UI strings in data/ui_strings.csv (English and
Hindi). The only model is Param 2 Embedding, called through ishara/embed.py.
"""
import base64
import re

import pandas as pd

import streamlit as st

from ishara import config
from ishara.embed import EmbedError, NotCached, api_recently_down
from ishara.fallback import spelling_match
from ishara.clusters import groups
from ishara.index import index_version, load_index, load_signs
from ishara.keyideas import uncovered
from ishara.phrases import load_phrase_index
from ishara.router import route

ICON = config.ROOT / "assets" / "icon_favicon.png"  # official icon (assets/icon.png), margins cropped, for the tab
ICON_SMALL = config.ROOT / "assets" / "icon_128.png"  # same icon, small, for the title
st.set_page_config(page_title="Ishara Setu · ISL sign finder", page_icon=str(ICON), layout="centered")

# Example chips are user-style queries in several languages (words and sentences), the same in both UI languages.
EXAMPLES = ["पानी", "kal", "bus stop kahan milega", "मला ताप आला आहे", "where is the toilet", "doctor ko bulao",
            "mujhe kal subah doctor ke paas jaana hai", "photosynthesis"]
ROUTE_MODES = ["auto", "signs", "phrase", "keys"]
CONFIDENCE_COLOR = {"high": "green", "medium": "orange", "low": "gray", "spelling": "blue"}
UI_LANGS = {"English": "en", "हिन्दी": "hi"}
TAB_KEYS = ["tab_search", "tab_explore", "tab_about"]
# Captions carry real content (meanings, "why this sign"): Streamlit fades them (grey at opacity 0.6, 3.9:1 on white),
# below WCAG AA. #4B5060 is 7.9:1.
BASE_CSS = """<style>.stApp [data-testid="stCaptionContainer"] { color: #4B5060 !important; opacity: 1 !important; }
/* Sign videos are 16:9: size the Drive player to the video, so no grey bars and Drive's controls cover less of it */
.stApp iframe[src*="drive.google.com/file"] { height: auto !important; aspect-ratio: 16 / 9; max-width: 640px; }
.stApp [data-testid="stElementContainer"]:has(> iframe[src*="drive.google.com/file"]) { height: auto !important; }
@media (max-width: 640px) {  /* phones: the video runs to the card's edges */
  .stApp [data-testid="stElementContainer"]:has(> iframe[src*="drive.google.com/file"])
    { margin: 0 -15px; width: calc(100% + 30px) !important; max-width: none !important; }
  .stApp iframe[src*="drive.google.com/file"] { width: 100% !important; max-width: none; }
}</style>"""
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
def warm(version: float) -> int:
    load_index()
    groups()
    load_phrase_index()
    return len(load_signs())


def cached_route(q: str, mode: str) -> dict:
    return _cached_route(q, mode, index_version())


@st.cache_data(show_spinner=False, ttl=3600)
def _cached_route(q: str, mode: str, version: float) -> dict:
    return route(q, mode, call_site="app")


@st.cache_data(show_spinner=False)
def demo_queries() -> list[tuple[str, str]]:
    d = pd.read_csv(config.DEMO_QUERIES_CSV, keep_default_na=False, dtype=str)
    return [(r.query, r.lang) for r in d.itertuples(index=False)]


def live_search_off() -> bool:
    return config.OFFLINE or api_recently_down()


def saved_queries(target: str) -> None:
    """Banner + searchable picker of prewarmed queries. Their results come from saved vectors, computed as in live mode."""
    opts = demo_queries()
    total = len(opts)
    st.warning(T("offline_banner" if config.OFFLINE else "down_banner", total=total))
    labels = {q: f"{q}  ·  {lang_name(lang)}" for q, lang in opts}
    st.selectbox(T("saved_label"), list(labels), index=None, key="pick_saved", format_func=labels.get,
                 placeholder=T("saved_placeholder"),
                 on_change=lambda: st.session_state.update({target: st.session_state["pick_saved"] or ""}))


def video(r: dict) -> None:
    if r["local_clip"]:
        st.video(r["local_clip"], loop=True, autoplay=True, muted=True)
        return
    fid = r["drive_file_id"]
    if re.fullmatch(r"[A-Za-z0-9_-]+", fid):  # Drive ids only: never pass anything else to an iframe
        st.iframe(f"https://drive.google.com/file/d/{fid}/preview", height=300)
        # Drive's embedded controls are large on a phone: this opens its own full-width player
        st.link_button(T("watch_full"), f"https://drive.google.com/file/d/{fid}/view", icon=":material/fullscreen:",
                       width="stretch")


def confidence_badge(level: str, score: float) -> None:
    st.badge(T(f"conf_{level}"), color=CONFIDENCE_COLOR[level])
    score = max(0.0, min(1.0, score))
    st.progress(score, text=T("match", score=f"{score:.0%}"))


def result_card(rank: int, r: dict) -> None:
    with st.container(border=True):
        st.markdown(f"### {rank}. {r['gloss_en'].capitalize()} · {r['gloss_hi']}")
        st.caption(r["meaning_en"])
        video(r)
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


def phrase_view(r: dict, q: str) -> None:
    """The closest everyday phrases (Medium or High) as a radio, then the chosen phrase with its sign player."""
    candidates = [x for x in r["phrases"] if x["confidence"] != "low"]
    if st.session_state.get("ph_q") != q:  # new sentence: start at the best phrase, first sign
        st.session_state.update(ph_q=q, ph_pick=candidates[0]["phrase_id"], ph_step=0)
    by_id = {x["phrase_id"]: x for x in candidates}
    if len(candidates) > 1:
        labels = {pid: f"“{phrase_title(x)}” ({x['score']:.0%})" for pid, x in by_id.items()}  # built in-run
        pick = st.radio(T("closest_everyday"), list(by_id), key="ph_pick", format_func=labels.get,
                        on_change=st.session_state.update, kwargs={"ph_step": 0})
    else:
        pick = candidates[0]["phrase_id"]
    phrase_card(by_id.get(pick, candidates[0]))


def keys_view(r: dict, q: str) -> None:
    if st.session_state.get("ki_q") != q:
        st.session_state.update(ki_q=q, ki_step=0)
    st.info(T("key_note"))
    st.markdown(" · ".join(f"“{k['span']}” → **{k['gloss_en'].upper()}**" for k in r["keys"]))
    missing, cut = uncovered(q, r["keys"])
    if missing:  # say what was left out instead of dropping it silently
        st.caption(T("key_missing", words=", ".join(missing)))
    if cut:
        st.caption(T("key_truncated", n=config.KEY_MAX_TOKENS))
    with st.container(border=True):
        sign_player(r["keys"], "ki")


def none_view(r: dict, mode: str) -> None:
    st.warning(T({"phrase": "no_phrase", "keys": "no_key"}.get(mode, "no_confident")))
    if mode == "phrase" and r["phrases"]:
        with st.expander(T("closest_phrases")):
            for x in r["phrases"]:
                st.markdown(f"- “{phrase_title(x)}” ({x['score']:.0%})")
    elif r["signs"]:
        with st.expander(T("closest_guesses")):
            for i, s in enumerate(r["signs"], 1):
                result_card(i, s)


def search_tab() -> None:
    st.write(T("search_intro"))
    if "q" not in st.session_state:  # a shared link like ?q=kal opens with that search filled in
        st.session_state.q = str(st.query_params.get("q", ""))[:100]
    off = live_search_off()
    if st.query_params.get("debug") == "1":  # diagnostics for the builders only, never shown otherwise
        import ishara.embed as E
        st.code(E.debug_status())
    if off:
        saved_queries("q")
    q = st.text_input(T("find_label"), key="q", placeholder=T("search_placeholder")).strip()
    if not q:
        examples(EXAMPLES, "q")
        return
    results_view(q, off)
    st.divider()  # after a search the examples move below the results, so the results come first on a phone
    examples(EXAMPLES, "q")


def results_view(q: str, off: bool) -> None:
    if st.session_state.get("route_q") != q:  # a new search starts in "Best match" mode
        st.session_state.update(route_q=q, route_mode="auto")
    mode_labels = {m: T(f"mode_{m}") for m in ROUTE_MODES}  # built in-run
    mode = st.segmented_control(T("show_as"), ROUTE_MODES, key="route_mode", format_func=mode_labels.get,
                                selection_mode="single") or "auto"
    try:
        with st.spinner(T("spinner_search")):
            r = cached_route(q, mode)
    except (NotCached, EmbedError):
        fb = spelling_match(q)  # no model: near-exact spelling of a sign label, so a plain word still works
        if fb:
            st.warning(T("fallback_note"))
            for i, s in enumerate(fb, 1):
                result_card(i, s)
            return
        st.error(T("err_sign"))
        if not off:
            saved_queries("q")
        return
    if r["auto"] and r["mode"] != "none":
        st.caption(T(f"why_route_{r['mode']}"))
    if r["mode"] == "signs":
        for i, s in enumerate([s for s in r["signs"] if s["confidence"] != "low"], 1):
            result_card(i, s)
    elif r["mode"] == "phrase":
        phrase_view(r, q)
    elif r["mode"] == "keys":
        keys_view(r, q)
    else:
        none_view(r, mode)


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
    icon64 = base64.b64encode(ICON_SMALL.read_bytes()).decode()  # inline, so icon and name stay on one line on phones
    head.markdown(f'<h1 style="display:flex;align-items:center;gap:0.4em;padding-bottom:0">'
                  f'<img src="data:image/png;base64,{icon64}" alt="" style="height:1.3em;width:auto">Ishara Setu</h1>',
                  unsafe_allow_html=True)
    with opts:
        st.segmented_control(T("lang_label"), list(UI_LANGS), key="ui_lang", default="English",
                             label_visibility="collapsed")
        large = st.toggle(T("large_text"), key="large_text")
    st.markdown(BASE_CSS + (LARGE_TEXT_CSS if large else ""), unsafe_allow_html=True)
    if config.FAKE_EMBED:
        st.warning(T("fake_warn"))
    with st.spinner(T("loading")):
        n_signs = warm(index_version())
    # The open tab is kept as a language-independent key, so switching language keeps you on the same tab.
    labels = {T(k): k for k in TAB_KEYS}
    tkey = f"tabs_{ui_lang()}"
    tab_search, tab_explore, tab_about = st.tabs(
        list(labels), key=tkey, default=T(st.session_state.get("active_tab", TAB_KEYS[0])),
        on_change=lambda: st.session_state.update(active_tab=labels.get(st.session_state[tkey], TAB_KEYS[0])))
    with tab_search:
        search_tab()
    with tab_explore:
        explore_tab()
    with tab_about:
        about_tab(n_signs)
    st.divider()
    st.caption(T("credit"))


main()
