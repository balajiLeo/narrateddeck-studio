"""OpenXmlPresentationWriter — package-safe narration embedding.

Replicates the exact structure PowerPoint's own Record Slide Show writes
(verified against a PowerPoint-recorded deck):

* media part  ppt/media/mediaN.<ext>
* two slide relationships (msoffice 2007 'media' + officeDocument 'audio')
* <p:pic> shape with <a:audioFile r:link=…/> and <p14:media r:embed=…/>
* <p:timing> tree: mediacall playFrom(0.0) on slide entry, <p:audio
  isNarration="1"> / <p:cMediaNode vol="80000" showWhenStopped="0">
* self-running mode: <p:transition advTm="…"> per slide

All untouched parts are copied byte-for-byte. The source file is opened
read-only and never modified."""
from __future__ import annotations

import posixpath
import re
import shutil
import zipfile
from importlib import resources
from pathlib import Path

from lxml import etree

from ...config import settings
from ...errors import ErrorCode, NarratedDeckError
from .interfaces import EmbedResult, SlideNarration, TimingMode
from .opc import open_package
from .reader import _resolve, _slide_order
from .xmlns import AUDIO_CONTENT_TYPES, NS, RT_AUDIO, RT_IMAGE, RT_MEDIA

_P = NS["p"]
_A = NS["a"]
_R = NS["r"]
_REL = NS["rel"]
_CT = NS["ct"]

_PIC_TEMPLATE = """<p:pic xmlns:p="{p}" xmlns:a="{a}" xmlns:r="{r}">
<p:nvPicPr><p:cNvPr id="{shape_id}" name="Narration {n}"><a:hlinkClick r:id="" action="ppaction://media"/></p:cNvPr>
<p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr>
<p:nvPr><a:audioFile r:link="{rid_audio}"/><p:extLst><p:ext uri="{{DAA4B4D4-6D71-4841-9C94-3DE7FCFB9230}}"><p14:media xmlns:p14="{p14}" r:embed="{rid_media}"/></p:ext></p:extLst></p:nvPr></p:nvPicPr>
<p:blipFill><a:blip r:embed="{rid_icon}"/><a:stretch><a:fillRect/></a:stretch></p:blipFill>
<p:spPr><a:xfrm><a:off x="9906000" y="6172200"/><a:ext cx="342900" cy="342900"/></a:xfrm>
<a:prstGeom prst="ellipse"><a:avLst/></a:prstGeom></p:spPr></p:pic>"""

_TIMING_TEMPLATE = """<p:timing xmlns:p="{p}" xmlns:a="{a}"><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst><p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst><p:par><p:cTn id="3" fill="hold"><p:stCondLst><p:cond delay="indefinite"/><p:cond evt="onBegin" delay="0"><p:tn val="2"/></p:cond></p:stCondLst><p:childTnLst><p:par><p:cTn id="4" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst><p:par><p:cTn id="5" presetID="1" presetClass="mediacall" presetSubtype="0" fill="hold" nodeType="afterEffect"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst><p:cmd type="call" cmd="playFrom(0.0)"><p:cBhvr><p:cTn id="6" dur="1" fill="hold"/><p:tgtEl><p:spTgt spid="{shape_id}"/></p:tgtEl></p:cBhvr></p:cmd></p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn><p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst><p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst></p:seq><p:audio isNarration="1"><p:cMediaNode vol="80000" showWhenStopped="0"><p:cTn id="7" fill="hold" display="0"><p:stCondLst><p:cond delay="indefinite"/></p:stCondLst><p:endCondLst><p:cond evt="onStopAudio" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:endCondLst></p:cTn><p:tgtEl><p:spTgt spid="{shape_id}"/></p:tgtEl></p:cMediaNode></p:audio></p:childTnLst></p:cTn></p:par></p:tnLst></p:timing>"""


def _icon_bytes() -> bytes:
    return (resources.files("narrateddeck.infrastructure.powerpoint") / "assets/audio_icon.png").read_bytes()


