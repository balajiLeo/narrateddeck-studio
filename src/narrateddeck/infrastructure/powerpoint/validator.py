"""PresentationValidator — structural validation of an exported deck."""
from __future__ import annotations

import posixpath
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree as ET

from .opc import open_package
from .reader import _resolve, _slide_order, read_relationships
from .xmlns import NS, RT_AUDIO, RT_MEDIA


@dataclass
class ValidationReport:
    ok: bool = True
    checks: dict[str, bool] = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)

    def record(self, name: str, passed: bool, problem: str = "") -> None:
        self.checks[name] = self.checks.get(name, True) and passed
        if not passed:
            self.ok = False
            if problem:
                self.problems.append(problem)


class PresentationValidator:
    def validate(
        self,
        output: str | Path,
        source: str | Path | None = None,
        narrated_slides: list[int] | None = None,
    ) -> ValidationReport:
        rep = ValidationReport()
        zf = open_package(output)
        names = set(zf.namelist())

        rep.record("zip_integrity", zf.testzip() is None, "ZIP integrity check failed")

        for name in names:
            if name.endswith((".xml", ".rels")):
                try:
                    ET.fromstring(zf.read(name))
                except ET.ParseError as exc:
                    rep.record("xml_validity", False, f"{name}: {exc}")
        rep.record("xml_validity", True)

        # every internal relationship target must exist
        for name in [n for n in names if n.endswith(".rels")]:
            base = posixpath.dirname(posixpath.dirname(name))
            base_name = posixpath.basename(name)
            src_part = posixpath.join(base, base_name[:-5]) if base_name != ".rels" else base
            root = ET.fromstring(zf.read(name))
            for rel in root:
                if rel.get("TargetMode", "Internal") != "Internal":
                    continue
                target = _resolve(src_part or "x", rel.get("Target") or "")
                if target not in names:
                    rep.record("relationships_resolve", False, f"{name}: missing target {target}")
        rep.record("relationships_resolve", True)

        # content types must cover every extension
        ct = ET.fromstring(zf.read("[Content_Types].xml"))
        defaults = {(d.get("Extension") or "").lower() for d in ct.findall(f"{{{NS['ct']}}}Default")}
        overrides = {o.get("PartName") for o in ct.findall(f"{{{NS['ct']}}}Override")}
        for name in names:
            if name == "[Content_Types].xml" or name.endswith("/"):
                continue
            ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""  # noqa: E501
            if ext not in defaults and f"/{name}" not in overrides:
                rep.record("content_types", False, f"no content type for {name}")
        rep.record("content_types", True)

        order = _slide_order(zf)
        for number in narrated_slides or []:
            slide_id, part = order[number - 1]
            rels = read_relationships(zf, part)
            audio_rels = [r for r in rels if r["type"] == RT_AUDIO]
            media_rels = [r for r in rels if r["type"] == RT_MEDIA]
            ok_rel = (bool(audio_rels) and bool(media_rels)
                      and all(r["mode"] == "Internal" for r in audio_rels + media_rels))
            rep.record("audio_embedded", ok_rel, f"slide {number}: audio relationships missing or external")
            if audio_rels:
                target = _resolve(part, audio_rels[-1]["target"])
                rep.record("audio_media_exists", target in names and zf.getinfo(target).file_size > 1000,
                           f"slide {number}: media part missing or empty")

            root = ET.fromstring(zf.read(part))
            pics = [pic for pic in root.iter(f"{{{NS['p']}}}pic")
                    if pic.find(f"{{{NS['p']}}}nvPicPr/{{{NS['p']}}}nvPr/{{{NS['a']}}}audioFile") is not None]
            rep.record("audio_shape_present", bool(pics), f"slide {number}: no audio shape")

            timing = root.find(f"{{{NS['p']}}}timing")
            has_autoplay = timing is not None and any(
                cmd.get("cmd", "").startswith("playFrom") for cmd in timing.iter(f"{{{NS['p']}}}cmd"))
            rep.record("autoplay_configured", has_autoplay, f"slide {number}: no autoplay command")
            media_nodes = list(timing.iter(f"{{{NS['p']}}}cMediaNode")) if timing is not None else []
            rep.record("icon_hidden", any(n.get("showWhenStopped") == "0" for n in media_nodes),
                       f"slide {number}: icon not hidden")
            audios = list(timing.iter(f"{{{NS['p']}}}audio")) if timing is not None else []
            rep.record("narration_flag", any(a.get("isNarration") == "1" for a in audios),
                       f"slide {number}: isNarration flag missing")
            [n for n in media_nodes if n.get("repeatCount") not in (None, "1000")]
            rep.record("no_looping", all(n.get("repeatCount") is None for n in media_nodes),
                       f"slide {number}: unexpected looping configuration")

        if source is not None:
            zsrc = open_package(source)
            src_names = set(zsrc.namelist())
            touched = set()
            if narrated_slides:
                for number in narrated_slides:
                    _, part = order[number - 1]
                    touched.add(part)
                    touched.add(posixpath.join(posixpath.dirname(part), "_rels", posixpath.basename(part) + ".rels"))
            touched.add("[Content_Types].xml")
            for name in src_names & names - touched:
                if zsrc.getinfo(name).CRC != zf.getinfo(name).CRC:
                    rep.record("unrelated_parts_unchanged", False, f"{name} changed unexpectedly")
            rep.record("unrelated_parts_unchanged", True)
            missing = src_names - names
            # replaced audio media may legitimately be gone
            unexplained = {m for m in missing if not m.startswith("ppt/media/")}
            rep.record("no_parts_lost", not unexplained, f"missing parts: {sorted(unexplained)[:5]}")
            zsrc.close()

        zf.close()
        return rep
