# User guide

## Importing a deck
Drag your `.pptx` onto the import screen (or paste its full path). You'll see the file name, slide count, how many slides have speaker notes, how many already contain recorded narration, and any warnings (hidden slides, multiple audio objects). Password-protected and macro-enabled files are not supported; save them as a plain `.pptx` first. Your original file is copied into the project and never modified.

## Creating My Voice
On the voice step, choose **Analyze deck recordings**. The app extracts the narration already recorded in your deck, cleans it, and scores each segment for noise, clipping, and silence. Review the selected segments (listen, include, exclude), then confirm two statements — that the recordings contain your own voice and that you authorize creating a local profile — and click **Create My Voice**. At least ~20 seconds of clean speech is required; if your deck doesn't have enough, record 30–60 seconds with the guided recorder. **Delete My Voice** removes every related file.

## Choosing a voice
My Voice appears first when available. Built-in voices (Kokoro) work without a GPU; the draft voice is instant and robotic — useful for checking timing before a final render. The engine indicator shows whether the high-quality engine is running on your GPU or CPU.

## Editing scripts
The center panel shows each slide's narration, taken from its speaker notes. Edit freely — only the affected slide regenerates. **Reset to original notes** restores the notes text. Blank lines in notes become natural pauses.

## Pronunciation dictionary
In the right panel, add one rule per line: `term = spoken form`, e.g. `SailPoint IIQ = Sail Point eye eye cue` or `OAuth = oh-auth`. Rules with uppercase letters match case-sensitively. Use the normalized-text preview to check exactly what will be spoken.

## Generating narration
**Generate all slides** or generate slides individually. Progress is shown per slide; a failing slide never stops the others. Pause, resume, cancel, and retry-failed are always available. Slides whose script, voice, and settings haven't changed reuse cached audio instantly.

## Reviewing slides
Each generated slide gets a player (play/pause/seek), its duration, and status: Ready, Missing script, Generating, Generated, Needs review, Approved, or Failed. Approve slides as you verify them; regenerate after any edit.

## Export modes
- **Narrated PowerPoint** — narration plays automatically; you advance slides.
- **Self-running** — each slide advances after its narration plus a configurable pause (250–1500 ms). Slides with intentional longer timings keep the longer value (you'll see a note).
- **Audio files only** / **Script and audio package** — for external workflows.
- **MP4 video** — available when Microsoft PowerPoint is installed.

Every export writes a new file; the exact destination is shown with an Open-folder button. For slides that already contained narration, choose replace, keep, or skip — nothing is deleted without your choice.

## Reopening projects
Projects appear on the start screen and restore scripts, voices, settings, generated audio, and approvals. If the original source file changed since import, the app tells you and asks you to re-import rather than guessing at stale slide mappings.
