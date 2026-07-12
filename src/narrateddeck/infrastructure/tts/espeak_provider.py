"""eSpeak NG provider — fully local, CPU-only, instant.

Quality tier 'draft': robotic but dependable. Bundled via the espeakng-loader
wheel so it works with zero downloads; used for instant script previews and as
the last-resort fallback. Clearly labeled in the UI; never sold as natural."""
from __future__ import annotations

import ctypes
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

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

_CAPS = TtsCapabilities(
    provider_name="espeak-ng", provider_version="1.52", model_version="bundled",
    languages=("en", "de", "fr", "es", "it", "pt", "hi", "ta", "zh", "ja"),
    supports_cloning=False, supports_expressiveness=False, supports_speed=True,
    supports_pitch=True, requires_gpu=False, cpu_supported=True,
    license="GPL-3.0 (dynamically loaded shared library)", model_download_mb=0,
    quality_tier="draft")

_VOICES = [
    Voice("espeak-ng:en-us", "Draft voice (US English)", "espeak-ng", "en"),
    Voice("espeak-ng:en-gb", "Draft voice (UK English)", "espeak-ng", "en"),
]


class EspeakNgProvider:
    def __init__(self) -> None:
        import ctypes as _ct
        self._lib: _ct.CDLL | None = None
        self._rate = 22050
        self._callback_ref: object | None = None
        self._buffer: list[bytes] = []
        # espeak-ng's DLL must always be driven from the SAME thread on
        # Windows; a single-thread executor guarantees init + synth affinity.
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="espeak")

    def get_capabilities(self) -> TtsCapabilities:
        return _CAPS

    def list_voices(self) -> list[Voice]:
        return list(_VOICES)

    def prepare_voice(self, request: VoicePreparationRequest) -> VoiceProfile:
        raise NarratedDeckError(ErrorCode.TTS_PROVIDER_UNAVAILABLE,
                                "The draft voice cannot clone voices.",
                                "Choose Chatterbox or OpenVoice for My Voice.")

    def health_check(self) -> ProviderHealth:
        try:
            self._executor.submit(self._ensure_loaded).result(timeout=30)
            return ProviderHealth(HealthState.READY, "bundled library loaded")
        except Exception as exc:                                  # noqa: BLE001
            return ProviderHealth(HealthState.PACKAGE_NOT_INSTALLED, str(exc))

    def _ensure_loaded(self) -> None:
        if self._lib is not None:
            return
        import espeakng_loader
        lib = ctypes.cdll.LoadLibrary(espeakng_loader.get_library_path())
        self._rate = lib.espeak_Initialize(2, 0, espeakng_loader.get_data_path().encode(), 0)
        callback_type = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.POINTER(ctypes.c_short),
                                         ctypes.c_int, ctypes.c_void_p)

        def _cb(wav, numsamples, _events):
            if numsamples > 0:
                self._buffer.append(ctypes.string_at(wav, numsamples * 2))
            return 0

        self._callback_ref = callback_type(_cb)
        lib.espeak_SetSynthCallback(self._callback_ref)
        self._lib = lib

    def synthesize(self, request: SynthesisRequest) -> SynthesisResult:
        return self._executor.submit(self._synthesize_on_owner_thread, request).result(timeout=600)

    def _synthesize_on_owner_thread(self, request: SynthesisRequest) -> SynthesisResult:
        self._ensure_loaded()
        lib = self._lib
        assert lib is not None
        variant = request.voice.voice_id.split(":", 1)[-1]
        lib.espeak_SetVoiceByName(variant.encode())
        lib.espeak_SetParameter(1, int(175 * request.settings.speed), 0)   # espeakRATE
        if request.settings.pitch is not None:
            lib.espeak_SetParameter(3, int(50 * request.settings.pitch), 0)  # espeakPITCH
        silence = lambda ms: b"\x00\x00" * int(self._rate * ms / 1000)     # noqa: E731
        pcm = b""
        for text, pause_ms in request.text_chunks:
            data = text.encode()
            self._buffer.clear()
            lib.espeak_Synth(data, len(data) + 1, 0, 0, 0, 0x01, None, None)
            pcm += b"".join(self._buffer) + silence(pause_ms)
        out = Path(request.output_wav)
        out.parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(out), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(self._rate)
            w.writeframes(pcm)
        return SynthesisResult(str(out), len(pcm) / 2 / self._rate, None,
                               "espeak-ng", "bundled")
