from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from fastapi import APIRouter

from ...infrastructure.system.diagnostics import collect_report
from ..deps import get_registry

router = APIRouter()


@router.get("/check")
def system_check() -> dict:
    return collect_report(get_registry()).to_dict()


@router.get("/health")
def health() -> dict:
    return {"status": "ok"}


_PICKER_SCRIPT = r"""
import tkinter as tk
from tkinter import filedialog
root = tk.Tk()
root.withdraw()
root.attributes("-topmost", True)
path = filedialog.askdirectory(title="Choose where to save the export")
print(path or "")
"""


@router.post("/pick-folder")
def pick_folder(req: dict | None = None) -> dict:
    """Opens the native folder picker on this computer (the app runs locally,
    so the dialog appears on the user's own desktop). Returns {'path': None}
    if the user cancels."""
    timeout = int((req or {}).get("timeout_s", 300))
    try:
        proc = subprocess.run([sys.executable, "-c", _PICKER_SCRIPT],
                              capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"path": None, "cancelled": True}
    chosen = (proc.stdout or "").strip()
    if not chosen:
        return {"path": None, "cancelled": True}
    return {"path": str(Path(chosen)), "cancelled": False}


@router.get("/default-export-dir")
def default_export_dir() -> dict:
    docs = Path.home() / "Documents" / "NarratedDeck Exports"
    return {"path": str(docs)}