class OpenXmlPresentationWriter:
    """Package-level writer. Stateless; one call per export."""

    def write(
        self,
        source: str | Path,
        output: str | Path,
        narrations: list[SlideNarration],
        mode: TimingMode = TimingMode.PRESENTER,
        padding_ms: int | None = None,
    ) -> EmbedResult:
        source, output = Path(source), Path(output)
        if source.resolve() == output.resolve():
            raise NarratedDeckError(ErrorCode.EMBEDDING_FAILED,
                                    "Output must be a new file; the original deck is never overwritten.",
                                    "Choose a different output location.")
        free = shutil.disk_usage(output.parent).free
        need = source.stat().st_size + sum(Path(n.audio_path).stat().st_size for n in narrations) + (64 << 20)
        if free < need:
            raise NarratedDeckError(ErrorCode.INSUFFICIENT_DISK_SPACE,
                                    "There is not enough free disk space to write the narrated deck.",
                                    f"Free at least {need // (1 << 20)} MB and try again.")
        padding = settings.self_running_padding_ms if padding_ms is None else max(250, min(int(padding_ms), 1500))

        zin = open_package(source)
        by_number = {n.slide_number: n for n in narrations}
        order = _slide_order(zin)
        if any(num < 1 or num > len(order) for num in by_number):
            raise NarratedDeckError(ErrorCode.EMBEDDING_FAILED, "A narration refers to a slide that does not exist.",
                                    "Rescan the deck and regenerate.")

        result = EmbedResult(output_path=str(output))
        modified: dict[str, bytes] = {}
        added: dict[str, bytes] = {}
        removed: set[str] = set()

        media_index = self._next_media_index(zin)
        icon_part = f"ppt/media/image{self._next_image_index(zin)}.png"
        added[icon_part] = _icon_bytes()

        exts = {"png"}
        for number, (_slide_id, part) in enumerate(order, start=1):
            if number not in by_number:
                continue
            narration = by_number[number]
            audio = Path(narration.audio_path)
            ext = audio.suffix.lower().lstrip(".")
            if ext not in AUDIO_CONTENT_TYPES:
                raise NarratedDeckError(ErrorCode.EMBEDDING_FAILED,
                                        f"Slide {number}: audio format '.{ext}' cannot be embedded.",
                                        "Use WAV, MP3 or M4A narration audio.", slide_number=number)
            exts.add(ext)
            media_part = f"ppt/media/media{media_index}.{ext}"
            media_index += 1
            added[media_part] = audio.read_bytes()

            slide_xml, rels_xml, slide_removed, warn = self._embed_into_slide(
                zin, part, media_part, icon_part, narration, mode, padding)
            modified[part] = slide_xml
            modified[posixpath.join(posixpath.dirname(part), "_rels", posixpath.basename(part) + ".rels")] = rels_xml
            removed |= slide_removed
            result.warnings += warn
            result.narrated_slides.append(number)
            if slide_removed:
                result.replaced_slides.append(number)

        modified["[Content_Types].xml"] = self._patch_content_types(zin, exts)

        # media parts still referenced elsewhere must not be removed
        removed = {p for p in removed if not self._still_referenced(zin, p, modified)}

        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                name = item.filename
                if name in removed:
                    continue
                data = modified.get(name)
                if data is None:
                    zout.writestr(item, zin.read(name))       # byte-for-byte copy
                else:
                    zout.writestr(name, data)
            for name, data in added.items():
                zout.writestr(name, data)
        zin.close()
        return result

    # ---------- helpers ----------

    @staticmethod
    def _next_media_index(zin: zipfile.ZipFile) -> int:
        nums = [int(m.group(1)) for n in zin.namelist()
                if (m := re.match(r"ppt/media/media(\d+)\.", n))]
        return max(nums, default=0) + 1

    @staticmethod
    def _next_image_index(zin: zipfile.ZipFile) -> int:
        nums = [int(m.group(1)) for n in zin.namelist()
                if (m := re.match(r"ppt/media/image(\d+)\.", n))]
        return max(nums, default=0) + 1

    @staticmethod
    def _still_referenced(zin: zipfile.ZipFile, part: str, modified: dict[str, bytes]) -> bool:
        target_name = posixpath.basename(part)
        for name in zin.namelist():
            if not name.endswith(".rels"):
                continue
            data = modified.get(name) or zin.read(name)
            if target_name.encode() in data and name not in modified:
                return True
            if name in modified and target_name.encode() in modified[name]:
                return True
        return False

    def _patch_content_types(self, zin: zipfile.ZipFile, exts: set[str]) -> bytes:
        root = etree.fromstring(zin.read("[Content_Types].xml"))
        existing = {d.get("Extension").lower() for d in root.findall(f"{{{_CT}}}Default")}
        mapping = dict(AUDIO_CONTENT_TYPES, png="image/png")
        for ext in sorted(exts):
            if ext not in existing:
                el = etree.SubElement(root, f"{{{_CT}}}Default")
                el.set("Extension", ext)
                el.set("ContentType", mapping[ext])
        return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)

    def _embed_into_slide(
        self, zin: zipfile.ZipFile, part: str, media_part: str, icon_part: str,
        narration: SlideNarration, mode: TimingMode, padding_ms: int,
    ) -> tuple[bytes, bytes, set[str], list[str]]:
        warnings: list[str] = []
        slide = etree.fromstring(zin.read(part))
        rels_name = posixpath.join(posixpath.dirname(part), "_rels", posixpath.basename(part) + ".rels")
        rels = etree.fromstring(zin.read(rels_name))
        removed_parts: set[str] = set()

        if narration.replace_existing:
            removed_parts |= self._remove_existing_audio(slide, rels, part, warnings, narration.slide_number)

        rid_media = self._add_rel(rels, RT_MEDIA, self._rel_target(part, media_part))
        rid_audio = self._add_rel(rels, RT_AUDIO, self._rel_target(part, media_part))
        rid_icon = self._reuse_or_add_rel(rels, RT_IMAGE, self._rel_target(part, icon_part))

        shape_id = self._next_shape_id(slide)
        pic = etree.fromstring(_PIC_TEMPLATE.format(
            p=_P, a=_A, r=_R, p14=NS["p14"], shape_id=shape_id, n=narration.slide_number,
            rid_audio=rid_audio, rid_media=rid_media, rid_icon=rid_icon))
        sp_tree = slide.find(f"{{{_P}}}cSld/{{{_P}}}spTree")
        sp_tree.append(pic)

        self._install_timing(slide, shape_id, narration, warnings)

        auto = narration.auto_advance if narration.auto_advance is not None else (mode == TimingMode.SELF_RUNNING)
        if auto:
            self._set_auto_advance(slide, int(narration.duration_s * 1000) + padding_ms, warnings, narration.slide_number)

        return (etree.tostring(slide, xml_declaration=True, encoding="UTF-8", standalone=True),
                etree.tostring(rels, xml_declaration=True, encoding="UTF-8", standalone=True),
                removed_parts, warnings)

    @staticmethod
    def _rel_target(slide_part: str, media_part: str) -> str:
        return posixpath.relpath(media_part, posixpath.dirname(slide_part)).replace("\\", "/")

    @staticmethod
    def _add_rel(rels: etree._Element, rtype: str, target: str) -> str:
        nums = [int(m.group(1)) for r in rels if (m := re.match(r"rId(\d+)", r.get("Id", "")))]
        rid = f"rId{max(nums, default=0) + 1}"
        el = etree.SubElement(rels, f"{{{_REL}}}Relationship")
        el.set("Id", rid)
        el.set("Type", rtype)
        el.set("Target", target)
        return rid

    def _reuse_or_add_rel(self, rels: etree._Element, rtype: str, target: str) -> str:
        for r in rels:
            if r.get("Type") == rtype and r.get("Target") == target:
                return r.get("Id")
        return self._add_rel(rels, rtype, target)

    @staticmethod
    def _next_shape_id(slide: etree._Element) -> int:
        ids = [int(el.get("id")) for el in slide.iter(f"{{{_P}}}cNvPr") if el.get("id", "").isdigit()]
        ids += [int(el.get("id")) for el in slide.iter(f"{{{_A}}}cNvPr") if el.get("id", "").isdigit()]
        return max(ids, default=1) + 1

    def _remove_existing_audio(self, slide, rels, part: str, warnings: list[str], number: int) -> set[str]:
        removed_parts: set[str] = set()
        removed_spids: set[str] = set()
        removed_rids: set[str] = set()
        sp_tree = slide.find(f"{{{_P}}}cSld/{{{_P}}}spTree")
        for pic in list(sp_tree.iter(f"{{{_P}}}pic")):
            audio_file = pic.find(f"{{{_P}}}nvPicPr/{{{_P}}}nvPr/{{{_A}}}audioFile")
            if audio_file is None:
                continue
            cnv = pic.find(f"{{{_P}}}nvPicPr/{{{_P}}}cNvPr")
            if cnv is not None and cnv.get("id"):
                removed_spids.add(cnv.get("id"))
            for el in pic.iter():
                for attr in (f"{{{_R}}}link", f"{{{_R}}}embed"):
                    rid = el.get(attr)
                    if rid:
                        removed_rids.add(rid)
            pic.getparent().remove(pic)
        for r in list(rels):
            if r.get("Id") in removed_rids and r.get("Type") in (RT_AUDIO, RT_MEDIA):
                removed_parts.add(_resolve(part, r.get("Target")))
                rels.remove(r)
        {r.get("Id") for r in rels}
        self._strip_timing_for(slide, removed_spids)
        if removed_parts:
            warnings.append(f"Slide {number}: existing narration was replaced as requested.")
        return removed_parts

    @staticmethod
    def _strip_timing_for(slide, spids: set[str]) -> None:
        timing = slide.find(f"{{{_P}}}timing")
        if timing is None:
            return
        for audio in list(timing.iter(f"{{{_P}}}audio")):
            tgt = audio.find(f".//{{{_P}}}spTgt")
            if tgt is not None and tgt.get("spid") in spids:
                audio.getparent().remove(audio)
        for cmd in list(timing.iter(f"{{{_P}}}cmd")):
            tgt = cmd.find(f".//{{{_P}}}spTgt")
            if tgt is not None and tgt.get("spid") in spids:
                # remove the enclosing mediacall <p:par>
                node = cmd
                while node is not None and not (node.tag == f"{{{_P}}}par" and node.find(f"{{{_P}}}cTn") is not None
                                                and node.find(f"{{{_P}}}cTn").get("presetClass") == "mediacall"):
                    node = node.getparent()
                container = node if node is not None else cmd.getparent()
                parent = container.getparent()
                if parent is not None:
                    parent.remove(container)
        remaining = [n for n in timing.iter(f"{{{_P}}}cTn") if n.get("presetClass")] + list(timing.iter(f"{{{_P}}}audio")) + list(timing.iter(f"{{{_P}}}video"))
        if not remaining:
            timing.getparent().remove(timing)

    def _install_timing(self, slide, shape_id: int, narration: SlideNarration, warnings: list[str]) -> None:
        timing = slide.find(f"{{{_P}}}timing")
        fresh = etree.fromstring(_TIMING_TEMPLATE.format(p=_P, a=_A, shape_id=shape_id))
        if timing is None:
            slide.append(fresh)
            return
        # merge into existing timing: renumber our node ids beyond existing max
        existing_ids = [int(n.get("id")) for n in timing.iter(f"{{{_P}}}cTn") if n.get("id", "").isdigit()]
        base = max(existing_ids, default=0)
        for n in fresh.iter(f"{{{_P}}}cTn"):
            n.set("id", str(base + int(n.get("id"))))
        root_ctn = timing.find(f"{{{_P}}}tnLst/{{{_P}}}par/{{{_P}}}cTn")
        if root_ctn is None:
            slide.remove(timing)
            slide.append(fresh)
            return
        child_list = root_ctn.find(f"{{{_P}}}childTnLst")
        if child_list is None:
            child_list = etree.SubElement(root_ctn, f"{{{_P}}}childTnLst")
        main_seq_ctn = None
        for seq in child_list.findall(f"{{{_P}}}seq"):
            ctn = seq.find(f"{{{_P}}}cTn")
            if ctn is not None and ctn.get("nodeType") == "mainSeq":
                main_seq_ctn = ctn
                break
        fresh_seq = fresh.find(f"{{{_P}}}tnLst/{{{_P}}}par/{{{_P}}}cTn/{{{_P}}}childTnLst/{{{_P}}}seq")
        fresh_media_par = fresh_seq.find(f"{{{_P}}}cTn/{{{_P}}}childTnLst/{{{_P}}}par")
        fresh_audio = fresh.find(f".//{{{_P}}}audio")
        if main_seq_ctn is None:
            child_list.append(fresh_seq)
        else:
            target = main_seq_ctn.find(f"{{{_P}}}childTnLst")
            if target is None:
                target = etree.SubElement(main_seq_ctn, f"{{{_P}}}childTnLst")
            target.append(fresh_media_par)
            warnings.append("Slide has existing animations; narration was added to the animation sequence. "
                            "Review animation timing in PowerPoint.")
        child_list.append(fresh_audio)

    _MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"

    @classmethod
    def _find_transitions(cls, slide) -> list:
        """All effective <p:transition> elements: a direct child, or the
        variants inside <mc:AlternateContent> (Choice + Fallback)."""
        found = [t for t in slide.findall(f"{{{_P}}}transition")]
        for ac in slide.findall(f"{{{cls._MC}}}AlternateContent"):
            for variant in ac:
                found.extend(variant.findall(f"{{{_P}}}transition"))
        return found

    @classmethod
    def _set_auto_advance(cls, slide, adv_ms: int, warnings: list[str], number: int) -> None:
        transitions = cls._find_transitions(slide)
        if not transitions:
            trans = etree.Element(f"{{{_P}}}transition")
            timing = slide.find(f"{{{_P}}}timing")
            if timing is not None:
                timing.addprevious(trans)
            else:
                slide.append(trans)
            transitions = [trans]
        merged = False
        for trans in transitions:
            existing = trans.get("advTm")
            value = adv_ms
            if existing is not None and int(existing) != adv_ms:
                value = max(int(existing), adv_ms)   # documented merge rule
                merged = True
            trans.set("advClick", "1")
            trans.set("advTm", str(value))
        if merged:
            warnings.append(f"Slide {number}: existing auto-advance timing was merged (kept the longer of the two).")
