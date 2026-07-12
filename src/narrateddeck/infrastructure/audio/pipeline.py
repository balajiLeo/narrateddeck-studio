"""Post-processing pipeline for generated narration.

raw synth WAV -> trim/fade/trailing-silence -> loudness-normalize (lossless WAV
kept) -> PowerPoint-compatible M4A/AAC for embedding. Includes quality gate."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ...config import settings
from ...errors import ErrorCode, NarratedDeckError
from . import ffmpeg
from .analysis import analyze_wav


@dataclass(frozen=True)
class ProcessedAudio:
    wav_path: str           # lossless intermediate (retained)
    m4a_path: str           # embedded format
    duration_s: float
    integrated_lufs: float | None
    warnings: tuple[str, ...] = ()


def postprocess_narration(raw_wav: str | Path, out_stem: str | Path,
                          trailing_silence_ms: int | None = None,
                          volume: float = 1.0,
                          tempo: float = 1.0) -> ProcessedAudio:
    out_stem = Path(out_stem)
    out_stem.parent.mkdir(parents=True, exist_ok=True)
    trimmed = out_stem.with_suffix(".trim.wav")
    final_wav = out_stem.with_suffix(".wav")
    final_m4a = out_stem.with_suffix(".m4a")
    trailing = settings.trailing_silence_ms if trailing_silence_ms is None else max(0, min(trailing_silence_ms, 1500))

    ffmpeg.trim_edges_and_fade(raw_wav, trimmed, trailing_silence_ms=trailing)
    if abs(tempo - 1.0) > 0.01:
        # Speaking-speed for engines without a native speed control (e.g. the
        # cloned voice): high-quality time-stretch, pitch preserved.
        rate = max(0.5, min(tempo, 2.0))
        ffmpeg._run(["ffmpeg", "-y", "-v", "error", "-i", str(trimmed),
                     "-af", f"atempo={rate}", str(trimmed) + ".t2.wav"])
        Path(str(trimmed) + ".t2.wav").replace(trimmed)
    if ffmpeg.duration_seconds(trimmed) < 0.3:
        trimmed.unlink(missing_ok=True)
        raise NarratedDeckError(ErrorCode.TTS_OUTPUT_SUSPECT,
                                "The generated narration is silent or nearly silent.",
                                "Regenerate this slide; if it recurs, try a different voice.",
                                retryable=True)
    ffmpeg.loudness_normalize(trimmed, final_wav, settings.target_lufs, settings.peak_dbfs)
    trimmed.unlink(missing_ok=True)
    if volume != 1.0:
        ffmpeg._run(["ffmpeg", "-y", "-v", "error", "-i", str(final_wav),
                     "-af", f"volume={max(0.1, min(volume, 1.5))}", str(final_wav) + ".v.wav"])
        Path(str(final_wav) + ".v.wav").replace(final_wav)
    ffmpeg.to_m4a(final_wav, final_m4a)

    metrics = analyze_wav(final_wav)
    warnings: list[str] = []
    if metrics.duration_s < 0.4 or metrics.speech_ratio < 0.05:
        raise NarratedDeckError(ErrorCode.TTS_OUTPUT_SUSPECT,
                                "The generated narration is silent or nearly silent.",
                                "Regenerate this slide; if it recurs, try a different voice.",
                                retryable=True)
    if metrics.clipping_ratio > 0.001:
        warnings.append("Some audio peaks are clipped; consider lowering volume.")
    if metrics.longest_silence_s > 6.0:
        warnings.append(f"The narration contains a {metrics.longest_silence_s:.0f}s silent gap; review it.")
    loud = ffmpeg.measure_loudness(final_wav)
    return ProcessedAudio(str(final_wav), str(final_m4a),
                          round(ffmpeg.duration_seconds(final_m4a), 2),
                          loud.get("integrated_lufs"), tuple(warnings))
