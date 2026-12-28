"""When did it begin? A blip, a flapping metric and a fault that comes and goes."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from corroborix.casework import CaseService

START = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)


def at(seconds: float) -> str:
    return (START + timedelta(seconds=seconds)).isoformat()


def series(component: str, name: str, values: list[float], step: int = 10) -> dict[str, Any]:
    return {"name": name, "component": component, "samples": [{"timestamp": at(i * step), "value": v} for i, v in enumerate(values)]}


def investigate(tmp_path: Path, **files: Any) -> dict[str, Any]:
    folder = tmp_path / "incident"
    folder.mkdir()
    for name, body in files.items():
        (folder / f"{name}.json").write_text(json.dumps(body), encoding="utf-8")
    return CaseService(tmp_path / "cases").investigate_path(folder)


CHANGE = {"change_id": "chg-7", "component": "api", "timestamp": at(155), "change_type": "config",
          "parameter": "client.parallel_requests", "old_value": 4, "new_value": 1}


def test_a_blip_before_the_change_does_not_clear_it(tmp_path: Path) -> None:
    values = [0.25] * 12 + [0.9] + [0.25] * 3 + [0.8] * 8
    package = investigate(tmp_path, metrics={"series": [series("api", "request_duration_seconds", values)]}, changes={"changes": [CHANGE]},
                          alert={"alert": {"name": "request_duration_seconds", "component": "api", "timestamp": at(235)}})
    finding = package["findings"][0]
    assert "chg-7" in finding["root_cause"] and not finding["ruled_out"], finding["root_cause"]


def test_a_change_made_after_the_slowdown_began_is_still_cleared(tmp_path: Path) -> None:
    values = [0.25] * 12 + [0.8] * 12
    package = investigate(tmp_path, metrics={"series": [series("api", "request_duration_seconds", values)]}, changes={"changes": [CHANGE]},
                          alert={"alert": {"name": "request_duration_seconds", "component": "api", "timestamp": at(235)}},
                          manifest={"sources": [{"locator": "metrics.json", "emitter": "api"}, {"locator": "changes.json", "emitter": "api"}]})  # one clock
    assert "after the first" in package["findings"][0]["ruled_out"][0]["reason"]


def runs(pattern: str) -> dict[str, Any]:
    return {"runs": [{"run_id": f"r{i}", "job": "api", "started_at": at(i * 10), "ended_at": at(i * 10 + 2),
                      "status": "SUCCESS" if mark == "." else "FAILED",
                      **({} if mark == "." else {"error_message": "connection reset by peer: partner-gateway"})} for i, mark in enumerate(pattern)]}


def test_a_fault_that_comes_and_goes_is_dated_from_its_first_failure(tmp_path: Path) -> None:
    change = {"change_id": "chg-8", "component": "api", "timestamp": at(98), "change_type": "network",
              "parameter": "network.route", "old_value": "primary", "new_value": "backup"}
    package = investigate(tmp_path, runs=runs("..........x..x.x..x"), changes={"changes": [change]},
                          alert={"alert": {"name": "intermittent_run_failures", "component": "api", "timestamp": at(190)}})
    assert package["verdict"] == "CONFIRMED_INCIDENT"
    assert not any("after the change" in item["reason"] for item in package["findings"][0]["ruled_out"])
