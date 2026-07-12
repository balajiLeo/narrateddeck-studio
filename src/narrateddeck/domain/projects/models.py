"""Project aggregate (see package docstring).

The persisted project shape lives in
`narrateddeck.infrastructure.persistence.models` (SQLAlchemy rows) and its
client-facing shape in `narrateddeck.api.schemas`. Keeping a third parallel
dataclass here would duplicate logic, so this module intentionally defines
nothing."""
