from __future__ import annotations

import re
import uuid
from pathlib import Path

from fastapi import APIRouter, UploadFile

from ...config import settings
from ...errors import ErrorCode, NarratedDeckError
from ...infrastructure.powerpoint.reader import scan_deck
from ..schemas import ImportRequest

router = APIRouter()

_MAX_UPLOAD = 2 * 1024**3  # matches settings.max_pptx_bytes


def _sanitize(name: str) -> str:
    base = Path(name).name
    base = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", base).strip() or "presentation.pptx"
    return base


@router.post("/upload")
async def upload(file: UploadFile) -> dict:
    """Receives a .pptx chosen with the Browse button (or dropped on the
    page) and stores it in the app's local uploads folder."""
    name = _sanitize(file.filename or "presentation.pptx")
    if not name.lower().endswith(".pptx"):
        raise NarratedDeckError(ErrorCode.UNSUPPORTED_FORMAT,
                                "Only PowerPoint .pptx files can be imported.",
                                "Save the deck as .pptx in PowerPoint, then import it.")
    settings.ensure_dirs()
    uploads = settings.data_root / "uploads"
    uploads.mkdir(parents=True, exist_ok=True)
    dest = uploads / f"{Path(name).stem}_{uuid.uuid4().hex[:6]}.pptx"
    size = 0
    with open(dest, "wb") as out:
        while chunk := await file.read(1 << 20):
            size += len(chunk)
            if size > _MAX_UPLOAD:
                out.close()
                dest.unlink(missing_ok=True)
                raise NarratedDeckError(ErrorCode.FILE_TOO_LARGE,
                                        "The presentation is larger than the 2 GB limit.",
                                        "Compress media in PowerPoint and try again.")
            out.write(chunk)
    return {"path": str(dest), "original_name": name}


@router.post("/scan")
def scan(req: ImportRequest) -> dict:
    deck = scan_deck(req.path)
    return {
        "path": deck.path, "fingerprint": deck.fingerprint,
        "slide_count": deck.slide_count, "notes_count": deck.notes_count,
        "existing_audio_count": deck.existing_audio_count,
        "warnings": deck.warnings,
        "slides": [{
            "slide_number": s.number, "slide_id": s.slide_id, "status": s.status.value,
            "notes_text": s.notes_text, "hidden": s.hidden,
            "has_animations": s.has_animations,
            "existing_audio": [vars(a) for a in s.existing_audio],
        } for s in deck.slides],
    }
