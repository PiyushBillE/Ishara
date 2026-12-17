"""Paths, model settings and thresholds. Thresholds are tuned on the dev split only."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # repo root (this file is src/ishara/config.py)
DATA_DIR = ROOT / "data"
ANCHORS_DIR = DATA_DIR / "anchors"
PHRASE_ANCHORS_DIR = DATA_DIR / "phrase_anchors"
RAW_DIR = DATA_DIR / "raw"
SIGNS_CSV = DATA_DIR / "signs.csv"
PHRASES_CSV = DATA_DIR / "phrases.csv"
CACHE_DIR = ROOT / "cache"
VECTORS_NPZ = CACHE_DIR / "vectors.npz"
PHRASE_VECTORS_NPZ = CACHE_DIR / "phrase_vectors.npz"
EMB_CACHE_DB = CACHE_DIR / "emb_cache.sqlite"
LOGS_DIR = ROOT / "logs"
MODEL_CALLS_LOG = LOGS_DIR / "model_calls.jsonl"
EVAL_DIR = ROOT / "evaluation"

# Param 2 Embedding (endpoint from the 6 pm email, 16 Dec)
EMBED_URL = os.getenv("PARAM2_URL", "https://api-3cf4b59f.bharatgen.com/v1/embeddings")
EMBED_MODEL = "param2-embedding"
API_SENDS_DIMENSIONS = True  # if the server ignores it, embed.py cuts locally and re-normalises
EMBED_RETRIES = 4            # documents (build_index): patient
EMBED_TIMEOUT_S = 30
QUERY_RETRIES = 2            # live queries: fail fast (worst case ~25 s), the UI shows "try again"
NETWORK_DROP_RETRIES = 1  # one extra try when the connection itself fails (DNS blip, 17 Dec); not for slow replies
QUERY_TIMEOUT_S = 10
CONNECT_TIMEOUT_S = 5
API_COOLDOWN_S = 30    # after a failed single-query call, serve only cached queries for this long (T15; was 120 s)
EMBED_DIM = 1024
QUERY_INSTRUCTION = ("Given a word or short phrase in any Indian language or English, "
                     "find the dictionary entry with the same meaning.")  # T2 probe winner (top-3 100%)
EMBED_BATCH_SIZE = 32

# Search
TOP_K = 3
SCRIPT_BONUS = 0.02         # ranking nudge for anchors in the query's own script; dev-split sweep (run_eval.py --sweep)
# Confidence gate on the top score (cosine). PROVISIONAL (16 Dec, T11): set from 15 in-catalogue vs 12
# out-of-catalogue AI-drafted calibration words (in-catalogue min 0.804, out max 0.764).
# Re-tune on the human dev split (T9/T10) and only there.
HIGH_THRESHOLD = 0.80        # >= High. Dev split (T16) needs >= 0.763 for 90% precision; 0.80 kept for a Medium band
LOW_THRESHOLD = 0.763        # < Low: the app abstains ("No confident match"). From the dev split, Youden J (T16)
# "Close but different": other signs whose anchor centroid is at least this similar to a result.
CLOSE_SIM = 0.88
CLOSE_MAX = 2
# Everyday phrases (T14). PROVISIONAL: set from AI-drafted calibration sentences; re-tune on the human
# phrase dev split. Phrase scores run lower than sign scores (whole sentences vs short anchors).
PHRASE_HIGH = 0.80            # dev split needs >= 0.776; 0.80 kept for a Medium band (T16)
PHRASE_LOW = 0.759            # below: "No matching everyday phrase". From the dev split, Youden J (T16)
PHRASE_TOP_K = 3
# Sentence -> key signs beta (T17). PROVISIONAL, from AI-drafted calibration sentences.
KEY_THRESHOLD = 0.80          # a span must match a sign at least this well to be shown
KEY_LEN_PENALTY = 0.015       # ranking penalty per extra word in a span
EXPLORE_K = 22                # Explore by meaning: number of k-means groups (T18; 22 for 624 signs, ~28 per group)
KEY_MAX_TOKENS = 30           # at most 30 words; pieces stay inside clauses, embedded in batches of 32 (≤ 3 calls)

# Modes (FAKE_EMBED is local development only, never deployed)
FAKE_EMBED = os.getenv("FAKE_EMBED") == "1"
OFFLINE = os.getenv("OFFLINE") == "1"

DEMO_QUERIES_CSV = DATA_DIR / "demo_queries.csv"   # saved showcase queries, prewarmed into the cache (T15)
UI_STRINGS_CSV = DATA_DIR / "ui_strings.csv"     # all UI text, English + Hindi (T20)
