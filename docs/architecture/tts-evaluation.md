# TTS engine evaluation (July 2026)

| Criterion | Chatterbox (Resemble AI) | OpenVoice V2 | Kokoro | XTTS-v2 | F5-TTS |
|---|---|---|---|---|---|
| License | MIT | MIT | Apache-2.0 | Coqui CPML (non-commercial) | Models CC-BY-NC |
| Zero-shot cloning | Yes (reference wav) | Yes (tone-color transfer) | No | Yes | Yes |
| Expressiveness control | exaggeration + cfg | style presets | No | limited | limited |
| Multilingual | 23 languages | 6 | 8 (no cloning) | 17 | 2 |
| GPU need | ~6 GB VRAM fp16 | ~4 GB | CPU-fine (82M params) | ~6 GB | ~8 GB |
| CPU viable | slow but works | slow | fast | very slow | no |
| Long-form stability | good w/ chunking; occasional runaway → detector required | good | very good | drift | good |
| Ecosystem | active, pip `chatterbox-tts` | maintained | very active | archived (Coqui shut) | active |

**Selection:** Chatterbox primary (MIT license, best cloning quality/control balance, active maintenance);
OpenVoice V2 secondary cloner; Kokoro CPU/draft voice. XTTS rejected on license; F5-TTS excluded from
distribution pending license review (CC-BY-NC pretrained weights) — adapter interface reserved.

**Pinned versions** (see pyproject/constraints): `chatterbox-tts==0.1.4`, `openvoice-cli==2.x pinned commit`,
`kokoro==0.9.4`, `torch==2.5.1+cu121` (bundled CUDA runtime wheels — no CUDA Toolkit install), CPU wheel fallback.
Model artifacts are checksum-verified at download (SHA-256 manifest in `narrateddeck/infrastructure/tts/models.lock.json`).
