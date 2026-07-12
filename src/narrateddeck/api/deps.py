"""Shared singletons (composition root helpers)."""
from __future__ import annotations

from functools import lru_cache

from ..application.services.export_service import ExportService
from ..application.services.narration_service import NarrationService
from ..application.services.voice_service import VoiceService
from ..infrastructure.persistence.repository import ProjectRepository
from ..infrastructure.tts.registry import TtsRegistry
from ..workers.generation_worker import GenerationWorker


@lru_cache(maxsize=1)
def get_registry() -> TtsRegistry:
    return TtsRegistry()


@lru_cache(maxsize=1)
def get_repo() -> ProjectRepository:
    return ProjectRepository()


@lru_cache(maxsize=1)
def get_narration_service() -> NarrationService:
    return NarrationService(get_registry())


@lru_cache(maxsize=1)
def get_voice_service() -> VoiceService:
    return VoiceService()


@lru_cache(maxsize=1)
def get_export_service() -> ExportService:
    return ExportService(get_repo())


@lru_cache(maxsize=1)
def get_worker() -> GenerationWorker:
    return GenerationWorker(get_narration_service(), get_repo())
