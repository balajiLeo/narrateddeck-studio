"""Regression matrix over synthetic fixture decks: scan -> embed -> validate.
Uses the real espeak-ng provider for audio (no mocks)."""
from pathlib import Path

import pytest

from narrateddeck.domain.narration.models import NarrationSettings
from narrateddeck.errors import ErrorCode, NarratedDeckError
from narrateddeck.infrastructure.powerpoint.interfaces import SlideNarration, TimingMode
from narrateddeck.infrastructure.powerpoint.openxml_writer import OpenXmlPresentationWriter
from narrateddeck.infrastructure.powerpoint.reader import scan_deck
from narrateddeck.infrastructure.powerpoint.validator import PresentationValidator
from narrateddeck.infrastructure.tts.base import SynthesisRequest, Voice
from narrateddeck.infrastructure.tts.espeak_provider import EspeakNgProvider

pytestmark = pytest.mark.regression

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "generated"
_provider = EspeakNgProvider()
_voice = Voice("espeak-ng:en-us", "Draft", "espeak-ng", "en")


def _tts(text: str, out: Path) -> tuple[str, float]:
    r = _provider.synthesize(SynthesisRequest(((text, 0),), _voice,
                                              NarrationSettings(), (), str(out)))
    return r.wav_path, r.duration_s


def _embed_and_validate(src: Path, tmp: Path, slides: list[int],
                        mode=TimingMode.PRESENTER, replace=False) -> None:
    wav, dur = _tts("Regression narration for this fixture deck.", tmp / "n.wav")
    narrations = [SlideNarration(n, wav, dur, replace_existing=replace) for n in slides]
    out = tmp / f"out_{src.stem}.pptx"
    result = OpenXmlPresentationWriter().write(src, out, narrations, mode)
    report = PresentationValidator().validate(out, src, result.narrated_slides)
    assert report.ok, report.problems


def test_one_slide_with_notes(tmp_path):
    deck = scan_deck(FIXTURES / "01_one_slide_notes.pptx")
    assert deck.slide_count == 1 and deck.notes_count == 1
    _embed_and_validate(FIXTURES / "01_one_slide_notes.pptx", tmp_path, [1])


def test_multiple_slides_with_notes(tmp_path):
    deck = scan_deck(FIXTURES / "02_multi_notes.pptx")
    assert deck.notes_count == 5
    _embed_and_validate(FIXTURES / "02_multi_notes.pptx", tmp_path, [1, 2, 3, 4, 5])


def test_slides_without_notes_marked_missing():
    deck = scan_deck(FIXTURES / "03_no_notes.pptx")
    assert all(s.status.value == "missing_script" for s in deck.slides)


def test_placeholder_detection():
    deck = scan_deck(FIXTURES / "04_placeholders.pptx")
    statuses = [s.status.value for s in deck.slides]
    assert statuses == ["placeholder_script", "placeholder_script",
                        "placeholder_script", "ready"]


def test_hyperlinks_preserved(tmp_path):
    src = FIXTURES / "05_hyperlinks.pptx"
    _embed_and_validate(src, tmp_path, [1])
    import zipfile
    out = tmp_path / "out_05_hyperlinks.pptx"
    rels = zipfile.ZipFile(out).read("ppt/slides/_rels/slide1.xml.rels")
    assert b"https://example.com" in rels


def test_images_preserved(tmp_path):
    _embed_and_validate(FIXTURES / "06_images.pptx", tmp_path, [1])


def test_hidden_slides_detected():
    deck = scan_deck(FIXTURES / "07_hidden.pptx")
    assert deck.slides[1].hidden and not deck.slides[0].hidden
    assert deck.warnings


def test_charts_preserved(tmp_path):
    _embed_and_validate(FIXTURES / "10_chart.pptx", tmp_path, [1])


def test_unicode_notes():
    deck = scan_deck(FIXTURES / "09_unicode.pptx")
    assert "München" in deck.slides[0].notes_text
    assert "中文" in deck.slides[0].notes_text


def test_existing_transition_merge_rule(tmp_path):
    src = FIXTURES / "11_transitions.pptx"
    wav, dur = _tts("Short.", tmp_path / "s.wav")     # ~1s << existing 5s advTm
    out = tmp_path / "out_trans.pptx"
    result = OpenXmlPresentationWriter().write(
        src, out, [SlideNarration(1, wav, dur)], TimingMode.SELF_RUNNING)
    assert any("merged" in w for w in result.warnings)
    import re
    import zipfile
    xml = zipfile.ZipFile(out).read("ppt/slides/slide1.xml").decode()
    adv = [int(v) for v in re.findall(r'advTm="(\d+)"', xml)]
    assert all(v == 5000 for v in adv)        # kept the longer original


def test_long_narration_chunks(tmp_path):
    deck = scan_deck(FIXTURES / "08_long_narration.pptx")
    from narrateddeck.domain.narration.pipeline import prepare_script
    p = prepare_script(deck.slides[0].notes_text)
    assert len(p.chunks) > 5


def test_corrupt_deck_friendly_error():
    with pytest.raises(NarratedDeckError) as e:
        scan_deck(FIXTURES / "90_corrupt.pptx")
    assert e.value.code == ErrorCode.INVALID_FILE
    assert "corrupt" in e.value.message


def test_password_protected_friendly_error():
    with pytest.raises(NarratedDeckError) as e:
        scan_deck(FIXTURES / "91_protected.pptx")
    assert e.value.code == ErrorCode.ENCRYPTED_PRESENTATION


def test_macro_deck_rejected_per_policy():
    with pytest.raises(NarratedDeckError) as e:
        scan_deck(FIXTURES / "92_macro.pptm")
    assert e.value.code == ErrorCode.UNSUPPORTED_FORMAT


def test_source_never_modified(tmp_path):
    import hashlib
    src = FIXTURES / "02_multi_notes.pptx"
    before = hashlib.sha256(src.read_bytes()).hexdigest()
    _embed_and_validate(src, tmp_path, [1, 3])
    assert hashlib.sha256(src.read_bytes()).hexdigest() == before


def test_original_notes_preserved_in_output(tmp_path):
    src = FIXTURES / "02_multi_notes.pptx"
    _embed_and_validate(src, tmp_path, [2])
    out_deck = scan_deck(tmp_path / "out_02_multi_notes.pptx")
    assert out_deck.slides[1].notes_text == scan_deck(src).slides[1].notes_text
