# Troubleshooting

**No GPU detected** — Everything still works on CPU; generation is slower. The System Check screen shows what was detected. For NVIDIA GPUs, install the current Game Ready/Studio driver (the app bundles its own CUDA-enabled PyTorch; the CUDA Toolkit is not needed).

**CUDA mismatch / GPU errors** — Update the NVIDIA driver, restart, re-check System Check. If errors persist, switch the engine to CPU mode in Settings; report the diagnostic ID.

**Model download failed** — Downloads resume; re-run first-run setup or `scripts\download_models.py`. Checksums are verified, so a partially downloaded model is never used silently.

**Generation is slow** — Use the draft voice or Kokoro for iteration and the premium engine for the final render; close other GPU applications; shorter reference clips also speed up cloning.

**PowerPoint unavailable** — Only MP4 export and the optional COM validation need PowerPoint. Narrated `.pptx` export works without it.

**PowerPoint COM timeout / modal dialog** — PowerPoint was busy or showing a dialog. Close dialogs and retry; the app only ever terminates the PowerPoint instance it started itself.

**Audio missing after export** — Verify the slide showed a duration before export and the export summary listed the slide. Run the exported deck's validation again from Export; send the diagnostic ID if it fails.

**Narration doesn't start automatically** — Confirm you're in Slide Show mode (playback settings apply only there) and the deck was exported by the app (not re-saved from another tool that strips timing).

**Deck repair warning on open** — Should not occur; exports are validated structurally before being handed to you. If PowerPoint still offers to repair, keep the file, note the diagnostic ID from Export history, and open a bug — this is release-blocking for us.

**Unsupported presentation** — Password-protected and macro-enabled files are rejected by design; remove protection/macros in PowerPoint and re-import.

**Low-quality voice clone** — Re-run My Voice with fewer, cleaner segments (the quality score helps); record fresh reference audio in a quiet room; raise Steadiness and lower Expressiveness.

**Incorrect pronunciation** — Add a dictionary rule (`term = spoken form`), verify in the normalized preview, regenerate the slide.

**Logs and diagnostic bundle** — `scripts\diagnose.ps1 -ExportZip` writes a bundle containing system/engine info only — no scripts, recordings, deck contents, or credentials unless you opt in.
