"""Writer-facing request/result types shared by both writer implementations."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class TimingMode(str, Enum):
    PRESENTER = "presenter"       # autoplay, manual advance
    SELF_RUNNING = "self_running"  # autoplay + auto-advance after narration


@dataclass(frozen=True)
class SlideNarration:
    slide_number: int
    audio_path: str
    duration_s: float
    replace_existing: bool = False
    auto_advance: bool | None = None   # per-slide override; None = mode default


@dataclass
class EmbedResult:
    output_path: str
    narrated_slides: list[int] = field(default_factory=list)
    replaced_slides: list[int] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
