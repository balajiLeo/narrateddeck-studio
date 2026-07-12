from __future__ import annotations

from fastapi import APIRouter

from ...errors import ErrorCode, NarratedDeckError
from ...infrastructure.tts.base import Voice
from ..deps import get_registry, get_repo, get_voice_service, get_worker
from ..schemas import GenerateRequest

router = APIRouter()


def _resolve_voice(project) -> tuple[Voice, tuple[str, ...]]:
    if not project.voice_id:
        raise NarratedDeckError(ErrorCode.TTS_PROVIDER_UNAVAILABLE,
                                "No voice is selected for this project.",
                                "Choose a voice in step 2 before generating.")
    profile = get_voice_service().get_profile(project.voice_id)
    if profile:
        return (Voice(profile.voice_id, profile.name, profile.provider,
                      profile.language, is_cloned=True),
                tuple(c.path for c in profile.reference_clips if c.included))
    registry = get_registry()
    for v in registry.all_voices():
        if v.voice_id == project.voice_id:
            return v, ()
    raise NarratedDeckError(ErrorCode.TTS_PROVIDER_UNAVAILABLE,
                            "The selected voice is not available.",
                            "Open System Check to review voice engine status.")


@router.post("/projects/{project_id}/generate")
def generate(project_id: str, req: GenerateRequest) -> dict:
    repo = get_repo()
    project = repo.require_reconciled(project_id)
    voice, refs = _resolve_voice(project)
    numbers = req.slide_numbers or [s.slide_number for s in project.slides
                                    if (s.edited_script or s.original_script).strip()]
    settings_by_slide = {0: {"preset": req.preset, **req.overrides}}
    for n, override in req.per_slide.items():
        settings_by_slide[int(n)] = {"preset": req.preset, **req.overrides, **override}
    job = get_worker().submit(project_id, sorted(numbers), voice, settings_by_slide,
                              req.dictionary, refs, req.verify)
    return job.to_dict()


@router.get("/jobs/{job_id}")
def job_status(job_id: str) -> dict:
    job = get_worker().get(job_id)
    if job is None:
        # The app restarted while the browser kept an old job id; report a
        # terminal state so the UI stops waiting on it.
        return {"job_id": job_id, "project_id": "", "state": "completed",
                "current_slide": None, "slides": []}
    return job.to_dict()


@router.post("/jobs/{job_id}/pause")
def pause(job_id: str) -> dict:
    get_worker().pause(job_id)
    return {"ok": True}


@router.post("/jobs/{job_id}/resume")
def resume(job_id: str) -> dict:
    get_worker().resume(job_id)
    return {"ok": True}


@router.post("/jobs/{job_id}/cancel")
def cancel(job_id: str) -> dict:
    get_worker().cancel(job_id)
    return {"ok": True}
