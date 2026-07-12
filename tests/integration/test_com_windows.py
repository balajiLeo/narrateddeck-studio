"""PowerPoint COM tests — run ONLY on a Windows machine with Microsoft
PowerPoint (self-hosted runner). Marker `com`; they are reported as skipped,
never passed, anywhere else."""
import sys

import pytest

from tests.conftest import real_deck

pytestmark = pytest.mark.com

requires_powerpoint = pytest.mark.skipif(
    sys.platform != "win32", reason="requires Windows + Microsoft PowerPoint")


@requires_powerpoint
def test_powerpoint_detected():
    from narrateddeck.infrastructure.powerpoint.com_writer import powerpoint_available
    assert powerpoint_available()


@requires_powerpoint
def test_openxml_output_opens_without_repair(tmp_path):
    """The critical L2 gate: a deck produced by OpenXmlPresentationWriter must
    open in real PowerPoint with DisplayAlerts suppressed-but-detected."""
    from narrateddeck.domain.narration.models import NarrationSettings
    from narrateddeck.infrastructure.powerpoint.com_writer import PowerPointComPresentationWriter
    from narrateddeck.infrastructure.powerpoint.interfaces import SlideNarration, TimingMode
    from narrateddeck.infrastructure.powerpoint.openxml_writer import OpenXmlPresentationWriter
    from narrateddeck.infrastructure.tts.base import SynthesisRequest, Voice
    from narrateddeck.infrastructure.tts.espeak_provider import EspeakNgProvider

    src = real_deck(0)
    r = EspeakNgProvider().synthesize(SynthesisRequest(
        (("COM validation narration.", 0),), Voice("espeak-ng:en-us", "d", "espeak-ng", "en"),
        NarrationSettings(), (), str(tmp_path / "n.wav")))
    out = tmp_path / "com_check.pptx"
    OpenXmlPresentationWriter().write(src, out,
                                      [SlideNarration(1, r.wav_path, r.duration_s,
                                                      replace_existing=True)],
                                      TimingMode.SELF_RUNNING)
    writer = PowerPointComPresentationWriter()
    result = writer.validate_openable(out)
    assert result["ok"] and result["slides"] == 49 and result["media_shapes"] >= 1


@requires_powerpoint
def test_com_embed_roundtrip(tmp_path):
    from narrateddeck.domain.narration.models import NarrationSettings
    from narrateddeck.infrastructure.powerpoint.com_writer import PowerPointComPresentationWriter
    from narrateddeck.infrastructure.powerpoint.interfaces import SlideNarration
    from narrateddeck.infrastructure.tts.base import SynthesisRequest, Voice
    from narrateddeck.infrastructure.tts.espeak_provider import EspeakNgProvider

    src = real_deck(1)
    r = EspeakNgProvider().synthesize(SynthesisRequest(
        (("COM embed roundtrip.", 0),), Voice("espeak-ng:en-us", "d", "espeak-ng", "en"),
        NarrationSettings(), (), str(tmp_path / "n.wav")))
    out = tmp_path / "com_embedded.pptx"
    writer = PowerPointComPresentationWriter()
    writer.write(src, out, [SlideNarration(1, str(tmp_path / "n.wav"), r.duration_s)])
    check = writer.validate_openable(out)
    assert check["ok"] and check["media_shapes"] >= 1
