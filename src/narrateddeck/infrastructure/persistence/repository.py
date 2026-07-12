"""Project repository: creation from a deck scan, resume, source-change
detection, slide script/status updates, export/error history."""
from __future__ import annotations

import shutil
import uuid
from pathlib import Path

from ...config import settings
from ...domain.presentations.models import DeckInfo
from ...errors import ErrorCode, NarratedDeckError
from ..powerpoint.reader import file_fingerprint
from .db import get_session, init_db
from .models import ErrorRow, ExportRow, ProjectRow, SlideRow


class ProjectRepository:
    def __init__(self) -> None:
        init_db()
        self._reset_stale_statuses()

    @staticmethod
    def _reset_stale_statuses() -> None:
        """Slides left in 'generating' by an interrupted session go back to
        'ready' so the queue can be resumed cleanly."""
        with get_session() as s:
            (s.query(SlideRow).filter(SlideRow.status == "generating")
             .update({SlideRow.status: "ready"}))
            s.commit()

    def create_from_deck(self, deck: DeckInfo, name: str | None = None) -> ProjectRow:
        project_id = uuid.uuid4().hex
        project_dir = settings.projects_dir / project_id
        project_dir.mkdir(parents=True, exist_ok=True)
        working_copy = project_dir / Path(deck.path).name
        shutil.copy2(deck.path, working_copy)          # source itself is never touched again
        with get_session() as s:
            row = ProjectRow(project_id=project_id,
                             name=name or Path(deck.path).stem,
                             source_path=str(deck.path),
                             source_fingerprint=deck.fingerprint,
                             working_copy=str(working_copy))
            for slide in deck.slides:
                row.slides.append(SlideRow(
                    slide_id=slide.slide_id, slide_number=slide.number,
                    original_script=slide.notes_text, status=slide.status.value))
            s.add(row)
            s.commit()
            s.refresh(row)
            _ = [(sl.slide_number, sl.status) for sl in row.slides]
        return row

    def get(self, project_id: str) -> ProjectRow:
        with get_session() as s:
            row = s.get(ProjectRow, project_id)
            if row is None:
                raise NarratedDeckError(ErrorCode.INTERNAL, "Project not found.",
                                        "It may have been deleted; create it again.")
            _ = [(sl.slide_number,) for sl in row.slides]
            _ = [(e.id,) for e in row.exports]
            return row

    def list(self) -> list[ProjectRow]:
        with get_session() as s:
            rows = s.query(ProjectRow).order_by(ProjectRow.updated_at.desc()).all()
            for r in rows:
                _ = len(r.slides)
            return rows

    def check_source_unchanged(self, project_id: str) -> bool:
        row = self.get(project_id)
        source = Path(row.source_path)
        return source.exists() and file_fingerprint(source) == row.source_fingerprint

    def require_reconciled(self, project_id: str) -> ProjectRow:
        row = self.get(project_id)
        if not self.check_source_unchanged(project_id):
            raise NarratedDeckError(
                ErrorCode.PROJECT_SOURCE_CHANGED,
                "The original presentation changed since this project was created.",
                "Re-import the deck; your edited scripts will be offered for transfer.")
        return row

    def update_slide(self, project_id: str, slide_number: int, **fields) -> None:
        with get_session() as s:
            slide = (s.query(SlideRow)
                     .filter_by(project_id=project_id, slide_number=slide_number).one())
            for key, value in fields.items():
                setattr(slide, key, value)
            s.commit()

    def set_voice(self, project_id: str, voice_id: str, project_settings: dict | None = None) -> None:
        with get_session() as s:
            row = s.get(ProjectRow, project_id)
            if row is None:
                raise NarratedDeckError(ErrorCode.INTERNAL, "Project not found.",
                                        "It may have been deleted; create it again.")
            row.voice_id = voice_id
            if project_settings is not None:
                row.settings = project_settings
            s.commit()

    def record_export(self, project_id: str, mode: str, output_path: str, validation: dict) -> None:
        with get_session() as s:
            s.add(ExportRow(project_id=project_id, mode=mode,
                            output_path=output_path, validation=validation))
            s.commit()

    def record_error(self, project_id: str, error: dict) -> None:
        with get_session() as s:
            s.add(ErrorRow(project_id=project_id, slide_number=error.get("slide_number"),
                           code=error.get("code", "NDS-9999"),
                           message=error.get("message", ""),
                           diagnostic_id=error.get("diagnostic_id", "")))
            slide_number = error.get("slide_number")
            if slide_number:
                slide = (s.query(SlideRow)
                         .filter_by(project_id=project_id, slide_number=slide_number).first())
                if slide:
                    slide.last_error = error
                    slide.status = "failed"
            s.commit()

    def delete(self, project_id: str) -> None:
        with get_session() as s:
            row = s.get(ProjectRow, project_id)
            if row:
                s.delete(row)
                s.commit()
        shutil.rmtree(settings.projects_dir / project_id, ignore_errors=True)

    def project_dir(self, project_id: str) -> Path:
        return settings.projects_dir / project_id
