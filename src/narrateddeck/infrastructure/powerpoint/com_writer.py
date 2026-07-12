"""PowerPointComPresentationWriter — supervises the COM worker process.

Hard wall-clock timeout, bounded retries, kill of only the PowerPoint PID the
worker reported (never other POWERPNT processes)."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from ...errors import ErrorCode, NarratedDeckError
from .interfaces import EmbedResult, SlideNarration, TimingMode

_WORKER = [sys.executable, "-m", "narrateddeck.infrastructure.powerpoint.com_worker"]


def powerpoint_available() -> bool:
    if sys.platform != "win32":
        return False
    try:
        import winreg  # type: ignore
        winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, "PowerPoint.Application")
        return True
    except OSError:
        return False


class ComWorkerSupervisor:
    def __init__(self, timeout_s: int = 300, retries: int = 1) -> None:
        self.timeout_s = timeout_s
        self.retries = retries

    def run(self, job: dict) -> dict:
        last: dict = {}
        for _attempt in range(self.retries + 1):
            with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
                json.dump(job, f)
                job_file = f.name
            try:
                proc = subprocess.run(_WORKER + [job_file], capture_output=True, text=True,
                                      timeout=job.get("timeout_s", self.timeout_s) + 30)
                last = json.loads(proc.stdout.strip() or "{}")
            except subprocess.TimeoutExpired as exc:
                last = {"ok": False, "error": "timeout"}
                self._kill_reported_powerpoint(last)
                raise NarratedDeckError(
                    ErrorCode.POWERPOINT_COM_TIMEOUT,
                    "PowerPoint did not respond in time. It may be showing a dialog box.",
                    "Close any open PowerPoint dialogs and retry.", retryable=True) from exc
            finally:
                Path(job_file).unlink(missing_ok=True)
            if last.get("ok"):
                return last
        raise NarratedDeckError(ErrorCode.EMBEDDING_FAILED,
                                "PowerPoint could not complete the operation.",
                                "Retry; if it persists, use the standard (OpenXML) export.",
                                retryable=True)

    @staticmethod
    def _kill_reported_powerpoint(result: dict) -> None:
        pid = result.get("powerpoint_pid")
        if pid and sys.platform == "win32":
            subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True)


class PowerPointComPresentationWriter:
    """COM-based writer; used for final validation/repair and as fallback."""

    def __init__(self) -> None:
        if not powerpoint_available():
            raise NarratedDeckError(ErrorCode.POWERPOINT_UNAVAILABLE,
                                    "Microsoft PowerPoint is not installed on this computer.",
                                    "Install PowerPoint, or use the standard export which does not require it.")
        self._supervisor = ComWorkerSupervisor()

    def write(self, source: str | Path, output: str | Path,
              narrations: list[SlideNarration], mode: TimingMode = TimingMode.PRESENTER,
              padding_ms: int = 700) -> EmbedResult:
        job = {"op": "embed", "path": str(Path(source).resolve()), "output": str(Path(output).resolve()),
               "narrations": [{
                   "slide_number": n.slide_number, "audio_path": str(Path(n.audio_path).resolve()),
                   "advance_ms": int(n.duration_s * 1000) + padding_ms
                   if (n.auto_advance if n.auto_advance is not None else mode == TimingMode.SELF_RUNNING) else None,
               } for n in narrations]}
        self._supervisor.run(job)
        return EmbedResult(output_path=str(output), narrated_slides=[n.slide_number for n in narrations])

    def validate_openable(self, path: str | Path) -> dict:
        return self._supervisor.run({"op": "validate", "path": str(Path(path).resolve())})
