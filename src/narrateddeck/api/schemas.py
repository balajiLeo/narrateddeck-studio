"""API request/response schemas."""
from __future__ import annotations

from pydantic import BaseModel, Field


class SlideOut(BaseModel):
    slide_number: int
    slide_id: int
    status: str
    script: str
    edited: bool
    duration_s: float | None = None
    approved: bool = False
    has_existing_audio: bool = False
    warnings: list[str] = []
    last_error: dict | None = None


class ProjectOut(BaseModel):
    project_id: str
    name: str
    source_path: str
    voice_id: str | None
    slide_count: int
    slides: list[SlideOut] = []


class ImportRequest(BaseModel):
    path: str
    name: str | None = None


class ScriptUpdate(BaseModel):
    script: str | None = None      # None = reset to original notes


class VoiceSelect(BaseModel):
    voice_id: str
    settings: dict = Field(default_factory=dict)


class GenerateRequest(BaseModel):
    slide_numbers: list[int] = []
    preset: str = "natural"
    overrides: dict = Field(default_factory=dict)
    per_slide: dict[int, dict] = Field(default_factory=dict)
    dictionary: str = ""
    verify: bool = False


class ExportRequest(BaseModel):
    out_dir: str
    mode: str = "presenter"        # presenter|self_running|audio_only|bundle|mp4
    existing_audio_policy: str = "replace"    # keep|replace|skip
    padding_ms: int | None = None


class VoiceProfileCreate(BaseModel):
    name: str = "My Voice"
    provider: str = "chatterbox"
    segment_ids: list[str]
    confirmed_own_voice: bool
    authorized_profile_creation: bool


class NormalizePreview(BaseModel):
    text: str
    dictionary: str = ""
    slide_number: int | None = None
