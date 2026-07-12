"""Chatterbox synthesis worker.

Runs inside the dedicated voice-engine environment (Python 3.12 venv with
torch + chatterbox-tts), separate from the app server's interpreter. The
provider shells out to this script with a JSON job file:

    {"chunks": [[text, pause_after_ms], ...], "ref": "path.wav" | null,
     "exaggeration": 0.5, "cfg_weight": 0.5, "seed": 123 | null,
     "out": "output.wav"}

Prints a single JSON result line on stdout."""
from __future__ import annotations

import json
import sys


def main() -> int:
    with open(sys.argv[1], encoding="utf-8") as fh:
        job = json.load(fh)
    try:
        import numpy as np
        import torch
        from chatterbox.tts import ChatterboxTTS
    except ImportError as exc:
        print(json.dumps({"ok": False, "error": f"engine import failed: {exc}"}))
        return 1

    device = "cuda" if torch.cuda.is_available() else "cpu"
    if job.get("seed") is not None:
        torch.manual_seed(int(job["seed"]))
    model = ChatterboxTTS.from_pretrained(device=device)
    sample_rate = model.sr

    pieces: list[np.ndarray] = []
    for text, pause_ms in job["chunks"]:
        kwargs = {"exaggeration": float(job.get("exaggeration", 0.5)),
                  "cfg_weight": float(job.get("cfg_weight", 0.5))}
        if job.get("ref"):
            kwargs["audio_prompt_path"] = job["ref"]
        wav = model.generate(text, **kwargs)
        audio = wav.squeeze().cpu().numpy()
        pieces.append(audio)
        pieces.append(np.zeros(int(sample_rate * int(pause_ms) / 1000), dtype=audio.dtype))

    full = np.concatenate(pieces) if pieces else np.zeros(1, dtype="float32")
    import wave
    with wave.open(job["out"], "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes((np.clip(full, -1, 1) * 32767).astype("int16").tobytes())
    print(json.dumps({"ok": True, "duration": len(full) / sample_rate, "device": device}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
