"""System Check: environment capability report in plain data."""
from __future__ import annotations

import platform
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass

from ... import __version__
from ...config import settings


@dataclass
class SystemReport:
    app_version: str
    os_version: str
    python_version: str
    powerpoint_available: bool
    powerpoint_version: str
    gpu_detected: bool
    gpu_model: str
    vram_mb: int
    cuda_available: bool
    cpu_fallback: bool
    ffmpeg_available: bool
    ffmpeg_version: str
    free_disk_gb: float
    models_dir: str
    models_dir_writable: bool
    providers: dict

    def to_dict(self) -> dict:
        return asdict(self)


def _gpu_info() -> tuple[bool, str, int, bool]:
    exe = shutil.which("nvidia-smi")
    if exe:
        try:
            out = subprocess.run([exe, "--query-gpu=name,memory.total",
                                  "--format=csv,noheader,nounits"],
                                 capture_output=True, text=True, timeout=15)
            if out.returncode == 0 and out.stdout.strip():
                name, mem = out.stdout.strip().splitlines()[0].rsplit(",", 1)
                cuda = False
                try:
                    import torch
                    cuda = torch.cuda.is_available()
                except ImportError:
                    pass
                return True, name.strip(), int(mem.strip()), cuda
        except (subprocess.SubprocessError, ValueError):
            pass
    return False, "", 0, False


def _powerpoint() -> tuple[bool, str]:
    if sys.platform != "win32":
        return False, ""
    try:
        import winreg  # type: ignore
        key = winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, "PowerPoint.Application\\CurVer")
        version, _ = winreg.QueryValueEx(key, "")
        return True, version
    except OSError:
        return False, ""


def _ffmpeg() -> tuple[bool, str]:
    exe = shutil.which("ffmpeg")
    if not exe:
        return False, ""
    import tempfile
    out = subprocess.run([exe, "-version"], capture_output=True, text=True, timeout=15,
                         cwd=tempfile.gettempdir())
    if out.returncode != 0 or not out.stdout:
        return False, "installed but not runnable"
    first = out.stdout.splitlines()[0]
    return True, first.replace("ffmpeg version ", "").split(" ")[0]


def collect_report(registry=None) -> SystemReport:
    gpu, model, vram, cuda = _gpu_info()
    ppt, ppt_ver = _powerpoint()
    ff, ff_ver = _ffmpeg()
    providers = {}
    if registry is not None:
        providers = {name: {"state": st.health.state.value, "detail": st.health.detail,
                            "tier": st.capabilities.quality_tier,
                            "cloning": st.capabilities.supports_cloning}
                     for name, st in registry.statuses().items()}
    settings.ensure_dirs()
    import os
    writable = os.access(settings.models_dir, os.W_OK)
    return SystemReport(
        app_version=__version__, os_version=f"{platform.system()} {platform.release()}",
        python_version=platform.python_version(),
        powerpoint_available=ppt, powerpoint_version=ppt_ver,
        gpu_detected=gpu, gpu_model=model, vram_mb=vram, cuda_available=cuda,
        cpu_fallback=not cuda, ffmpeg_available=ff, ffmpeg_version=ff_ver,
        free_disk_gb=round(shutil.disk_usage(settings.data_root).free / 1e9, 1),
        models_dir=str(settings.models_dir), models_dir_writable=writable,
        providers=providers)
