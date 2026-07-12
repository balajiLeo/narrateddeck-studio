"""Benchmarks (reported, not asserted-tight). Run with -m '' to include."""
import time

import pytest

from tests.conftest import real_deck

pytestmark = pytest.mark.integration


def test_benchmark_report(tmp_path, capsys):
    from narrateddeck.domain.narration.models import NarrationSettings
    from narrateddeck.infrastructure.powerpoint.interfaces import SlideNarration, TimingMode
    from narrateddeck.infrastructure.powerpoint.openxml_writer import OpenXmlPresentationWriter
    from narrateddeck.infrastructure.powerpoint.reader import scan_deck
    from narrateddeck.infrastructure.tts.base import SynthesisRequest, Voice
    from narrateddeck.infrastructure.tts.espeak_provider import EspeakNgProvider

    src = real_deck(0)
    results = {}

    t = time.perf_counter()
    deck = scan_deck(src)
    results["deck_scan_49_slides_s"] = round(time.perf_counter() - t, 2)

    provider = EspeakNgProvider()
    voice = Voice("espeak-ng:en-us", "d", "espeak-ng", "en")
    t = time.perf_counter()
    provider.synthesize(SynthesisRequest(((deck.slides[0].notes_text, 0),),
                                             voice, NarrationSettings(), (),
                                             str(tmp_path / "p.wav")))
    results["single_slide_preview_s"] = round(time.perf_counter() - t, 2)

    narrations = []
    t = time.perf_counter()
    for n in range(1, 11):
        rr = provider.synthesize(SynthesisRequest(
            ((deck.slides[n - 1].notes_text, 0),), voice, NarrationSettings(), (),
            str(tmp_path / f"b{n}.wav")))
        narrations.append(SlideNarration(n, rr.wav_path, rr.duration_s, replace_existing=True))
    results["ten_slide_generation_s"] = round(time.perf_counter() - t, 2)

    t = time.perf_counter()
    OpenXmlPresentationWriter().write(src, tmp_path / "bench.pptx", narrations,
                                      TimingMode.SELF_RUNNING)
    results["narrated_deck_export_s"] = round(time.perf_counter() - t, 2)

    print("\nBENCHMARKS", results)
    assert results["deck_scan_49_slides_s"] < 15
    assert results["narrated_deck_export_s"] < 60
