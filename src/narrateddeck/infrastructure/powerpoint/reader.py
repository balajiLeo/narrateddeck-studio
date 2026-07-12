"""PresentationReader: scans a .pptx package without modifying it."""
from __future__ import annotations

import hashlib
import posixpath
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from ...domain.narration.placeholder import is_missing, is_placeholder
from ...domain.presentations.models import DeckInfo, ExistingAudio, SlideInfo, SlideNarrationStatus
from .opc import open_package
from .xmlns import NS, RT_AUDIO, RT_MEDIA, RT_NOTES, RT_SLIDE

_A_T = f"{{{NS['a']}}}t"
_A_P = f"{{{NS['a']}}}p"
_A_BR = f"{{{NS['a']}}}br"


def file_fingerprint(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _rels_path(part_name: str) -> str:
    d, base = posixpath.split(part_name)
    return posixpath.join(d, "_rels", base + ".rels")


def _resolve(base_part: str, target: str) -> str:
    if target.startswith("/"):
        return target[1:]
    return posixpath.normpath(posixpath.join(posixpath.dirname(base_part), target))


def read_relationships(zf: zipfile.ZipFile, part_name: str) -> list[dict]:
    rp = _rels_path(part_name)
    if rp not in zf.namelist():
        return []
    root = ET.fromstring(zf.read(rp))
    return [
        {"id": r.get("Id"), "type": r.get("Type"), "target": r.get("Target"),
         "mode": r.get("TargetMode", "Internal")}
        for r in root
    ]


def extract_notes_paragraphs(zf: zipfile.ZipFile, notes_part: str) -> list[str]:
    """Paragraph list from the notes body placeholder, preserving order and
    intentional blank lines. Slide-number and header/footer placeholders are
    excluded."""
    root = ET.fromstring(zf.read(notes_part))
    paragraphs: list[str] = []
    for sp in root.iter(f"{{{NS['p']}}}sp"):
        ph = sp.find(f".//{{{NS['p']}}}nvSpPr/{{{NS['p']}}}nvPr/{{{NS['p']}}}ph")
        ph_type = ph.get("type", "") if ph is not None else ""
        if ph_type in ("sldNum", "hdr", "ftr", "dt", "sldImg"):
            continue
        if ph_type != "body":       # notes body only; skip stray shapes
            continue
        for para in sp.iter(_A_P):
            parts: list[str] = []
            for node in para.iter():
                if node.tag == _A_T and node.text:
                    parts.append(node.text)
                elif node.tag == _A_BR:
                    parts.append("\n")
            paragraphs.append("".join(parts).strip())
    # collapse leading/trailing empties, keep interior blanks (pause hints)
    while paragraphs and not paragraphs[0]:
        paragraphs.pop(0)
    while paragraphs and not paragraphs[-1]:
        paragraphs.pop()
    return paragraphs


def _slide_order(zf: zipfile.ZipFile) -> list[tuple[int, str]]:
    """[(slide_id, slide part name)] in presentation order."""
    pres = ET.fromstring(zf.read("ppt/presentation.xml"))
    rels = {r["id"]: r for r in read_relationships(zf, "ppt/presentation.xml")}
    out: list[tuple[int, str]] = []
    for sld in pres.iter(f"{{{NS['p']}}}sldId"):
        rid = sld.get(f"{{{NS['r']}}}id")
        rel = rels.get(rid)
        if rel and rel["type"] == RT_SLIDE:
            out.append((int(sld.get("id") or 0), _resolve("ppt/presentation.xml", rel["target"])))
    return out


def scan_deck(path: str | Path) -> DeckInfo:
    zf = open_package(path)
    warnings: list[str] = []
    slides: list[SlideInfo] = []
    names = set(zf.namelist())
    for number, (slide_id, part) in enumerate(_slide_order(zf), start=1):
        rels = read_relationships(zf, part)
        xml = zf.read(part)
        root = ET.fromstring(xml)
        info = SlideInfo(number=number, part_name=part, slide_id=slide_id)
        info.hidden = root.get("show") == "0"

        notes_rel = next((r for r in rels if r["type"] == RT_NOTES), None)
        if notes_rel:
            notes_part = _resolve(part, notes_rel["target"])
            if notes_part in names:
                info.notes_paragraphs = extract_notes_paragraphs(zf, notes_part)
                info.notes_text = "\n\n".join(p for p in info.notes_paragraphs)

        seen_media: set[str] = set()
        for rel in rels:
            if rel["type"] in (RT_AUDIO, RT_MEDIA) and rel["mode"] == "Internal":
                media = _resolve(part, rel["target"])
                if media in seen_media:
                    continue
                seen_media.add(media)
                if media in names:
                    info.existing_audio.append(ExistingAudio(
                        media_path=media, relationship_id=rel["id"],
                        size_bytes=zf.getinfo(media).file_size,
                        extension=media.rsplit(".", 1)[-1].lower()))

        timing = root.find(f"{{{NS['p']}}}timing")
        if timing is not None:
            non_media = [n for n in timing.iter(f"{{{NS['p']}}}cTn")
                         if n.get("presetClass") not in (None, "mediacall")]
            info.has_animations = len(non_media) > 0
        mc = "http://schemas.openxmlformats.org/markup-compatibility/2006"
        transitions = root.findall(f"{{{NS['p']}}}transition")
        for ac in root.findall(f"{{{mc}}}AlternateContent"):
            for variant in ac:
                transitions.extend(variant.findall(f"{{{NS['p']}}}transition"))
        adv = [int(t.get("advTm") or 0) for t in transitions if t.get("advTm") is not None]
        if adv:
            info.has_transition_timing = True
            info.transition_adv_ms = max(adv)

        if is_missing(info.notes_text):
            info.status = SlideNarrationStatus.MISSING_SCRIPT
        elif is_placeholder(info.notes_text):
            info.status = SlideNarrationStatus.PLACEHOLDER_SCRIPT
        else:
            info.status = SlideNarrationStatus.READY
        slides.append(info)

    if any(s.hidden for s in slides):
        hidden_count = sum(s.hidden for s in slides)
        warnings.append(f"{hidden_count} hidden slide(s) will be skipped during generation "
                        "unless included explicitly.")
    multi = [s.number for s in slides if len(s.existing_audio) > 1]
    if multi:
        warnings.append(f"Slides {multi} contain more than one audio object "
                        "(e.g. background music); review before replacing.")

    deck = DeckInfo(
        path=str(path), fingerprint=file_fingerprint(path),
        slide_count=len(slides),
        notes_count=sum(1 for s in slides if s.notes_text.strip()),
        existing_audio_count=sum(len(s.existing_audio) for s in slides),
        slides=slides, warnings=warnings)
    zf.close()
    return deck


def extract_audio(path: str | Path, out_dir: str | Path) -> dict[int, list[str]]:
    """Copy each slide's audio media out of the package (source untouched).
    Returns {slide_number: [extracted file paths]}."""
    deck = scan_deck(path)
    zf = open_package(path)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    result: dict[int, list[str]] = {}
    for slide in deck.slides:
        files: list[str] = []
        for i, audio in enumerate(slide.existing_audio, start=1):
            safe_ext = re.sub(r"[^a-z0-9]", "", audio.extension)[:4] or "bin"
            dest = out / f"slide{slide.number:03d}_{i}.{safe_ext}"
            dest.write_bytes(zf.read(audio.media_path))
            files.append(str(dest))
        if files:
            result[slide.number] = files
    zf.close()
    return result
