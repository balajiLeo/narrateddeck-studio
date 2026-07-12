"""Provider registry with health-aware selection and fallback chain."""
from __future__ import annotations

from dataclasses import dataclass

from .base import HealthState, ProviderHealth, TtsCapabilities, TtsProvider, Voice
from .chatterbox_provider import ChatterboxProvider
from .cloud import AzureSpeechProvider
from .espeak_provider import EspeakNgProvider
from .kokoro_provider import KokoroProvider
from .openvoice_provider import OpenVoiceProvider
from .sapi_provider import WindowsSapiProvider

CLONING_FALLBACK_ORDER = ("chatterbox", "openvoice")
BUILTIN_FALLBACK_ORDER = ("kokoro", "windows-sapi", "espeak-ng")


@dataclass
class ProviderStatus:
    capabilities: TtsCapabilities
    health: ProviderHealth


class TtsRegistry:
    def __init__(self) -> None:
        self._providers: dict[str, TtsProvider] = {
            "chatterbox": ChatterboxProvider(),
            "openvoice": OpenVoiceProvider(),
            "kokoro": KokoroProvider(),
            "windows-sapi": WindowsSapiProvider(),
            "espeak-ng": EspeakNgProvider(),
            "azure-speech": AzureSpeechProvider(),
        }
        self._active: str | None = None

    def get(self, name: str) -> TtsProvider:
        return self._providers[name]

    def statuses(self) -> dict[str, ProviderStatus]:
        return {name: ProviderStatus(p.get_capabilities(), p.health_check())
                for name, p in self._providers.items()}

    def all_voices(self) -> list[Voice]:
        voices: list[Voice] = []
        for _name, provider in self._providers.items():
            if provider.health_check().state == HealthState.READY:
                voices.extend(provider.list_voices())
        return voices

    def activate(self, name: str) -> TtsProvider:
        """Only one heavyweight model resident at a time; unload on switch."""
        if self._active and self._active != name:
            previous = self._providers[self._active]
            unload = getattr(previous, "unload", None)
            if callable(unload):
                unload()
        self._active = name
        return self._providers[name]

    def resolve_for_voice(self, voice_id: str) -> str:
        return voice_id.split(":", 1)[0]

    def fallback_chain(self, primary: str, cloning: bool) -> list[str]:
        order = CLONING_FALLBACK_ORDER if cloning else BUILTIN_FALLBACK_ORDER
        chain = [primary] + [n for n in order if n != primary]
        if not cloning and "espeak-ng" not in chain:
            chain.append("espeak-ng")
        return chain
