"""FFmpeg wrapper. All invocations use argument lists (never shell strings),
so file names cannot inject commands."""
from __future__ import annotations

import contextlib
import json
import os
import shutil
import subprocess
from pathlib import Path


def fspath(path: "str | Path") -> str:
    """FFmpeg-safe path: on Windows, apply the extended-length prefix when the
    absolute path approaches the legacy MAX_PATH limit."""
    text = str(Path(path).absolute())
    if os.name == "nt" and len(text) > 240 and not text.startswith("\\\\?\\"):
        return "\\\\?\\" + text
    return text

from ...config import settings
from ...errors import ErrorCode, NarratedDeckError


def ffmpeg_available() -> bool:
    return shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


def _require() -> None:
    if not ffmpeg_available():
        raise NarratedDeckError(ErrorCode.FFMPEG_UNAVAILABLE,
                                "FFmpeg is not available on this computer.",
                                "Run setup again, or reinstall the application.")


def _workdir() -> str:
    """Short, guaranteed-existing CWD for tool subprocesses. Launcher shims
    (e.g. Chocolatey's .NET shim) crash when inheriting a CWD beyond legacy
    Windows path limits, so never inherit the application CWD."""
    settings.ensure_dirs()
    return str(settings.tmp_dir)


def _run(args: list[str], timeout: int = 600) -> subprocess.CompletedProcess:
    _require()
    proc = subprocess.run(args, capture_output=True, text=True, timeout=timeout, cwd=_workdir())
    if proc.returncode != 0:
        raise NarratedDeckError(ErrorCode.AUDIO_PROCESSING_FAILED,
                                "Audio processing failed.",
                                "Retry the operation; if it persists, export a diagnostic bundle.",
                                retryable=True)
    return proc


def probe(path: str | Path) -> dict:
    _require()
    proc = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json",
         "-show_format", "-show_streams", fspath(path)],
        capture_output=True, text=True, timeout=120, cwd=_workdir())
    if proc.returncode != 0:
        raise NarratedDeckError(ErrorCode.AUDIO_PROCESSING_FAILED,
                                "This audio file could not be read.",
                                "The file may be corrupt; try regenerating it.")
    return json.loads(proc.stdout)


def duration_seconds(path: str | Path) -> float:
    fmt = probe(path).get("format", {})
    return float(fmt.get("duration", 0.0))


def to_wav(src: str | Path, dst: str | Path, sample_rate: int = 24000, mono: bool = True) -> None:
    args = ["ffmpeg", "-y", "-v", "error", "-i", fspath(src), "-ar", str(sample_rate)]
    if mono:
        args += ["-ac", "1"]
    args += ["-c:a", "pcm_s16le", fspath(dst)]
    _run(args)


def to_m4a(src: str | Path, dst: str | Path, bitrate: str = "128k") -> None:
    _run(["ffmpeg", "-y", "-v", "error", "-i", fspath(src), "-c:a", "aac", "-b:a", bitrate, fspath(dst)])


def loudness_normalize(src: str | Path, dst: str | Path, target_lufs: float = -18.0,
                       peak_dbfs: float = -1.5) -> None:
    """Two-pass EBU R128 loudnorm with true-peak limit."""
    first = subprocess.run(
        ["ffmpeg", "-y", "-v", "info", "-i", fspath(src),
         "-af", f"loudnorm=I={target_lufs}:TP={peak_dbfs}:LRA=11:print_format=json",
         "-f", "null", "-"], capture_output=True, text=True, timeout=600, cwd=_workdir())
    stats = None
    if first.returncode == 0 and "{" in first.stderr:
        try:
            stats = json.loads(first.stderr[first.stderr.rfind("{"): first.stderr.rfind("}") + 1])
        except json.JSONDecodeError:
            stats = None
    if stats:
        af = (f"loudnorm=I={target_lufs}:TP={peak_dbfs}:LRA=11:"
              f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
              f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
              f"offset={stats['target_offset']}:linear=true")
    else:
        af = f"loudnorm=I={target_lufs}:TP={peak_dbfs}:LRA=11"
    _run(["ffmpeg", "-y", "-v", "error", "-i", fspath(src), "-af", af,
          "-ar", str(probe(src)["streams"][0].get("sample_rate", 24000)), fspath(dst)])


def trim_edges_and_fade(src: str | Path, dst: str | Path,
                        threshold_db: int = -45, fade_ms: int = 12,
                        trailing_silence_ms: int = 0) -> None:
    """Trim long leading/trailing silence, apply short anti-click fades, then
    append the configured trailing silence."""
    duration_seconds(src)
    af = (f"silenceremove=start_periods=1:start_threshold={threshold_db}dB:start_silence=0.15,"
          f"areverse,silenceremove=start_periods=1:start_threshold={threshold_db}dB:start_silence=0.25,areverse")
    _run(["ffmpeg", "-y", "-v", "error", "-i", fspath(src), "-af", af, fspath(str(dst) + ".t.wav")])
    dur = duration_seconds(str(dst) + ".t.wav")
    fade = fade_ms / 1000
    af2 = f"afade=t=in:d={fade},afade=t=out:st={max(dur - fade, 0)}:d={fade}"
    if trailing_silence_ms > 0:
        af2 += f",apad=pad_dur={trailing_silence_ms / 1000}"
    _run(["ffmpeg", "-y", "-v", "error", "-i", fspath(str(dst) + ".t.wav"), "-af", af2, fspath(dst)])
    Path(str(dst) + ".t.wav").unlink(missing_ok=True)


def measure_loudness(path: str | Path) -> dict:
    proc = subprocess.run(
        ["ffmpeg", "-v", "info", "-i", fspath(path), "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, text=True, timeout=600, cwd=_workdir())
    out = proc.stderr
    result = {}
    for key, tag in (("integrated_lufs", "I:"), ("true_peak_dbfs", "Peak:")):
        idx = out.rfind(tag)
        if idx != -1:
            token = out[idx + len(tag):].split()[0]
            with contextlib.suppress(ValueError):
                result[key] = float(token)
    return result
