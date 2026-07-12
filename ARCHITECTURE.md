# Architecture

## System context
```mermaid
flowchart LR
    U[User] --> W[Desktop window\npywebview + WebView2]
    W --> F[React app\napps/web]
    F -->|HTTP 127.0.0.1| A[FastAPI\nnarrateddeck.api]
    A --> APP[Application services]
    APP --> D[Domain\nnarration · presentations · voices]
    APP --> P[(SQLite\nprojects)]
    APP --> T[TTS providers\nChatterbox · OpenVoice · Kokoro · eSpeak · cloud]
    APP --> X[OpenXML writer/reader/validator]
    APP --> C[COM worker\nseparate process]
    C --> PPT[Microsoft PowerPoint]
    APP --> FF[FFmpeg]
```

## Layering
- **domain/** — pure logic, no I/O: script normalization, pronunciation, chunking, placeholder detection, presets, value objects.
- **application/** — use-case services: voice preparation, narration generation (with caching + provider fallback), export orchestration.
- **infrastructure/** — adapters: OPC/OpenXML package handling, COM supervision, FFmpeg, TTS engines, SQLite, keyring, diagnostics.
- **api/** — thin FastAPI routers; no business logic in handlers.
- **workers/** — background generation queue (pause/cancel/retry/resume, per-slide failure isolation).

## Data flow (generation)
```mermaid
sequenceDiagram
    participant UI
    participant API
    participant Worker
    participant NS as NarrationService
    participant TTS
    participant FF as FFmpeg
    UI->>API: POST /projects/{id}/generate
    API->>Worker: submit(slides, voice, settings)
    loop each slide
        Worker->>NS: generate_slide()
        NS->>NS: dictionary → normalize → chunk (cache check)
        NS->>TTS: synthesize(chunks, reference wavs)
        TTS-->>NS: raw WAV (+fallback chain on failure)
        NS->>FF: trim/fade → loudnorm → M4A
        NS-->>Worker: SlideAudio (duration, warnings)
    end
    UI->>API: poll /jobs/{id}
```

## PowerPoint integration
Two writers behind one interface (ADR-002). `OpenXmlPresentationWriter` is the default: byte-for-byte copy of untouched parts, media part + dual relationships + `<p:pic>` + `<p:timing>` replicating PowerPoint's own Record-Slide-Show output (verified against a real recorded deck), `advTm` merge rule for self-running mode, `mc:AlternateContent`-aware transition handling. `PowerPointComPresentationWriter` runs COM in a supervised subprocess (hard timeout, retry, kills only its own POWERPNT PID) for native insertion and final open-without-repair validation.

## Storage
`%LOCALAPPDATA%\NarratedDeckStudio\` — `narrateddeck.sqlite3` (projects, slides, exports, errors; Alembic migrations), `projects/<id>/` (working copy + per-slide audio versions keyed by generation hash), `voices/` (consented reference clips + profile.json), `models/` (checksum-verified TTS weights), `tmp/` (isolated scratch, cleaned automatically).

## Security decisions
Zip-bomb limits (entries/size/ratio) before any parse; OLE-header detection for encrypted decks; `.pptm` rejected by policy; filename sanitization on export; FFmpeg/COM always invoked with argument lists, never shell strings; API bound to 127.0.0.1; keys only in the OS credential store (graceful degradation without one); voice cloning gated on explicit ownership consent; "Delete My Voice" removes all artifacts.

## Tradeoffs
- pywebview shell instead of Tauri (ADR-001): one packaging toolchain; revisit if a Rust shell becomes worthwhile.
- Draft eSpeak voice included: guarantees a zero-download working pipeline and honest CI; clearly labeled, never presented as natural.
- Single-threaded generation queue: TTS models are not GPU-concurrency-safe; simplicity beats speculative parallelism.
