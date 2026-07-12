"""Windows Speech (SAPI) provider — natural-sounding voices built into
Windows, zero download, works fully offline.

Synthesis runs through PowerShell + System.Speech with SSML written to a temp
file (no shell string interpolation with user text — paths only)."""
from __future__ import annotations

import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from xml.sax.saxutils import escape

from ...config import settings
from ...domain.voices.models import VoiceProfile
from ...errors import ErrorCode, NarratedDeckError
from .base import (HealthState, ProviderHealth, SynthesisRequest, SynthesisResult,
                   TtsCapabilities, Voice, VoicePreparationRequest)

_CAPS = TtsCapabilities(
    provider_name="windows-sapi", provider_version="System.Speech",
    model_version="os-built-in", languages=("en",),
    supports_cloning=False, supports_expressiveness=False, supports_speed=True,
    supports_pitch=False, requires_gpu=False, cpu_supported=True,
    license="Microsoft Windows component", model_download_mb=0,
    quality_tier="standard")

_LIST_VOICES_PS = (
    "Add-Type -AssemblyName System.Speech; "
    "(New-Object System.Speech.Synthesis.SpeechSynthesizer).GetInstalledVoices() "
    "| ForEach-Object { $_.VoiceInfo.Name }")

_SPEAK_PS = r"""
param([string]$SsmlPath, [string]$OutPath, [string]$VoiceName, [int]$Rate)
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
if ($VoiceName -ne "") { $s.SelectVoice($VoiceName) }
$s.Rate = $Rate
$s.SetOutputToWaveFile($OutPath)
$s.SpeakSsml((Get-Content -Raw -LiteralPath $SsmlPath))
$s.Dispose()
"""


def _workdir() -> str:
    settings.ensure_dirs()
    return str(settings.tmp_dir)


class WindowsSapiProvider:
    def __init__(self) -> None:
        self._voice_cache: list[Voice] | None = None

    def get_capabilities(self) -> TtsCapabilities:
        return _CAPS

    def health_check(self) -> ProviderHealth:
        if sys.platform != "win32":
            return ProviderHealth(HealthState.PACKAGE_NOT_INSTALLED,
                                  "Windows voices are only available on Windows.")
        try:
            return ProviderHealth(HealthState.READY,
                                  f"{len(self.list_voices())} Windows voice(s) available")
        except Exception as exc:                                  # noqa: BLE001
            return ProviderHealth(HealthState.ERROR, str(exc))

    def list_voices(self) -> list[Voice]:
        if sys.platform != "win32":
            return []
        if self._voice_cache is None:
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", _LIST_VOICES_PS],
                capture_output=True, text=True, timeout=60, cwd=_workdir())
            names = [ln.strip() for ln in (proc.stdout or "").splitlines() if ln.strip()]
            self._voice_cache = [
                Voice(f"windows-sapi:{name}", name.replace("Microsoft ", "").replace(" Desktop", "")
                      + " (Windows)", "windows-sapi", "en")
                for name in names]
        return list(self._voice_cache)

    def prepare_voice(self, request: VoicePreparationRequest) -> VoiceProfile:
        raise NarratedDeckError(ErrorCode.TTS_PROVIDER_UNAVAILABLE,
                                "Windows voices cannot clone your voice.",
                                "Choose Chatterbox or OpenVoice for My Voice.")

    def synthesize(self, request: SynthesisRequest) -> SynthesisResult:
        if sys.platform != "win32":
            raise NarratedDeckError(ErrorCode.TTS_PROVIDER_UNAVAILABLE,
                                    "Windows voices are only available on Windows.",
                                    "Choose another voice engine.")
        voice_name = request.voice.voice_id.split(":", 1)[-1]
        rate = max(-10, min(10, round((request.settings.speed - 1.0) * 10)))

        body = "".join(
            f"<s>{escape(text)}</s>" + (f'<break time="{min(pause_ms, 5000)}ms"/>' if pause_ms else "")
            for text, pause_ms in request.text_chunks)
        ssml = ('<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" '
                'xml:lang="en-US"><p>' + body + "</p></speak>")

        out = Path(request.output_wav)
        out.parent.mkdir(parents=True, exist_ok=True)
        settings.ensure_dirs()
        with tempfile.NamedTemporaryFile("w", suffix=".xml", dir=_workdir(),
                                         delete=False, encoding="utf-8") as ssml_file:
            ssml_file.write(ssml)
            ssml_path = ssml_file.name
        with tempfile.NamedTemporaryFile("w", suffix=".ps1", dir=_workdir(),
                                         delete=False, encoding="utf-8") as script_file:
            script_file.write(_SPEAK_PS)
            script_path = script_file.name
        try:
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                 "-File", script_path, "-SsmlPath", ssml_path, "-OutPath", str(out),
                 "-VoiceName", voice_name, "-Rate", str(rate)],
                capture_output=True, text=True, timeout=600, cwd=_workdir())
            if proc.returncode != 0 or not out.exists():
                raise NarratedDeckError(ErrorCode.TTS_GENERATION_FAILED,
                                        "The Windows voice could not generate this narration.",
                                        "Try a different Windows voice, or the draft voice.",
                                        retryable=True)
        finally:
            Path(ssml_path).unlink(missing_ok=True)
            Path(script_path).unlink(missing_ok=True)

        with wave.open(str(out), "rb") as w:
            duration = w.getnframes() / w.getframerate()
        return SynthesisResult(str(out), duration, request.settings.seed,
                               "windows-sapi", _CAPS.model_version)
