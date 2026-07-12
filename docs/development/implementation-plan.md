# Implementation plan

Phase 1 Core engine (this delivery): domain + script pipeline + OpenXML reader/writer/embedder/validator + audio pipeline + voice extraction/scoring + persistence + API + worker queue + tests run on real decks.
Phase 2 UI: React app wired to API; Playwright suite.
Phase 3 Windows: COM writer live validation, installer (PyInstaller+Inno), self-hosted runner, MP4 export validation.
Phase 4 Models at scale: Chatterbox/OpenVoice on user GPU, benchmark table, acceptance run per section 20, listening tests.
Each phase ends with the gate report updated from actual evidence.
