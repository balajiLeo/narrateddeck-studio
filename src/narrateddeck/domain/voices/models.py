"""Voice profiles. A profile is only created after explicit user consent."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class ReferenceClip:
    path: str
    duration_s: float
    snr_db: float
    clipping_ratio: float
    silence_ratio: float
    score: float
    included: bool = True
    source: str = ""            # e.g. "slide 3 narration"


@dataclass
class VoiceConsent:
    confirmed_own_voice: bool
    authorized_profile_creation: bool
    confirmed_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


@dataclass
class VoiceProfile:
    voice_id: str
    name: str
    provider: str               # provider that can synthesize with it
    reference_clips: list[ReferenceClip] = field(default_factory=list)
    consent: VoiceConsent | None = None
    language: str = "en"
    builtin: bool = False
