"""Rule-based text clean-up (no models): Unicode NFC, trim, collapse spaces, lowercase Latin letters,
strip punctuation at the ends. Indic scripts are left as typed (only NFC)."""
import re
import unicodedata

_SPACES = re.compile(r"\s+")
_EDGE_PUNCT = re.compile(r"^[\s\.,!?;:'\"()\[\]{}।॥-]+|[\s\.,!?;:'\"()\[\]{}।॥-]+$")


def normalize(text: str) -> str:
    t = unicodedata.normalize("NFC", str(text))
    t = _SPACES.sub(" ", t).strip()
    t = _EDGE_PUNCT.sub("", t)
    return "".join(ch.lower() if "A" <= ch <= "Z" else ch for ch in t)
