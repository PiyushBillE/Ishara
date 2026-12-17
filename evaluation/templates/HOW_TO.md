# Writing the test queries (T9) — humans only

No AI tool writes, edits or reads these files (project rule 6). Only `src/evaluation/run_eval.py` reads them.

1. Copy `template_signs.csv` to `evaluation/queries_signs.csv` and `template_none.csv` to `evaluation/queries_none.csv`.
2. Look up sign ids in `data/raw/sign_list.csv` (sorted by category). **Don't open `data/anchors/`** —
   if your queries copy the anchor examples, the test is meaningless.
3. One row per query:

| column | what to write |
|---|---|
| query_id | unique, e.g. `s001`, `s002` … and `n001` … in the none file |
| query | the words, as a real person would type them |
| lang | `hi`, `hi-Latn` (Hinglish in English letters), `mr`, `en` (optional: `ta`, `bn`) |
| script | `Deva` for hi/mr, `Latn` for hi-Latn/en (`Taml`, `Beng`) |
| expected_sign_ids | the right sign id(s); several acceptable ones joined with `|`, e.g. `water|drink`. **Empty in queries_none.csv** |
| author | who wrote it (first name or initials) |
| split | `dev` for about 30% of rows, `test` for the rest. Mix them across languages |

Targets: ~160 sign queries (~40 per language, ~60 different signs), ~30 none queries (words with no sign in the list).
Make them varied: synonyms, spellings (`bhook`, `bhuk`), inflections (`khaana khaya?`), questions, short sentences.
Best source: ask friends/family to describe a situation ("you're thirsty — what do you say?"), not to translate a word.

4. Save as **CSV UTF-8** (in Excel: *Save as → CSV UTF-8*). Then run:

    python src/evaluation/run_eval.py --check

It prints counts and the query_ids of problem rows only (never the query text). Fix and repeat until it says OK.
