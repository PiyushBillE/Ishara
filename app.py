"""Ishara Setu: type what you mean in an Indian language, see the Indian Sign Language sign for it.

Every text shown comes from data files or the fixed strings below. The only model is Param 2 Embedding,
called through ishara/embed.py.
"""
import re

import streamlit as st

from ishara import config
from ishara.embed import EmbedError, NotCached
from ishara.index import load_index, load_signs
from ishara.search import search

st.set_page_config(page_title="Ishara Setu · ISL sign finder", page_icon="🤟", layout="centered")

EXAMPLES = ["पानी", "doctor ko bulao", "मुझे भूख लगी है", "पाऊस", "where is the toilet", "मदद करो"]
CREDIT = ("Sign videos © Indian Sign Language Research and Training Centre (ISLRTC), Govt. of India, "
          "played from ISLRTC's public ISL Dictionary on Google Drive.")
LANG_NAMES = {"en": "English", "hi": "Hindi", "hi-Latn": "Hinglish", "mr": "Marathi"}
KIND_NAMES = {"gloss": "sign label", "meaning": "meaning", "example": "example"}


@st.cache_resource(show_spinner=False)
def warm() -> int:
    load_index()
    return len(load_signs())


@st.cache_data(show_spinner=False, ttl=3600)
def cached_search(q: str) -> list[dict]:
    return search(q, call_site="app")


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
        st.progress(score, text=f"Match {score:.0%}")
        lang = LANG_NAMES.get(r["why_lang"], r["why_lang"])
        kind = KIND_NAMES.get(r["why_kind"], r["why_kind"])
        st.caption(f"Why this sign: your words matched the {lang} {kind} “{r['why_text']}”.")


def find_tab() -> None:
    st.write("Type what you mean in Hindi, Hinglish, Marathi or English. See the Indian Sign Language sign.")
    if "q" not in st.session_state:
        st.session_state.q = ""
    cols = st.columns(3)
    for i, ex in enumerate(EXAMPLES):
        cols[i % 3].button(ex, key=f"ex{i}", width="stretch",
                           on_click=st.session_state.update, kwargs={"q": ex})
    q = st.text_input("What do you want to say?", key="q", placeholder="e.g. पानी, bhookh lagi hai, आई")
    if not q.strip():
        return
    try:
        with st.spinner("Finding the sign…"):
            results = cached_search(q.strip())
    except NotCached:
        st.warning("This app is in offline demo mode, and this search was not prepared in advance. "
                   "Try one of the examples above.")
        return
    except EmbedError:
        st.error("The search service is not responding right now. Please try again in a minute.")
        return
    if not results:
        st.info("Type a word or a short sentence.")
        return
    for i, r in enumerate(results, 1):
        result_card(i, r)


def about_tab(n_signs: int) -> None:
    st.markdown(
        f"""
**Ishara Setu** helps hearing people find the Indian Sign Language (ISL) sign for an everyday word,
typed in their own language. It covers **{n_signs} everyday signs** in 15 topics: family, food, health,
time, numbers, transport, emergencies and more.

**How it works.** Each sign has short texts: its English and Hindi label and a one-line meaning.
Param 2 Embedding (BharatGen) turns your words and these texts into vectors, and the app shows the signs
whose texts are closest in meaning. Param 2 is the only AI model used, and it never writes text.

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
    tab_find, tab_about = st.tabs(["Find a sign", "About"])
    with tab_find:
        find_tab()
    with tab_about:
        about_tab(n_signs)
    st.divider()
    st.caption(CREDIT)


main()
