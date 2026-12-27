"""Small helpers for writing incident bundles. Contains no expected answers."""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

START = datetime(2027, 3, 4, 6, 0, tzinfo=timezone.utc)
WORDS = ("parcel", "route", "depot", "manifest", "tariff", "customs", "fleet", "hub", "scan", "invoice", "linehaul", "pickup")
ROLES = ("loader", "sync", "builder", "enricher", "exporter", "rollup", "ingest", "worker")


@dataclass
class Label:
    verdict: str
    domain: str | None = None
    # Text that must appear in the accepted trigger; None when no trigger should be claimed.
    cause: str | None = None
    component: str | None = None
    # True when naming a root cause would be wrong.
    abstain: bool = False
    impact: tuple[str, ...] = ()
    incidents: int = 1


@dataclass
class Bundle:
    files: dict[str, str] = field(default_factory=dict)

    def json(self, name: str, value: Any) -> "Bundle":
        self.files[name] = json.dumps(value, indent=1)
        return self

    def lines(self, name: str, rows: list[Any]) -> "Bundle":
        self.files[name] = "\n".join(row if isinstance(row, str) else json.dumps(row) for row in rows) + "\n"
        return self

    def write(self, folder: Path) -> Path:
        for name, text in self.files.items():
            path = folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")
        return folder


class World:
    """Random names, times and numbers, so nothing can be recognised by name."""

    def __init__(self, seed: int) -> None:
        self.random = random.Random(seed)
        words = self.random.sample(WORDS, 6)
        joiner = self.random.choice(("-", "_"))
        self.names = [f"{word}{joiner}{self.random.choice(ROLES)}" for word in words]
        self.shift = timedelta(minutes=self.random.randint(0, 600))

    def at(self, minute: float) -> str:
        return (START + self.shift + timedelta(minutes=minute)).strftime("%Y-%m-%dT%H:%M:%SZ")

    def log(self, minute: float, level: str, component: str, message: str) -> dict[str, Any]:
        return {"timestamp": self.at(minute), "level": level, "service": component, "message": message}

    def series(self, name: str, component: str, values: list[float], start: float = 0, step: float = 5) -> dict[str, Any]:
        return {"name": name, "component": component,
                "samples": [{"timestamp": self.at(start + index * step), "value": value} for index, value in enumerate(values)]}

    def run(self, identifier: str, component: str, minute: float, status: str, length: float = 3, **extra: Any) -> dict[str, Any]:
        return {"run_id": identifier, "job": component, "started_at": self.at(minute), "ended_at": self.at(minute + length),
                "status": status, **extra}

    def signal(self, name: str, component: str, minute: float, **extra: Any) -> dict[str, Any]:
        return {"alert": {"name": name, "component": component, "timestamp": self.at(minute), "severity": "high", **extra}}

    def change(self, identifier: str, component: str, minute: float, summary: str, **extra: Any) -> dict[str, Any]:
        return {"change_id": identifier, "component": component, "timestamp": self.at(minute), "summary": summary, **extra}

    def decoy(self, component: str, minute: float = 18) -> dict[str, Any]:
        """A recent, harmless change to something unrelated."""

        return self.change(f"CHG-{self.random.randint(100, 499)}", component, minute, "Raised log retention", change_type="config",
                           parameter="log.retention_days", old_value=7, new_value=14)
