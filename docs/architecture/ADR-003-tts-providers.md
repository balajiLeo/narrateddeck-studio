# ADR-003: TTS provider architecture and selection

## Status
Accepted — 2026-07-11

## Decision
A `TtsProvider` protocol (capabilities, list_voices, prepare_voice, synthesize, health_check) with a registry and per-provider lazy import. Providers never load models at import time; `health_check()` reports installed/missing states as data, not exceptions.

Providers:
- **Chatterbox (primary)** — `chatterbox-tts==0.1.4` (pinned), multilingual model for final renders, Turbo variant for English previews. Zero-shot cloning from reference WAV, exaggeration/cfg pacing controls, seeded generation, chunked synthesis with per-chunk validation (duration sanity, repetition detection via normalized substring analysis, optional STT verification).
- **OpenVoice V2 (fallback cloner)** — tone-color-converter style transfer over a base TTS; used on Chatterbox failure, user choice, or low-VRAM machines.
- **Kokoro (built-in CPU voices)** — `kokoro>=0.9,<0.10` ONNX/PyTorch small model, fast CPU drafts, no cloning.
- **Cloud adapters (optional, off by default)** — Azure Speech, Google TTS, ElevenLabs; keys via OS credential store (`keyring` → Windows Credential Manager). Explicitly not required for any workflow.
- **F5-TTS** — excluded from the distributable pending license review (documented restriction).

GPU policy: one resident model at a time; `torch.cuda.empty_cache()` + provider unload on switch; OOM → retry with smaller chunk → inform user → CPU fallback only after consent.
