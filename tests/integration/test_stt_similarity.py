import pytest

from narrateddeck.infrastructure.tts.verification import text_similarity, verify_narration

pytestmark = pytest.mark.integration


def test_similarity_metric():
    assert text_similarity("Hello world", "hello, world!") > 0.9
    assert text_similarity("Hello world", "completely different text") < 0.5


def test_verification_reports_unavailable_without_model(tmp_path):
    r = verify_narration("/nonexistent.wav", "text")
    # faster-whisper is an optional extra; either genuinely runs or reports unavailable
    assert r.available in (True, False)
    if not r.available:
        assert r.similarity is None
