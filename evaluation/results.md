# Samvaad: evaluation results

Run 2026-12-17 14:35 · commit `945780d` · 5789 anchors for 626 signs · Param 2 Embedding, 1024 dims · query instruction: *Given a word or short phrase in any Indian language or English, find the dictionary entry with the same meaning.*

Reported numbers use the **test split** (150 sign queries, 14 no-match queries). Thresholds are chosen on the dev split (65 + 7) only.

## Sign search, test split

| Language / script | n | Param 2 top-1 | top-3 | MRR | Fuzzy lexical top-1 | top-3 | Exact label top-1 |
|---|---|---|---|---|---|---|---|
| Hindi (Devanagari) | 33 | 91% | 100% | 0.95 | 70% | 82% | 9% |
| Hinglish (Latin) | 46 | 80% | 87% | 0.85 | 74% | 89% | 17% |
| Marathi (Devanagari) | 31 | 90% | 100% | 0.95 | 71% | 84% | 23% |
| English | 40 | 82% | 98% | 0.90 | 45% | 65% | 0% |
| **All 4 test-set languages** | 150 | 85% | 95% | 0.91 | 65% | 80% | 12% |

Dev split, for reference (used for tuning): n=65, top-1 83%, top-3 98%.

![Top-1 by language](charts/top1_by_language.png)

## Ablation (test split, the 4 test-set languages)

| System | top-1 | top-3 | MRR |
|---|---|---|---|
| Param 2 (all anchors) | 85% | 95% | 0.91 |
| Param 2, label anchors only | 81% | 93% | 0.87 |
| Param 2, no example anchors | 85% | 94% | 0.90 |
| Fuzzy lexical (same anchors) | 65% | 80% | 0.73 |
| Exact label lookup | 12% | 12% | 0.12 |

## Confidence gate and abstain (test split)

Thresholds in use: High ≥ 0.800, abstain below 0.763.

- Sign queries answered (not abstained): 84%; top-1 precision among answered: 89%; among High: 89% (61% of queries are High).
- No-match queries (n=14): the app wrongly showed a confident answer for 7% (High for 0%); it abstained for 93%.
- Spelling fallback (only when Param 2 is unreachable): answers 13% of sign test queries, right on 100% of those it answers (13% of all); shows something for 0 of 14 no-match queries.
- Suggested from the dev split: High ≥ 0.794, abstain below 0.752. (Copy into `src/ishara/config.py` and re-run if they differ.)

## Other

- Latency: median 3437 ms, p90 9046 ms per live query (n = 50 logged calls).
- Leakage check: 0 exact and 0 near-copies of anchor sentences out of 236 queries.

## Phrase mode, test split (42 sentences → 120 curated phrases)

| Language / script | n | Param 2 top-1 | top-3 | Fuzzy lexical top-1 | top-3 |
|---|---|---|---|---|---|
| Hindi (Devanagari) | 8 | 88% | 88% | 62% | 62% |
| Hinglish (Latin) | 22 | 68% | 91% | 59% | 68% |
| Marathi (Devanagari) | 4 | 100% | 100% | 75% | 100% |
| English | 8 | 100% | 100% | 62% | 75% |
| **All 4 test-set languages** | 42 | 81% | 93% | 62% | 71% |

Phrase thresholds in use: High ≥ 0.800, abstain below 0.759. Answered 67% of test sentences; top-1 precision among answered 100%.
No-match queries (n=14) in phrase mode: wrongly matched to a phrase 0%, abstained 100%.
Suggested from the dev split: PHRASE_HIGH ≥ 0.776, PHRASE_LOW 0.759.

| query_id | lang | query | expected | got | score |
|---|---|---|---|---|---|
| p009 | hi-Latn | ek glass paani milega | home_03 | shop_17 | 0.693 |
| p029 | hi-Latn | ghar ki chaabi kisne uthayi | home_12 | home_18 | 0.679 |
| p030 | hi | भैया हिसाब बना दो, कितना हुआ | shop_13 | shop_01 | 0.707 |
| p039 | hi-Latn | kuch palle nahi pada | school_03 | home_03 | 0.658 |
| p042 | hi-Latn | paper kab se shuru ho rahe hain | school_07 | school_17 | 0.653 |
| p050 | hi-Latn | atm kidhar hai | shop_15 | emergency_10 | 0.685 |
| p052 | hi-Latn | gaadi platform pe kitne baje lagegi | travel_02 | travel_09 | 0.711 |
| p056 | hi-Latn | pata nahi main kahan aa gaya hu | travel_10 | school_03 | 0.745 |

## Error analysis (test split, Param 2 top-1 misses)

| query_id | lang | query | expected | got | score | rank of expected |
|---|---|---|---|---|---|---|
| s003 | mr | घसा कोरडा पडलाय, काहीतरी प्यायला दे | thirsty or water | carrot | 0.740 | 2 |
| s022 | hi-Latn | anda bhurji | egg | full | 0.721 | 53 |
| s035 | mr | आई कुठे आहे | mother | where | 0.762 | 2 |
| s042 | hi-Latn | papa ghar pe hai | father | sister | 0.747 | 4 |
| s045 | hi | बहन की शादी है | sister or marriage | daughter | 0.810 | 2 |
| s050 | hi-Latn | didi | sister | curd | 0.747 | 78 |
| s058 | hi-Latn | sir bhaari bhaari lag raha h | headache | heavy | 0.815 | 8 |
| s063 | mr | ताप आला आहे | fever | hot | 0.859 | 2 |
| s066 | hi-Latn | khansi ruk nahi rahi | cough | bleeding | 0.820 | 2 |
| s069 | hi | आम बहुत मीठा है | mango or sweet | honey | 0.774 | 2 |
| s078 | hi-Latn | chot lag gayi | injury or pain | head | 0.777 | 3 |
| s088 | en | catch you tmrw then | tomorrow or meet | later | 0.711 | 2 |
| s128 | en | train station | station or train | railway_station | 0.852 | 2 |
| s136 | en | hang a left at the signal | left | right | 0.768 | 2 |
| s140 | en | somebody dial 100 | police or call | hundred | 0.740 | 2 |
| s160 | en | my bad | sorry | bad | 0.810 | 19 |
| s162 | hi-Latn | bahut thandi hawa chal rahi h, kaanp raha hu | cold | wind | 0.832 | 5 |
| s173 | hi | ज़रा धीरे बोलिए | slow | speak | 0.882 | 2 |
| s176 | en | heyyy | hello | yes | 0.765 | 2 |
| s196 | en | go scrub your hands with soap | wash or hand | soap | 0.836 | 2 |
| s203 | hi-Latn | nahana hai | bath | no | 0.854 | 2 |
| s205 | hi-Latn | soja ab | sleep | swelling | 0.733 | 9 |

*Do not add anchors to fix these test misses: that would leak the test set. Fix only from dev-split misses.*

Every query with what each system returned: `evaluation/outputs_signs.csv` (sign queries) and `evaluation/outputs_none.csv` (no-match queries).
