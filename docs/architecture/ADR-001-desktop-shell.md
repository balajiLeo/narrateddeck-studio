# ADR-001: Desktop shell

## Status
Accepted — 2026-07-11

## Context
The product must launch as a single Windows application for nontechnical users. The stack is a React frontend and a Python (FastAPI) backend. Candidates evaluated:

1. **Tauri shell + Python sidecar** — Tauri 2.x webview hosting the built React app; FastAPI packaged as a PyInstaller sidecar binary managed by Tauri's sidecar API.
2. **Packaged local web app** — PyInstaller executable that starts FastAPI, serves the built frontend as static files, and opens the default browser (or a pywebview window).
3. Electron — rejected: heaviest runtime, no benefit over Tauri for this use.

## Decision
**Method A installer ships option 2 (packaged local web app with a pywebview window), with the Tauri shell tracked as a follow-up (ADR-001-b) once sidecar lifecycle management is validated on target machines.**

Rationale:
- The backend is unavoidably Python (TTS models, audio, OpenXML). Whatever the shell, the Python runtime must be packaged. PyInstaller one-dir mode is the proven path for PyTorch-bearing apps.
- Tauri adds Rust toolchain + sidecar process supervision complexity; its benefit (small webview shell) is achievable with pywebview (~1 MB, uses WebView2 already present on Windows 11).
- A single `NarratedDeckStudio.exe` starts the backend on a localhost ephemeral port bound to 127.0.0.1, opens a WebView2 window, and shuts the backend down on window close. No terminals, no separate processes for the user to manage.

## Consequences
- One packaging pipeline (PyInstaller + Inno Setup) instead of two toolchains.
- Frontend and backend are still developed and tested as separate apps (`apps/web`, `src/narrateddeck`); the shell is thin (`apps/desktop/shell.py`).
- If Tauri is adopted later, only `apps/desktop` changes.
