# Windows PowerPoint runner & runbook

## Self-hosted runner (CI)
1. Windows 11 machine with Microsoft PowerPoint (M365) activated, FFmpeg on PATH, Python 3.11, Git.
2. Install a GitHub self-hosted runner; add labels `windows`, `powerpoint`.
3. The `windows-powerpoint.yml` workflow runs `pytest tests -m com` weekly and on demand; results are uploaded as artifacts. Hosted runners never claim these tests.

## Manual acceptance runbook (release gate, ~30 min)
On the target Windows 11 machine, from a clean clone:
1. `.\scripts\setup.ps1` → expect green summary. **Gate: GitHub checkout setup.**
2. `.\scripts\start.ps1` → app window opens. **Gate: launch.**
3. Import the real acceptance deck; verify slide/notes/audio counts match PowerPoint's own view. **Gates: upload, notes extraction, existing-audio detection.**
4. Create My Voice from deck recordings (confirm both consent boxes). Preview one slide with My Voice. **Gates: My Voice, preview.**
5. Generate the full deck; then export presenter mode AND self-running mode.
6. Open both exports in PowerPoint: no repair prompt (**gate**), press F5:
   - narration starts by itself on each slide (**gate: automatic playback**),
   - no speaker icon visible during the show (**gate: icon hidden**),
   - presenter deck waits for you; self-running deck advances ~0.7 s after narration (**gates: both modes**).
7. Copy the self-running export to another folder/PC, reopen, re-run the show. **Gate: portability.**
8. Verify the source deck's modification time/hash is unchanged. **Gate: source preservation.**
9. `pytest tests -m com` → all pass. Record results in docs/testing/release-gates.md with dates and hardware.
