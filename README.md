# Samvaad · संवाद

**Samvaad (संवाद, "conversation") lets you type what you mean in any Indian language and see the Indian Sign Language (ISL) sign for it.**
Tested in Hindi, Hinglish, Marathi, English and the 20 other scheduled languages of India ([details](#languages-you-can-type-in)).

Live app: **https://ishara-i95y57x5phbrnjflvnltsv.streamlit.app/**

<img src="extra/screenshot.jpg" alt="Samvaad: typing kal shows the ISL signs for yesterday and tomorrow" width="520">

*One search box: typing* `kal` *shows YESTERDAY (and TOMORROW below it), with the ISLRTC video, a confidence level and why it matched.* Try it: [`?q=kal`](https://ishara-i95y57x5phbrnjflvnltsv.streamlit.app/?q=kal)

<!-- DEMO VIDEO: paste the link on the next line, e.g. **Demo video (2 min):** https://... -->

Built for the BharatGen Embeddathon 2026. The only AI model in the product is **Param 2 Embedding**.

---

## The problem

India has about **50.7 lakh people with a hearing disability** (Census 2011, [MoSPI, *Disabled Persons in India 2016*](https://www.mospi.gov.in/sites/default/files/publication_reports/Disabled_persons_in_India_2016.pdf)),
but ISLRTC reports **fewer than 300 certified ISL interpreters** ([ISLRTC](https://islrtc.nic.in/?p=7439)).
Most everyday conversations, such as at a shop, a clinic or a bus stop, happen with no interpreter at all.

ISLRTC publishes thousands of official sign videos, but they are filed under **English words**. A hearing
person who thinks *"मुझे भूख लगी है"* or *"pani chahiye"* can't find the sign for what they mean.

**Samvaad is for hearing people** (family members, shopkeepers, nurses, teachers, bus conductors) who want to *start*
communicating with a Deaf person, in their own language.

## Try it

There is **one search box**. Type a word or a whole sentence, and the app picks the best way to show it:
- **a word or two** → the single signs, best match first;
- **a sentence that matches one of 120 everyday phrases** → that phrase's signs, one by one;
- **any other sentence** → the key signs for its words, in your order.

A **Show as** switch (Best match · Signs · Phrase · Key signs) lets you pick another view. The choice is made by fixed
rules in `src/ishara/router.py`, not by a model.

| Type this | You get |
|---|---|
| `पानी` (Hindi) | WATER, with DRINK as a close alternative |
| `bhookh lagi hai` (Hinglish) | HUNGRY |
| `पाऊस` (Marathi) | RAIN |
| `where is the toilet` (English) | TOILET |
| `doctor ko bulao` | DOCTOR |
| `kal` | YESTERDAY and TOMORROW, both shown, because "kal" means both ([open this search](https://ishara-i95y57x5phbrnjflvnltsv.streamlit.app/?q=kal)) |
| `photosynthesis` | *No confident match*: the app says so instead of guessing |
| `bus stop kahan milega` | The everyday phrase *Where is the bus stop?*: BUS → STATION → WHERE |
| `mujhe kal subah doctor ke paas jaana hai` | Key signs TOMORROW · DOCTOR · GO |

Each result shows:
- the ISLRTC video;
- a confidence level (High, Medium or Low);
- **why it matched**, e.g. *your words matched the Hindi example "मुझे भूख लगी है"*;
- up to two **close but different** signs, so you can tell YESTERDAY from TOMORROW.

**Everyday phrases.** Type a whole sentence, like `bus stop kahan milega`, `मुझे तेज़ बुखार है` or `पोलिसांना फोन करा`.
- The app matches it, as a whole, to one of **120 curated everyday phrases**. They cover home, school, the hospital, shops, travel and emergencies.
- It then steps you through that phrase's key signs, e.g. BUS → STATION → WHERE, with Previous/Next buttons or all at once.
- The sequences are fixed in the data, never generated, and are labelled **"ISL word order not certified"**.

**Key signs (beta).** Type any other sentence, like `mujhe kal subah doctor ke paas jaana hai`, and get the signs
for its key ideas in your order: TOMORROW · DOCTOR · GO.
- The app tries every 1–3-word piece of the sentence, without crossing punctuation (so “अरेच्चा! उद्या” is never one piece). Up to 30 words, embedded in batches of 32 pieces: one Param 2 call for a short sentence, at most three for a long one.
- It keeps the pieces that clearly match a sign. Longer pieces count slightly less, so "खिड़की बंद करो" gives WINDOW + CLOSE, not DOOR.
- It's labelled **"key ideas only, not ISL grammar"**.
- Long sentences: words with no sign in the dictionary are **listed, not dropped silently** ("No sign in this dictionary for: …"). Grammar words (*ko*, *ne*, *because*, …) are not listed. For example, the Marathi `अरेच्चा! उद्या परवापर्यंत पावसाची रिमझिम चालूच राहणार की काय, कोण जाणे!` gives TOMORROW · RAIN · WHAT · GO and lists *रिमझिम* (drizzle), *परवापर्यंत* (until the day after) and the rest. Idioms like *कोण जाणे* (who knows) are matched word by word, so they can come out wrong (जाणे → GO).

**Explore by meaning (second tab).** All 626 signs, grouped by their Param 2 vectors alone (spherical k-means, k = 22, written
in numpy). Our topic labels are not used. Each group is named after its most central signs, for example *Rain · Storm · Wind* or
*Aunt · Sister · Son*.
- 57% of signs land in a group whose most common hand-made topic is their own (22 topics), against 15% for a random grouping.
- It uses the saved vectors only: **no extra model call**.

**Made for phones, in English or Hindi.**
- A switch at the top changes the whole interface to Hindi. All UI text comes from `data/ui_strings.csv` (72 strings, English + Hindi), never from a model.
- A **Large text** switch raises body text to 20 px.
- Example queries are chips that wrap on a narrow screen, below the input box.
- A search can be shared as a link: `…streamlit.app/?q=पानी` opens with it filled in.
- Every text passes the WCAG AA contrast ratio of 4.5:1, measured in the browser: lowest 5.2:1, captions 8:1, body 13.7:1.

Tamil, Bengali and the other scheduled languages work too, through Param 2's cross-lingual matching:
our team tested all 22 (see *Languages you can type in*).

## Languages you can type in

You can type in any of these. Search works on meaning, so you don't need the exact dictionary word.

**Our team tested all 22 scheduled languages of India by hand, plus Hinglish and English, and search works in each.**
Every language is measured on the same 150 held-out test queries; the number is how often the first sign shown was right.

| How it was measured | Languages (first answer right, of 150 test queries) |
|---|---|
| **Original test set** (written in the language) | Hindi 88%, Marathi 87%, English 82%, Hinglish (Hindi typed in English letters) 80% |
| **Same 150 queries, AI-translated** | Tamil 85%, Telugu 85%, Punjabi 84%, Assamese 83%, Bengali 83%, Kannada 82%, Nepali 82%, Urdu 82%, Odia 81%, Sanskrit 81%, Gujarati 79%, Malayalam 79%, Konkani 76%, Maithili 74%, Dogri 72% |
| **Weakest so far** (also AI-translated; the drafted sign names and our translations in these languages are the least reliable) | Kashmiri 69%, Sindhi 64%, Bodo 58%, Santali (Ol Chiki) 53%, Manipuri (Meitei Mayek) 40% |

The translated queries ([`evaluation/queries_languages.csv`](evaluation/queries_languages.csv), 3,000 in all) are AI-drafted and
were not reviewed by native speakers, so read those numbers as indicative. Across them Param 2 is right first time on 75%
and in the top 3 on 88%. Per-language table:
[`evaluation/results.md`](evaluation/results.md#all-22-scheduled-languages-plus-hinglish-and-english-test-split).

**Sign names in all 20 other languages** (17 Dec). The everyday word for each of the 626 signs in each of the 20 other
scheduled languages was AI-drafted, in batches, from the sign list only (English and Hindi label, meaning and sense note;
the test queries were never shown). We dropped 14 names written in the wrong script and 720 that pointed to two different
signs, leaving 13,378 new names (`data/anchors/batch_62.csv`–`batch_116.csv`, `author=ai_draft`). Before and after, on the same 3,000 translated queries:

| | Param 2 top-1 | top-3 | Keyword matching top-1 | Original 4 languages top-1 |
|---|---|---|---|---|
| Before the added names | 66% | 80% | 18% | 85% |
| After | 73% | 86% | 62% | 83% |
| After, plus same-script preference | **75%** | **88%** | 62% | **84%** |

- Keyword matching jumps because 435 of the 3,000 translated queries (15%) are now exactly one of the added names. Before
  the names, it got 0% in Gujarati, Kannada, Malayalam, Odia, Punjabi, Tamil and Telugu, because spelling cannot cross scripts.
- The names cost the original 4 languages a little: a Hindi or Hinglish query was sometimes pulled to a name in another
  script that scored a hair higher ("kaun hai" → the Urdu word for WHICH). The **same-script preference** (see *How it works*)
  won back half of that.

**22-language spot check** ([`evaluation/language_probe.md`](evaluation/language_probe.md), `python src/scripts/language_probe.py`): all 22 scheduled
languages of India, each with 6 everyday words (water, mother, doctor, rain, house, thank you) and 2 sentences ("I am hungry",
"Where is the hospital?"), typed in the language's usual script into the real search box.
- **Before the added names (clean run):** words 106 of 132 right (80%); the app declined 17 and was wrong on 9. **Sentences:** 39 of 44 right (89%), 4 declined, 1 wrong.
- When it fails, it mostly **declines** rather than showing a wrong sign. Common misses: the informal word for mother
  (*amma*, *aama*) in Tamil, Telugu, Kannada and Nepali is declined, and a few sound-alikes slip through (Bodo नो "house" → NO,
  Punjabi ਮੀਂਹ "rain" → FROG).
- **Manipuri** did poorly in Meitei Mayek script (1 of 6 words) and somewhat better in Bengali script (3 of 6).
- **Strengthening the 5 weakest** (Bodo, Kashmiri, Manipuri in both scripts, Santali, Sindhi): first we wrote 36 held-out
  sentences ("give me water", "where is father", "call the doctor"…, `data/probe/weak_heldout.csv`), scored them
  (13/36 right), and only then added AI-drafted names for about 80 everyday signs in each (`data/raw/weak_lang_names.csv`,
  340 anchors). After: **29/36 right, the other 7 declined, none wrong**. Three drafted names that collided with words in
  other languages (Bodo मा, मैया, हो; Manipuri মৈ) were removed, so the other 17 languages score exactly as before.
  The 22-language word table above was re-run after this step and now overlaps those names, so the held-out sentences are the fair measure.
- The probe words and sentences are AI-drafted and **not checked by native speakers**, so some misses may be translation
  errors, especially for Bodo, Kashmiri, Manipuri, Santali and Sindhi. Nothing in the app was tuned on them.

The app recognises the script of what you type by Unicode ranges only (no language-detection model): Devanagari, Bengali,
Gurmukhi, Gujarati, Odia, Tamil, Telugu, Kannada, Malayalam, Perso-Arabic (Urdu, Kashmiri, Sindhi), Ol Chiki (Santali),
Meitei Mayek (Manipuri) and Latin. Answers are shown with
English and Hindi labels; the interface itself is in English or Hindi.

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

- **Many anchors per sign.** Each of the 626 signs has about 9 short texts:
  - its English and Hindi label;
  - a one-line meaning;
  - Marathi and Hinglish labels;
  - everyday example sentences in Hindi, Hinglish, Marathi and English.

  - since 17 Dec, the everyday word for the sign in each of the 20 other scheduled languages (AI-drafted).

  That makes 19,170 anchors in total.
- **Max, not average.** A sign's score is its *best* anchor's score. One good match is enough, and that
  anchor becomes the "why" shown to the user.
- **Same-script preference.** Anchors written in the query's own script (found by Unicode ranges) get +0.02 when ranking,
  so a Hindi query is not pulled to a near-tie in another script. Shown scores and the confidence gate use the plain
  cosine. The 0.02 was picked on the dev split (`python src/evaluation/run_eval.py --sweep`).
- **Queries get an instruction; documents don't.** We use Param 2's asymmetric retrieval mode:
  *"Given a word or short phrase in any Indian language or English, find the dictionary entry with the same meaning."*
  - We chose it with a 35-query probe before building.
  - It reached 100% top-3, against 91% with no instruction.
  - Using 1024 dimensions scored the same as 2048.
- **Confidence gate.** Below a threshold the app shows *"No confident match"*. The thresholds are tuned on the
  dev split only (see Evaluation).
- **Close but different.** These are signs whose anchors are, on average, very close to a result's anchors, for example left/right or headache/pain.
- **Phrases are matched as a whole.** Each phrase has 4 anchors (its Hindi, Hinglish, Marathi and English wording) in a
  separate index (`cache/phrase_vectors.npz`), scored the same way, with its own threshold. Below it the app says
  *"No matching everyday phrase"*.
- **Works when the API doesn't.** Every query vector is cached, keyed by the text, the instruction and the size.
  - `src/scripts/prewarm_cache.py` saves 155 showcase queries (`data/demo_queries.csv`) in advance.
  - If the Param 2 service stops answering, the app says so. It then offers those saved queries in a searchable picker, and their
    results are computed exactly as in live mode, from the saved vectors.
  - **Spelling fallback.** If a new search can't reach Param 2, the app still answers plain words whose spelling is almost exactly a
    sign label (*pani*, *पाणी*, *doctr* → DOCTOR), clearly marked "Spelling match (no meaning search)" (`src/ishara/fallback.py`,
    RapidFuzz string similarity, no model). It declines anything else. On the test set it answers 13% of sign queries, all of
    them correctly, and shows nothing for any of the 14 no-match queries.
  - A dropped connection (for example a DNS blip) gets one extra try; a slow reply does not, so users never wait longer.
  - After a failed search, unsaved queries fail fast for 30 seconds instead of making users wait. A slow key-signs batch does not trigger this. `?debug=1` shows the last API error (never the key).
- **Grouping without labels.** The Explore tab clusters the sign vectors (the mean of each sign's anchor vectors) with
  k-means++ plus spherical k-means in numpy (`src/ishara/clusters.py`, fixed seed, best of 10 restarts).
- **One box, fixed routing.** `src/ishara/router.py` decides what to show: a High-confidence everyday-phrase match wins; otherwise one or two content words (filler words like *hai*, *ko*, *the* don't count) show single signs; longer text shows a Medium phrase match, else key signs. Sign and phrase search embed the same text with the same instruction, so they share one cached vector: a search costs one Param 2 call, plus one to three batched calls only when it falls through to key signs.
- **Nothing is generated.** Every word on screen comes from a data file or a fixed UI string.

## Every model call

All model access goes through one function, `src/ishara/embed.py:embed`. It checks a local cache first and logs every API call
to `logs/model_calls.jsonl`: call site, kind, number of texts, dimensions, latency and status. It never logs the text or the key.

| # | Where (file:function) | When | Input | Output | Approx. calls |
|---|---|---|---|---|---|
| 1 | `src/ishara/embed.py:embed` via `src/ishara/index.py:build` and `src/ishara/phrases.py:build` (`src/scripts/build_index.py`) | Build time, when anchors change | Sign anchor texts (19,170) and phrase anchor texts (483), batches of 32, no instruction | Vectors → `cache/vectors.npz`, `cache/phrase_vectors.npz` | ~104 batches for a full rebuild; only new texts afterwards |
| 2 | `src/ishara/embed.py:embed` via `src/ishara/search.py:search` (called by `src/ishara/router.py:route` from `app.py`) | Each search, skipped on a cache hit | The user's normalised query, with the query instruction | 1 vector | ≤ 1 per query |
| 2b | `src/ishara/embed.py:embed` via `src/ishara/phrases.py:search_phrases` (called by `src/ishara/router.py:route` from `app.py`) | Each search with more than one word, skipped on a cache hit | The same text as row 2, so the same cached vector | – | 0 extra |
| 2c | `src/ishara/embed.py:embed` via `src/ishara/keyideas.py:key_ideas` (called by `src/ishara/router.py:route` from `app.py`) | Only when routing falls through to key signs (or *Show as: Key signs*), skipped on a cache hit | All 1–3-word spans inside each clause (≤ 30 words), with the query instruction, in batches of 32 | 1 vector per span | ≤ 3 per query (1 for a short sentence) |
| 3 | `src/ishara/embed.py:embed` via `src/evaluation/run_eval.py:embed_queries` | Evaluation time | Test, no-match, phrase and translated queries (3,297), batches of 4 | Vectors (cached) | ~825 batches per first run, 0 on re-runs |
| 3b | `src/ishara/embed.py:embed` via `src/scripts/prewarm_cache.py` (through `search` and `search_phrases`) | Before the demo | The 155 saved showcase queries (words, phrases, key-sign sentences), run through the search box's routing too | Vectors (cached) | ≤ ~170 on the first run, 0 afterwards |
| 4 | `src/ishara/embed.py:embed` via `src/scripts/probe_param2.py` | Once, before building (go/no-go probe) | 35 probe queries and 40 short documents (30 labels, 10 sentences) × 3 instructions × 2 sizes | Vectors (cached) | 15 (logged) |

Endpoint: Param 2 Embedding `/v1/embeddings` only. The `/v1/rerank` and `/v1/score` endpoints are never called.

**No other AI model, LLM, translation, speech, OCR, language-ID or re-ranking component is used.**
- Script detection uses Unicode-range rules (`src/ishara/script_detect.py`).
- Text normalisation uses string rules (`src/ishara/normalize.py`).
- The lexical baseline and the offline spelling fallback use rapidfuzz string similarity (no model).
- Dependencies: streamlit, numpy, pandas, requests, python-dotenv, rapidfuzz and matplotlib (`requirements.txt`).

### Compliance audit

`src/scripts/audit_model_calls.py` checks the rules automatically:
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
Audit of commit `945780d`: all checks passed. Output of `python src/scripts/audit_model_calls.py`:

| Result | Check | Detail |
|---|---|---|
| PASS | No banned package imported | 31 Python files scanned (AST imports) |
| PASS | requirements.txt only has allowed packages | matplotlib, numpy, pandas, python-dotenv, rapidfuzz, requests, streamlit |
| PASS | No banned package installed in this environment | 43 packages checked |
| PASS | Only embed.py (and the Drive lister) use an HTTP library | src/ishara/embed.py → Param 2 /v1/embeddings; src/scripts/list_drive_files.py → Google Drive metadata (files.list), not a model |
| PASS | Model URL used only in embed.py (defined in config.py) | EMBED_URL read only by src/ishara/embed.py |
| PASS | /v1/rerank and /v1/score never called | not referenced in code |
| INFO | embed() call sites (8) | src/evaluation/run_eval.py:embed_queries (call_site=eval); src/ishara/index.py:build (call_site=build_index); src/ishara/keyideas.py:key_ideas (call_site=(passed in)); src/ishara/phrases.py:build (call_site=build_phrase_index); src/ishara/phrases.py:search_phrases (call_site=(passed in)); src/ishara/search.py:search (call_site=(passed in)); src/scripts/probe_param2.py:main (call_site=probe_param2); src/scripts/probe_param2.py:run (call_site=probe_param2) |
| PASS | FAKE_EMBED and OFFLINE off (env and .env) | both off |
| PASS | .env is git-ignored and not tracked | ok |
| PASS | No API key in git history or tracked files | 2 keys from .env searched (full value and prefix) across 63 commits and 143 tracked files |
| PASS | Only src/evaluation/run_eval.py names the test query files | checked string constants (docstrings excluded) |
| INFO | Model call log: 851 API calls, 789 OK | build_index 206, lang_probe 192, prewarm 150, eval 82, search 59, calibration 42, phrase_smoke 30, lang_probe_keyideas 18, probe_param2 15, expand_check 10, t2_check 8, app 7, diag 5, app_keyideas 4, t_long_keyideas 4, keyideas 3, fix_check 3, timeout_test 2, phrases 2, prewarm_keyideas 2, diag_keyideas 2, t_long 2, app_phrases 1, build_phrase_index 1, t23_health 1 |
<!-- audit:end -->

## Data and credits

- **Sign videos © Indian Sign Language Research and Training Centre (ISLRTC), Govt. of India.**
  - They are played from ISLRTC's public ISL Dictionary on Google Drive through Google's preview player. No copies are made.
  - We listed the folder's metadata only: 15,463 video files.
- **Signs (626 in 22 topics):** family, food, health, time, numbers, transport, emergency, money, school, places,
  home, feelings, weather, actions, questions and replies, animals, nature, colours, clothes, body, describing words and jobs.
  - We picked them from an everyday-word list and matched them to ISLRTC file names by rule (`src/scripts/select_signs.py`).
  - The first 324 were chosen at the start; 300 more were added on 17 Dec (`src/scripts/add_signs.py`, from `data/raw/new_signs_*.txt`)
    using only words with an exact ISLRTC file name, leaving out ambiguous names (*fly*, *ring*, *date*) and academic-only videos.
    Two more followed: *buy* (ISLRTC's *purchase* video) and *cricket bat*.
  - Some common words have no ISLRTC video under any name we could find: *need, bed, leg, dirty, bring, dal, rupee, church*.
  - Where ISLRTC has several videos for one word, a fixed rule picked one (the plain entry, not academic, smaller file).
    The candidates are listed in `data/raw/duplicates_to_review.csv`; no person has reviewed those choices yet.
- **Labels, meanings, anchors and the Hindi interface.** The Hindi labels, one-line meanings, all 17,840 multilingual anchor texts and the Hindi UI strings were
  **AI-drafted**. They are marked `author=ai_draft` in the data and are not yet reviewed by native speakers.
  Param 2 is the only model at run time.
- **Libraries:** Streamlit, NumPy, pandas, Requests, python-dotenv, RapidFuzz, Matplotlib.

## Evaluation

Full results are in [`evaluation/results.md`](evaluation/results.md); reproduce them with `python src/evaluation/run_eval.py`.

**What the product returned for every query:** [`evaluation/outputs_signs.csv`](evaluation/outputs_signs.csv) lists all 215 sign queries with the expected sign, Param 2's top 3, its score, the confidence the app shows, whether it was right, and what the two keyword baselines (fuzzy match and exact label lookup) returned. [`evaluation/outputs_none.csv`](evaluation/outputs_none.csv) does the same for the 21 queries that have no sign in the dictionary (right = the app said *No confident match*). [`evaluation/outputs_languages.csv`](evaluation/outputs_languages.csv) does the same for the 3,000 translated test queries in the other 20 languages. The test queries themselves are in `evaluation/queries_signs.csv`, `evaluation/queries_none.csv` and `evaluation/queries_phrases.csv`.
> **Note:** the test queries were AI-drafted, like the anchors, and then
> **reviewed by a team member (Harshal Sukhdare)**; they were not written by native speakers or real users. We rewrote every
> query that copied an anchor sentence (the leakage check now finds 0 copies in 297 queries).
> Even so, treat these scores as optimistic; the comparison with the baselines on the same queries is the fairer signal.
> When the dictionary grew from 324 to 626 signs, 10 no-match queries gained a real sign (cat, dog, lion, horse, elephant,
> butterfly in Hindi, Hinglish and Marathi, and "cricket ka bat"), so they were moved to the sign test set with the same dev/test split.

**Sign search, held-out test split** (150 queries over 626 signs; thresholds tuned on a separate 65-query dev split):

| Language / script | n | Param 2 top-1 | top-3 | MRR | Fuzzy match top-1 | Exact label top-1 |
|---|---|---|---|---|---|---|
| Hindi (Devanagari) | 33 | **88%** | 97% | 0.93 | 73% | 9% |
| Hinglish (Latin) | 46 | **80%** | 87% | 0.86 | 74% | 17% |
| Marathi (Devanagari) | 31 | **87%** | 97% | 0.92 | 68% | 23% |
| English | 40 | **82%** | 98% | 0.90 | 45% | 0% |
| **All** | **150** | **84%** | **94%** | **0.90** | 65% | 12% |

![Top-1 by language](evaluation/charts/top1_by_language.png)

**The same 150 test queries in the other 20 scheduled languages** (3,000 queries, AI-translated, not reviewed by native
speakers): Param 2 **75% top-1, 88% top-3**, against 62% for fuzzy matching and 14% for exact label lookup. Per language,
top-1 runs from 85% (Tamil, Telugu) to 40% (Manipuri); the table is in [`results.md`](evaluation/results.md#all-22-scheduled-languages-plus-hinglish-and-english-test-split).

![Top-1 in every language](evaluation/charts/top1_all_languages.png)

- **Against the baselines:** Param 2 is **+19 points top-1** over fuzzy string matching on the *same* anchor texts,
  and +72 over exact label lookup, which is how ISL dictionaries are searched today. The biggest gain is English (+37),
  where people use words the labels don't contain ("starving", "too pricey").
- **Ablation:** label anchors only 77% top-1, no example anchors 80%, all anchors 84% (83% without the same-script
  preference). The meanings and examples add 7 points top-1 and 5 top-3 (89% → 94%).
- **Bigger dictionary, small cost:** with 324 signs the same kind of test gave 87% top-1 and 97% top-3. Nearly doubling the
  dictionary to 626 signs cost 2 points, because there are more near neighbours ("didi" → CURD, from *dahi*).
- **Knowing when to say no:** on 14 no-match test queries (volcano, giraffe, chhipkali…) the app declined 93% and never gave
  a *High* answer; the one miss is "chhipkali" (lizard) → SLIPPERS. Among sign queries it answers, top-1 precision is 87%
  (86% for *High*); it declines 14%.
- **Phrase mode** (42 test sentences → 120 curated phrases): top-1 81%, top-3 93%, against 62% / 71% for fuzzy matching.
  The gate is strict here: the app answers 67% of sentences, **and every one it answered was right**; it declined all
  14 no-match queries.
- **Thresholds** come from the dev split only: *abstain* below 0.763 (signs) and 0.759 (phrases), by Youden's J.
  *High* stays at 0.80, stricter than the 0.763 the dev split needs for 90% precision, to keep a *Medium: check the meaning* band.
  With 626 signs the dev split would allow a slightly lower bar (0.752); we kept 0.763 to stay cautious.
- **Typical misses:** idioms read word by word ("my bad" → BAD, "somebody dial 100" → HUNDRED), Hinglish sound-alikes
  ("nahana hai" = I want to bathe → NO, as in *nahi*), and close neighbours ("ताप आला आहे" = fever → HOT, with FEVER second).
  Most misses have the right sign at rank 2–3. They are listed in the results file and were **not** fixed, so the test set stays clean.

Each view is evaluated on its own (signs, phrases); the search box's routing rules themselves are not separately scored.

How it's measured: top-1, top-3 and MRR for each language and script on the test split; baselines over the same
anchors (RapidFuzz `token_set_ratio`, exact label lookup); ablation; abstain rate on no-match queries; leakage check;
latency (median 3.4 s per live query); error analysis.

## Limitations and ethics

- **It's a word-level aid, not a translator.** ISL has its own grammar. A sequence of signs is not an ISL sentence.
- **Regional variants exist.** The videos show ISLRTC's standard signs, which may differ from signs used locally.
- **Videos on phones look dim and partly covered.** Every sign plays in Google Drive's own preview player. On phones,
  Drive darkens the video and puts its progress bar on top while its controls are showing, and the app is not allowed to
  change Google's player. **This can only be fixed by storing the videos ourselves** (all of ISLRTC's ~255 GB, see
  *Future implementations*). Until then, the *Watch full screen (Google Drive)* button under every video gives the clearest view.
- **No ISL-literate reviewer yet.** The videos are matched to words by ISLRTC's own file names, and a human check of 30 random videos is pending.
- **AI-drafted text, not yet reviewed by native speakers.** The labels, meanings, anchors and Hindi interface text are
  AI-drafted. We are a two-person team, and reviewing 626 signs and 17,840 anchor texts with native speakers of each language
  needs far more time than the hackathon allowed. Mistakes are possible; native-speaker review is the first item on our list after the event.
- **Accuracy outside 4 languages comes from translated queries.** The 150-query test set was written in Hindi, Hinglish, Marathi and English (84% top-1). For the other 20 scheduled languages we used the same queries, AI-translated and not checked by native speakers: 75% top-1 overall, lower in Bodo, Kashmiri, Manipuri, Santali and Sindhi, where both the sign names and our translations are weakest. Manipuri was tested in Meitei Mayek only. See *Languages you can type in*.
- **Speed:** each new search needs the Param 2 API (median ~3.4 s per query in our logs). Repeated searches are served from the cache.
- **Purpose:** this tool helps hearing people take a first step. It doesn't replace learning ISL, Deaf teachers or
  interpreters. Deaf ISL users are the experts on their language.

## Future implementations

What we would add with no hackathon constraints (time, the Param-2-only model rule, storage, reviewers). None of this is built yet.

- **Our own copy of the whole ISLRTC dictionary.** Today every video plays from ISLRTC's public Google Drive folder:
  15,463 videos, about **255 GB**. Storing all of them ourselves would end the dependence on Google Drive: faster
  playback, clean phone video without Google's player controls, loop and slow-motion, and no outages when Drive is busy.
  (We tried copying just our 626 clips on 17 Dec, but Google's per-file download quota on ISLRTC's popular files blocked it.)
- **Speak instead of type.** An AI speech recognizer for Indian languages would turn what you say into text in that
  language (Hindi speech → Hindi text, Tamil speech → Tamil text), which then goes into the same search. This needs a
  speech model, which this hackathon's rules don't allow, so it is future work.
- **Every sign, not 626.** Index all ~10,000 distinct ISLRTC signs, with the same multilingual anchors.
- **Reviewed by the people who know.** Native speakers check every label and anchor, Deaf ISL users and ISLRTC experts check
  the sign choices and regional variants, and real users write the test set instead of an AI.
- **Real ISL sentences.** Work with ISL linguists so whole sentences come out in ISL word order, not word-by-word key signs.
- **The other direction: sign to text.** Use the phone camera to recognize a sign and show the word, so Deaf and hearing
  people can both start the conversation.
- **Native-speaker test sets in every language.** Our 20-language test set is translated by AI; queries written by native
  speakers of Tamil, Bengali, Telugu, Gujarati, Kannada, Malayalam, Punjabi, Odia, Urdu and the rest, including typing
  them in English letters, would give firmer numbers and show where to add sign names.
- **Our own Param 2 server.** Self-host Param 2 Embedding so searches are fast and don't depend on a shared API.
- **Works offline as a phone app.** A home-screen app that keeps your recent and saved signs on the phone, for places with
  poor internet such as hospitals and trains.
- **Learn mode.** A sign of the day, flashcards and short quizzes built from the same dictionary.
- **"Wrong sign?" button.** Let users flag bad matches so reviewers can fix the anchors (without touching the test set).

## Repo layout

| Folder | What's in it |
|---|---|
| [`src/`](src) | All code. [`src/app.py`](src/app.py) is the Streamlit app (front end); [`src/ishara/`](src/ishara) is the search engine, with [`src/ishara/embed.py`](src/ishara/embed.py) the only file that calls Param 2; [`src/scripts/`](src/scripts) builds the data and index, audits model calls and runs the smoke test; [`src/evaluation/`](src/evaluation) runs the evaluation and the keyword baselines. The top-level `app.py` only starts `src/app.py`, because Streamlit Cloud runs `app.py`. |
| [`evaluation/`](evaluation) | Test queries (`queries_*.csv`; `queries_languages.csv` is the test split in 20 more languages), what the product returned for each (`outputs_*.csv`), results ([`results.md`](evaluation/results.md), chart) and the 22-language spot check. |
| [`data/`](data) | The 626 signs, their multilingual anchor texts, the 120 everyday phrases and all interface text (English and Hindi). |
| [`cache/`](cache) | Param 2 vectors for every anchor, and the embedding cache, so the app and the evaluation run without re-embedding. |
| [`extra/`](extra) | Screenshot. |
| [`assets/`](assets) | App icon. |
| `.env.example`, `requirements.txt`, `.gitignore` | Variable names only (the real `.env` is git-ignored), Python packages, ignore rules. |

## Run locally

```powershell
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env      # then put your PARAM2_API_KEY (and GDRIVE_API_KEY for scripts) in .env
streamlit run app.py
```

Other commands:
- `python src/scripts/validate_data.py`: check all data files.
- `python src/scripts/build_index.py`: re-embed the anchors after they change.
- `cd src; python -m ishara.search "pani"`: search from the command line.
- `python src/evaluation/run_eval.py`: run the evaluation.
- `python src/scripts/prewarm_cache.py`: save the showcase queries in the cache.
- Offline mode, served from the cache only: `$env:OFFLINE=1; streamlit run app.py`.
- `python src/scripts/language_probe.py`: the 22-language spot check.
- `$env:OFFLINE=1; python src/scripts/smoke_test.py`: offline smoke test (saved queries, spelling fallback, script detection,
  the app in English and Hindi). GitHub Actions runs it after every push, with the data validator and the rules audit
  (`.github/workflows/checks.yml`). It needs no API key.

## Team

- **Piyush:** builder.
- **Harshal Sukhdare:** research, data and evaluation.

