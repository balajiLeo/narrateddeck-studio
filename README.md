# NarratedDeck Studio

Turn a PowerPoint deck with speaker notes into a fully narrated presentation — locally, on your own computer. Import a `.pptx`, pick a voice (including **My Voice**, cloned from narration you already recorded), review and edit each slide's script, generate natural speech, and export a new deck whose narration plays automatically, with the audio icon hidden, in presenter-controlled or self-running mode. The original file is never modified.

## Privacy model
Everything — script processing, voice cloning, speech generation, audio processing, PowerPoint editing — runs locally. The network is used only for the initial optional model download, updates, and cloud voices you explicitly configure. Your decks, scripts, and voice never leave your machine. Voice profiles require your explicit confirmation that the recordings are your own voice, and can be deleted completely at any time.

## Supported environment
Windows 11 · PowerPoint for Microsoft 365 or 2021+ (optional — needed only for MP4 export and final COM validation) · NVIDIA GPU preferred, CPU fallback supported · FFmpeg (installed by setup).

## Install (normal users)
Download `NarratedDeckStudio-Setup-<version>.exe` from Releases and run it. It installs everything (no Python, Node, or CUDA Toolkit needed), creates a Start Menu shortcut, and opens first-run setup where you choose which voice engines to download (built-in Kokoro voices ~330 MB; Chatterbox voice cloning ~3.2 GB).

## Install (developers)
```powershell
git clone <repository-url>
cd narrateddeck-studio
.\scripts\setup.ps1
.\scripts\start.ps1
```
Also available: `.\scripts\test.ps1`, `.\scripts\diagnose.ps1`, `.\scripts\package.ps1`. All scripts are idempotent.

## First use
1. **Add presentation** — drag in your `.pptx`; you'll see slide, notes, and existing-audio counts plus any warnings.
2. **Choose voice** — "My Voice" (built from narration already in your deck, with your consent), built-in voices, or the instant draft voice.
3. **Review & generate** — edit scripts, set style and pronunciation, generate all or selected slides; failures never stop the queue.
4. **Export** — narrated deck, self-running deck, audio only, script+audio bundle, or MP4 (requires PowerPoint).

## Test status (honest)
See `docs/testing/release-gates.md` for the current gate-by-gate report with evidence. In short: the core engine, API, and packaging logic are covered by 84+ automated tests including regression runs against two real 49- and 30-slide decks with recorded narration; PowerPoint COM behavior, installer, and GPU voice-cloning quality are verified on a Windows machine with PowerPoint via `pytest -m com` and the Windows runbook — gates not yet executed there are marked **NOT RUN**, never assumed.

## Known limitations
- `.pptm` (macro-enabled) and password-protected decks are rejected by policy with a clear message.
- Voice cloning quality depends on reference-audio cleanliness; the app scores and filters clips but a quiet microphone beats any filter.
- MP4 export requires an installed Microsoft PowerPoint.
- The draft (eSpeak) voice is intentionally robotic — it exists for instant previews and hardware-limited machines.

Troubleshooting: `docs/troubleshooting/TROUBLESHOOTING.md` · Architecture: `ARCHITECTURE.md` · User guide: `docs/user-guide/USER_GUIDE.md`
