"""Watch live services and open one case per incident. Sends GET requests only."""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from typing import Any

from corroborix.casework import CaseService
from corroborix.intake.model import norm
from corroborix.intake.live import LiveSources, failing_services, service_metrics
from corroborix.intake.live import prepare as capture  # the investigation itself asks for the evidence
from corroborix.reasoning.facts import FLAKY_WINDOW, SLOW, Series

# Fewer readings than this do not show what is normal.
MIN_READINGS = 9
# With few requests, one failure moves an error rate by a point. It takes longer to learn what chance does.
MIN_READINGS_SMALL_STEP = 18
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
        enough = MIN_READINGS_SMALL_STEP if line.small_step else MIN_READINGS
        if line.abnormal and line.baseline is not None and len(line.points) >= enough and last <= set(line.hits):
            recent = line.values[-readings:]
            up = line.direction == "up"
            nearest = min(recent) if up else max(recent)
            found.append(Drift(line.component, line.name, line.baseline, line.values[-1], (line.baseline + nearest) / 2, up))
    return found


@dataclass
class OpenCase:
    """What an open case already covers, so that its echoes do not open another one."""

    case_id: str
    services: set[str]  # the services that opened it, the causes it names, and all they feed

    def covers(self, name: str) -> bool:
        return norm(name) in self.services


def reach(package: dict[str, Any], started: set[str]) -> set[str]:
    """The services a case started from or blames, with everything downstream of them."""

    found = {norm(name) for name in started} | {norm(item["component"]) for item in package.get("findings", [])}
    edges = [(norm(edge["from"]), norm(edge["to"])) for edge in package.get("dependency_graph", [])]
    grown = True
    while grown:
        more = {child for parent, child in edges if parent in found} - found
        found |= more
        grown = bool(more)
    return found


class LiveMonitor:
    def __init__(self, sources: LiveSources, cases: CaseService) -> None:
        self.sources, self.cases = sources, cases
        cases.live = sources
        self.state: dict[str, Any] = {"platform": sources.name, "services": list(sources.services), "failing": {}, "silent": [], "slow": {}, "flaky": {},
                                      "checked_at": None, "open_case": None, "open_cases": [], "error": None}
        self._open: list[OpenCase] = []
        self._unanswered: dict[str, int] = {}
        self._drift: list[Drift] = []  # set while the open case is about metrics alone
        self._stop = threading.Event()
        self._lock = threading.Lock()

    def check(self) -> dict[str, Any] | None:
        """One poll. Returns a package when a new incident was opened."""

        failing, silent, flaky = self._look()
        # One missed answer is not an outage. A service is down when it stays silent.
        self._unanswered = {name: self._unanswered.get(name, 0) + 1 for name in silent}
        silent = [name for name in silent if self._unanswered[name] >= self.sources.silent_polls_to_open]
        self.state.update(failing=failing, silent=silent, flaky=flaky, checked_at=_now(), error=None)
        confirmed = {name for name, count in failing.items() if count >= self.sources.failures_to_open} | set(silent) | set(flaky)
        drift = [] if failing or silent or flaky else self._drifting()
        self.state["slow"] = {item.service: str(item) for item in reversed(drift)}
        if confirmed and self._drift:  # it was only slow, and now it fails: that is a new fact
            self._open, self._drift = [], []
        troubled = set(failing) | set(self._unanswered) | set(flaky) | {item.service for item in drift}
        self._open = [case for case in self._open if any(case.covers(name) for name in troubled)]
        if not self._open:
            self._drift = []
        self._show()
        new = confirmed or {item.service for item in drift}
        if self._open:
            # A second fault elsewhere. It must last longer, because a cascade does not arrive all at once.
            new = {name for name in new if not any(case.covers(name) for case in self._open)
                   and (name in silent or name in flaky or failing.get(name, 0) >= self.sources.failures_to_open + 2)}
            drift = []
        if not new:
            return None
        self._drift = drift if not confirmed else self._drift
        return self.open_case({k: v for k, v in failing.items() if not self._covered(k)}, [k for k in silent if not self._covered(k)],
                              drift if not confirmed else [], {k: v for k, v in flaky.items() if not self._covered(k)})

    def _covered(self, name: str) -> bool:
        return any(case.covers(name) for case in self._open)

    def _show(self) -> None:
        self.state["open_cases"] = [case.case_id for case in self._open]
        self.state["open_case"] = self._open[-1].case_id if self._open else None

    def _look(self) -> tuple[dict[str, int], list[str], dict[str, int]]:
        flaky: dict[str, int] = {}
        failing, silent = failing_services(self.sources, flaky)
        return failing, silent, flaky

    def _drifting(self) -> list[Drift]:
        """What is out of range now. An open case keeps its first idea of normal, so a long slowdown never becomes normal."""

        lines, readings = service_metrics(self.sources), self.sources.slow_readings_to_open
        if not self._drift:
            return drifting(lines, readings)
        current = {(line.component, line.name): line for line in lines}
        return [replace(item, latest=line.values[-1]) if (line := current.get((item.service, item.metric))) else item for item in self._drift
                if item.service in self._unanswered and (item.service, item.metric) not in current  # nothing new is known
                or (line := current.get((item.service, item.metric))) and not item.ended(line, readings)]

    def open_case(self, failing: dict[str, int], silent: list[str], drift: list[Drift] | None = None,
                  flaky: dict[str, int] | None = None) -> dict[str, Any]:
        """Report the last failing service in the flow, as a user would see it."""

        with self._lock:
            flaky = flaky or {}
            affected = [name for name in self.sources.services if name in failing or name in silent or name in flaky]
            stamp = _now()
            signal: dict[str, Any] | None = None
            if affected:
                seen = affected[-1]
                detail = "does not answer" if seen in silent and seen not in failing else \
                    f"{flaky[seen]} of its last {FLAKY_WINDOW} runs failed, with successes in between" if seen in flaky else \
                    f"{failing.get(seen, 0)} consecutive failed runs"
                signal = {"name": "intermittent_run_failures" if seen in flaky else "consecutive_run_failures", "component": seen, "timestamp": stamp, "severity": "high",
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
            self._open.append(OpenCase(package["case_id"], reach(package, set(affected) | {item.service for item in drift or []})))
            self._show()
            return package

    def investigate_now(self) -> dict[str, Any]:
        failing, silent, flaky = self._look()
        drift = [] if failing or silent or flaky else self._drifting()
        if not failing and not silent and not flaky and not drift:
            raise NothingFailing("Every service answers, its latest run succeeded and its metrics are normal, so there is nothing to investigate.")
        return self.open_case(failing, silent, drift, flaky)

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
