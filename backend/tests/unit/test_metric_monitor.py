"""When does the live monitor call a metric out of range, and when is it over?"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from corroborix.intake.live import LiveSources
from corroborix.live import monitor as live
from corroborix.live.monitor import LiveMonitor


class Cases:
    def __init__(self, root: Path) -> None:
        self.root, self.signals = root, []  # type: ignore[var-annotated]

    def investigate_capture(self, folder: Path) -> dict[str, Any]:
        return {"case_id": f"case-{len(self.signals)}"}


@pytest.fixture
def world(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> dict[str, Any]:
    """Two services whose runs and metrics the test sets directly."""

    state: dict[str, Any] = {"runs": {"api": ["SUCCESS"], "store": ["SUCCESS"]}, "metrics": {}}
    sources = LiveSources("t", {"api": "http://127.0.0.1:1", "store": "http://127.0.0.1:2"},
                          {"runs": "/runs", "metrics": "/metrics"})

    def get(service: str, kind: str) -> tuple[Any, dict[str, Any]]:
        if kind == "runs":
            return {"runs": [{"status": value} for value in state["runs"][service]]}, {}
        return {"series": [{"name": name, "component": service, "samples": [
            {"timestamp": f"2026-11-02T08:{i // 60:02d}:{i % 60:02d}Z", "value": value} for i, value in enumerate(values)]}
            for (owner, name), values in state["metrics"].items() if owner == service]}, {}
    monkeypatch.setattr(sources, "get", get)
    cases = Cases(tmp_path)

    def capture(_: Any, folder: Path, *, signal: dict[str, Any], silent: list[str]) -> None:
        folder.mkdir(parents=True)
        cases.signals.append(signal)
    monkeypatch.setattr(live, "capture", capture)
    return {**state, "monitor": LiveMonitor(sources, cases), "signals": cases.signals}  # type: ignore[arg-type]


NORMAL = [0.30, 0.28, 0.31, 0.29, 0.30, 0.30, 0.29, 0.31, 0.30, 0.30]
KEY = ("api", "run_duration_seconds")


def test_a_lasting_slowdown_opens_one_case(world: dict[str, Any]) -> None:
    monitor = world["monitor"]
    world["metrics"][KEY] = NORMAL
    assert monitor.check() is None
    world["metrics"][KEY] = [*NORMAL, 0.6, 0.6]  # two slow readings may be chance
    assert monitor.check() is None
    world["metrics"][KEY] = [*NORMAL, 0.6, 0.6, 0.6]
    assert monitor.check() and monitor.check() is None
    assert world["signals"][0]["name"] == "run_duration_seconds" and world["signals"][0]["component"] == "api"
    assert "still succeed" in world["signals"][0]["message"] and "api" in monitor.state["slow"]


def test_a_long_slowdown_never_becomes_the_new_normal(world: dict[str, Any]) -> None:
    monitor = world["monitor"]
    world["metrics"][KEY] = [*NORMAL, 0.6, 0.6, 0.6]
    assert monitor.check()
    world["metrics"][KEY] = [0.6] * 60  # the old readings have scrolled away
    assert monitor.check() is None and monitor.state["open_case"]
    world["metrics"][KEY] = [*[0.6] * 60, 0.3]
    assert monitor.check() is None and monitor.state["open_case"] is None and not monitor.state["slow"]


def test_a_spike_and_too_little_history_open_nothing(world: dict[str, Any]) -> None:
    world["metrics"][KEY] = [*NORMAL, 0.9, 0.3, 0.9, 0.9]
    assert world["monitor"].check() is None
    world["metrics"][KEY] = [0.3, 0.3, 0.9, 0.9, 0.9]
    assert world["monitor"].check() is None


def test_a_metric_with_no_known_bad_direction_opens_nothing(world: dict[str, Any]) -> None:
    world["metrics"][("api", "revenue_total")] = [10.0] * 10 + [30.0] * 5
    assert world["monitor"].check() is None


def test_a_slowdown_that_turns_into_a_failure_opens_a_new_case(world: dict[str, Any]) -> None:
    monitor = world["monitor"]
    world["metrics"][KEY] = [*NORMAL, 0.6, 0.6, 0.6]
    assert monitor.check()
    world["runs"]["api"] += ["FAILED"]
    assert monitor.check() is None and monitor.state["open_case"]
    world["runs"]["api"] += ["FAILED"]
    assert monitor.check()["case_id"] == "case-2"
    assert [signal["name"] for signal in world["signals"]] == ["run_duration_seconds", "consecutive_run_failures"]
    assert monitor.check() is None


def test_a_fault_that_comes_and_goes_opens_one_case(world: dict[str, Any]) -> None:
    monitor = world["monitor"]
    world["runs"]["api"][:] = ["SUCCESS"] * 6 + ["FAILED", "SUCCESS", "SUCCESS", "FAILED", "SUCCESS"]
    assert monitor.check() is None  # twice may be chance
    world["runs"]["api"] += ["FAILED", "SUCCESS"]
    assert monitor.check() and monitor.check() is None
    assert world["signals"][0]["name"] == "intermittent_run_failures"
    world["runs"]["api"] += ["SUCCESS"] * 4
    assert monitor.check() is None and monitor.state["open_case"] is None


def test_a_repaired_failure_is_not_called_intermittent(world: dict[str, Any]) -> None:
    world["runs"]["api"][:] = ["SUCCESS"] * 3 + ["FAILED"] * 4 + ["SUCCESS"] * 3
    assert world["monitor"].check() is None


def test_one_missed_answer_is_not_an_outage(world: dict[str, Any]) -> None:
    monitor = world["monitor"]
    answer = monitor.sources.get
    monitor.sources.get = lambda service, kind: (None, {}) if service == "store" else answer(service, kind)
    assert monitor.check() is None and not monitor.state["silent"]
    assert monitor.check() and monitor.state["silent"] == ["store"]
    monitor.sources.get = answer
    assert monitor.check() is None and monitor.state["open_case"] is None


def test_a_second_fault_opens_its_own_case_but_an_echo_does_not(world: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    monitor = world["monitor"]
    linked = {"case_id": "first", "dependency_graph": [{"from": "api", "to": "store"}]}
    monkeypatch.setattr(monitor.cases, "investigate_capture", lambda _: linked)
    world["runs"]["api"] += ["FAILED"] * 2
    assert monitor.check()
    world["runs"]["store"] += ["FAILED"] * 9  # it is fed by the failing service
    assert monitor.check() is None
    monitor._open.clear()
    monkeypatch.setattr(monitor.cases, "investigate_capture", lambda _: {"case_id": f"case-{len(world['signals'])}"})
    world["runs"]["store"][:] = ["SUCCESS"]
    assert monitor.check()
    world["runs"]["store"] += ["FAILED"] * 3
    assert monitor.check() is None  # a cascade may still be arriving
    world["runs"]["store"] += ["FAILED"]
    assert monitor.check() and len(monitor.state["open_cases"]) == 2
    assert monitor.check() is None
