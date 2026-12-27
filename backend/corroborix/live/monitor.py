"""Watch live services and open one case per incident. Sends GET requests only."""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from typing import Any

from corroborix.casework import CaseService
from corroborix.intake.live import LiveSources, capture, failing_services, service_metrics
from corroborix.reasoning.facts import SLOW, Series

# Fewer readings than this do not show what is normal.
MIN_READINGS = 9
log = logging.getLogger("corroborix.monitor")


class NothingFailing(RuntimeError):
    pass


@dataclass
class Drift:
    """A metric that left its normal range and stayed out, and the value that ends it."""

    service: str
    metric: str
    normal: float
    latest: float
    limit: float
    up: bool

    def ended(self, line: Series, readings: int) -> bool:
        return not all(value > self.limit if self.up else value < self.limit for value in line.values[-readings:])

    def __str__(self) -> str:
        return f"{self.metric} moved from {self.normal:.3g} to {self.latest:.3g}"


def drifting(lines: list[Series], readings: int) -> list[Drift]:
    """Metrics whose last few readings are all out of range, in a direction that is bad for them."""

    found = []
    for line in lines:
        last = set(range(len(line.points) - readings, len(line.points)))
        if line.abnormal and line.baseline is not None and len(line.points) >= MIN_READINGS and last <= set(line.hits):
            recent = line.values[-readings:]
            up = line.direction == "up"
            nearest = min(recent) if up else max(recent)
            found.append(Drift(line.component, line.name, line.baseline, line.values[-1], (line.baseline + nearest) / 2, up))
    return found


class LiveMonitor:
    def __init__(self, sources: LiveSources, cases: CaseService) -> None:
        self.sources, self.cases = sources, cases
        self.state: dict[str, Any] = {"platform": sources.name, "services": list(sources.services), "failing": {}, "silent": [], "slow": {},
                                      "checked_at": None, "open_case": None, "error": None}
        self._open: set[str] = set()
        self._drift: list[Drift] = []  # set while the open case is about metrics alone
        self._stop = threading.Event()
        self._lock = threading.Lock()

    def check(self) -> dict[str, Any] | None:
        """One poll. Returns a package when a new incident was opened."""

        failing, silent = failing_services(self.sources)
        self.state.update(failing=failing, silent=silent, checked_at=_now(), error=None)
        confirmed = {name for name, count in failing.items() if count >= self.sources.failures_to_open} | set(silent)
        drift = [] if failing or silent else self._drifting()
        self.state["slow"] = {item.service: str(item) for item in reversed(drift)}
        if not failing and not silent and not drift:
            self._open, self._drift = set(), []
            self.state["open_case"] = None
            return None
        if confirmed and self._drift:  # it was only slow, and now it fails: that is a new fact
            self._open, self._drift = set(), []
        if not (confirmed or drift) or self._open:
            return None
        self._open, self._drift = confirmed or {item.service for item in drift}, drift
        try:
            return self.open_case(failing, silent, drift)
        except Exception:
            self._open, self._drift = set(), []  # no case was opened, so the next check must try again
            raise

    def _drifting(self) -> list[Drift]:
        """What is out of range now. An open case keeps its first idea of normal, so a long slowdown never becomes normal."""

        lines, readings = service_metrics(self.sources), self.sources.slow_readings_to_open
        if not self._drift:
            return drifting(lines, readings)
        current = {(line.component, line.name): line for line in lines}
        return [replace(item, latest=line.values[-1]) for item in self._drift
                if (line := current.get((item.service, item.metric))) and not item.ended(line, readings)]

    def open_case(self, failing: dict[str, int], silent: list[str], drift: list[Drift] | None = None) -> dict[str, Any]:
        """Report the last failing service in the flow, as a user would see it."""

        with self._lock:
            affected = [name for name in self.sources.services if name in failing or name in silent]
            stamp = _now()
            signal: dict[str, Any] | None = None
            if affected:
                seen = affected[-1]
                detail = "does not answer" if seen in silent and seen not in failing else f"{failing.get(seen, 0)} consecutive failed runs"
                signal = {"name": "consecutive_run_failures", "component": seen, "timestamp": stamp, "severity": "high",
                          "source": "corroborix-monitor", "message": f"{seen}: {detail}"}
            elif drift:
                order = list(self.sources.services)
                worst = max(drift, key=lambda item: (bool(SLOW.search(item.metric)), order.index(item.service) if item.service in order else -1))
                signal = {"name": worst.metric, "component": worst.service, "timestamp": stamp, "severity": "medium", "value": worst.latest,
                          "source": "corroborix-monitor", "message": f"{worst.service}: {worst}, while its runs still succeed"}
            name = f"{self.sources.name}-{stamp[:19].replace(':', '').replace('T', '-')}"
            folder = self.cases.root / "captures" / name
            suffix = 1
            while folder.exists():
                suffix += 1
                folder = folder.with_name(f"{name}-{suffix}")
            capture(self.sources, folder, signal=signal, silent=silent)
            package = self.cases.investigate_capture(folder)
            self.state["open_case"] = package["case_id"]
            return package

    def investigate_now(self) -> dict[str, Any]:
        failing, silent = failing_services(self.sources)
        drift = [] if failing or silent else self._drifting()
        if not failing and not silent and not drift:
            raise NothingFailing("Every service answers, its latest run succeeded and its metrics are normal, so there is nothing to investigate.")
        return self.open_case(failing, silent, drift)

    def start(self) -> None:
        threading.Thread(target=self._loop, daemon=True, name="corroborix-monitor").start()

    def stop(self) -> None:
        self._stop.set()

    def _loop(self) -> None:
        while not self._stop.wait(self.sources.poll_interval_s):
            try:
                self.check()
            except Exception as exc:  # the monitor must survive one bad poll
                self.state["error"] = type(exc).__name__
                log.warning("monitor check failed: %s", type(exc).__name__)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
