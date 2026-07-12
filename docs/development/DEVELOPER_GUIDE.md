# Developer guide

## Layout
`src/narrateddeck` (backend, layered domain/application/infrastructure/api/workers) · `apps/web` (React UI) · `apps/desktop` (pywebview shell) · `tests` (unit/integration/regression/e2e/performance) · `scripts` (PowerShell tooling) · `docs`.

## Daily loop
```powershell
.\scripts\setup.ps1          # once
$env:PYTHONPATH="src;."
.\.venv\Scripts\python -m pytest tests -m "not com" -q     # backend
cd apps\web; npm run dev      # UI with proxy to 127.0.0.1:8471
python -m uvicorn --factory narrateddeck.api.app:create_app --port 8471
```

## Adding a TTS provider
Implement the `TtsProvider` protocol in `infrastructure/tts/`, lazy-import heavy deps, report install state via `health_check()` (never raise at import), register in `TtsRegistry`, pin the package in `pyproject.toml [tts]`, add the model to `models.lock.json`, and add an integration test guarded by installation state.

## Error handling contract
Raise `NarratedDeckError(code, message, remediation, slide_number=?, retryable=?)` — the API and UI render it verbatim with the diagnostic ID; raw exceptions become NDS-9999 and are logged with stack traces (never shown to users).

## Migrations
Change ORM models → `alembic revision --autogenerate -m "..."` → review → commit. `setup.ps1` runs `alembic upgrade head` idempotently.
