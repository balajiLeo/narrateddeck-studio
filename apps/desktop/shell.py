"""Desktop shell: starts the backend on a loopback ephemeral port and opens a
WebView2 window (pywebview). Closing the window stops the backend.

Packaged by PyInstaller as NarratedDeckStudio.exe (see scripts/package.ps1)."""
from __future__ import annotations

import socket
import threading

import uvicorn

from narrateddeck.api.app import create_app


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main() -> None:
    port = _free_port()
    config = uvicorn.Config(create_app(), host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    import webview  # pywebview; WebView2 runtime ships with Windows 11
    window = webview.create_window("NarratedDeck Studio", f"http://127.0.0.1:{port}/",
                                   width=1280, height=840, min_size=(1000, 700))
    webview.start()          # blocks until the window closes
    server.should_exit = True
    thread.join(timeout=5)


if __name__ == "__main__":
    main()
