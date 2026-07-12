from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse

from ...domain.narration.pipeline import prepare_script
from ...domain.narration.pronunciation import PronunciationDictionary
from ...infrastructure.powerpoint.reader import scan_deck
from ..deps import get_export_service, get_repo
from ..schemas import (
    ExportRequest,
    ImportRequest,
    NormalizePreview,
    ProjectOut,
    ScriptUpdate,
    SlideOut,
    VoiceSelect,
)

router = APIRouter()


def _project_out(row, with_slides: bool = True) -> ProjectOut:
    slides = []
    if with_slides:
        deck = scan_deck(row.working_copy)
        audio_map = {s.number: bool(s.existing_audio) for s in deck.slides}
        for s in sorted(row.slides, key=lambda x: x.slide_number):
            slides.append(SlideOut(
                slide_number=s.slide_number, slide_id=s.slide_id, status=s.status,
                script=s.edited_script if s.edited_script is not None else s.original_script,
                edited=s.edited_script is not None, duration_s=s.duration_s,
                approved=s.approved, has_existing_audio=audio_map.get(s.slide_number, False),
                last_error=s.last_error))
    return ProjectOut(project_id=row.project_id, name=row.name, source_path=row.source_path,
                      voice_id=row.voice_id, slide_count=len(row.slides), slides=slides)


@router.post("", response_model=ProjectOut)
def create_project(req: ImportRequest) -> ProjectOut:
    deck = scan_deck(req.path)
    row = get_repo().create_from_deck(deck, req.name)
    return _project_out(row)


@router.get("")
def list_projects() -> list[dict]:
    return [{"project_id": r.project_id, "name": r.name, "updated_at": r.updated_at,
             "slide_count": len(r.slides)} for r in get_repo().list()]


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(project_id: str) -> ProjectOut:
    return _project_out(get_repo().get(project_id))


@router.delete("/{project_id}")
def delete_project(project_id: str) -> dict:
    get_repo().delete(project_id)
    return {"deleted": True}


@router.get("/{project_id}/reconciled")
def reconciled(project_id: str) -> dict:
    return {"source_unchanged": get_repo().check_source_unchanged(project_id)}


@router.put("/{project_id}/slides/{slide_number}/script")
def update_script(project_id: str, slide_number: int, req: ScriptUpdate) -> dict:
    get_repo().update_slide(project_id, slide_number, edited_script=req.script,
                            status="ready" if req.script else "missing_script",
                            approved=False)
    return {"ok": True}


@router.post("/{project_id}/slides/{slide_number}/approve")
def approve(project_id: str, slide_number: int) -> dict:
    get_repo().update_slide(project_id, slide_number, approved=True, status="approved")
    return {"ok": True}


@router.get("/{project_id}/slides/{slide_number}/audio")
def slide_audio(project_id: str, slide_number: int):
    row = get_repo().get(project_id)
    slide = next(s for s in row.slides if s.slide_number == slide_number)
    if not slide.active_audio or not Path(slide.active_audio).exists():
        return {"available": False}
    return FileResponse(slide.active_audio, media_type="audio/mp4")


@router.put("/{project_id}/voice")
def select_voice(project_id: str, req: VoiceSelect) -> dict:
    get_repo().set_voice(project_id, req.voice_id, req.settings)
    return {"ok": True}


@router.post("/normalize-preview")
def normalize_preview(req: NormalizePreview) -> dict:
    dictionary = PronunciationDictionary.parse(req.dictionary) if req.dictionary else None
    prepared = prepare_script(req.text, dictionary, slide_number=req.slide_number)
    return {"normalized": prepared.normalized, "missing": prepared.missing,
            "placeholder": prepared.placeholder,
            "chunks": [{"text": c.text, "pause_after_ms": c.pause_after_ms}
                       for c in prepared.chunks]}


@router.post("/{project_id}/export")
def export(project_id: str, req: ExportRequest) -> dict:
    svc = get_export_service()
    if req.mode in ("presenter", "self_running"):
        outcome = svc.export_deck(project_id, req.out_dir, req.mode,
                                  req.existing_audio_policy, req.padding_ms)
    elif req.mode == "audio_only":
        outcome = svc.export_audio_only(project_id, req.out_dir)
    else:
        outcome = svc.export_bundle(project_id, req.out_dir)
    return vars(outcome)
