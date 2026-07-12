import pytest

from narrateddeck.config import Settings
from narrateddeck.errors import ErrorCode, NarratedDeckError

pytestmark = pytest.mark.unit


def test_error_carries_diagnostics():
    e = NarratedDeckError(ErrorCode.TTS_GENERATION_FAILED, "msg", "fix it", slide_number=4)
    d = e.to_dict()
    assert d["code"] == "NDS-4003" and d["slide_number"] == 4 and len(d["diagnostic_id"]) == 12


def test_error_codes_unique():
    values = [c.value for c in ErrorCode]
    assert len(values) == len(set(values))


def test_settings_paths_derive_from_root(tmp_path, monkeypatch):
    s = Settings(data_root=tmp_path)
    assert str(s.projects_dir).startswith(str(tmp_path))
    s.ensure_dirs()
    assert s.voices_dir.exists() and s.models_dir.exists()


def test_repetition_detector():
    from narrateddeck.infrastructure.tts.base import detect_repetition
    looped = ("the quick brown fox jumps over the lazy dog and then " * 4)
    assert detect_repetition(looped)
    assert not detect_repetition("A perfectly normal sentence with no loops at all.")
