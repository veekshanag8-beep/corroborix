"""FastAPI application: health, the GET-only dashboard API, cases and the built dashboard.

This module contains no RCA logic. ``/api`` only reads. ``/review`` records cases and human
decisions in Corroborix's own database.
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from corroborix import __version__
from corroborix.casework import CaseService
from corroborix.dashboard import DashboardService, DashboardSettings, build_router
from corroborix.intake.live import LiveSources
from corroborix.live.monitor import LiveMonitor
from corroborix.logs import configure as configure_logs

from .review import build_review_router


def health() -> dict[str, str | int]:
    """Return a deterministic health response for M0 smoke checks."""
    return {
        "status": "ok",
        "service": "corroborix",
        "level": 2,
        "version": __version__,
    }


def create_app(settings: DashboardSettings | None = None) -> FastAPI:
    configure_logs()
    resolved = settings if settings is not None else DashboardSettings.from_env()
    cases = CaseService(os.environ.get("CORROBORIX_CASES_DIR") or "runs/casework")
    live = os.environ.get("CORROBORIX_LIVE_SOURCES")
    monitor = LiveMonitor(LiveSources.load(live), cases) if live else None

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        if password := cases.accounts.first_approver():
            print(f"\nSign in to decide cases. User name: approver   Password: {password}\nThis is shown once. "
                  "Add people with: corroborix account add NAME\n", flush=True)
        if monitor:
            monitor.start()
        yield
        if monitor:
            monitor.stop()

    application = FastAPI(title="Corroborix", version=__version__, lifespan=lifespan)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=list(resolved.cors_origins),
        allow_methods=["GET"],
        allow_headers=["Accept"],
    )
    application.get("/health")(health)
    application.include_router(build_router(DashboardService(resolved)))
    application.include_router(build_review_router(cases, monitor, os.environ.get("CORROBORIX_REVIEW_TOKEN", "")))
    if static := os.environ.get("CORROBORIX_STATIC_DIR"):
        _serve_dashboard(application, Path(static).resolve())
    return application


def _serve_dashboard(application: FastAPI, root: Path) -> None:
    """Serve the built dashboard from the same origin, so no write needs CORS."""

    if not (root / "index.html").is_file():
        return

    @application.get("/{path:path}", include_in_schema=False)
    def dashboard(path: str) -> FileResponse:
        if path.split("/")[0] in ("api", "review", "health"):
            raise HTTPException(404, "Not found.")
        target = (root / path).resolve()
        if not (target.is_relative_to(root) and target.is_file()):
            target = root / "index.html"
        # Built assets get a new name when they change. Browsers must check anything else again,
        # or a returning visitor keeps the old page after an update.
        headers = None if target.is_relative_to(root / "assets") else {"Cache-Control": "no-cache"}
        return FileResponse(target, headers=headers)


app = create_app()
