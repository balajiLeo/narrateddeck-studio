"""Export orchestration: narrated deck (presenter/self-running), audio-only,
script+audio bundle, optional MP4 — always to a new file, always validated."""
from __future__ import annotations

import json
import re
import shutil
import zipfile
from dataclasses import dataclass
from pathlib import Path

from ...errors import ErrorCode, NarratedDeckError
from ...infrastructure.audio import ffmpeg
from ...infrastructure.persistence.repository import ProjectRepository
from ...infrastructure.powerpoint.interfaces import SlideNarration, TimingMode
from ...infrastructure.powerpoint.openxml_writer import OpenXmlPresentationWriter
from ...infrastructure.powerpoint.validator import PresentationValidator


def sanitize_filename(name: str) -> str:
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip() or "narrated"


@dataclass(frozen=True)
class ExportOutcome:
    output_path: str
    mode: str
    narrated_slides: list[int]
    warnings: list[str]
    validation_ok: bool


class ExportService:
    def __init__(self, repo: ProjectRepository) -> None:
        self._repo = repo
        self._writer = OpenXmlPresentationWriter()
        self._validator = PresentationValidator()

    def _collect(self, project_id: str, existing_audio_policy: str) -> tuple[list[SlideNarration], Path]:
        project = self._repo.require_reconciled(project_id)
        replace = existing_audio_policy == "replace"
        skip_existing = existing_audio_policy == "skip"
        from ...infrastructure.powerpoint.reader import scan_deck
        deck = scan_deck(project.working_copy)
        has_audio = {s.number for s in deck.slides if s.existing_audio}
        narrations = []
        for slide in project.slides:
            if not slide.active_audio or not Path(slide.active_audio).exists():
                continue
            if skip_existing and slide.slide_number in has_audio:
                continue
            per_slide = (slide.slide_settings or {})
            narrations.append(SlideNarration(
                slide_number=slide.slide_number, audio_path=slide.active_audio,
                duration_s=slide.duration_s or ffmpeg.duration_seconds(slide.active_audio),
                replace_existing=replace and slide.slide_number in has_audio,
                auto_advance=per_slide.get("auto_advance")))
        if not narrations:
            raise NarratedDeckError(ErrorCode.EMBEDDING_FAILED,
                                    "No generated narration is ready to export.",
                                    "Generate narration for at least one slide first.")
        return narrations, Path(project.working_copy)

    def export_deck(self, project_id: str, out_dir: str, mode: str = "presenter",
                    existing_audio_policy: str = "replace",
                    padding_ms: int | None = None) -> ExportOutcome:
        narrations, working_copy = self._collect(project_id, existing_audio_policy)
        timing = TimingMode.SELF_RUNNING if mode == "self_running" else TimingMode.PRESENTER
        suffix = "self-running" if mode == "self_running" else "narrated"
        out = Path(out_dir) / f"{sanitize_filename(working_copy.stem)} ({suffix}).pptx"
        out.parent.mkdir(parents=True, exist_ok=True)
        result = self._writer.write(working_copy, out, narrations, timing, padding_ms)
        report = self._validator.validate(out, working_copy, result.narrated_slides)
        if not report.ok:
            out.unlink(missing_ok=True)
            raise NarratedDeckError(ErrorCode.RELATIONSHIP_VALIDATION_FAILED,
                                    "The exported deck failed validation and was discarded.",
                                    "Retry the export; if it persists, export a diagnostic bundle.",
                                    retryable=True)
        self._repo.record_export(project_id, mode, str(out),
                                 {"checks": report.checks, "ok": report.ok})
        return ExportOutcome(str(out), mode, result.narrated_slides,
                             result.warnings, report.ok)

    def export_audio_only(self, project_id: str, out_dir: str) -> ExportOutcome:
        project = self._repo.get(project_id)
        out = Path(out_dir) / f"{sanitize_filename(Path(project.working_copy).stem)} (audio)"
        out.mkdir(parents=True, exist_ok=True)
        exported = []
        for slide in project.slides:
            if slide.active_audio and Path(slide.active_audio).exists():
                shutil.copy2(slide.active_audio, out / f"slide{slide.slide_number:03d}.m4a")
                exported.append(slide.slide_number)
        self._repo.record_export(project_id, "audio_only", str(out), {"count": len(exported)})
        return ExportOutcome(str(out), "audio_only", exported, [], True)

    def export_bundle(self, project_id: str, out_dir: str) -> ExportOutcome:
        project = self._repo.get(project_id)
        out = Path(out_dir) / f"{sanitize_filename(Path(project.working_copy).stem)} (scripts+audio).zip"
        out.parent.mkdir(parents=True, exist_ok=True)
        exported = []
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            manifest = []
            for slide in project.slides:
                script = slide.edited_script if slide.edited_script is not None else slide.original_script
                manifest.append({"slide": slide.slide_number, "script": script,
                                 "duration_s": slide.duration_s, "approved": slide.approved})
                if slide.active_audio and Path(slide.active_audio).exists():
                    z.write(slide.active_audio, f"audio/slide{slide.slide_number:03d}.m4a")
                    exported.append(slide.slide_number)
            z.writestr("scripts.json", json.dumps(manifest, indent=2, ensure_ascii=False))
        self._repo.record_export(project_id, "bundle", str(out), {"count": len(exported)})
        return ExportOutcome(str(out), "bundle", exported, [], True)
