"""Narration generation for one slide: prepare script -> synthesize (with
provider fallback) -> post-process -> optional STT verification -> cache."""
from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass
from pathlib import Path

from ...config import settings
from ...domain.narration.models import PRESETS, NarrationSettings
from ...domain.narration.pipeline import prepare_script
from ...domain.narration.pronunciation import PronunciationDictionary
from ...errors import ErrorCode, NarratedDeckError
from ...infrastructure.audio.pipeline import ProcessedAudio, postprocess_narration
from ...infrastructure.tts.base import SynthesisRequest, Voice
from ...infrastructure.tts.registry import TtsRegistry
from ...infrastructure.tts.verification import verify_narration

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class SlideAudio:
    audio: ProcessedAudio
    provider: str
    seed: int | None
    cache_hit: bool
    verification_similarity: float | None
    warnings: tuple[str, ...]


def generation_hash(script: str, voice_id: str, s: NarrationSettings) -> str:
    payload = json.dumps({"script": script, "voice": voice_id, "settings": vars(s)},
                         sort_keys=True, default=str)
    return hashlib.sha256(payload.encode()).hexdigest()[:20]


class NarrationService:
    def __init__(self, registry: TtsRegistry | None = None) -> None:
        self.registry = registry or TtsRegistry()
        settings.ensure_dirs()

    def resolve_settings(self, preset: str | None, overrides: dict | None) -> NarrationSettings:
        base = PRESETS.get(preset or "natural", PRESETS["natural"])
        if overrides:
            valid = {k: v for k, v in overrides.items() if hasattr(base, k)}
            base = NarrationSettings(**{**vars(base), **valid})
        return base

    def generate_slide(self, project_dir: Path, slide_number: int, script: str,
                       voice: Voice, narration_settings: NarrationSettings,
                       dictionary: PronunciationDictionary | None = None,
                       reference_wavs: tuple[str, ...] = (),
                       verify: bool = False) -> SlideAudio:
        prepared = prepare_script(script, dictionary, narration_settings, slide_number)
        if prepared.missing:
            raise NarratedDeckError(ErrorCode.NO_NARRATION_SCRIPT,
                                    "No narration text was found in this slide's notes.",
                                    "Add narration text, or mark the slide as silent.",
                                    slide_number=slide_number)
        if prepared.placeholder:
            raise NarratedDeckError(ErrorCode.PLACEHOLDER_SCRIPT,
                                    "This slide's notes contain only placeholder text.",
                                    "Replace the placeholder with real narration text.",
                                    slide_number=slide_number)

        ghash = generation_hash(prepared.normalized, voice.voice_id, narration_settings)
        cache_dir = project_dir / "audio" / f"slide{slide_number:03d}"
        stem = cache_dir / ghash
        meta = stem.with_suffix(".json")
        if meta.exists() and stem.with_suffix(".m4a").exists():
            data = json.loads(meta.read_text())
            return SlideAudio(ProcessedAudio(**data["audio"]), data["provider"],
                              data.get("seed"), True, data.get("similarity"),
                              tuple(data.get("warnings", [])))

        primary = self.registry.resolve_for_voice(voice.voice_id)
        chain = self.registry.fallback_chain(primary, cloning=bool(reference_wavs))
        chunks = tuple((c.text, c.pause_after_ms) for c in prepared.chunks)
        last_error: NarratedDeckError | None = None
        for provider_name in chain:
            provider = self.registry.activate(provider_name)
            request = SynthesisRequest(chunks, voice, narration_settings,
                                       reference_wavs, str(stem) + ".raw.wav")
            try:
                result = provider.synthesize(request)
            except NarratedDeckError as exc:
                last_error = exc
                log.warning("provider %s failed on slide %s: %s",
                            provider_name, slide_number, exc.code.value,
                            extra={"slide_number": slide_number, "provider": provider_name,
                                   "code": exc.code.value, "diagnostic_id": exc.diagnostic_id})
                if provider_name != chain[-1]:
                    continue
                raise
            break
        else:
            raise last_error or NarratedDeckError(ErrorCode.TTS_GENERATION_FAILED,
                                                  "No voice engine could generate this slide.",
                                                  "Open System Check to review engine status.",
                                                  slide_number=slide_number, retryable=True)

        # Engines with no native speed control get post-processing time-stretch.
        tempo = narration_settings.speed if result.provider == "chatterbox" else 1.0
        processed = postprocess_narration(result.wav_path, stem,
                                          narration_settings.trailing_silence_ms,
                                          narration_settings.volume, tempo)
        Path(result.wav_path).unlink(missing_ok=True)

        warnings = list(processed.warnings)
        similarity = None
        if result.suspect:
            warnings.append(f"Generation flagged for review: {result.suspect_reason}.")
        if verify:
            v = verify_narration(processed.wav_path, prepared.normalized,
                                 settings.stt_similarity_threshold)
            if v.available:
                similarity = v.similarity
                if v.passed is False:
                    warnings.append("Spoken audio may not match the script "
                                    f"(similarity {v.similarity:.0%}); listen before approving.")

        meta.parent.mkdir(parents=True, exist_ok=True)
        meta.write_text(json.dumps({"audio": vars(processed), "provider": result.provider,
                                    "seed": result.seed_used, "similarity": similarity,
                                    "warnings": warnings}, default=list))
        return SlideAudio(processed, result.provider, result.seed_used, False,
                          similarity, tuple(warnings))
