# Testing

## Pyramid & markers
| Layer | Marker | Where it runs |
|---|---|---|
| Unit (domain/application, no I/O) | `unit` | everywhere |
| Integration (package I/O, FFmpeg, SQLite, API, worker) | `integration` | everywhere |
| Regression matrix (fixture decks + real decks) | `regression` | everywhere |
| PowerPoint COM / slideshow | `com` | self-hosted Windows runner only |
| GPU model tests | `gpu` | machine with models installed |
| Playwright UI | — | CI job `e2e` |

## Commands
```powershell
.\scripts\test.ps1                    # full local suite + coverage
pytest tests -m "not com"             # cross-platform suite
pytest tests -m com                   # Windows + PowerPoint machine only
cd apps\web; npx playwright test      # UI suite (needs built frontend)
```

## Fixtures
`tests/fixtures/build_fixtures.py` generates 14 synthetic decks (notes/no-notes/placeholders, hyperlinks, images, charts, hidden slides, transitions with existing advTm, long narration, Unicode, corrupt, password-protected, macro-enabled). The two **real acceptance decks** (49-slide API Testing Mastery, 30-slide SailPoint, both with recorded narration) drive `tests/regression/test_real_decks.py` and the voice-service tests; they are not committed — place them locally to run acceptance tests, otherwise those tests skip with an explicit reason.

## Windows runner setup
See `docs/testing/windows-runner.md`. Summary: Windows 11 + PowerPoint (M365), self-hosted GitHub runner labeled `[self-hosted, windows, powerpoint]`, weekly `windows-powerpoint.yml` workflow; results uploaded as artifacts.

## Regression matrix & gates
`docs/testing/release-gates.md` maps every section-26 gate to its evidence. `docs/testing/human-listening-checklist.md` documents the human acceptance pass (voice similarity, naturalness, pronunciation, pacing, mapping, transitions, portability).

## Current results
84 automated tests pass; domain+application coverage 89% (see CI artifacts / gate report). COM and GPU suites are environment-gated and reported as skipped elsewhere — never faked.
