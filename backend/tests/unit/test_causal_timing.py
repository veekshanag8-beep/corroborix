"""Time order: what a change set off cannot have happened before it."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from corroborix.agent import investigate
from corroborix.intake import open_bundle

ERROR = "timed out acquiring connection from pool after 400ms (pool_max=3, waiters=13)"


def _diagnose(folder: Path, change_at: str) -> Any:
    files: dict[str, Any] = {
        "logs.json": [
            {"timestamp": "2027-01-02T08:00:00Z", "level": "ERROR", "service": "tariff-report", "message": "HTTP 503 from tariff-api: no output"},
            {"timestamp": "2027-01-02T10:00:04Z", "level": "ERROR", "service": "tariff-api", "message": ERROR},
            {"timestamp": "2027-01-02T10:01:04Z", "level": "ERROR", "service": "tariff-api", "message": ERROR},
            {"timestamp": "2027-01-02T10:01:09Z", "level": "ERROR", "service": "tariff-report", "message": "HTTP 503 from tariff-api: no output"}],
        "changes.json": [{"change_id": "CHG-7", "component": "tariff-api", "timestamp": change_at, "parameter": "db.max_connections",
                          "old_value": 20, "new_value": 3, "summary": "Set db.max_connections"}],
        "metrics.json": {"series": [{"name": "db_pool_utilization_percent", "component": "tariff-api", "samples": [
            {"timestamp": f"2027-01-02T{at}Z", "value": value} for at, value in
            (("09:40:00", 60), ("09:50:00", 61), ("09:58:00", 60), ("10:00:03", 100), ("10:01:00", 100))]}]},
        "dependencies.json": {"edges": [{"from": "tariff-api", "to": "tariff-report"}]}}
    for name, value in files.items():
        (folder / name).write_text(json.dumps(value), encoding="utf-8")
    with open_bundle(folder) as evidence:
        return investigate(evidence).assessment.primary


def test_older_failures_downstream_are_not_called_impact(tmp_path: Path) -> None:
    finding = _diagnose(tmp_path, "2027-01-02T09:59:50Z")
    assert finding.root_status == "IDENTIFIED" and "CHG-7" in finding.root_cause
    impact = next(link for link in finding.chain if link.role == "impact")
    assert "logs.json#4" in impact.evidence and "logs.json#1" not in impact.evidence
    assert all(link.at is None or link.at >= finding.trigger.change.ts for link in finding.chain)


def test_a_change_after_the_first_failure_is_not_its_cause(tmp_path: Path) -> None:
    finding = _diagnose(tmp_path, "2027-01-02T10:30:00Z")
    assert finding.trigger is None and finding.root_status != "IDENTIFIED"
    assert any("after the first failure" in check.explanation for item in finding.ruled_out for check in item.checks)


def test_a_share_measured_under_another_limit_is_not_used(tmp_path: Path) -> None:
    _diagnose(tmp_path, "2027-01-02T09:59:50Z")  # writes the files
    changes = json.loads((tmp_path / "changes.json").read_text(encoding="utf-8"))
    earlier = {**changes[0], "change_id": "CHG-6", "timestamp": "2027-01-02T09:45:00Z", "old_value": 3, "new_value": 20}
    (tmp_path / "changes.json").write_text(json.dumps([earlier, *changes]), encoding="utf-8")
    metrics = json.loads((tmp_path / "metrics.json").read_text(encoding="utf-8"))
    metrics["series"][0]["samples"][0]["value"] = 100  # 100% of 3, before the limit went back to 20
    (tmp_path / "metrics.json").write_text(json.dumps(metrics), encoding="utf-8")
    with open_bundle(tmp_path) as evidence:
        finding = investigate(evidence).assessment.primary
    assert finding.trigger.check("counterfactual").calculation["demand"] == 12.2


def test_a_few_lucky_runs_do_not_clear_a_change_proved_by_its_limit() -> None:
    from datetime import datetime, timedelta, timezone

    from corroborix.intake.model import Observation
    from corroborix.reasoning.causal import examine_change
    from corroborix.reasoning.knowledge import load_mechanisms
    from corroborix.topology import DependencyGraph

    start = datetime(2026, 12, 1, tzinfo=timezone.utc)
    limited = next(m for m in load_mechanisms() if m.id == "rate_limited")

    def verdict(lucky: int) -> str:
        change = Observation("c", "change", "s", start, "ingest", "set", {"parameter": "client.parallel_requests", "old_value": 4, "new_value": 12})
        good = [Observation(f"g{n}", "run", "s", start + timedelta(seconds=n + 1), "ingest", "", {"status": "SUCCESS"}) for n in range(lucky)]
        bad = Observation("b", "log", "s", start + timedelta(seconds=9), "ingest", "too many requests: 7 in parallel, limit 6",
                          {"level": "ERROR", "message": "too many requests: 7 in parallel, limit 6"})
        return examine_change(change, limited, "ingest", [bad], bad.ts, [change, *good, bad], [], DependencyGraph()).check("order").result
    assert [verdict(n) for n in (0, 1, 3, 4)] == ["PASS", "PASS", "PASS", "FAIL"]


def test_an_error_that_quotes_the_new_value_outweighs_runs_on_older_data() -> None:
    from datetime import datetime, timedelta, timezone

    from corroborix.intake.model import Observation
    from corroborix.reasoning.causal import examine_change
    from corroborix.reasoning.knowledge import load_mechanisms
    from corroborix.topology import DependencyGraph

    start = datetime(2026, 12, 1, tzinfo=timezone.utc)
    missing = next(m for m in load_mechanisms() if m.domain == "schema_contract")
    graph = DependencyGraph.build([Observation("e", "edge", "s", None, None, "", {"from": "feed", "to": "transform"})])

    def verdict(message: str, seconds: int) -> str:
        change = Observation("c", "change", "s", start, "feed", "set", {"parameter": "feed.weight_field", "old_value": "weight_kg", "new_value": "weight_grams"})
        good = [Observation(f"g{n}", "run", "s", start + timedelta(seconds=seconds * (n + 1)), "transform", "", {"status": "SUCCESS"}) for n in range(4)]
        bad = Observation("b", "log", "s", start + timedelta(seconds=seconds * 5), "transform", message, {"level": "ERROR", "message": message})
        return examine_change(change, missing, "transform", [bad], bad.ts, [change, *good, bad], [], graph).check("order").result
    assert verdict("column weight_kg is missing, found weight_grams", 1) == "PASS"
    assert verdict("column weight_kg is missing", 1) == "FAIL"  # it does not say what this change did
    assert verdict("column weight_kg is missing, found weight_grams", 120) == "FAIL"  # far too late to be delay


def test_a_lone_blip_just_before_a_lasting_change_is_not_its_start() -> None:
    from corroborix.reasoning.facts import _current_run

    assert _current_run([9, 11, 12, 13, 14]) == [11, 12, 13, 14]
    assert _current_run([9, 10, 12, 13, 14]) == [9, 10, 12, 13, 14]  # two readings are more than a blip
    assert _current_run([9, 11, 13, 15]) == [9, 11, 13, 15]  # it keeps coming and going, so all of it counts
