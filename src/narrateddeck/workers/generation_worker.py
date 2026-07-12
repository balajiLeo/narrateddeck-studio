"""Queued generation worker.

One background thread processes slides sequentially (TTS models are not
concurrency-safe on one GPU). Supports pause, resume, cancel and per-slide
retry; a failing slide never stops the rest of the queue."""
from __future__ import annotations

import logging
import threading
import uuid
from dataclasses import dataclass, field
from enum import Enum

from ..application.services.narration_service import NarrationService
from ..domain.narration.pronunciation import PronunciationDictionary
from ..errors import NarratedDeckError
from ..infrastructure.persistence.repository import ProjectRepository
from ..infrastructure.tts.base import Voice

log = logging.getLogger(__name__)


class JobState(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    PAUSED = "paused"
    CANCELLED = "cancelled"
    COMPLETED = "completed"
    COMPLETED_WITH_ERRORS = "completed_with_errors"


@dataclass
class SlideProgress:
    slide_number: int
    status: str = "queued"        # queued|generating|generated|failed|skipped
    duration_s: float | None = None
    error: dict | None = None
    warnings: list[str] = field(default_factory=list)


@dataclass
class GenerationJob:
    job_id: str
    project_id: str
    slides: list[SlideProgress]
    state: JobState = JobState.QUEUED
    current_slide: int | None = None

    def to_dict(self) -> dict:
        return {"job_id": self.job_id, "project_id": self.project_id,
                "state": self.state.value, "current_slide": self.current_slide,
                "slides": [vars(s) for s in self.slides]}


class GenerationWorker:
    _tts_lock = threading.Lock()   # one synthesis pipeline at a time, app-wide

    def __init__(self, narration: NarrationService, repo: ProjectRepository) -> None:
        self._narration = narration
        self._repo = repo
        self._jobs: dict[str, GenerationJob] = {}
        self._pause = threading.Event()
        self._cancel: set[str] = set()
        self._lock = threading.Lock()

    def submit(self, project_id: str, slide_numbers: list[int], voice: Voice,
               settings_by_slide: dict[int, dict], dictionary_text: str = "",
               reference_wavs: tuple[str, ...] = (), verify: bool = False) -> GenerationJob:
        job = GenerationJob(job_id=uuid.uuid4().hex[:12], project_id=project_id,
                            slides=[SlideProgress(n) for n in slide_numbers])
        with self._lock:
            self._jobs[job.job_id] = job
        thread = threading.Thread(
            target=self._run, daemon=True,
            args=(job, voice, settings_by_slide, dictionary_text, reference_wavs, verify))
        thread.start()
        return job

    def get(self, job_id: str) -> GenerationJob | None:
        return self._jobs.get(job_id)

    def pause(self, job_id: str) -> None:
        job = self._jobs.get(job_id)
        if job and job.state == JobState.RUNNING:
            job.state = JobState.PAUSED
            self._pause.set()

    def resume(self, job_id: str) -> None:
        job = self._jobs.get(job_id)
        if job and job.state == JobState.PAUSED:
            job.state = JobState.RUNNING
            self._pause.clear()

    def cancel(self, job_id: str) -> None:
        self._cancel.add(job_id)
        self._pause.clear()

    def _run(self, job: GenerationJob, voice: Voice, settings_by_slide: dict,
             dictionary_text: str, reference_wavs: tuple[str, ...], verify: bool) -> None:
        job.state = JobState.RUNNING
        project = self._repo.get(job.project_id)
        project_dir = self._repo.project_dir(job.project_id)
        dictionary = PronunciationDictionary.parse(dictionary_text) if dictionary_text else None
        scripts = {s.slide_number: (s.edited_script if s.edited_script is not None
                                    else s.original_script) for s in project.slides}
        failed = 0
        for progress in job.slides:
            while job.state == JobState.PAUSED:
                threading.Event().wait(0.2)
            if job.job_id in self._cancel:
                job.state = JobState.CANCELLED
                for rest in job.slides:
                    if rest.status == "queued":
                        rest.status = "skipped"
                return
            progress.status = "generating"
            job.current_slide = progress.slide_number
            per_slide = settings_by_slide.get(progress.slide_number, settings_by_slide.get(0, {}))
            narration_settings = self._narration.resolve_settings(
                per_slide.get("preset"), per_slide)
            try:
                self._repo.update_slide(job.project_id, progress.slide_number,
                                        status="generating")
                with self._tts_lock:
                    result = self._narration.generate_slide(
                        project_dir, progress.slide_number,
                        scripts.get(progress.slide_number, ""), voice, narration_settings,
                        dictionary, reference_wavs, verify)
            except NarratedDeckError as exc:
                failed += 1
                progress.status = "failed"
                progress.error = exc.to_dict()
                self._repo.record_error(job.project_id, exc.to_dict())
                continue                       # keep processing other slides
            except Exception:                  # noqa: BLE001 - one slide must never kill the queue
                log.exception("unexpected failure on slide %s", progress.slide_number)
                from ..errors import ErrorCode
                err = NarratedDeckError(ErrorCode.INTERNAL,
                                        "Something unexpected interrupted this slide.",
                                        "Retry the slide; export a diagnostic bundle if it recurs.",
                                        slide_number=progress.slide_number, retryable=True)
                failed += 1
                progress.status = "failed"
                progress.error = err.to_dict()
                self._repo.record_error(job.project_id, err.to_dict())
                continue
            progress.status = "generated"
            progress.duration_s = result.audio.duration_s
            progress.warnings = list(result.warnings)
            try:
                self._repo.update_slide(
                    job.project_id, progress.slide_number,
                    status="needs_review" if result.warnings else "generated",
                    active_audio=result.audio.m4a_path, duration_s=result.audio.duration_s)
            except Exception:                  # noqa: BLE001
                log.exception("status write failed for slide %s", progress.slide_number)
        job.current_slide = None
        job.state = JobState.COMPLETED_WITH_ERRORS if failed else JobState.COMPLETED
