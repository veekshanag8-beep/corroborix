"""Several failures of one component, and incidents that only metrics show."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from corroborix.casework import CaseService


def at(minute: float) -> str:
    return f"2026-11-02T{8 + int(minute) // 60:02d}:{int(minute) % 60:02d}:{int(minute * 60) % 60:02d}Z"


def log(minute: float, component: str, level: str, message: str) -> dict[str, Any]:
    return {"timestamp": at(minute), "service": component, "level": level, "message": message}


def change(name: str, minute: float, component: str, kind: str, summary: str, **more: Any) -> dict[str, Any]:
    return {"change_id": name, "component": component, "timestamp": at(minute), "change_type": kind, "summary": summary, **more}


def series(name: str, component: str, values: list[float], start: float = 0, step: float = 2) -> dict[str, Any]:
    return {"name": name, "component": component,
            "samples": [{"timestamp": at(start + i * step), "value": value} for i, value in enumerate(values)]}


@pytest.fixture
def investigate(tmp_path: Path) -> Any:
    def run(**body: Any) -> dict[str, Any]:
        path = tmp_path / "incident.json"
        path.write_text(json.dumps(body), encoding="utf-8")
        return CaseService(tmp_path / "cases").investigate_path(path)
    return run


RENAMED = log(41, "loader", "ERROR", "column 'ship_wt' not found in input")
DENIED = log(43, "loader", "ERROR", "permission denied writing to bucket out-parcels")
WORKED = log(5, "loader", "INFO", "run completed successfully")
RENAME = change("C-RENAME", 35, "loader", "schema", "Producer renamed ship_wt to shipment_weight")
REVOKE = change("C-REVOKE", 36, "loader", "iam", "Removed writer role on out-parcels from loader")
ALERT = {"name": "loader failing", "component": "loader", "timestamp": at(45), "severity": "high"}


def _ruled_out(package: dict[str, Any]) -> str:
    return json.dumps([finding["ruled_out"] for finding in package["findings"]])


def test_two_causes_in_one_component_are_two_findings(investigate: Any) -> None:
    package = investigate(alert=ALERT, logs=[WORKED, RENAMED, DENIED], changes=[RENAME, REVOKE])
    causes = [finding["root_cause"] for finding in package["findings"]]
    assert len(causes) == 2 and all(finding["root_cause_status"] == "IDENTIFIED" for finding in package["findings"])
    assert any("C-RENAME" in cause for cause in causes) and any("C-REVOKE" in cause for cause in causes)
    assert "C-REVOKE" not in _ruled_out(package) and "C-RENAME" not in _ruled_out(package)
    assert "Separate problems were also found" in package["summary"]
    for finding in package["findings"]:  # each explanation shows its own error only
        text = json.dumps(finding["causal_chain"])
        assert ("ship_wt" in text) != ("out-parcels" in text)


def test_a_harmless_change_does_not_become_a_second_cause(investigate: Any) -> None:
    harmless = change("C-LABEL", 37, "loader", "config", "Changed the cost label on loader")
    package = investigate(alert=ALERT, logs=[WORKED, RENAMED, DENIED], changes=[RENAME, harmless])
    assert len(package["findings"]) == 1
    assert "C-RENAME" in package["findings"][0]["root_cause"] and "C-LABEL" in _ruled_out(package)


def test_one_cause_with_two_kinds_of_error_stays_one_finding(investigate: Any) -> None:
    follow = log(42, "loader", "ERROR", "load of ship_wt timed out waiting for the previous step")
    package = investigate(alert=ALERT, logs=[WORKED, RENAMED, follow], changes=[RENAME])
    assert len(package["findings"]) == 1


def test_a_second_cause_without_direct_proof_is_neither_blamed_nor_cleared(investigate: Any) -> None:
    memory = change("C-MEMORY", 36, "loader", "config", "Right-size loader", parameter="memory_limit", old_value="2Gi", new_value="512Mi")
    killed = log(43, "loader", "ERROR", "OOMKilled")
    package = investigate(alert=ALERT, logs=[WORKED, RENAMED, killed], changes=[RENAME, memory])
    by_type = {finding["mechanism"]: finding for finding in package["findings"]}
    assert len(by_type) == 2 and "C-MEMORY" not in _ruled_out(package)
    second = next(finding for finding in package["findings"] if "C-MEMORY" in finding["root_cause"])
    assert second["root_cause_status"] == "SUSPECTED" and second["confidence"]["grade"] == "LOW"
    assert second["recommendation"]["kind"] == "READ_ONLY_CHECKS"


STEADY = [101, 99, 100, 102, 98, 100, 101, 99, 100, 100]
SLOW = [210, 215, 212, 220, 214]
SLOW_ALERT = {"name": "latency_ms", "component": "quotes", "timestamp": at(29), "severity": "medium"}


def test_a_slowdown_without_errors_names_the_component(investigate: Any) -> None:
    package = investigate(alert=SLOW_ALERT, metrics=[series("latency_ms", "quotes", [*STEADY, *SLOW])])
    finding = package["findings"][0]
    assert package["verdict"] == "CONFIRMED_INCIDENT" and finding["component"] == "quotes"
    assert finding["root_cause_status"] == "UNDETERMINED" and "latency_ms moved from" in finding["root_cause"]
    assert finding["recommendation"]["kind"] == "READ_ONLY_CHECKS"


def test_a_change_before_a_slowdown_is_only_suspected(investigate: Any) -> None:
    metrics = [series("latency_ms", "quotes", [*STEADY, *SLOW])]
    package = investigate(alert=SLOW_ALERT, metrics=metrics, changes=[change("C-REL", 19, "quotes", "deployment", "Release 7.2 of quotes")])
    finding = package["findings"][0]
    assert finding["root_cause_status"] == "SUSPECTED" and "C-REL" in finding["root_cause"]
    assert finding["recommendation"]["kind"] == "READ_ONLY_CHECKS"


def test_a_change_followed_by_normal_readings_is_not_suspected(investigate: Any) -> None:
    metrics = [series("latency_ms", "quotes", [*STEADY, *SLOW])]
    package = investigate(alert=SLOW_ALERT, metrics=metrics, changes=[change("C-OLD", 3, "quotes", "deployment", "Release 7.1 of quotes")])
    assert "C-OLD" not in package["findings"][0]["root_cause"]
    assert "normal reading(s) came after the change" in _ruled_out(package)


@pytest.mark.parametrize("name", ["run_duration_seconds", "job_duration_ms"])
def test_millisecond_jitter_of_a_short_step_is_not_an_incident(investigate: Any, name: str) -> None:
    scale = 1000 if name.endswith("ms") else 1
    values = [value * scale for value in (0.01, 0.012, 0.009, 0.011, 0.01, 0.01, 0.012, 0.03, 0.045, 0.04)]
    package = investigate(alert={**SLOW_ALERT, "name": name}, metrics=[series(name, "quotes", values)])
    assert package["verdict"] != "CONFIRMED_INCIDENT"
