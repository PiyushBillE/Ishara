"""SQLite vector cache: sha256(kind + instruction + dims + text) -> vector (float32; anchor vectors float16)."""
import hashlib
import sqlite3
import threading

import numpy as np

from ishara import config

_lock = threading.Lock()


def make_key(kind: str, instruction: str | None, dims: int, text: str) -> str:
    raw = f"{kind}\x1f{instruction or ''}\x1f{dims}\x1f{text}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _connect() -> sqlite3.Connection:
    config.CACHE_DIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(config.EMB_CACHE_DB, check_same_thread=False)
    con.execute("CREATE TABLE IF NOT EXISTS emb (key TEXT PRIMARY KEY, dims INTEGER, vec BLOB)")
    return con


def get_many(keys: list[str]) -> dict[str, np.ndarray]:
    if not keys:
        return {}
    out: dict[str, np.ndarray] = {}
    with _lock:
        con = _connect()
        try:
            uniq = list(dict.fromkeys(keys))
            for i in range(0, len(uniq), 500):
                chunk = uniq[i:i + 500]
                q = "SELECT key, dims, vec FROM emb WHERE key IN (%s)" % ",".join("?" * len(chunk))
                for k, d, blob in con.execute(q, chunk):
                    # Anchor (document) vectors are stored as float16, as in vectors.npz, to keep the file small.
                    dt = np.float16 if len(blob) == 2 * d else np.float32
                    out[k] = np.frombuffer(blob, dtype=dt).astype(np.float32)
        finally:
            con.close()
    return out


def put_many(items: dict[str, np.ndarray]) -> None:
    if not items:
        return
    with _lock:
        con = _connect()
        try:
            con.executemany(
                "INSERT OR REPLACE INTO emb (key, dims, vec) VALUES (?, ?, ?)",
                [(k, int(v.shape[0]), np.asarray(v, dtype=np.float32).tobytes()) for k, v in items.items()],
            )
            con.commit()
        finally:
            con.close()


def count() -> int:
    with _lock:
        con = _connect()
        try:
            return con.execute("SELECT COUNT(*) FROM emb").fetchone()[0]
        finally:
            con.close()
