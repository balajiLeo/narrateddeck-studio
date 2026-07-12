"""Safe Open Packaging Convention (.pptx ZIP) access.

Protections: zip-bomb (entry count, uncompressed size, compression ratio),
path traversal, encrypted OLE container detection."""
from __future__ import annotations

import zipfile
from pathlib import Path

from ...config import settings
from ...errors import ErrorCode, NarratedDeckError

_OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"   # encrypted pptx = OLE compound file
_ZIP_MAGIC = b"PK\x03\x04"


def open_package(path: str | Path) -> zipfile.ZipFile:
    p = Path(path)
    if not p.is_file():
        raise NarratedDeckError(ErrorCode.INVALID_FILE, f"File not found: {p.name}",
                                "Check that the file still exists and try again.")
    if p.suffix.lower() == ".pptm":
        raise NarratedDeckError(ErrorCode.UNSUPPORTED_FORMAT,
                                "Macro-enabled presentations (.pptm) are not supported.",
                                "Save the deck as .pptx in PowerPoint and import it again.")
    if p.suffix.lower() != ".pptx":
        raise NarratedDeckError(ErrorCode.UNSUPPORTED_FORMAT,
                                f"'{p.suffix}' files are not supported.",
                                "Import a PowerPoint .pptx file.")
    if p.stat().st_size > settings.max_pptx_bytes:
        raise NarratedDeckError(ErrorCode.FILE_TOO_LARGE,
                                "The presentation is larger than the 2 GB limit.",
                                "Compress media in PowerPoint (File > Info > Compress Media).")
    head = p.open("rb").read(8)
    if head.startswith(_OLE_MAGIC):
        raise NarratedDeckError(ErrorCode.ENCRYPTED_PRESENTATION,
                                "This presentation is password protected or encrypted.",
                                "Remove the password in PowerPoint and import again.")
    if not head.startswith(_ZIP_MAGIC):
        raise NarratedDeckError(ErrorCode.INVALID_FILE,
                                "This file is not a valid PowerPoint package.",
                                "Re-export the presentation from PowerPoint as .pptx.")
    try:
        zf = zipfile.ZipFile(p)
    except zipfile.BadZipFile as exc:
        raise NarratedDeckError(ErrorCode.INVALID_FILE,
                                "The presentation package is corrupt and cannot be read.",
                                "Open and re-save the deck in PowerPoint, then import again.") from exc
    _guard_zip(zf)
    return zf


def _guard_zip(zf: zipfile.ZipFile) -> None:
    infos = zf.infolist()
    if len(infos) > settings.zip_max_entries:
        raise NarratedDeckError(ErrorCode.ZIP_BOMB_SUSPECTED,
                                "The package contains an unusually large number of entries.",
                                "This file looks unsafe and was not opened.")
    total_uncompressed = 0
    for info in infos:
        name = info.filename
        if name.startswith("/") or ".." in Path(name).parts or "\\" in name.split("/")[0][:2]:
            raise NarratedDeckError(ErrorCode.ZIP_BOMB_SUSPECTED,
                                    "The package contains an unsafe file path.",
                                    "This file looks unsafe and was not opened.")
        total_uncompressed += info.file_size
        ratio_bad = (info.compress_size
                     and info.file_size / max(info.compress_size, 1) > settings.zip_max_ratio)
        if ratio_bad and info.file_size > 50_000_000:
            raise NarratedDeckError(ErrorCode.ZIP_BOMB_SUSPECTED,
                                    "The package contains suspiciously compressed data.",
                                    "This file looks unsafe and was not opened.")
    if total_uncompressed > settings.zip_max_uncompressed_bytes:
        raise NarratedDeckError(ErrorCode.ZIP_BOMB_SUSPECTED,
                                "The package expands beyond the safety limit.",
                                "This file looks unsafe and was not opened.")
