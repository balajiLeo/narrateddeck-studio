"""VideoExporter — MP4 export through an installed PowerPoint (optional)."""
from __future__ import annotations

from pathlib import Path

from ...errors import ErrorCode, NarratedDeckError
from .com_writer import ComWorkerSupervisor, powerpoint_available


class VideoExporter:
    def export(self, pptx: str | Path, mp4_out: str | Path, resolution: int = 1080,
               timeout_s: int = 3600) -> None:
        if not powerpoint_available():
            raise NarratedDeckError(ErrorCode.POWERPOINT_UNAVAILABLE,
                                    "MP4 export needs Microsoft PowerPoint, which was not found.",
                                    "Install PowerPoint or export the narrated .pptx instead.")
        result = ComWorkerSupervisor(timeout_s=timeout_s).run({
            "op": "export_video", "path": str(Path(pptx).resolve()),
            "output": str(Path(mp4_out).resolve()), "resolution": resolution,
            "timeout_s": timeout_s})
        if not result.get("ok"):
            raise NarratedDeckError(ErrorCode.EMBEDDING_FAILED,
                                    "PowerPoint reported that the video could not be created.",
                                    "Open the deck in PowerPoint and try File > Export > Create a Video.",
                                    retryable=True)
