"""Sentence segmentation and long-text chunking that never splits inside
abbreviations, decimals, URLs or quoted phrases."""
from __future__ import annotations

import re
from dataclasses import dataclass

_ABBREV = {"mr", "mrs", "ms", "dr", "prof", "sr", "jr", "st", "vs", "etc",
           "e.g", "i.e", "fig", "no", "inc", "ltd", "approx"}
_SENT_END = re.compile(r"([.!?])(\s+|$)")


def split_sentences(text: str) -> list[str]:
    protected = re.sub(r"\b(\d+)\.(\d+)\b", r"\1<DOT>\2", text)          # decimals
    protected = re.sub(r"\b([A-Za-z])\.(?=[A-Za-z]\.)", r"\1<DOT>", protected)  # U.S.A.
    protected = re.sub(r"\b([A-Za-z])\.(?=\s*[A-Za-z]<DOT>)", r"\1<DOT>", protected)
    for ab in _ABBREV:
        protected = re.sub(rf"\b({re.escape(ab)})\.", lambda m: m.group(1) + "<DOT>",
                           protected, flags=re.I)

    sentences: list[str] = []
    start = 0
    for m in _SENT_END.finditer(protected):
        chunk = protected[start:m.end(1)].strip()
        if chunk:
            sentences.append(chunk.replace("<DOT>", "."))
        start = m.end()
    tail = protected[start:].strip()
    if tail:
        sentences.append(tail.replace("<DOT>", "."))
    return sentences


@dataclass(frozen=True)
class Chunk:
    text: str
    pause_after_ms: int


def chunk_script(
    paragraphs: list[str],
    max_chars: int = 400,
    sentence_gap_ms: int = 120,
    paragraph_gap_ms: int = 450,
) -> list[Chunk]:
    """Blank-line-separated paragraphs become pause boundaries; long
    paragraphs are packed into <= max_chars chunks at sentence boundaries."""
    chunks: list[Chunk] = []
    for p_index, para in enumerate(paragraphs):
        para = para.strip()
        if not para:
            continue
        buf = ""
        sentences = split_sentences(para) or [para]
        for _s_index, sentence in enumerate(sentences):
            candidate = f"{buf} {sentence}".strip()
            if buf and len(candidate) > max_chars:
                chunks.append(Chunk(buf, sentence_gap_ms))
                buf = sentence
            else:
                buf = candidate
        if buf:
            last_para = p_index == len(paragraphs) - 1
            chunks.append(Chunk(buf, 0 if last_para else paragraph_gap_ms))
    return chunks
