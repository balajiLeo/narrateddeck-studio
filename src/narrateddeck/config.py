"""Application configuration. All paths derive from a single data root; no
hardcoded machine-specific paths."""
from __future__ import annotations

import os
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings


def _default_data_root() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
        return base / "NarratedDeckStudio"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "narrateddeck-studio"


class Settings(BaseSettings):
    model_config = {"env_prefix": "NDS_"}

    data_root: Path = Field(default_factory=_default_data_root)
    max_pptx_bytes: int = 2 * 1024**3
    zip_max_entries: int = 20_000
    zip_max_uncompressed_bytes: int = 4 * 1024**3
    zip_max_ratio: float = 200.0
    trailing_silence_ms: int = 700          # 250–1500 permitted
    self_running_padding_ms: int = 700
    target_lufs: float = -18.0
    peak_dbfs: float = -1.5
    stt_similarity_threshold: float = 0.80
    diagnostic_logging: bool = False

    @property
    def projects_dir(self) -> Path:
        return self.data_root / "projects"

    @property
    def voices_dir(self) -> Path:
        return self.data_root / "voices"

    @property
    def models_dir(self) -> Path:
        return self.data_root / "models"

    @property
    def tmp_dir(self) -> Path:
        return self.data_root / "tmp"

    @property
    def db_path(self) -> Path:
        return self.data_root / "narrateddeck.sqlite3"

    def ensure_dirs(self) -> None:
        for p in (self.projects_dir, self.voices_dir, self.models_dir, self.tmp_dir):
            p.mkdir(parents=True, exist_ok=True)


settings = Settings()
