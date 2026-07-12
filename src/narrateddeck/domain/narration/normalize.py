"""Speech-oriented text normalization. Improves pronunciation without
rewriting meaning: numbers, URLs, acronym spacing, symbols. Never sends raw
URLs or code fragments blindly to the engine."""
from __future__ import annotations

import re

_SMALL = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
          "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
          "seventeen", "eighteen", "nineteen"]
_TENS = ["zero", "ten", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]


def number_to_words(n: int) -> str:
    if n < 0:
        return "minus " + number_to_words(-n)
    if n < 20:
        return _SMALL[n]
    if n < 100:
        t, r = divmod(n, 10)
        return _TENS[t] + (f"-{_SMALL[r]}" if r else "")
    if n < 1000:
        h, r = divmod(n, 100)
        return _SMALL[h] + " hundred" + (f" {number_to_words(r)}" if r else "")
    for value, name in ((10**9, "billion"), (10**6, "million"), (10**3, "thousand")):
        if n >= value:
            major, r = divmod(n, value)
            return number_to_words(major) + f" {name}" + (f" {number_to_words(r)}" if r else "")
    return str(n)


_YEAR = re.compile(r"\b(1[6-9]\d\d|20\d\d)\b")
_CURRENCY = re.compile(r"\$([\d,]+(?:\.\d{1,2})?)")
_PERCENT = re.compile(r"(\d+(?:\.\d+)?)\s?%")
_URL = re.compile(r"\bhttps?://[^\s]+|\bwww\.[^\s]+", re.I)
_INT = re.compile(r"\b\d{1,9}\b")


def _year_words(y: int) -> str:
    if 2000 <= y <= 2009:
        return "two thousand" + ("" if y == 2000 else f" {_SMALL[y-2000]}")
    hi, lo = divmod(y, 100)
    tail = "hundred" if lo == 0 else number_to_words(lo) if lo >= 10 else "oh " + _SMALL[lo]
    return f"{number_to_words(hi)} {tail}".replace(" hundred hundred", " hundred")


def _speak_url(match: re.Match[str]) -> str:
    url = match.group(0)
    host = re.sub(r"^https?://(www\.)?", "", url, flags=re.I).split("/")[0]
    spoken = host.replace(".", " dot ").replace("-", " dash ")
    return spoken


def normalize_for_speech(text: str) -> str:
    text = _URL.sub(_speak_url, text)
    text = _CURRENCY.sub(lambda m: number_to_words(int(m.group(1).split(".")[0].replace(",", ""))) + " dollars", text)
    text = _PERCENT.sub(lambda m: f"{m.group(1)} percent", text)
    text = _YEAR.sub(lambda m: _year_words(int(m.group(0))), text)
    text = _INT.sub(lambda m: number_to_words(int(m.group(0))), text)
    text = re.sub(r"&", " and ", text)
    text = re.sub(r"(\w)/(\w)", r"\1 \2", text)          # CI/CD → CI CD (post-dictionary)
    text = re.sub(r"[–—]", ", ", text)          # dashes to pauses
    text = re.sub(r"\s{2,}", " ", text)
    return text.strip()
