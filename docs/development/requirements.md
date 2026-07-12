# Requirements

## Functional (F)
F1 Import `.pptx` (drag-drop/file picker); reject non-pptx, encrypted, macro (`.pptm` per support policy), oversize (>2 GB), zip-bombs.
F2 Scan deck: slides, thumbnails, speaker notes, existing audio per slide, warnings.
F3 Narration source per slide: notes (default) | slide text | pasted script | mapping file | none. Placeholder detection ("TBD", "Slide 1", "Add narration").
F4 Script pipeline: segmentation, chunking, pause hints from blank lines, pronunciation dictionary (global+per-slide), number/date/currency/URL/acronym normalization, preview of normalized text. No LLM rewriting by default; optional rewrite = opt-in, previewed, reversible, labeled.
F5 Voices: My Voice (from deck audio or guided recorder, consent-gated, deletable), built-in (Kokoro), other local profiles, optional cloud.
F6 Generation: per-slide or full deck, queued, progress, pause/cancel/retry/resume, per-slide failure isolation, cache by (script, voice, settings) hash.
F7 Review: play/pause/seek, regenerate, edit script, version compare, approve, reset to notes.
F8 Embed: one audio/slide, autoplay, hidden icon, stop at slide end, no loop, embedded not linked, portable.
F9 Modes: presenter-controlled; self-running (advTm = narration + padding 250–1500 ms, per-slide opt-out, documented merge rule, animation-conflict warnings).
F10 Existing audio: keep | replace | extract-only | build My Voice | skip | compare. Never delete without explicit replacement. Always write new output file; source never modified (enforced by read-only open + fingerprint check).
F11 Export: narrated pptx, self-running pptx, audio-only, script+audio bundle, MP4 via PowerPoint COM when available. Show destination + Open folder.
F12 Projects: fingerprint, scripts (orig+edited), voice+settings, audio versions, approvals, export/error history, seeds, provider versions; resume; source-change reconciliation.
F13 Diagnostics: System Check screen + diagnose.ps1 + diagnostic ZIP (privacy-filtered).

## Nonfunctional (N)
N1 Local-first; network only for model download/updates/opt-in cloud. N2 100-slide deck loads without UI freeze (scan < 15 s, thumbnails async). N3 Errors: plain-language, slide-scoped, remediation + diagnostic ID; raw tracebacks only in structured logs. N4 Security: path/MIME validation, zip-bomb limits (ratio 200:1, 4 GB uncompressed cap, 10k entries), filename sanitization, temp-dir isolation + cleanup, no shell string interpolation, keyring secrets, voice-consent gate. N5 Coverage ≥85% domain+application. N6 Idempotent setup scripts. N7 Pinned dependencies. N8 Semantic versioning + conventional commits.
