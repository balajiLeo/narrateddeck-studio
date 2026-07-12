"""Section-20 acceptance regression against the user-provided decks."""
import hashlib
import zipfile

import pytest

from narrateddeck.domain.narration.models import NarrationSettings
from narrateddeck.infrastructure.powerpoint.interfaces import SlideNarration, TimingMode
from narrateddeck.infrastructure.powerpoint.openxml_writer import OpenXmlPresentationWriter
from narrateddeck.infrastructure.powerpoint.reader import extract_audio, scan_deck
from narrateddeck.infrastructure.powerpoint.validator import PresentationValidator
from narrateddeck.infrastructure.tts.base import SynthesisRequest, Voice
from narrateddeck.infrastructure.tts.espeak_provider import EspeakNgProvider
from tests.conftest import real_deck

pytestmark = [pytest.mark.regression, pytest.mark.e2e]


def test_api_deck_scan_counts():
    deck = scan_deck(real_deck(0))
    assert deck.slide_count == 49
    assert deck.notes_count == 49
    assert deck.existing_audio_count == 49
    assert all(s.status.value == "ready" for s in deck.slides)


def test_sailpoint_deck_scan_counts():
    deck = scan_deck(real_deck(1))
    assert deck.slide_count == 30 and deck.notes_count == 30
    assert deck.existing_audio_count == 30


def test_existing_audio_extraction(tmp_path):
    extracted = extract_audio(real_deck(1), tmp_path)
    assert len(extracted) == 30
    assert all(len(files) == 1 for files in extracted.values())


def test_replace_and_validate_five_slides_both_modes(tmp_path):
    src = real_deck(0)
    before = hashlib.sha256(src.read_bytes()).hexdigest()
    provider = EspeakNgProvider()
    voice = Voice("espeak-ng:en-us", "Draft", "espeak-ng", "en")
    deck = scan_deck(src)
    narrations = []
    for n in (1, 2, 3, 4, 5):
        r = provider.synthesize(SynthesisRequest(
            ((deck.slides[n - 1].notes_text[:300], 0),), voice,
            NarrationSettings(), (), str(tmp_path / f"s{n}.wav")))
        narrations.append(SlideNarration(n, r.wav_path, r.duration_s, replace_existing=True))
    validator = PresentationValidator()
    for mode, name in ((TimingMode.PRESENTER, "presenter"), (TimingMode.SELF_RUNNING, "selfrun")):
        out = tmp_path / f"{name}.pptx"
        result = OpenXmlPresentationWriter().write(src, out, narrations, mode)
        report = validator.validate(out, src, result.narrated_slides)
        assert report.ok, (name, report.problems)
        if mode == TimingMode.SELF_RUNNING:
            xml = zipfile.ZipFile(out).read("ppt/slides/slide2.xml").decode()
            assert 'advTm=' in xml
    assert hashlib.sha256(src.read_bytes()).hexdigest() == before
