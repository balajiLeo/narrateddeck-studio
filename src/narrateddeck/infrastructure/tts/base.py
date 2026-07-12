"""Provider-neutral TTS contract."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Protocol, runtime_checkable

from ...domain.narration.models import NarrationSettings
from ...domain.voices.models import VoiceProfile


class HealthState(str, Enum):
    READY = "ready"
    MODEL_NOT_INSTALLED = "model_not_installed"
    PACKAGE_NOT_INSTALLED = "package_not_installed"
    GPU_REQUIRED = "gpu_required"
    ERROR = "error"


@dataclass(frozen=True)
class TtsCapabilities:
    provider_name: str
    provider_version: str
    model_version: str
    languages: tuple[str, ...]
    supports_cloning: bool
    supports_expressiveness: bool
    supports_speed: bool
    supports_pitch: bool
    requires_gpu: bool
    cpu_supported: bool
    license: str
    model_download_mb: int
    quality_tier: str          # "draft" | "standard" | "premium"


@dataclass(frozen=True)
class Voice:
    voice_id: str
    name: str
    provider: str
    language: str
    is_cloned: bool = False
    description: str = ""


@dataclass(frozen=True)
class VoicePreparationRequest:
    name: str
    reference_wavs: tuple[str, ...]
    language: str = "en"


@dataclass(frozen=True)
class SynthesisRequest:
    text_chunks: tuple[tuple[str, int], ...]   # (text, pause_after_ms)
    voice: Voice
    settings: NarrationSettings
    reference_wavs: tuple[str, ...] = ()
    output_wav: str = ""


@dataclass(frozen=True)
class SynthesisResult:
    wav_path: str
    duration_s: float
    seed_used: int | None
    provider: str
    model_version: str
    retries: int = 0
    suspect: bool = False
    suspect_reason: str = ""


@dataclass(frozen=True)
class ProviderHealth:
    state: HealthState
    detail: str = ""
    gpu_available: bool = False


@runtime_checkable
class TtsProvider(Protocol):
    def get_capabilities(self) -> TtsCapabilities: ...
    def list_voices(self) -> list[Voice]: ...
    def prepare_voice(self, request: VoicePreparationRequest) -> VoiceProfile: ...
    def synthesize(self, request: SynthesisRequest) -> SynthesisResult: ...
    def health_check(self) -> ProviderHealth: ...


def detect_repetition(text: str, min_period: int = 20, max_period: int = 160) -> bool:
    """Cheap detector for runaway/looped generation: True when a span of at
    least `min_period` characters immediately repeats itself (any period up to
    `max_period`)."""
    compact = " ".join(text.split()).lower()
    n = len(compact)
    for period in range(min_period, min(max_period, n // 2) + 1):
        for i in range(0, n - 2 * period + 1, max(period // 4, 1)):
            if compact[i:i + period] == compact[i + period:i + 2 * period]:
                return True
    return False
