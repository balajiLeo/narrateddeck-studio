"""My Voice workflow: extract deck narration -> clean -> score -> user
selection -> explicit consent -> profile. Deletion removes every artifact."""
from __future__ import annotations

import json
import shutil
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path

from ...config import settings
from ...domain.voices.models import ReferenceClip, VoiceConsent, VoiceProfile
from ...errors import ErrorCode, NarratedDeckError
from ...infrastructure.audio import ffmpeg
from ...infrastructure.audio.analysis import analyze_wav, split_speech_segments
from ...infrastructure.powerpoint.reader import extract_audio

MIN_TOTAL_REFERENCE_S = 20.0
MIN_CLIP_SCORE = 55.0


@dataclass
class CandidateSegment:
    segment_id: str
    wav_path: str
    source: str
    duration_s: float
    score: float
    snr_db: float
    clipping_ratio: float
    silence_ratio: float
    included: bool


class VoiceService:
    def __init__(self) -> None:
        settings.ensure_dirs()

    # -- candidate extraction ------------------------------------------------

    def extract_candidates(self, deck_path: str, work_dir: str | None = None) -> list[CandidateSegment]:
        work = Path(work_dir or settings.tmp_dir / f"voiceprep_{uuid.uuid4().hex[:8]}")
        raw_dir, seg_dir = work / "raw", work / "segments"
        raw_dir.mkdir(parents=True, exist_ok=True)
        seg_dir.mkdir(parents=True, exist_ok=True)

        extracted = extract_audio(deck_path, raw_dir)
        candidates: list[CandidateSegment] = []
        for slide_number, files in sorted(extracted.items()):
            for f in files:
                wav = raw_dir / (Path(f).stem + ".wav")
                ffmpeg.to_wav(f, wav, sample_rate=24000, mono=True)
                for i, (start, end) in enumerate(split_speech_segments(wav), start=1):
                    seg = seg_dir / f"s{slide_number:03d}_{i}.wav"
                    ffmpeg._run(["ffmpeg", "-y", "-v", "error", "-i", str(wav),
                                 "-ss", str(start), "-to", str(end), "-c:a", "pcm_s16le", str(seg)])
                    m = analyze_wav(seg)
                    candidates.append(CandidateSegment(
                        segment_id=seg.stem, wav_path=str(seg),
                        source=f"slide {slide_number} narration",
                        duration_s=m.duration_s, score=m.score(), snr_db=m.snr_db,
                        clipping_ratio=m.clipping_ratio, silence_ratio=m.silence_ratio,
                        included=m.score() >= MIN_CLIP_SCORE))
        candidates.sort(key=lambda c: -c.score)
        for i, c in enumerate(candidates):        # keep the best ~90s selected
            if c.included and sum(x.duration_s for x in candidates[:i] if x.included) > 90:
                c.included = False
        return candidates

    # -- profile creation ----------------------------------------------------

    def create_profile(self, name: str, provider: str,
                       segments: list[CandidateSegment],
                       confirmed_own_voice: bool,
                       authorized: bool, language: str = "en") -> VoiceProfile:
        if not (confirmed_own_voice and authorized):
            raise NarratedDeckError(ErrorCode.VOICE_CONSENT_REQUIRED,
                                    "Voice profile creation needs your confirmation.",
                                    "Confirm the recordings are your own voice and that you "
                                    "authorize creating a local voice profile.")
        chosen = [s for s in segments if s.included]
        total = sum(s.duration_s for s in chosen)
        if total < MIN_TOTAL_REFERENCE_S:
            raise NarratedDeckError(ErrorCode.REFERENCE_AUDIO_TOO_SHORT,
                                    f"Only {total:.0f} seconds of clean speech were found; "
                                    f"at least {MIN_TOTAL_REFERENCE_S:.0f} seconds are needed.",
                                    "Use the built-in recorder to add 30–60 seconds of clean speech.")
        voice_id = f"{provider}:cloned:{uuid.uuid4().hex[:8]}"
        vdir = settings.voices_dir / voice_id.replace(":", "_")
        vdir.mkdir(parents=True, exist_ok=True)
        clips: list[ReferenceClip] = []
        for seg in chosen:
            normalized = vdir / f"{seg.segment_id}.wav"
            ffmpeg.loudness_normalize(seg.wav_path, normalized)
            clips.append(ReferenceClip(path=str(normalized), duration_s=seg.duration_s,
                                       snr_db=seg.snr_db, clipping_ratio=seg.clipping_ratio,
                                       silence_ratio=seg.silence_ratio, score=seg.score,
                                       source=seg.source))
        profile = VoiceProfile(voice_id=voice_id, name=name, provider=provider,
                               reference_clips=clips,
                               consent=VoiceConsent(confirmed_own_voice, authorized),
                               language=language)
        (vdir / "profile.json").write_text(json.dumps(asdict(profile), indent=2))
        return profile

    # -- profile management --------------------------------------------------

    def list_profiles(self) -> list[VoiceProfile]:
        profiles = []
        for pj in sorted(settings.voices_dir.glob("*/profile.json")):
            data = json.loads(pj.read_text())
            data["reference_clips"] = [ReferenceClip(**c) for c in data["reference_clips"]]
            data["consent"] = VoiceConsent(**data["consent"]) if data.get("consent") else None
            profiles.append(VoiceProfile(**data))
        return profiles

    def get_profile(self, voice_id: str) -> VoiceProfile | None:
        return next((p for p in self.list_profiles() if p.voice_id == voice_id), None)

    def delete_profile(self, voice_id: str) -> bool:
        vdir = settings.voices_dir / voice_id.replace(":", "_")
        if vdir.exists():
            shutil.rmtree(vdir)          # removes clips + metadata
            return True
        return False
