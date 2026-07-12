# PowerPoint integration proof

## Ground truth
The embedding strategy is not speculative: both user-provided acceptance decks
(`API_Testing_Mastery_Course.pptx`, 49 slides; `SailPoint_For_Manual_Testers_Deck.pptx`, 30 slides)
contain narration recorded with PowerPoint's own **Record Slide Show**. Extracting slide1 of the API
deck shows exactly what PowerPoint itself writes, and our `OpenXmlPresentationWriter` replicates it:

1. **Media part**: `ppt/media/mediaN.m4a` (AAC). We embed M4A/AAC (PowerPoint-native narration format)
   or WAV/MP3, all registered in `[Content_Types].xml`.
2. **Slide relationships** (two per audio, matching PowerPoint):
   - `http://schemas.microsoft.com/office/2007/relationships/media` → media part
   - `.../officeDocument/2006/relationships/audio` → media part
3. **Shape**: a `<p:pic>` with `<a:audioFile r:link=.../>` + `<p14:media r:embed=.../>` extension,
   placed off-slide/hidden-icon semantics via `<p:nvPicPr>` and the timing node's `showWhenStopped="0"`.
4. **Timing tree** (verbatim structure observed in the recorded deck):
   - `mainSeq` containing a `mediacall` `presetClass` par with `<p:cmd type="call" cmd="playFrom(0.0)">`
     targeting the audio shape, start condition `delay="0"` → **autoplay on slide entry**.
   - `<p:audio isNarration="1">` wrapping `<p:cMediaNode vol="80000" showWhenStopped="0">` with
     `endCondLst` `onStopAudio` → **icon hidden, narration semantics, stops with slide**.
5. **Self-running mode**: per-slide `<p:transition spd="med" advClick="1" advTm="{narration_ms + padding}">`;
   documented merge rule: existing `advTm` is replaced by `max(existing, narration+padding)` unless the
   slide is excluded; a warning lists every slide whose original timing was altered.

## Verification levels
- **L1 (automated, any OS)**: round-trip package tests — ZIP integrity, XML schema well-formedness,
  relationship resolution, content types, timing-tree equivalence to the recorded-deck reference,
  byte-identity of all unrelated parts.
- **L2 (automated, Windows runner)**: COM open → `Presentation.Slides(n).Shapes` media check →
  save-as → reopen without repair dialog (`DisplayAlerts` trap) → slideshow `Run()` smoke.
- **L3 (human)**: listening/playback checklist (docs/testing/human-listening-checklist.md).

Status in this handover: L1 executed and reported; L2/L3 require the user's Windows+PowerPoint machine
(runbook: docs/testing/windows-runbook.md).
