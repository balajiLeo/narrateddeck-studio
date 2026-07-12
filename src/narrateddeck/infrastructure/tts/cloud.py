"""Optional cloud TTS adapters. Disabled unless the user stores an API key in
the OS credential store; never required for any workflow. No reverse-
engineered endpoints — official SDK/REST APIs only."""
from __future__ import annotations

import wave
from pathlib import Path

from ...domain.voices.models import VoiceProfile
from ...errors import ErrorCode, NarratedDeckError
from ..system import secrets
from .base import (
    HealthState,
    ProviderHealth,
    SynthesisRequest,
    SynthesisResult,
    TtsCapabilities,
    Voice,
    VoicePreparationRequest,
)


class AzureSpeechProvider:
    """Adapter for Azure Cognitive Services Speech (official SDK)."""

    def get_capabilities(self) -> TtsCapabilities:
        return TtsCapabilities("azure-speech", "1.41.1", "neural-2024", ("en", "many"),
                               supports_cloning=False, supports_expressiveness=True,
                               supports_speed=True, supports_pitch=True, requires_gpu=False,
                               cpu_supported=True, license="proprietary (cloud)",
                               model_download_mb=0, quality_tier="premium")

    def list_voices(self) -> list[Voice]:
        return [Voice("azure:en-US-JennyNeural", "Jenny (Azure)", "azure-speech", "en"),
                Voice("azure:en-US-GuyNeural", "Guy (Azure)", "azure-speech", "en")]

    def prepare_voice(self, request: VoicePreparationRequest) -> VoiceProfile:
        raise NarratedDeckError(ErrorCode.TTS_PROVIDER_UNAVAILABLE,
                                "Cloud voice cloning is not offered by this application.",
                                "Use the local Chatterbox engine for My Voice.")

    def health_check(self) -> ProviderHealth:
        if not secrets.get_api_key("azure"):
            return ProviderHealth(HealthState.PACKAGE_NOT_INSTALLED,
                                  "No Azure key configured (optional).")
        try:
            import azure.cognitiveservices.speech  # noqa: F401
            return ProviderHealth(HealthState.READY, "key configured")
        except ImportError:
            return ProviderHealth(HealthState.PACKAGE_NOT_INSTALLED,
                                  "Install with: pip install azure-cognitiveservices-speech==1.41.1")

    def synthesize(self, request: SynthesisRequest) -> SynthesisResult:
        key = secrets.get_api_key("azure")
        region = secrets.get_api_key("azure-region") or "eastus"
        if not key:
            raise NarratedDeckError(ErrorCode.TTS_PROVIDER_UNAVAILABLE,
                                    "Azure Speech is not configured.",
                                    "Add your Azure key in Settings > Cloud voices.")
        import azure.cognitiveservices.speech as speechsdk
        cfg = speechsdk.SpeechConfig(subscription=key, region=region)
        cfg.speech_synthesis_voice_name = request.voice.voice_id.split(":", 1)[-1]
        cfg.set_speech_synthesis_output_format(
            speechsdk.SpeechSynthesisOutputFormat.Riff24Khz16BitMonoPcm)
        out = Path(request.output_wav)
        out.parent.mkdir(parents=True, exist_ok=True)
        synth = speechsdk.SpeechSynthesizer(cfg, speechsdk.audio.AudioOutputConfig(filename=str(out)))
        rate_pct = int((request.settings.speed - 1.0) * 100)
        body = "".join(f"<s>{t}</s><break time='{p}ms'/>" for t, p in request.text_chunks)
        ssml = (f"<speak version='1.0' xml:lang='{request.settings.language}'>"
                f"<voice name='{cfg.speech_synthesis_voice_name}'>"
                f"<prosody rate='{rate_pct:+d}%'>{body}</prosody></voice></speak>")
        result = synth.speak_ssml_async(ssml).get()
        if result.reason != speechsdk.ResultReason.SynthesizingAudioCompleted:
            raise NarratedDeckError(ErrorCode.TTS_GENERATION_FAILED,
                                    "The Azure voice service could not generate this narration.",
                                    "Check your internet connection and Azure key, then retry.",
                                    retryable=True)
        with wave.open(str(out), "rb") as w:
            dur = w.getnframes() / w.getframerate()
        return SynthesisResult(str(out), dur, None, "azure-speech", "neural-2024")
