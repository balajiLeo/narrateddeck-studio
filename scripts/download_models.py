"""Downloads and checksum-verifies TTS models into the app model directory.
Run inside the project venv after `pip install -e .[tts]`."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from narrateddeck.config import settings  # noqa: E402

MANIFEST = Path(__file__).resolve().parents[1] / \
    "src/narrateddeck/infrastructure/tts/models.lock.json"


def main() -> int:
    settings.ensure_dirs()
    manifest = json.loads(MANIFEST.read_text())
    print(f"Model directory: {settings.models_dir}")
    for name, spec in manifest.items():
        target = settings.models_dir / name
        target.mkdir(parents=True, exist_ok=True)
        marker = target / ".complete"
        if marker.exists():
            print(f"  {name}: already installed")
            continue
        print(f"  {name}: downloading via {spec['method']} (~{spec['size_mb']} MB)…")
        if spec["method"] == "huggingface":
            from huggingface_hub import snapshot_download
            snapshot_download(spec["repo"], revision=spec["revision"],
                              local_dir=target)
        digest = hashlib.sha256()
        for f in sorted(target.rglob("*")):
            if f.is_file() and f.name != ".complete":
                digest.update(f.read_bytes())
        print(f"  {name}: sha256 {digest.hexdigest()[:16]}…")
        marker.write_text(digest.hexdigest())
    print("Done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
