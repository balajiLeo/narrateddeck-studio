"""Optional speech-to-text verification of generated narration.

Successful model execution is not proof of correct narration; when enabled and
faster-whisper is installed, the final audio is transcribed and compared to
the normalized source text."""
from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher


@dataclass(frozen=True)
class VerificationResult:
    available: bool
    similarity: float | None = None
    passed: bool | None = None
    transcript_preview: str = ""


def _normalize_for_compare(text: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", text.lower()).strip()


def text_similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, _normalize_for_compare(a), _normalize_for_compare(b)).ratio()


def verify_narration(wav_path: str, source_text: str, threshold: float = 0.80) -> VerificationResult:
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        return VerificationResult(available=False)
    model = WhisperModel("base", device="auto", compute_type="int8")
    segments, _info = model.transcribe(wav_path)
    transcript = " ".join(s.text for s in segments)
    similarity = text_similarity(transcript, source_text)
    return VerificationResult(True, round(similarity, 3), similarity >= threshold,
                              transcript[:160])
