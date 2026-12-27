"""Watch live services and open one case per incident. Sends GET requests only."""

from __future__ import annotations

import logging
import threading
from datetime import datetime, timezone
from typing import Any

from corroborix.casework import CaseService
from corroborix.intake.live import LiveSources, capture, failing_services

log = logging.getLogger("corroborix.monitor")


class NothingFailing(RuntimeError):
    pass


class LiveMonitor:
    def __init__(self, sources: LiveSources, cases: CaseService) -> None:
        self.sources, self.cases = sources, cases
        self.state: dict[str, Any] = {"platform": sources.name, "services": list(sources.services), "failing": {}, "silent": [],
                                      "checked_at": None, "open_case": None, "error": None}
        self._open: set[str] = set()
        self._stop = threading.Event()
        self._lock = threading.Lock()

    def check(self) -> dict[str, Any] | None:
        """One poll. Returns a package when a new incident was opened."""

        failing, silent = failing_services(self.sources)
        self.state.update(failing=failing, silent=silent, checked_at=_now(), error=None)
        confirmed = {name for name, count in failing.items() if count >= self.sources.failures_to_open} | set(silent)
        if not failing and not silent:
            self._open.clear()
            self.state["open_case"] = None
            return None
        if not confirmed or self._open:
            return None
        self._open = confirmed
        try:
            return self.open_case(failing, silent)
        except Exception:
            self._open = set()  # no case was opened, so the next check must try again
            raise

    def open_case(self, failing: dict[str, int], silent: list[str]) -> dict[str, Any]:
        """Report the last failing service in the flow, as a user would see it."""

        with self._lock:
            affected = [name for name in self.sources.services if name in failing or name in silent]
            stamp = _now()
            signal = None
            if affected:
                seen = affected[-1]
                detail = "does not answer" if seen in silent and seen not in failing else f"{failing.get(seen, 0)} consecutive failed runs"
                signal = {"name": "consecutive_run_failures", "component": seen, "timestamp": stamp, "severity": "high",
                          "source": "corroborix-monitor", "message": f"{seen}: {detail}"}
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
        if not failing and not silent:
            raise NothingFailing("Every service answers and its latest run succeeded, so there is nothing to investigate.")
        return self.open_case(failing, silent)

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
