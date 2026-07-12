"""My Voice creation from the real deck's recorded narration (section 20.4)."""
import pytest

from narrateddeck.application.services.voice_service import VoiceService
from narrateddeck.errors import ErrorCode, NarratedDeckError
from tests.conftest import real_deck

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def candidates():
    return VoiceService().extract_candidates(str(real_deck(1)))


def test_candidates_extracted_and_scored(candidates):
    assert len(candidates) > 20
    included = [c for c in candidates if c.included]
    assert included and sum(c.duration_s for c in included) >= 20
    assert all(c.score >= 55 for c in included)
    assert all(c.snr_db > 15 for c in included)


def test_consent_gate(candidates):
    svc = VoiceService()
    with pytest.raises(NarratedDeckError) as e:
        svc.create_profile("My Voice", "chatterbox", candidates, False, True)
    assert e.value.code == ErrorCode.VOICE_CONSENT_REQUIRED


def test_profile_create_and_delete(candidates):
    svc = VoiceService()
    profile = svc.create_profile("My Voice", "chatterbox", candidates, True, True)
    assert profile.consent and profile.consent.confirmed_own_voice
    assert svc.get_profile(profile.voice_id)
    from pathlib import Path
    clip = Path(profile.reference_clips[0].path)
    assert clip.exists()
    assert svc.delete_profile(profile.voice_id)
    assert not clip.exists()                    # all artifacts removed
    assert svc.get_profile(profile.voice_id) is None


def test_insufficient_audio_error(tmp_path):
    svc = VoiceService()
    with pytest.raises(NarratedDeckError) as e:
        svc.create_profile("My Voice", "chatterbox", [], True, True)
    assert e.value.code == ErrorCode.REFERENCE_AUDIO_TOO_SHORT
