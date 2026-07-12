"""FastAPI application wiring (composition root)."""
from __future__ import annotations

import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .. import __version__
from ..errors import NarratedDeckError
from ..logging_setup import configure
from .routers import decks, generation, projects, system, voices

log = logging.getLogger(__name__)


def create_app() -> FastAPI:
    configure()
    app = FastAPI(title="NarratedDeck Studio", version=__version__)
    app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173",
                                                      "http://127.0.0.1:5173"],
                       allow_methods=["*"], allow_headers=["*"])

    @app.exception_handler(NarratedDeckError)
    async def _nde_handler(_request, exc: NarratedDeckError):
        log.error("user-facing error %s", exc.code.value,
                  extra={"code": exc.code.value, "diagnostic_id": exc.diagnostic_id})
        return JSONResponse(status_code=422, content={"error": exc.to_dict()})

    @app.exception_handler(Exception)
    async def _unexpected(_request, exc: Exception):
        log.exception("unexpected error")
        return JSONResponse(status_code=500, content={"error": {
            "code": "NDS-9999",
            "message": "Something unexpected went wrong.",
            "remediation": "Retry the action; if it persists, export a diagnostic bundle.",
            "diagnostic_id": "see-logs"}})

    @app.middleware("http")
    async def _no_stale_shell(request, call_next):
        """The page shell must never be cached: hashed JS/CSS bundles change
        on every update, and a browser-cached index.html would keep loading
        the previous UI (or a deleted bundle) after an app update."""
        response = await call_next(request)
        content_type = response.headers.get("content-type", "")
        if content_type.startswith("text/html"):
            response.headers["Cache-Control"] = "no-cache, must-revalidate"
        return response

    app.include_router(system.router, prefix="/api/system", tags=["system"])
    app.include_router(decks.router, prefix="/api/decks", tags=["decks"])
    app.include_router(projects.router, prefix="/api/projects", tags=["projects"])
    app.include_router(voices.router, prefix="/api/voices", tags=["voices"])
    app.include_router(generation.router, prefix="/api", tags=["generation"])

    web_dist = Path(__file__).resolve().parents[3] / "apps" / "web" / "dist"
    if web_dist.exists():
        app.mount("/", StaticFiles(directory=web_dist, html=True), name="web")
    return app
