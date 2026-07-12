"""Kokoro provider — fast built-in CPU voices (82M params, Apache-2.0)."""
from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

from ...config import settings
from ...domain.voices.models import VoiceProfile
from ...errors import ErrorCode, NarratedDeckError
from .base import (
    HealthState,
    ProviderHealth,
    SynthesisRequest,
    SynthesisResult,
    TtsCapabilities,
    Voice,
    VoicePreparationRequest,
)

PINNED_PACKAGE = "kokoro==0.9.4"

_CAPS = TtsCapabilities(
    provider_name="kokoro", provider_version="0.9.4", model_version="v1.0",
    languages=("en", "es", "fr", "hi", "it", "pt", "ja", "zh"),
    supports_cloning=False, supports_expressiveness=False, supports_speed=True,
    supports_pitch=False, requires_gpu=False, cpu_supported=True,
    license="Apache-2.0", model_download_mb=330, quality_tier="standard")

_BUILTIN = [
    Voice("kokoro:af_heart", "Heart (female, US)", "kokoro", "en"),
    Voice("kokoro:af_bella", "Bella (female, US)", "kokoro", "en"),
    Voice("kokoro:am_michael", "Michael (male, US)", "kokoro", "en"),
    Voice("kokoro:bm_george", "George (male, UK)", "kokoro", "en"),
]


class KokoroProvider:
    def __init__(self) -> None:
        self._pipeline = None

    def get_capabilities(self) -> TtsCapabilities:
        return _CAPS

    def list_voices(self) -> list[Voice]:
        return list(_BUILTIN)

    def prepare_voice(self, request: VoicePreparationRequest) -> VoiceProfile:
        raise NarratedDeckError(ErrorCode.TTS_PROVIDER_UNAVAILABLE,
                                "Kokoro voices cannot clone your voice.",
                                "Choose Chatterbox or OpenVoice for My Voice.")

    def health_check(self) -> ProviderHealth:
        try:
            import kokoro  # noqa: F401
        except ImportError:
            return ProviderHealth(HealthState.PACKAGE_NOT_INSTALLED,
                                  f"Install with: pip install {PINNED_PACKAGE}")
        model_dir = settings.models_dir / "kokoro"
        if not model_dir.exists() or not any(model_dir.iterdir()):
            return ProviderHealth(HealthState.MODEL_NOT_INSTALLED,
                                  "Voice model not downloaded yet; run first-run setup.")
        return ProviderHealth(HealthState.READY, "model cached")

    def unload(self) -> None:
        self._pipeline = None

    def _ensure(self):
        if self._pipeline is None:
            try:
                from kokoro import KPipeline
            except ImportError as exc:
                raise NarratedDeckError(ErrorCode.TTS_PROVIDER_UNAVAILABLE,
                                        "The built-in Kokoro voices are not installed.",
                                        "Open System Check and install the built-in voices.") from exc
            self._pipeline = KPipeline(lang_code="a")
        return self._pipeline

    def synthesize(self, request: SynthesisRequest) -> SynthesisResult:
        pipeline = self._ensure()
        voice = request.voice.voice_id.split(":", 1)[-1]
        sr = 24000
        pieces: list[np.ndarray] = []
        for text, pause_ms in request.text_chunks:
            for _gs, _ps, audio in pipeline(text, voice=voice, speed=request.settings.speed):
                pieces.append(np.asarray(audio, dtype=np.float32))
            pieces.append(np.zeros(int(sr * pause_ms / 1000), dtype=np.float32))
        full = np.concatenate(pieces) if pieces else np.zeros(1, dtype=np.float32)
        out = Path(request.output_wav)
        out.parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(out), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes((np.clip(full, -1, 1) * 32767).astype(np.int16).tobytes())
        return SynthesisResult(str(out), len(full) / sr, request.settings.seed,
                               "kokoro", _CAPS.model_version)
