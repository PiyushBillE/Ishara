"""Paths, model settings and thresholds. Thresholds are tuned on the dev split only."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
ANCHORS_DIR = DATA_DIR / "anchors"
PHRASE_ANCHORS_DIR = DATA_DIR / "phrase_anchors"
RAW_DIR = DATA_DIR / "raw"
SIGNS_CSV = DATA_DIR / "signs.csv"
PHRASES_CSV = DATA_DIR / "phrases.csv"
CACHE_DIR = ROOT / "cache"
VECTORS_NPZ = CACHE_DIR / "vectors.npz"
EMB_CACHE_DB = CACHE_DIR / "emb_cache.sqlite"
LOGS_DIR = ROOT / "logs"
MODEL_CALLS_LOG = LOGS_DIR / "model_calls.jsonl"
EVAL_DIR = ROOT / "eval"

# Param 2 Embedding (endpoint confirmed in T2)
EMBED_DIM = 1024
QUERY_INSTRUCTION = "Retrieve text based on user query."  # T2 probe picks the winner
EMBED_BATCH_SIZE = 32

# Search
TOP_K = 3
CONFIDENCE_THRESHOLD = 0.0   # set in T11 from the dev split
CLOSE_MARGIN = 0.0           # set in T11 from the dev split

# Modes (FAKE_EMBED is local development only, never deployed)
FAKE_EMBED = os.getenv("FAKE_EMBED") == "1"
OFFLINE = os.getenv("OFFLINE") == "1"
