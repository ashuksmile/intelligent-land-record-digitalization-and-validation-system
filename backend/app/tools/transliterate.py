from __future__ import annotations

import re

from indic_transliteration import sanscript
from indic_transliteration.sanscript import transliterate
from rapidfuzz import fuzz

_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_GURMUKHI_RE = re.compile(r"[\u0A00-\u0A7F]")


def _normalize_phonetic(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    # Common Indic-to-English transliteration equivalences
    cleaned = cleaned.replace("aa", "a").replace("ee", "i").replace("oo", "u")
    cleaned = cleaned.replace("sh", "s").replace("ph", "f").replace("v", "w")
    return cleaned


def transliterate_to_latin(text: str) -> str:
    """Transliterate Devanagari or Gurmukhi text deterministically to normalized Latin."""
    stripped = text.strip()
    if not stripped:
        return ""
    if _DEVANAGARI_RE.search(stripped):
        raw_latin = transliterate(stripped, sanscript.DEVANAGARI, sanscript.ITRANS)
        return " ".join(w.capitalize() for w in re.sub(r"[~^.]", "", raw_latin).split())
    if _GURMUKHI_RE.search(stripped):
        raw_latin = transliterate(stripped, sanscript.GURMUKHI, sanscript.ITRANS)
        return " ".join(w.capitalize() for w in re.sub(r"[~^.]", "", raw_latin).split())
    return " ".join(stripped.split())


def fuzzy_name_match(
    name_a: str,
    name_b: str,
    threshold: float = 85.0,
) -> tuple[bool, float]:
    """Compare two names across scripts using transliteration and RapidFuzz."""
    lat_a = _normalize_phonetic(transliterate_to_latin(name_a))
    lat_b = _normalize_phonetic(transliterate_to_latin(name_b))
    if not lat_a or not lat_b:
        return False, 0.0
    score = max(
        float(fuzz.token_sort_ratio(lat_a, lat_b)),
        float(fuzz.ratio(lat_a, lat_b)),
    )
    return score >= threshold, round(score, 2)
