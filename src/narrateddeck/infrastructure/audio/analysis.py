"""Waveform analysis: VAD, SNR, clipping, silence — used to score reference
clips for My Voice and to sanity-check generated narration."""
from __future__ import annotations

import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass(frozen=True)
class ClipMetrics:
    duration_s: float
    snr_db: float
    clipping_ratio: float
    silence_ratio: float
    speech_ratio: float
    rms_dbfs: float
    longest_silence_s: float

    def score(self) -> float:
        """0–100 quality score for voice-reference selection."""
        s = 100.0
        s -= min(30.0, max(0.0, (20.0 - self.snr_db) * 2.0))         # noisy
        s -= min(30.0, self.clipping_ratio * 3000)                    # clipped
        s -= min(20.0, max(0.0, (self.silence_ratio - 0.35) * 80))    # too much silence
        if self.duration_s < 3:
            s -= 25
        elif self.duration_s < 6:
            s -= 10
        if self.rms_dbfs < -40:
            s -= 15                                                   # too quiet
        return max(0.0, round(s, 1))


def load_wav_mono(path: str | Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as w:
        rate = w.getframerate()
        frames = w.readframes(w.getnframes())
        data = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
        if w.getnchannels() > 1:
            data = data.reshape(-1, w.getnchannels()).mean(axis=1)
    return data, rate


def frame_energy(data: np.ndarray, rate: int, frame_ms: int = 30) -> np.ndarray:
    n = int(rate * frame_ms / 1000)
    usable = len(data) - len(data) % n
    if usable <= 0:
        return np.zeros(0)
    frames = data[:usable].reshape(-1, n)
    return np.sqrt((frames ** 2).mean(axis=1))


def analyze_wav(path: str | Path) -> ClipMetrics:
    data, rate = load_wav_mono(path)
    duration = len(data) / rate
    energy = frame_energy(data, rate)
    if len(energy) == 0:
        return ClipMetrics(duration, 0.0, 0.0, 1.0, 0.0, -120.0, duration)
    threshold = max(energy.max() * 0.08, 1e-4)
    speech = energy > threshold
    speech_ratio = float(speech.mean())
    silence_ratio = 1.0 - speech_ratio

    noise_frames = energy[~speech]
    speech_frames = energy[speech]
    noise_floor = float(np.median(noise_frames)) if len(noise_frames) else 1e-5
    speech_level = float(np.median(speech_frames)) if len(speech_frames) else 1e-5
    snr_db = 20 * np.log10(max(speech_level, 1e-6) / max(noise_floor, 1e-6))

    clipping_ratio = float((np.abs(data) > 0.985).mean())
    rms = float(np.sqrt((data ** 2).mean()))
    rms_dbfs = 20 * np.log10(max(rms, 1e-9))

    longest = 0
    run = 0
    for is_speech in speech:
        run = 0 if is_speech else run + 1
        longest = max(longest, run)
    longest_silence_s = longest * 0.03

    return ClipMetrics(round(duration, 2), round(float(snr_db), 1), clipping_ratio,
                       round(silence_ratio, 3), round(speech_ratio, 3),
                       round(rms_dbfs, 1), round(longest_silence_s, 2))


def split_speech_segments(path: str | Path, min_s: float = 4.0, max_s: float = 20.0,
                          frame_ms: int = 30) -> list[tuple[float, float]]:
    """(start, end) speech regions suitable as cloning references."""
    data, rate = load_wav_mono(path)
    energy = frame_energy(data, rate, frame_ms)
    if len(energy) == 0:
        return []
    threshold = max(energy.max() * 0.08, 1e-4)
    speech = energy > threshold
    step = frame_ms / 1000
    segments: list[tuple[float, float]] = []
    start = None
    gap = 0
    for i, flag in enumerate(speech):
        if flag:
            if start is None:
                start = i * step
            gap = 0
        elif start is not None:
            gap += 1
            if gap * step > 0.6:                     # 600 ms gap closes a segment
                end = (i - gap) * step
                if end - start >= min_s:
                    segments.append((round(start, 2), round(min(end, start + max_s), 2)))
                start, gap = None, 0
    if start is not None:
        end = len(speech) * step
        if end - start >= min_s:
            segments.append((round(start, 2), round(min(end, start + max_s), 2)))
    return segments
