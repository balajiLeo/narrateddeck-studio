"""Chatterbox provider — primary high-quality local engine.

Lazy-imports `chatterbox-tts` (pinned) so the app runs without it installed;
health_check reports installation state instead of raising. Supports zero-shot
cloning from reference WAVs, exaggeration/cfg mapping, deterministic seeds,
chunked generation with per-chunk retry and runaway detection, and GPU→CPU
fallback signalling via TTS_OUT_OF_MEMORY."""
from __future__ import annotations

import contextlib
import uuid
import wave
from pathlib import Path

import numpy as np

from ...config import settings
from ...domain.voices.models import ReferenceClip, VoiceProfile
from ...errors import ErrorCode, NarratedDeckError
from .base import (
    HealthState,
    ProviderHealth,
    SynthesisRequest,
    SynthesisResult,
    TtsCapabilities,
    Voice,
    VoicePreparationRequest,
)

PINNED_PACKAGE = "chatterbox-tts==0.1.4"

_CAPS = TtsCapabilities(
    provider_name="chatterbox", provider_version="0.1.4", model_version="multilingual-v2",
    languages=("en", "es", "fr", "de", "it", "pt", "pl", "tr", "ru", "nl", "cs", "ar",
               "zh", "ja", "hu", "ko", "hi", "sv", "da", "fi", "no", "el", "he"),
    supports_cloning=True, supports_expressiveness=True, supports_speed=True,
    supports_pitch=False, requires_gpu=False, cpu_supported=True,
    license="MIT", model_download_mb=3200, quality_tier="premium")

MAX_CHUNK_RETRIES = 2


