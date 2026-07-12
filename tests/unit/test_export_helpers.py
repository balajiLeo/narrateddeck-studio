import pytest

from narrateddeck.application.services.export_service import sanitize_filename
from narrateddeck.application.services.narration_service import generation_hash
from narrateddeck.domain.narration.models import PRESETS, NarrationSettings

pytestmark = pytest.mark.unit


def test_sanitize_filename():
    assert sanitize_filename('bad<>:"/\\|?*name') == "bad_________name"
    assert sanitize_filename("  ") == "narrated"


def test_generation_hash_changes_with_inputs():
    s = NarrationSettings()
    h1 = generation_hash("text", "v1", s)
    assert h1 == generation_hash("text", "v1", s)
    assert h1 != generation_hash("text2", "v1", s)
    assert h1 != generation_hash("text", "v2", s)
    assert h1 != generation_hash("text", "v1", NarrationSettings(speed=1.2))


def test_presets_complete():
    assert set(PRESETS) == {"natural", "professional_instructor", "conversational",
                            "energetic", "calm", "storytelling",
                            "technical_explanation", "dramatic"}
    for p in PRESETS.values():
        assert 0.5 <= p.speed <= 2.0 and 0 <= p.expressiveness <= 1
