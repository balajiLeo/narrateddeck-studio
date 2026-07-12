"""Presentation-domain value objects."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class SlideNarrationStatus(str, Enum):
    READY = "ready"
    MISSING_SCRIPT = "missing_script"
    PLACEHOLDER_SCRIPT = "placeholder_script"
    GENERATING = "generating"
    GENERATED = "generated"
    NEEDS_REVIEW = "needs_review"
    APPROVED = "approved"
    FAILED = "failed"


@dataclass(frozen=True)
class ExistingAudio:
    media_path: str          # part name inside the package, e.g. ppt/media/media1.m4a
    relationship_id: str
    size_bytes: int
    extension: str


@dataclass
class SlideInfo:
    number: int              # 1-based position in slide order
    part_name: str           # ppt/slides/slideN.xml
    slide_id: int            # p:sldId id from presentation.xml (stable identity)
    title: str = ""
    notes_text: str = ""
    notes_paragraphs: list[str] = field(default_factory=list)
    hidden: bool = False
    has_animations: bool = False
    has_transition_timing: bool = False
    transition_adv_ms: int | None = None
    existing_audio: list[ExistingAudio] = field(default_factory=list)
    status: SlideNarrationStatus = SlideNarrationStatus.MISSING_SCRIPT


@dataclass
class DeckInfo:
    path: str
    fingerprint: str         # sha256 of file bytes
    slide_count: int
    notes_count: int
    existing_audio_count: int
    slides: list[SlideInfo] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
