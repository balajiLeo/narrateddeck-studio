"""End-to-end script preparation: dictionary -> normalization -> chunking.
Produces a preview the user can inspect before synthesis."""
from __future__ import annotations

from dataclasses import dataclass

from .chunking import Chunk, chunk_script
from .models import NarrationSettings
from .normalize import normalize_for_speech
from .placeholder import is_missing, is_placeholder
from .pronunciation import PronunciationDictionary


@dataclass(frozen=True)
class PreparedScript:
    original: str
    normalized: str
    chunks: list[Chunk]
    missing: bool = False
    placeholder: bool = False


def prepare_script(
    text: str,
    dictionary: PronunciationDictionary | None = None,
    settings: NarrationSettings | None = None,
    slide_number: int | None = None,
) -> PreparedScript:
    settings = settings or NarrationSettings()
    if is_missing(text):
        return PreparedScript(text, "", [], missing=True)
    if is_placeholder(text):
        return PreparedScript(text, "", [], placeholder=True)
    paragraphs = [p.strip() for p in text.split("\n\n")]
    processed: list[str] = []
    for para in paragraphs:
        if not para.strip():
            continue
        p = dictionary.apply(para, slide_number) if dictionary else para
        processed.append(normalize_for_speech(p))
    gap_s = int(settings.sentence_gap_ms * settings.pause_scale)
    gap_p = int(settings.paragraph_gap_ms * settings.pause_scale)
    chunks = chunk_script(processed, sentence_gap_ms=gap_s, paragraph_gap_ms=gap_p)
    return PreparedScript(text, "\n\n".join(processed), chunks)
