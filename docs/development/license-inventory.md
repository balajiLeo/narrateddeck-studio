# Dependency & license inventory (v0.1.0)

## Backend (runtime, pinned in pyproject.toml)
| Package | Version | License |
|---|---|---|
| fastapi | 0.115.6 | MIT |
| uvicorn | 0.32.1 | BSD-3-Clause |
| pydantic / pydantic-settings | 2.10.4 / 2.7.0 | MIT |
| sqlalchemy | 2.0.36 | MIT |
| alembic | 1.14.0 | MIT |
| lxml | 6.1.1 | BSD-3-Clause |
| numpy | ≥1.26,<3 | BSD-3-Clause |
| keyring | 25.5.0 | MIT |
| espeakng-loader (bundles libespeak-ng) | 0.2.4 | MIT loader / **GPL-3.0 library** — dynamically loaded shared library, listed in installer license screen |
| python-multipart | 0.0.19 | Apache-2.0 |

## Optional TTS extras
| Package | Version | License | Model license |
|---|---|---|---|
| chatterbox-tts | 0.1.4 | MIT | MIT (ResembleAI/chatterbox weights) |
| kokoro | 0.9.4 | Apache-2.0 | Apache-2.0 (hexgrad/Kokoro-82M) |
| OpenVoice V2 | pinned commit | MIT | MIT |
| faster-whisper | 1.1.0 | MIT | MIT (CTranslate2 Whisper) |
| **F5-TTS** | — | **excluded from distribution** | CC-BY-NC weights — not approved for bundling (documented restriction) |

## Frontend (pinned in apps/web/package.json)
react 18.3.1 (MIT) · react-dom 18.3.1 (MIT) · @tanstack/react-query 5.62.11 (MIT) · zustand 5.0.2 (MIT) · vite 6.0.7 (MIT) · typescript 5.7.2 (Apache-2.0) · @playwright/test 1.49.1 (Apache-2.0)

## Bundled tools
FFmpeg (LGPL/GPL build via winget `Gyan.FFmpeg`) — invoked as an external process; installer offers download rather than redistributing where licensing requires.

Regenerate with `pip-licenses` / `license-checker` in CI (dependency-audit job).
