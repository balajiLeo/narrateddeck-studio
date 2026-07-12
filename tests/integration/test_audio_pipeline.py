import wave
from pathlib import Path

import pytest

from narrateddeck.domain.narration.models import NarrationSettings
from narrateddeck.infrastructure.audio import ffmpeg
from narrateddeck.infrastructure.audio.analysis import analyze_wav, split_speech_segments
from narrateddeck.infrastructure.audio.pipeline import postprocess_narration
from narrateddeck.infrastructure.tts.base import SynthesisRequest, Voice
from narrateddeck.infrastructure.tts.espeak_provider import EspeakNgProvider

pytestmark = pytest.mark.integration
VOICE = Voice("espeak-ng:en-us", "Draft", "espeak-ng", "en")


def _speech(tmp: Path, text="Hello, this is a pipeline test of narrated deck studio.") -> Path:
    out = tmp / "raw.wav"
    EspeakNgProvider().synthesize(SynthesisRequest(((text, 0),), VOICE,
                                                   NarrationSettings(), (), str(out)))
    return out


def test_ffmpeg_available():
    assert ffmpeg.ffmpeg_available()


def test_postprocess_targets(tmp_path):
    raw = _speech(tmp_path)
    p = postprocess_narration(raw, tmp_path / "final", trailing_silence_ms=500)
    assert Path(p.wav_path).exists() and Path(p.m4a_path).exists()   # lossless WAV retained
    assert 2 < p.duration_s < 15
    assert p.integrated_lufs is not None and -21 <= p.integrated_lufs <= -15
    info = ffmpeg.probe(p.m4a_path)["streams"][0]
    assert info["codec_name"] == "aac" and int(info["channels"]) == 1


def test_silence_rejected(tmp_path):
    silent = tmp_path / "silent.wav"
    with wave.open(str(silent), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050)
        w.writeframes(b"\x00\x00" * 22050 * 3)
    from narrateddeck.errors import NarratedDeckError
    with pytest.raises(NarratedDeckError):
        postprocess_narration(silent, tmp_path / "out")


def test_analysis_metrics(tmp_path):
    raw = _speech(tmp_path)
    m = analyze_wav(raw)
    assert m.duration_s > 1 and m.speech_ratio > 0.3 and m.snr_db > 10
    assert m.clipping_ratio < 0.01
    assert m.score() > 50


def test_vad_segments(tmp_path):
    long = tmp_path / "long.wav"
    EspeakNgProvider().synthesize(SynthesisRequest(
        (("This is segment one of the recording, spoken clearly and long enough to matter for testing. "
          "It keeps going with several sentences to pass the minimum duration threshold for a reference clip.", 0),),
        VOICE, NarrationSettings(), (), str(long)))
    segments = split_speech_segments(long, min_s=2.0)
    assert segments and all(e - s >= 2.0 for s, e in segments)
