# Contributing

- Branch from `main`; protect `main` (require PR + passing CI + 1 review; no force pushes).
- Conventional commits (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`). Semantic versioning; update `CHANGELOG.md` under *Unreleased*.
- Every behavior change ships with tests. `pytest -m "not com"` and `npm run typecheck` must pass before review.
- No business logic in route handlers, React components, or PowerPoint adapters — keep it in `domain`/`application`.
- Never commit: secrets, user decks, voice recordings, model weights.
- PowerPoint-affecting changes must run `pytest -m com` on a Windows+PowerPoint machine (attach evidence to the PR) or be explicitly queued for the weekly Windows-runner workflow.
