"""Builds the synthetic regression fixture decks (python-pptx, dev-only dep).

Covers the testable-in-CI classes of the section-19 matrix; classes requiring
PowerPoint-authored content (SmartArt, embedded video, macro) are represented
by the real acceptance decks and the Windows runner suite."""
from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

from pptx import Presentation
from pptx.util import Inches


def _deck(path: Path, notes: list[str | None], titles: list[str] | None = None) -> None:
    prs = Presentation()
    for i, note in enumerate(notes):
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = (titles[i] if titles else f"Slide {i + 1} title")
        slide.placeholders[1].text = f"Body text for slide {i + 1}"
        if note is not None:
            slide.notes_slide.notes_text_frame.text = note
    prs.save(path)


def build_all(out: Path) -> dict[str, Path]:
    out.mkdir(parents=True, exist_ok=True)
    decks: dict[str, Path] = {}

    decks["one_slide_notes"] = out / "01_one_slide_notes.pptx"
    _deck(decks["one_slide_notes"], ["A single narrated slide about testing."])

    decks["multi_notes"] = out / "02_multi_notes.pptx"
    _deck(decks["multi_notes"], [f"Narration for slide {i}." for i in range(1, 6)])

    decks["no_notes"] = out / "03_no_notes.pptx"
    _deck(decks["no_notes"], [None, None, None])

    decks["placeholders"] = out / "04_placeholders.pptx"
    _deck(decks["placeholders"], ["Slide 1", "TBD", "Add narration here", "Real narration text."])

    decks["hyperlinks"] = out / "05_hyperlinks.pptx"
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "Links"
    para = slide.placeholders[1].text_frame.paragraphs[0]
    run = para.add_run()
    run.text = "Visit example"
    run.hyperlink.address = "https://example.com"
    slide.notes_slide.notes_text_frame.text = "See https://example.com for details."
    prs.save(decks["hyperlinks"])

    decks["images"] = out / "06_images.pptx"
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    icon = Path(__file__).resolve().parents[2] / \
        "src/narrateddeck/infrastructure/powerpoint/assets/audio_icon.png"
    slide.shapes.add_picture(str(icon), Inches(1), Inches(1))
    slide.notes_slide.notes_text_frame.text = "A slide with an image."
    prs.save(decks["images"])

    decks["hidden"] = out / "07_hidden.pptx"
    _deck(decks["hidden"], ["Visible.", "Hidden slide narration."])
    _set_hidden(decks["hidden"], slide_index=2)

    decks["long_narration"] = out / "08_long_narration.pptx"
    long_text = " ".join(f"Sentence number {i} of a very long narration script." for i in range(1, 120))
    _deck(decks["long_narration"], [long_text])

    decks["unicode"] = out / "09_unicode.pptx"
    _deck(decks["unicode"], ["Grüße aus München — テスト 中文 नमस्ते こんにちは."])

    decks["chart"] = out / "10_chart.pptx"
    _chart_deck(decks["chart"])

    decks["transitions"] = out / "11_transitions.pptx"
    _deck(decks["transitions"], ["Slide with transition timing."])
    _add_transition(decks["transitions"])

    corrupt = out / "90_corrupt.pptx"
    corrupt.write_bytes(b"PK\x03\x04 this is not really a zip file .....")
    decks["corrupt"] = corrupt

    fake_protected = out / "91_protected.pptx"
    fake_protected.write_bytes(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 64)
    decks["protected"] = fake_protected

    macro = out / "92_macro.pptm"
    shutil.copy2(decks["one_slide_notes"], macro)
    decks["macro"] = macro
    return decks


def _set_hidden(path: Path, slide_index: int) -> None:
    tmp = path.with_suffix(".tmp")
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == f"ppt/slides/slide{slide_index}.xml":
                data = data.replace(b"<p:sld ", b'<p:sld show="0" ', 1)
            zout.writestr(item, data)
    tmp.replace(path)


def _add_transition(path: Path) -> None:
    tmp = path.with_suffix(".tmp")
    trans = (b'<p:transition xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
             b'spd="med" advClick="1" advTm="5000"><p:fade/></p:transition>')
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "ppt/slides/slide1.xml":
                data = data.replace(b"</p:sld>", trans + b"</p:sld>")
            zout.writestr(item, data)
    tmp.replace(path)


def _chart_deck(path: Path) -> None:
    from pptx.chart.data import CategoryChartData
    from pptx.enum.chart import XL_CHART_TYPE
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    data = CategoryChartData()
    data.categories = ["A", "B", "C"]
    data.add_series("Series 1", (1.0, 2.0, 3.0))
    slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(1), Inches(1),
                           Inches(6), Inches(4), data)
    slide.notes_slide.notes_text_frame.text = "This slide contains a chart."
    prs.save(path)


if __name__ == "__main__":
    built = build_all(Path(__file__).parent / "generated")
    print(f"built {len(built)} fixture decks")
