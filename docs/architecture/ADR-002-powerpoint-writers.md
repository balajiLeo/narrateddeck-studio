# ADR-002: Dual PowerPoint writer strategy

## Status
Accepted — 2026-07-11

## Context
Audio must be embedded with: autoplay on slide entry, hidden icon in slideshow, stop at end of slide, optional auto-advance. `python-pptx` cannot author media parts or `<p:timing>` trees. Two viable mechanisms: direct Open XML package manipulation, and PowerPoint COM automation.

## Decision
Implement both behind `PresentationWriter`:

1. **`OpenXmlPresentationWriter` (default, always available).** Operates on the `.pptx` ZIP package directly: copies all untouched parts byte-for-byte, adds `ppt/media/*` audio parts, slide relationships, `[Content_Types].xml` entries, a `<p:pic>` media shape, and a `<p:timing>` tree replicating the exact structure PowerPoint's own *Record Slide Show* produces (verified against a real recorded deck — see powerpoint-integration-proof.md). Self-running mode additionally sets `<p:transition advTm="...">` per slide.
2. **`PowerPointComPresentationWriter` (optional, Windows + PowerPoint).** Uses `Shapes.AddMediaObject2` + `AnimationSettings`/timeline via COM in a **dedicated worker subprocess** (`com_worker.py`) with: STA apartment init, explicit `Marshal`-style release (del + gc + CoUninitialize), hard wall-clock timeout with process kill, retry policy, `DisplayAlerts=ppAlertsNone`, tracking of the PowerPoint PID it started (never touching pre-existing POWERPNT.EXE), and post-write open/validate/repair pass.

The OpenXML writer is the production default because it is deterministic, testable on any OS, and cannot hang. The COM writer serves as final validator and fallback when PowerPoint is present.

## Consequences
- Package-level regression tests run cross-platform in CI; COM tests run only on the self-hosted Windows runner and are skipped (reported as skipped, never passed) elsewhere.
- The timing XML template is data, derived from a PowerPoint-authored deck, minimizing schema-drift risk.
