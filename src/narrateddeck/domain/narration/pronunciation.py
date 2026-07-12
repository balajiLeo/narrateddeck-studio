"""User pronunciation dictionary: global and per-slide overrides.

Entries map a source term to a spoken form, e.g.
    SailPoint IIQ = Sail Point eye eye cue
Longest-match-first, word-boundary aware, case-sensitive when the source term
contains an uppercase letter (so 'IIQ' does not rewrite 'liquid')."""
from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class PronunciationRule:
    source: str
    spoken: str

    def pattern(self) -> re.Pattern[str]:
        escaped = re.escape(self.source)
        flags = 0 if any(c.isupper() for c in self.source) else re.IGNORECASE
        return re.compile(rf"(?<![\w]){escaped}(?![\w])", flags)


@dataclass
class PronunciationDictionary:
    rules: list[PronunciationRule] = field(default_factory=list)
    slide_overrides: dict[int, list[PronunciationRule]] = field(default_factory=dict)

    @classmethod
    def parse(cls, text: str) -> PronunciationDictionary:
        rules = []
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            src, spoken = line.split("=", 1)
            if src.strip():
                rules.append(PronunciationRule(src.strip(), spoken.strip()))
        return cls(rules=rules)

    def apply(self, text: str, slide_number: int | None = None) -> str:
        active = list(self.slide_overrides.get(slide_number or -1, [])) + self.rules
        for rule in sorted(active, key=lambda r: -len(r.source)):
            text = rule.pattern().sub(rule.spoken, text)
        return text
