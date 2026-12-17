"""The ONLY model gateway in Ishara Setu: Param 2 Embedding via the BharatGen /v1/embeddings API.

- Cache first (sqlite), only misses go to the API, in batches, with retries.
- Every API call is logged to logs/model_calls.jsonl (no texts, no key).
- OFFLINE=1: never calls the API; a cache miss raises NotCached.
- FAKE_EMBED=1: deterministic hash vectors, for local development only.
- Queries get an instruction; documents (anchors) get none. Vectors are L2-normalised.
"""
import hashlib
import json
import os
import time
from datetime import datetime, timezone

import numpy as np
import requests
from dotenv import load_dotenv

from ishara import cache, config

load_dotenv(config.ROOT / ".env")


class NotCached(RuntimeError):
    """Raised in OFFLINE mode when a text has no cached vector."""


class EmbedError(RuntimeError):
    """Raised when the API keeps failing after retries."""


def _api_key() -> str:
    key = os.getenv("PARAM2_API_KEY", "").strip()
    if not key:
        try:  # Streamlit Cloud secrets
            import streamlit as st
            key = str(st.secrets.get("PARAM2_API_KEY", "")).strip()
        except Exception:
            key = ""
    if not key:
        raise EmbedError("PARAM2_API_KEY is not set (.env or hosting secrets).")
    return key


def debug_status() -> str:
    """One line for the ?debug=1 view: whether a key is set (never its value), the API host, breaker state, last error."""
    try:
        has_key = bool(_api_key())
    except EmbedError:
        has_key = False
    host = config.EMBED_URL.split("/")[2]
    return f"key set: {has_key} | host: {host} | down: {api_recently_down()} | last error: {last_api_error or '-'}"


