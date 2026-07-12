"""Detection of placeholder / unusable speaker notes."""
from __future__ import annotations

import re

_PLACEHOLDER_PATTERNS = [
    re.compile(r"^\s*slide\s*\d+\s*$", re.I),
    re.compile(r"^\s*(add|insert|enter|write)\s+(your\s+)?(narration|notes?|script)\s*(here)?\s*[.!]?\s*$", re.I),
    re.compile(r"^\s*(tbd|todo|t\.b\.d\.|xxx+|n/?a|placeholder|coming soon|\.{3,})\s*$", re.I),
    re.compile(r"^\s*(speaker\s+)?notes?\s*(go(es)?\s+here)?\s*$", re.I),
    re.compile(r"^\s*lorem ipsum", re.I),
]

MIN_USABLE_CHARS = 3


def is_placeholder(text: str) -> bool:
    stripped = text.strip()
    if len(stripped) < MIN_USABLE_CHARS:
        return False  # 'empty' is handled separately as missing
    lines = [ln for ln in stripped.splitlines() if ln.strip()]
    return all(any(p.match(ln) for p in _PLACEHOLDER_PATTERNS) for ln in lines)


def is_missing(text: str) -> bool:
    return len(text.strip()) < MIN_USABLE_CHARS
