"""OpenVoice V2 provider — fallback voice cloner via tone-color conversion."""
from __future__ import annotations

import uuid
from pathlib import Path

from ...config import settings
from ...domain.voices.models import ReferenceClip, VoiceProfile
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

PINNED_PACKAGE = "myshell-openvoice==2.0.0"

_CAPS = TtsCapabilities(
    provider_name="openvoice", provider_version="2.0.0", model_version="v2",
    languages=("en", "es", "fr", "zh", "ja", "ko"),
    supports_cloning=True, supports_expressiveness=True, supports_speed=True,
    supports_pitch=False, requires_gpu=False, cpu_supported=True,
    license="MIT", model_download_mb=1200, quality_tier="standard")


class OpenVoiceProvider:
    def __init__(self, device: str | None = None) -> None:
        self._device = device
        self._converter = None
        self._base_tts = None

    def get_capabilities(self) -> TtsCapabilities:
        return _CAPS

    def list_voices(self) -> list[Voice]:
        return [Voice("openvoice:base-en", "OpenVoice narrator", "openvoice", "en",
                      description="Style-transfer cloning; good CPU fallback.")]

    def health_check(self) -> ProviderHealth:
        try:
            import openvoice  # noqa: F401
        except ImportError:
            return ProviderHealth(HealthState.PACKAGE_NOT_INSTALLED,
                                  f"Install with: pip install {PINNED_PACKAGE}")
        model_dir = settings.models_dir / "openvoice"
        if not model_dir.exists() or not any(model_dir.iterdir()):
            return ProviderHealth(HealthState.MODEL_NOT_INSTALLED,
                                  "Checkpoints not downloaded yet; run first-run setup.")
        return ProviderHealth(HealthState.READY, "checkpoints cached")

    def prepare_voice(self, request: VoicePreparationRequest) -> VoiceProfile:
        if not request.reference_wavs:
            raise NarratedDeckError(ErrorCode.REFERENCE_AUDIO_TOO_SHORT,
                                    "No reference audio was provided for the voice profile.",
                                    "Select at least one clean recording segment.")
        clips = [ReferenceClip(path=p, duration_s=0, snr_db=0, clipping_ratio=0,
                               silence_ratio=0, score=0) for p in request.reference_wavs]
        return VoiceProfile(voice_id=f"openvoice:cloned:{uuid.uuid4().hex[:8]}",
                            name=request.name, provider="openvoice",
                            reference_clips=clips, language=request.language)

    def unload(self) -> None:
        self._converter = None
        self._base_tts = None

    def _ensure(self):
        if self._converter is None:
            try:
                import torch
                from melo.api import TTS as MeloTTS
                from openvoice import se_extractor  # noqa: F401
                from openvoice.api import ToneColorConverter
            except ImportError as exc:
                raise NarratedDeckError(ErrorCode.TTS_PROVIDER_UNAVAILABLE,
                                        "The OpenVoice engine is not installed.",
                                        "Open System Check and install the fallback cloning engine.") from exc
            device = self._device or ("cuda" if torch.cuda.is_available() else "cpu")
            ckpt = settings.models_dir / "openvoice" / "converter"
            self._converter = ToneColorConverter(str(ckpt / "config.json"), device=device)
            self._converter.load_ckpt(str(ckpt / "checkpoint.pth"))
            self._base_tts = MeloTTS(language="EN", device=device)
        return self._converter, self._base_tts

    def synthesize(self, request: SynthesisRequest) -> SynthesisResult:
        converter, base = self._ensure()
        from openvoice import se_extractor

        out = Path(request.output_wav)
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp_base = out.with_suffix(".base.wav")
        speaker_id = list(base.hps.data.spk2id.values())[0]
        text = " ".join(t for t, _ in request.text_chunks)
        base.tts_to_file(text, speaker_id, str(tmp_base), speed=request.settings.speed)

        if request.reference_wavs:
            target_se, _ = se_extractor.get_se(request.reference_wavs[0], converter, vad=True)
            source_se, _ = se_extractor.get_se(str(tmp_base), converter, vad=True)
            converter.convert(audio_src_path=str(tmp_base), src_se=source_se,
                              tgt_se=target_se, output_path=str(out))
            tmp_base.unlink(missing_ok=True)
        else:
            tmp_base.replace(out)
        from ..audio.ffmpeg import duration_seconds
        return SynthesisResult(str(out), duration_seconds(out), request.settings.seed,
                               "openvoice", _CAPS.model_version)