def _log(call_site: str, kind: str, n_texts: int, dims: int, latency_ms: float, status: str) -> None:
    config.LOGS_DIR.mkdir(parents=True, exist_ok=True)
    rec = {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "call_site": call_site, "kind": kind, "n_texts": n_texts,
        "dims": dims, "latency_ms": round(latency_ms, 1), "status": status,
    }
    with open(config.MODEL_CALLS_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")


def _normalise(m: np.ndarray) -> np.ndarray:
    m = np.asarray(m, dtype=np.float32)
    n = np.linalg.norm(m, axis=1, keepdims=True)
    n[n == 0] = 1.0
    return m / n


def _fake(texts: list[str], dims: int) -> np.ndarray:
    rows = []
    for t in texts:
        seed = int.from_bytes(hashlib.sha256(t.encode("utf-8")).digest()[:8], "little")
        rows.append(np.random.default_rng(seed).standard_normal(dims))
    return _normalise(np.array(rows))


def _call_api(texts: list[str], kind: str, instruction: str | None, dims: int, call_site: str) -> np.ndarray:
    """One HTTP request for one batch. Retries on 429/5xx/network errors."""
    body: dict = {"model": config.EMBED_MODEL, "input": texts}
    if config.API_SENDS_DIMENSIONS:
        body["dimensions"] = dims
    if instruction:
        body["instruction"] = instruction
    headers = {"Authorization": f"Bearer {_api_key()}", "Content-Type": "application/json"}
    if kind == "query" and len(texts) == 1:  # one live user query: fail fast
        retries, read_timeout = config.QUERY_RETRIES, config.QUERY_TIMEOUT_S
    elif kind == "query":                      # batched queries (key ideas, eval): fewer tries, longer wait
        retries, read_timeout = config.QUERY_RETRIES, config.EMBED_TIMEOUT_S
    else:
        retries, read_timeout = config.EMBED_RETRIES, config.EMBED_TIMEOUT_S
    delay = 1.0
    last_err = ""
    attempt = 0
    drop_retries = config.NETWORK_DROP_RETRIES  # extra tries for a dropped connection (DNS/connect), which fails fast
    while attempt < retries:
        t0 = time.perf_counter()
        try:
            r = requests.post(config.EMBED_URL, headers=headers, json=body,
                              timeout=(config.CONNECT_TIMEOUT_S, read_timeout))
            ms = (time.perf_counter() - t0) * 1000
            _log(call_site, kind, len(texts), dims, ms, str(r.status_code))
            if r.status_code == 200:
                data = sorted(r.json()["data"], key=lambda d: d["index"])
                m = np.array([d["embedding"] for d in data], dtype=np.float32)
                if m.shape[1] > dims:  # server ignored `dimensions`: cut locally (re-normalised below)
                    m = m[:, :dims]
                return _normalise(m)
            last_err = f"HTTP {r.status_code}: {r.text[:200]}"
            if r.status_code not in (408, 429) and r.status_code < 500:
                break  # client error: retrying won't help
        except requests.RequestException as e:
            _log(call_site, kind, len(texts), dims, (time.perf_counter() - t0) * 1000, type(e).__name__)
            last_err = f"{type(e).__name__}: {str(e)[:160]}"
            dropped = isinstance(e, requests.ConnectionError) and not isinstance(e, requests.ReadTimeout)
            if dropped and drop_retries > 0 and attempt == retries - 1:
                drop_retries -= 1
                attempt -= 1  # a brief network drop: one more try after a short wait
        attempt += 1
        if attempt < retries:
            time.sleep(delay)
            delay *= 2
    global last_api_error
    last_api_error = f"{time.strftime('%H:%M:%S')} {call_site} n={len(texts)}: {last_err}"
    print(f"[embed] API failed: {last_api_error}", flush=True)  # visible in the hosting logs
    raise EmbedError(f"Embedding API failed: {last_err}")


last_api_error = ""   # last failure (status code / exception type), shown only with ?debug=1; never contains the key
_api_down_until = 0.0  # circuit breaker for the APP's queries (call_site "app*"): after a failure, skip the API
                       # for API_COOLDOWN_S. Scripts (eval, prewarm, build) never use it: they retry instead.


def api_recently_down() -> bool:
    return time.time() < _api_down_until


def embed(texts: list[str], kind: str, call_site: str = "unknown",
          instruction: str | None = "default", dims: int | None = None) -> np.ndarray:
    """Return an (n, dims) L2-normalised float32 matrix, in the order of `texts`.

    kind: "query" (gets the query instruction) or "document" (no instruction).
    instruction: "default" = config.QUERY_INSTRUCTION for queries, None for documents.
    """
    if kind not in ("query", "document"):
        raise ValueError("kind must be 'query' or 'document'")
    dims = dims or config.EMBED_DIM
    if instruction == "default":
        instruction = config.QUERY_INSTRUCTION if kind == "query" else None
    if kind == "document":
        instruction = None
    if not texts:
        return np.zeros((0, dims), dtype=np.float32)

    if config.FAKE_EMBED:
        return _fake(texts, dims)

    keys = [cache.make_key(kind, instruction, dims, t) for t in texts]
    found = cache.get_many(keys)
    missing = list(dict.fromkeys(t for t, k in zip(texts, keys) if k not in found))
    if missing:
        if config.OFFLINE:
            raise NotCached(f"{len(missing)} text(s) not in cache (OFFLINE mode).")
        breaker = kind == "query" and call_site.startswith("app")
        if breaker and api_recently_down():
            raise NotCached(f"{len(missing)} text(s) not in cache (API unreachable, cooling down).")
        new: dict[str, np.ndarray] = {}
        for i in range(0, len(missing), config.EMBED_BATCH_SIZE):
            batch = missing[i:i + config.EMBED_BATCH_SIZE]
            try:
                vecs = _call_api(batch, kind, instruction, dims, call_site)
            except EmbedError:
                if breaker and len(texts) == 1:  # only a failed plain search trips it, not a big key-signs batch
                    global _api_down_until
                    _api_down_until = time.time() + config.API_COOLDOWN_S
                raise
            for t, v in zip(batch, vecs):
                new[cache.make_key(kind, instruction, dims, t)] = v
        cache.put_many(new)
        found.update(new)
    return np.stack([found[k] for k in keys])
