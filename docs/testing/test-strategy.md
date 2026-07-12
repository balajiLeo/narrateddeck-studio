# Test strategy

Pyramid: unit (domain/application, no I/O) → integration (package I/O, ffmpeg, SQLite, provider adapters with model-installed guard) → PowerPoint regression matrix (22 fixture classes, cross-platform package assertions) → Windows/COM suite (self-hosted runner, marker `com`) → Playwright E2E → audio regression (silence/clipping/loudness/duration/STT-similarity) → human listening checklist.

Markers: `unit`, `integration`, `regression`, `com` (Windows+PowerPoint only), `gpu` (model required), `e2e`.
CI: `com`/`gpu` are *skipped-and-reported*, never faked. Acceptance fixtures: the two real user decks (kept out of git via fixtures/README pointer; placed locally for the acceptance run).
Gates: docs/testing/release-gates.md tracks each section-26 gate with evidence links; anything unexecuted is marked NOT RUN.
