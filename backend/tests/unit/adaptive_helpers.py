"""Simulated incidents and unreliable sources for the investigation loop.

All evidence here is SIMULATED. None of it is taken from an evaluation set, and no helper says what the answer is.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from corroborix.agent import Investigation, investigate
from corroborix.intake import open_bundle
from corroborix.intake.model import Observation, Source

from test_scenarios import alert, at, change, edges, runs

POOL_ERROR = "connection pool exhausted: 9 connections requested, limit 3"


def write(folder: Path, files: dict[str, Any]) -> Path:
    for name, body in files.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body if isinstance(body, str) else json.dumps(body), encoding="utf-8")
    return folder


def look(folder: Path, files: dict[str, Any], **options: Any) -> Investigation:
    with open_bundle(write(folder, files)) as evidence:
        return investigate(evidence, **options)


def pool_incident() -> dict[str, Any]:
    """A pool limit was cut and runs began to fail."""

    return {"alert.json": alert("pricing", "run failures", 10), "runs.json": {"runs": runs("pricing", "SSSSSSFFFF", POOL_ERROR)},
            "changes.json": {"changes": [change("chg-7", "pricing", 5.5, "db.max_connections", 20, 3)]}}


def calm_service(number: int) -> dict[str, Any]:
    name = f"bystander{number:02d}"
    return {f"{name}/logs.json": {"logs": [{"timestamp": at(minute), "level": "INFO", "service": name, "message": "request completed ok"} for minute in range(3)]}}


def noisy(files: dict[str, Any], count: int) -> dict[str, Any]:
    """The same incident among many services that have nothing to do with it."""

    found = dict(files)
    for number in range(count):
        found.update(calm_service(number))
    return found


def passed_on() -> dict[str, Any]:
    """The alerted service only repeats what a service two steps up began."""

    down = "upstream dependency unavailable: HTTP 503 from pricing"
    return {"alert.json": alert("web", "run failures", 12), "web/runs.json": {"runs": runs("web", "SSSSSSSFFFF", down)},
            "web/dependencies.json": edges(("pricing", "web")), "pricing/runs.json": {"runs": runs("pricing", "SSSSSSFFFFF", POOL_ERROR)},
            "pricing/changes.json": {"changes": [change("chg-7", "pricing", 5.5, "db.max_connections", 20, 3)]},
            "web/changes.json": {"changes": [change("chg-8", "web", 4, "log.retention_days", 7, 14)]}}


class Wrapped:
    """A store whose reads can be made to fail. It counts every read."""

    def __init__(self, inner: Any, act: Callable[[str], Any] | None = None) -> None:
        self.inner, self.act, self.name, self.mode = inner, act, inner.name, inner.mode
        self.calls: list[str] = []

    def sources(self) -> list[Source]:
        return self.inner.sources()

    def read(self, source_id: str) -> list[Observation]:
        self.calls.append(source_id)
        answer = self.act(source_id) if self.act else None
        return self.inner.read(source_id) if answer is None else answer

    def sanitize_report(self) -> Any:
        return self.inner.sanitize_report()


def reads(run: Investigation) -> list[str]:
    return [step.source for step in run.steps]
