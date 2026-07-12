"""Narration settings and presets."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class NarrationSettings:
    preset: str = "natural"
    speed: float = 1.0                 # 0.5–2.0
    expressiveness: float = 0.5        # 0–1
    stability: float = 0.5             # 0–1
    pause_scale: float = 1.0
    sentence_gap_ms: int = 120
    paragraph_gap_ms: int = 450
    volume: float = 1.0                # 0–1.5
    pitch: float | None = None
    seed: int | None = None
    reference_strength: float = 0.7
    language: str = "en"
    trailing_silence_ms: int = 700


PRESETS: dict[str, NarrationSettings] = {
    "natural": NarrationSettings(),
    "professional_instructor": NarrationSettings(preset="professional_instructor", speed=0.97,
                                                  expressiveness=0.45, stability=0.7, paragraph_gap_ms=550),
    "conversational": NarrationSettings(preset="conversational", speed=1.03, expressiveness=0.6, stability=0.45),
    "energetic": NarrationSettings(preset="energetic", speed=1.1, expressiveness=0.85, stability=0.35),
    "calm": NarrationSettings(preset="calm", speed=0.92, expressiveness=0.3, stability=0.8,
                              paragraph_gap_ms=650),
    "storytelling": NarrationSettings(preset="storytelling", speed=0.95, expressiveness=0.75,
                                      stability=0.5, pause_scale=1.3),
    "technical_explanation": NarrationSettings(preset="technical_explanation", speed=0.94,
                                                expressiveness=0.35, stability=0.75, sentence_gap_ms=200),
    "dramatic": NarrationSettings(preset="dramatic", speed=0.9, expressiveness=0.95, stability=0.3, pause_scale=1.5),
}
