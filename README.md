# Ishara Setu · इशारा सेतु

**Type what you mean in Hindi, Hinglish, Marathi or English, and see the Indian Sign Language (ISL) sign for it.**

Live app: **https://ishara-i95y57x5phbrnjflvnltsv.streamlit.app/**

<!-- TODO (T16): screenshot or GIF + demo video link -->

Built for the BharatGen Embeddathon 2026. The only AI model in the product is **Param 2 Embedding**.

---

## The problem

India has about **50.7 lakh people with a hearing disability** (Census 2011, [MoSPI, *Disabled Persons in India 2016*](https://www.mospi.gov.in/sites/default/files/publication_reports/Disabled_persons_in_India_2016.pdf)),
but ISLRTC reports **fewer than 300 certified ISL interpreters** ([ISLRTC](https://islrtc.nic.in/?p=7439)).
Most everyday conversations, such as at a shop, a clinic or a bus stop, happen with no interpreter at all.

ISLRTC publishes thousands of official sign videos, but they are filed under **English words**. A hearing
person who thinks *"मुझे भूख लगी है"* or *"pani chahiye"* can't find the sign for what they mean.

**Ishara Setu is for hearing people** (family members, shopkeepers, nurses, teachers, bus conductors) who want to *start*
communicating with a Deaf person, in their own language.

## Try it

| Type this | You get |
|---|---|
| `पानी` (Hindi) | WATER, with DRINK as a close alternative |
| `bhookh lagi hai` (Hinglish) | HUNGRY |
| `पाऊस` (Marathi) | RAIN |
| `where is the toilet` (English) | TOILET |
| `doctor ko bulao` | DOCTOR |
| `kal` | YESTERDAY and TOMORROW, both shown, because "kal" means both |
| `photosynthesis` | *No confident match*: the app says so instead of guessing |

Each result shows:
- the ISLRTC video;
- a confidence level (High, Medium or Low);
- **why it matched**, e.g. *your words matched the Hindi example "मुझे भूख लगी है"*;
- up to two **close but different** signs, so you can tell YESTERDAY from TOMORROW.

**Everyday phrases tab.** Type a whole sentence, like `bus stop kahan milega`, `मुझे तेज़ बुखार है` or `पोलिसांना फोन करा`.
- The app matches it, as a whole, to one of **120 curated everyday phrases**. They cover home, school, the hospital, shops, travel and emergencies.
- It then steps you through that phrase's key signs, e.g. BUS → STATION → WHERE, with Previous/Next buttons or all at once.
- The sequences are fixed in the data, never generated, and are labelled **"ISL word order not certified"**.

**Key signs (beta) tab.** Type any other sentence, like `mujhe kal subah doctor ke paas jaana hai`, and get the signs
for its key ideas in your order: TOMORROW · DOCTOR · GO.
- The app tries every 1–3-word piece of the sentence in one batched Param 2 call.
- It keeps the pieces that clearly match a sign. Longer pieces count slightly less, so "खिड़की बंद करो" gives WINDOW + CLOSE, not DOOR.
- It's labelled **"key ideas only, not ISL grammar"**.

**Explore by meaning tab.** All 324 signs, grouped by their Param 2 vectors alone (spherical k-means, k = 15, written
in numpy). Our topic labels are not used. Each group is named after its most central signs, for example *Rain · Storm · Wind* or
*Aunt · Sister · Son*.
- 63% of signs land in a group whose most common hand-made topic is their own, against 18% for a random grouping.
- It uses the saved vectors only: **no extra model call**.

**Made for phones, in English or Hindi.**
- A switch at the top changes the whole interface to Hindi. All UI text comes from `data/ui_strings.csv` (72 strings, English + Hindi), never from a model.
- A **Large text** switch raises body text to 20 px.
- Example queries are chips that wrap on a narrow screen, below the input box.
- Every text passes the WCAG AA contrast ratio of 4.5:1, measured in the browser: lowest 5.2:1, captions 8:1, body 13.7:1.

Tamil, Bengali and other Indian languages may also work through Param 2's cross-lingual matching,
but **they have not been verified** by native speakers.

## How it works

```
                        build time (once)                                    every search
 data/signs.csv ─┐                                          user query ─► normalise (Unicode NFC, spaces, punctuation)
 data/anchors/*  ├─► anchor texts ─► Param 2 ─► vectors ─┐                  │
                 │   (no instruction)       cache/vectors.npz              Param 2 (with query instruction) ─► 1 vector
                 │                                        └──────────────►  dot product with every anchor
                 │                                                           │
                 │                                    best anchor per sign (max) ─► top 3 signs
                 │                                                           │
                 │                           confidence gate · "why" anchor · close-but-different
                 └────────────────────────────────────────────────────────► ISLRTC video (Google Drive player)
```

- **Many anchors per sign.** Each of the 324 signs has about 9 short texts:
  - its English and Hindi label;
  - a one-line meaning;
  - Marathi and Hinglish labels;
  - everyday example sentences in Hindi, Hinglish, Marathi and English.

  That makes 2,826 anchors in total.
- **Max, not average.** A sign's score is its *best* anchor's score. One good match is enough, and that
  anchor becomes the "why" shown to the user.
- **Queries get an instruction; documents don't.** We use Param 2's asymmetric retrieval mode:
  *"Given a word or short phrase in any Indian language or English, find the dictionary entry with the same meaning."*
  - We chose it with a 35-query probe before building.
  - It reached 100% top-3, against 91% with no instruction.
  - Using 1024 dimensions scored the same as 2048.
- **Confidence gate.** Below a threshold the app shows *"No confident match"*. The thresholds are tuned on the
  dev split of the test set only.
- **Close but different.** These are signs whose anchors are, on average, very close to a result's anchors, for example left/right or headache/pain.
- **Phrases are matched as a whole.** Each phrase has 4 anchors (its Hindi, Hinglish, Marathi and English wording) in a
  separate index (`cache/phrase_vectors.npz`), scored the same way, with its own threshold. Below it the app says
  *"No matching everyday phrase"*.
- **Works when the API doesn't.** Every query vector is cached, keyed by the text, the instruction and the size.
  - `scripts/prewarm_cache.py` saves 154 showcase queries (`data/demo_queries.csv`) in advance.
  - If the Param 2 service stops answering, the app says so. It then offers those saved queries in a searchable picker, and their
    results are computed exactly as in live mode, from the saved vectors.
  - After one failed call, unsaved queries fail fast for 2 minutes instead of making users wait.
- **Grouping without labels.** The Explore tab clusters the sign vectors (the mean of each sign's anchor vectors) with
  k-means++ plus spherical k-means in numpy (`ishara/clusters.py`, fixed seed, best of 10 restarts).
- **Nothing is generated.** Every word on screen comes from a data file or a fixed UI string.

## Every model call

All model access goes through one function, `ishara/embed.py:embed`. It checks a local cache first and logs every API call
to `logs/model_calls.jsonl`: call site, kind, number of texts, dimensions, latency and status. It never logs the text or the key.

| # | Where (file:function) | When | Input | Output | Approx. calls |
|---|---|---|---|---|---|
| 1 | `ishara/embed.py:embed` via `ishara/index.py:build` and `ishara/phrases.py:build` (`scripts/build_index.py`) | Build time, when anchors change | Sign anchor texts (2,826) and phrase anchor texts (480), batches of 32, no instruction | Vectors → `cache/vectors.npz`, `cache/phrase_vectors.npz` | ~104 batches for a full rebuild; only new texts afterwards |
| 2 | `ishara/embed.py:embed` via `ishara/search.py:search` (called by `app.py`) | Each search, skipped on a cache hit | The user's normalised query, with the query instruction | 1 vector | ≤ 1 per query |
| 2b | `ishara/embed.py:embed` via `ishara/phrases.py:search_phrases` (called by `app.py`) | Each phrase search, skipped on a cache hit | The user's normalised sentence, with the query instruction | 1 vector | ≤ 1 per query |
| 2c | `ishara/embed.py:embed` via `ishara/keyideas.py:key_ideas` (called by `app.py`) | Each key-signs search, skipped on a cache hit | All 1–3-word spans of the sentence (≤ 27), with the query instruction, in **one** batched request | 1 vector per span | ≤ 1 per query |
| 3 | `ishara/embed.py:embed` via `eval/run_eval.py:embed_queries` | Evaluation time | Test and no-match queries, batches of 4 | Vectors (cached) | ~50 batches per first run, 0 on re-runs |
| 3b | `ishara/embed.py:embed` via `scripts/prewarm_cache.py` (through `search` and `search_phrases`) | Before the demo | The 154 saved showcase queries (words, phrases, key-sign sentences) | Vectors (cached) | ≤ 154 on the first run, 0 afterwards |
| 4 | `ishara/embed.py:embed` via `scripts/probe_param2.py` | Once, before building (go/no-go probe) | 35 probe queries and 40 short documents (30 labels, 10 sentences) × 3 instructions × 2 sizes | Vectors (cached) | 15 (logged) |

Endpoint: Param 2 Embedding `/v1/embeddings` only. The `/v1/rerank` and `/v1/score` endpoints are never called.

**No other AI model, LLM, translation, speech, OCR, language-ID or re-ranking component is used.**
- Script detection uses Unicode-range rules (`ishara/script_detect.py`).
- Text normalisation uses string rules (`ishara/normalize.py`).
- The lexical baseline uses rapidfuzz string similarity.
- Dependencies: streamlit, numpy, pandas, requests, python-dotenv, rapidfuzz and matplotlib (`requirements.txt`).

### Compliance audit

`scripts/audit_model_calls.py` checks the rules automatically:
- banned packages, in imports (parsed from the code), in `requirements.txt` and in the environment;
- a single model gateway;
- no `/rerank` or `/score` calls;
- every `embed()` call site, read from the code;
- development switches are off;
- no API key in the git history or in tracked files;
- the test-set files are read only by the eval runner.

It never prints secrets. We tested it on purpose-planted violations: all 7 were caught.
The call log also counts one-off development checks; all of them went through `embed()`.

<!-- audit:start -->
Audit of commit `753e9b2`: all checks passed. Output of `python scripts/audit_model_calls.py`:

| Result | Check | Detail |
|---|---|---|
| PASS | No banned package imported | 24 Python files scanned (AST imports) |
| PASS | requirements.txt only has allowed packages | matplotlib, numpy, pandas, python-dotenv, rapidfuzz, requests, streamlit |
| PASS | No banned package installed in this environment | 43 packages checked |
| PASS | Only embed.py (and the Drive lister) use an HTTP library | ishara/embed.py → Param 2 /v1/embeddings; scripts/list_drive_files.py → Google Drive metadata (files.list), not a model |
| PASS | Model URL used only in embed.py (defined in config.py) | EMBED_URL read only by ishara/embed.py |
| PASS | /v1/rerank and /v1/score never called | not referenced in code |
| INFO | embed() call sites (8) | eval/run_eval.py:embed_queries (call_site=eval); ishara/index.py:build (call_site=build_index); ishara/keyideas.py:key_ideas (call_site=(passed in)); ishara/phrases.py:build (call_site=build_phrase_index); ishara/phrases.py:search_phrases (call_site=(passed in)); ishara/search.py:search (call_site=(passed in)); scripts/probe_param2.py:main (call_site=probe_param2); scripts/probe_param2.py:run (call_site=probe_param2) |
| PASS | FAKE_EMBED and OFFLINE off (env and .env) | both off |
| PASS | .env is git-ignored and not tracked | ok |
| PASS | No API key in git history or tracked files | 2 keys from .env searched (full value and prefix) across 34 commits and 68 tracked files |
| PASS | Only eval/run_eval.py names the eval query files | checked string constants (docstrings excluded) |
| INFO | Model call log: 414 API calls, 361 OK | prewarm 127, build_index 111, search 59, calibration 42, phrase_smoke 30, probe_param2 15, t2_check 8, eval 6, app 5, keyideas 3, timeout_test 2, phrases 2, app_phrases 1, build_phrase_index 1, app_keyideas 1, t23_health 1 |
<!-- audit:end -->

## Data and credits

- **Sign videos © Indian Sign Language Research and Training Centre (ISLRTC), Govt. of India.**
  - They are played from ISLRTC's public ISL Dictionary on Google Drive through Google's preview player. No copies are made.
  - We listed the folder's metadata only: 15,463 video files.
- **Signs (324 in 15 topics):** family, food, health, time, numbers, transport, emergency, money, school, places,
  home, feelings, weather, actions, and questions and replies.
  - We picked them from an everyday-word list and matched them to ISLRTC file names by rule (`scripts/select_signs.py`).
  - Duplicate candidates were reviewed.
- **Labels, meanings, anchors and the Hindi interface.** The Hindi labels, one-line meanings, all 1,944 multilingual anchor texts and the Hindi UI strings were
  **drafted with an AI coding assistant (Claude Code)**. They are marked `author=ai_draft` in the data and are not yet
  reviewed by native speakers. Param 2 is the only model at run time; the assistant was used only to write code and draft data files.
- **Libraries:** Streamlit, NumPy, pandas, Requests, python-dotenv, RapidFuzz, Matplotlib.

## Evaluation

> **Pending.** The held-out test set (≥ 160 queries in Hindi, Hinglish, Marathi and English, plus ~30 no-match queries)
> is being written by people, not by the AI that drafted the anchors. The numbers will appear here and in
> [`eval/results.md`](eval/results.md).

How it's measured (`python eval/run_eval.py`):
- **Metrics:** top-1, top-3 and MRR for each language and script, on the **test** split. Thresholds are tuned on the **dev** split only.
- **A fair baseline:** fuzzy string matching (RapidFuzz `token_set_ratio`) over the **same** anchor texts, plus exact label lookup, which is how
  ISL dictionaries are searched today.
- **Ablation:** label anchors only, versus no example anchors, versus all anchors.
- **Abstain:** on no-match queries, how often the app wrongly shows a confident answer.
- **Leakage check:** flags test queries that copy an anchor sentence.
- **Also reported:** latency and error analysis.

## Limitations and ethics

- **It's a word-level aid, not a translator.** ISL has its own grammar. A sequence of signs is not an ISL sentence.
- **Regional variants exist.** The videos show ISLRTC's standard signs, which may differ from signs used locally.
- **No ISL-literate reviewer yet.** The videos are matched to words by ISLRTC's own file names, and a human check of 30 random videos is pending.
- **AI-drafted text.** The labels, meanings and anchors are AI-drafted and 0% are reviewed so far. Mistakes are possible.
- **Only 4 languages verified:** Hindi, Hinglish, Marathi and English. Others are unverified.
- **Speed:** each new search needs the Param 2 API (median ~3.4 s per query in our logs). Repeated searches are served from the cache.
- **Purpose:** this tool helps hearing people take a first step. It doesn't replace learning ISL, Deaf teachers or
  interpreters. Deaf ISL users are the experts on their language.

## Run locally

```powershell
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env      # then put your PARAM2_API_KEY (and GDRIVE_API_KEY for scripts) in .env
streamlit run app.py
```

Other commands:
- `python scripts/validate_data.py`: check all data files.
- `python scripts/build_index.py`: re-embed the anchors after they change.
- `python -m ishara.search "pani"`: search from the command line.
- `python eval/run_eval.py`: run the evaluation.
- `python scripts/prewarm_cache.py`: save the showcase queries in the cache.
- Offline mode, served from the cache only: `$env:OFFLINE=1; streamlit run app.py`.

## Team

- **Piyush:** builder.
- **Harshal Sukhdare:** research, data and evaluation.

Code written with the help of Claude Code (an AI coding assistant). The product itself uses only Param 2 Embedding.