class ChatterboxProvider:
    def __init__(self, device: str | None = None) -> None:
        self._model = None
        self._device = device

    # -- dedicated voice-engine environment (subprocess mode) -----------------
    # The cloning engine lives in its own Python environment (installed by
    # scripts/install-my-voice-engine.bat) so the app server's interpreter
    # version never constrains torch/chatterbox pins.

    @staticmethod
    def _engine_python() -> "Path | None":
        from pathlib import Path
        venv = settings.data_root / "venv312" / "Scripts" / "python.exe"
        marker = settings.data_root / "venv312" / "engine-ready.txt"
        if venv.exists() and marker.exists():
            return venv
        return None

    def get_capabilities(self) -> TtsCapabilities:
        return _CAPS

    def list_voices(self) -> list[Voice]:
        return [Voice("chatterbox:default", "Chatterbox narrator", "chatterbox", "en",
                      description="High-quality neural voice; add a reference to clone.")]

    def health_check(self) -> ProviderHealth:
        if self._engine_python() is not None:
            return ProviderHealth(HealthState.READY, "voice engine installed", True)
        installing = settings.data_root / "venv312"
        if installing.exists():
            return ProviderHealth(HealthState.MODEL_NOT_INSTALLED,
                                  "Voice engine is still being installed.")
        try:
            import chatterbox  # noqa: F401
        except ImportError:
            return ProviderHealth(HealthState.PACKAGE_NOT_INSTALLED,
                                  f"Install with: pip install {PINNED_PACKAGE}")
        import torch
        gpu = torch.cuda.is_available()
        model_dir = settings.models_dir / "chatterbox"
        if not model_dir.exists() or not any(model_dir.iterdir()):
            return ProviderHealth(HealthState.MODEL_NOT_INSTALLED,
                                  "Model not downloaded yet; run first-run setup.", gpu)
        return ProviderHealth(HealthState.READY, "model cached", gpu)

    def prepare_voice(self, request: VoicePreparationRequest) -> VoiceProfile:
        """Zero-shot: the profile simply stores validated reference clips."""
        clips = [ReferenceClip(path=p, duration_s=0, snr_db=0, clipping_ratio=0,
                               silence_ratio=0, score=0) for p in request.reference_wavs]
        if not clips:
            raise NarratedDeckError(ErrorCode.REFERENCE_AUDIO_TOO_SHORT,
                                    "No reference audio was provided for the voice profile.",
                                    "Select at least one clean recording segment.")
        return VoiceProfile(voice_id=f"chatterbox:cloned:{uuid.uuid4().hex[:8]}",
                            name=request.name, provider="chatterbox",
                            reference_clips=clips, language=request.language)

    def unload(self) -> None:
        if self._model is not None:
            self._model = None
            with contextlib.suppress(Exception):
                import torch
                torch.cuda.empty_cache()

    def _synthesize_subprocess(self, engine_python, request: SynthesisRequest) -> SynthesisResult:
        """Run synthesis in the dedicated voice-engine environment."""
        import json
        import subprocess
        import tempfile
        from pathlib import Path

        worker = Path(__file__).resolve().parent / "chatterbox_worker.py"
        out = Path(request.output_wav)
        out.parent.mkdir(parents=True, exist_ok=True)
        settings.ensure_dirs()
        job = {
            "chunks": [[text, pause] for text, pause in request.text_chunks],
            "ref": request.reference_wavs[0] if request.reference_wavs else None,
            "exaggeration": 0.25 + request.settings.expressiveness * 0.75,
            "cfg_weight": 0.2 + request.settings.stability * 0.5,
            "seed": request.settings.seed,
            "out": str(out),
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", dir=str(settings.tmp_dir),
                                         delete=False, encoding="utf-8") as fh:
            json.dump(job, fh)
            job_path = fh.name
        try:
            proc = subprocess.run([str(engine_python), str(worker), job_path],
                                  capture_output=True, text=True, timeout=3600,
                                  cwd=str(settings.tmp_dir))
        finally:
            Path(job_path).unlink(missing_ok=True)
        try:
            result = json.loads((proc.stdout or "").strip().splitlines()[-1])
        except (json.JSONDecodeError, IndexError):
            result = {"ok": False, "error": (proc.stderr or "no output")[-400:]}
        if not result.get("ok"):
            raise NarratedDeckError(ErrorCode.TTS_GENERATION_FAILED,
                                    "The cloned-voice engine could not generate this narration.",
                                    "Retry the slide; if it persists, open System Check.",
                                    retryable=True)
        return SynthesisResult(str(out), float(result["duration"]), request.settings.seed,
                               "chatterbox", _CAPS.model_version)

    def _ensure_model(self):
        if self._model is None:
            try:
                import torch
                from chatterbox.mtl_tts import ChatterboxMultilingualTTS
            except ImportError as exc:
                raise NarratedDeckError(ErrorCode.TTS_PROVIDER_UNAVAILABLE,
                                        "The Chatterbox voice engine is not installed.",
                                        "Open System Check and install the high-quality engine.") from exc
            device = self._device or ("cuda" if torch.cuda.is_available() else "cpu")
            self._device = device
            self._model = ChatterboxMultilingualTTS.from_pretrained(device=device)
        return self._model

    def synthesize(self, request: SynthesisRequest) -> SynthesisResult:
        engine = self._engine_python()
        if engine is not None:
            return self._synthesize_subprocess(engine, request)
        model = self._ensure_model()
        import torch

        seed = request.settings.seed
        if seed is not None:
            torch.manual_seed(seed)

        exaggeration = 0.25 + request.settings.expressiveness * 0.75          # 0.25–1.0
        cfg_weight = 0.2 + request.settings.stability * 0.5                   # 0.2–0.7
        ref = request.reference_wavs[0] if request.reference_wavs else None

        sr = model.sr
        pieces: list[np.ndarray] = []
        retries = 0
        suspect_reason = ""
        for text, pause_ms in request.text_chunks:
            wav_tensor = None
            for attempt in range(MAX_CHUNK_RETRIES + 1):
                try:
                    kwargs = {"exaggeration": exaggeration, "cfg_weight": cfg_weight,
                              "language_id": request.settings.language}
                    if ref:
                        kwargs["audio_prompt_path"] = ref
                    wav_tensor = model.generate(text, **kwargs)
                except torch.cuda.OutOfMemoryError as exc:
                    self.unload()
                    raise NarratedDeckError(ErrorCode.TTS_OUT_OF_MEMORY,
                                            "The graphics card ran out of memory while generating narration.",
                                            "Close other GPU applications, or switch to CPU mode in Settings.",
                                            retryable=True) from exc
                audio = wav_tensor.squeeze().cpu().numpy()
                expected_s = max(1.0, len(text.split()) / 3.2)                # ~190 wpm lower bound
                actual_s = len(audio) / sr
                if actual_s > expected_s * 4:
                    retries += 1
                    suspect_reason = "generated audio far longer than the text implies"
                    if attempt < MAX_CHUNK_RETRIES:
                        continue
                break
            pieces.append(audio)
            pieces.append(np.zeros(int(sr * pause_ms / 1000), dtype=audio.dtype))

        full = np.concatenate(pieces) if pieces else np.zeros(1)
        out = Path(request.output_wav)
        out.parent.mkdir(parents=True, exist_ok=True)
        pcm = (np.clip(full, -1, 1) * 32767).astype(np.int16).tobytes()
        with wave.open(str(out), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes(pcm)
        return SynthesisResult(str(out), len(full) / sr, seed, "chatterbox",
                               _CAPS.model_version, retries=retries,
                               suspect=bool(suspect_reason), suspect_reason=suspect_reason)
