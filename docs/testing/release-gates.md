# Release gates — status (v0.1.0)

Updated 2026-07-11 (evening: Windows verification pass). Environments: Linux sandbox
(Ubuntu 22.04, CPU, FFmpeg 4.4.2, Py 3.10) for the automated suite; the user's Windows 11
machine (Py 3.14.2, PowerPoint M365, FFmpeg 8.0.1 gyan build, RTX 5080) for live verification.
No gate is marked pass without evidence.

## Windows verification results (user machine, 2026-07-11)
- Launch via `scripts/dev-launch-windows.bat`: PASS (venv + pinned-minimum deps + server on 127.0.0.1:8471).
- UI workflow end-to-end (import → voice → generate all → export presenter + self-running):
  PASS on a 2-slide deck; exports validated and saved to Documents\NarratedDeck Handover.
- PowerPoint live checks: 49-slide narrated deck opened with NO repair prompt; narration
  autoplays (player timeline observed advancing); audio icon hidden in slideshow; presenter
  mode held the slide for 53 s with no auto-advance; self-running decks auto-advanced
  hands-free (49-slide deck: slides 5→7 observed; tiny deck: 1→2→end observed); presenter-view
  notes intact. PASS.
- Defects found by this verification and fixed the same day:
  1. FFmpeg/ffprobe launcher shims (Chocolatey .NET) crash when the inherited working
     directory exceeds legacy MAX_PATH — all tool subprocesses now run from a short CWD, and
     System Check now requires returncode 0 (previously reported a broken FFmpeg as ready).
  2. SQLite writer starvation under UI polling stalled the generation worker — WAL journal
     mode + busy_timeout enabled; worker loop fully exception-guarded; stale 'generating'
     statuses reset at startup.
  3. espeak-ng calls pinned to a single owner thread (Windows DLL thread-affinity).
- Still NOT RUN on Windows: `pytest -m com` suite, installer clean-machine test,
  Chatterbox/Kokoro model install (natural voices), My Voice end-to-end with a
  narration-bearing deck (the local copy of the acceptance deck has no recorded audio).

| Gate | Status | Evidence |
|---|---|---|
| Clean installation (installer) | NOT RUN | requires Windows machine; installer script `scripts/package.ps1` + `installer/narrateddeck.iss` ready |
| GitHub checkout setup | NOT RUN (Windows) / logic verified | setup steps executed piecewise in sandbox (deps, DB init, build, smoke test) |
| Application launches | PASS (backend+UI) | uvicorn + built frontend served, `/api/system/health` 200; desktop window NOT RUN (needs Windows) |
| Upload real deck | PASS | 49-slide & 30-slide user decks scanned via API |
| Notes extracted correctly | PASS | 49/49 and 30/30 notes; regression `test_real_decks.py` |
| Existing narration detected/extracted | PASS | 49+30 m4a mapped 1:1; extraction test |
| My Voice created | PASS (pipeline) | 190 segments scored, 13 selected (SNR 26–54 dB), consent gate enforced, delete verified; clone *synthesis quality* NOT RUN (needs GPU model) |
| Slide preview | PASS | draft voice preview via API; premium-engine preview NOT RUN (model not installed here) |
| Complete deck generated | PASS | full 49/49-slide draft-voice generation, 0 failures; exports validated (comparison-report.json) |
| Narration embedded | PASS | validator: relationships, media, content-types on real deck |
| Automatic playback | PASS (structural) / NOT RUN (slideshow) | timing XML equals PowerPoint's own Record-Slide-Show pattern; live F5 check needs Windows |
| Audio icon hidden | PASS (structural) / NOT RUN (visual) | `showWhenStopped="0"` validated |
| Presenter mode | PASS (structural) / NOT RUN (live) | no advTm written in presenter mode |
| Self-running mode | PASS (structural) / NOT RUN (live) | advTm = narration+padding; merge rule test |
| Output opens without repair | NOT RUN | requires PowerPoint (COM test provided: `pytest -m com`) |
| Output works after moving | PASS (structural) | validator on moved file; audio embedded not linked |
| Source deck unchanged | PASS | sha256 identical before/after full workflow |
| Unit tests | PASS | see test-results.xml |
| Integration tests | PASS | 19 tests incl. API, worker, persistence, audio |
| UI tests (Playwright) | NOT RUN here | suite provided; runs in CI job `e2e` (browsers unavailable in this sandbox) |
| Regression tests | PASS | 20 tests over 14 fixture decks + 2 real decks |
| Security checks | PASS (behavioral) | zip-bomb/encrypted/macro rejection tests; `pip-audit`/`npm audit` wired in CI, full scan NOT RUN here |
| Installer test | NOT RUN | requires clean Windows machine |
| Documentation matches product | PASS | docs written from the implemented behavior; verified against tests |
