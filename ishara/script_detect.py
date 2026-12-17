"""Script detection by Unicode ranges only (no language-ID models).

detect_script(text) -> ISO 15924 code of the dominant script ("Deva", "Latn", "Taml", ...) or "Zyyy" if none.
Hindi vs Marathi cannot be told apart by script (both Devanagari): callers must not claim to.
"""
RANGES = [
    ("Deva", 0x0900, 0x097F), ("Beng", 0x0980, 0x09FF), ("Guru", 0x0A00, 0x0A7F), ("Gujr", 0x0A80, 0x0AFF),
    ("Orya", 0x0B00, 0x0B7F), ("Taml", 0x0B80, 0x0BFF), ("Telu", 0x0C00, 0x0C7F), ("Knda", 0x0C80, 0x0CFF),
    ("Mlym", 0x0D00, 0x0D7F), ("Arab", 0x0600, 0x06FF), ("Olck", 0x1C50, 0x1C7F), ("Mtei", 0xABC0, 0xABFF),
    ("Latn", 0x0041, 0x005A), ("Latn", 0x0061, 0x007A), ("Latn", 0x00C0, 0x024F),
]
NAMES = {"Deva": "Devanagari", "Beng": "Bengali", "Guru": "Gurmukhi", "Gujr": "Gujarati", "Orya": "Odia",
         "Taml": "Tamil", "Telu": "Telugu", "Knda": "Kannada", "Mlym": "Malayalam", "Arab": "Perso-Arabic",
         "Olck": "Ol Chiki", "Mtei": "Meitei Mayek", "Latn": "Latin", "Zyyy": "unknown"}


def char_script(ch: str) -> str | None:
    cp = ord(ch)
    for code, lo, hi in RANGES:
        if lo <= cp <= hi:
            return code
    return None


def script_counts(text: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for ch in str(text):
        s = char_script(ch)
        if s:
            counts[s] = counts.get(s, 0) + 1
    return counts


def detect_script(text: str) -> str:
    counts = script_counts(text)
    return max(counts, key=counts.get) if counts else "Zyyy"
