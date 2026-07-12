from __future__ import annotations

import uuid

from fastapi import APIRouter
from fastapi.responses import FileResponse

from ...config import settings
from ...domain.narration.pipeline import prepare_script
from ...errors import ErrorCode, NarratedDeckError
from ...infrastructure.audio import ffmpeg
from ...infrastructure.tts.base import SynthesisRequest, Voice
from ...workers.generation_worker import GenerationWorker
from ..deps import get_narration_service, get_registry, get_voice_service
from ..schemas import VoiceProfileCreate

router = APIRouter()
_candidates_cache: dict[str, list] = {}

_SAMPLE_TEXT = ("Here is how this narration style sounds. "
                "Adjust the settings, then press preview again to compare.")


@router.post("/preview")
def preview_style(req: dict) -> FileResponse:
    """Speaks one sample sentence with the given voice + style settings so the
    user can audition changes without regenerating a slide."""
    voice_id = req.get("voice_id") or ""
    narration = get_narration_service()
    resolved = narration.resolve_settings(req.get("preset"), req.get("overrides") or {})

    refs: tuple[str, ...] = ()
    profile = get_voice_service().get_profile(voice_id)
    if profile is not None:
        voice = Voice(profile.voice_id, profile.name, profile.provider,
                      profile.language, is_cloned=True)
        refs = tuple(c.path for c in profile.reference_clips if c.included)
    else:
        voice = next((v for v in get_registry().all_voices() if v.voice_id == voice_id), None)
    if voice is None:
        raise NarratedDeckError(ErrorCode.TTS_PROVIDER_UNAVAILABLE,
                                "Select a voice before previewing a style.",
                                "Choose a voice on the Voice step first.")

    prepared = prepare_script(_SAMPLE_TEXT, None, resolved)
    chunks = tuple((c.text, c.pause_after_ms) for c in prepared.chunks)
    settings.ensure_dirs()
    out = settings.tmp_dir / f"stylepreview_{uuid.uuid4().hex[:8]}.wav"
    registry = get_registry()
    provider = registry.activate(registry.resolve_for_voice(voice.voice_id))
    with GenerationWorker._tts_lock:          # never contend with a running job
        result = provider.synthesize(SynthesisRequest(chunks, voice, resolved, refs, str(out)))
    if result.provider == "chatterbox" and abs(resolved.speed - 1.0) > 0.01:
        rate = max(0.5, min(resolved.speed, 2.0))
        ffmpeg._run(["ffmpeg", "-y", "-v", "error", "-i", str(out),
                     "-af", f"atempo={rate}", str(out) + ".t.wav"])
        from pathlib import Path
        Path(str(out) + ".t.wav").replace(out)
    m4a = out.with_suffix(".m4a")
    ffmpeg.to_m4a(out, m4a)
    return FileResponse(str(m4a), media_type="audio/mp4")


@router.get("")
def list_voices() -> dict:
    registry = get_registry()
    profiles = get_voice_service().list_profiles()
    return {
        "my_voices": [{"voice_id": p.voice_id, "name": p.name, "provider": p.provider,
                       "clips": len(p.reference_clips)} for p in profiles],
        "builtin": [vars(v) for v in registry.all_voices()],
        "providers": {n: {"state": s.health.state.value, "tier": s.capabilities.quality_tier}
                      for n, s in registry.statuses().items()},
    }


@router.post("/candidates")
def extract_candidates(req: dict) -> dict:
    candidates = get_voice_service().extract_candidates(req["deck_path"])
    _candidates_cache[req["deck_path"]] = candidates
    return {"candidates": [vars(c) for c in candidates]}


@router.post("/profiles")
def create_profile(req: VoiceProfileCreate) -> dict:
    all_candidates = [c for lst in _candidates_cache.values() for c in lst]
    for c in all_candidates:
        c.included = c.segment_id in req.segment_ids
    profile = get_voice_service().create_profile(
        req.name, req.provider, all_candidates,
        req.confirmed_own_voice, req.authorized_profile_creation)
    return {"voice_id": profile.voice_id, "name": profile.name,
            "clips": len(profile.reference_clips)}


@router.delete("/profiles/{voice_id:path}")
def delete_profile(voice_id: str) -> dict:
    return {"deleted": get_voice_service().delete_profile(voice_id)}
