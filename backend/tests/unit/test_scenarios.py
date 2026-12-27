"""The 18 situations from the brief, each from evidence to the decision a person would face.

All evidence here is SIMULATED: it is generated below and describes no real system. Live faults
in running services are in test_live_platform.py, and labelled accuracy is in evaluation/.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

from corroborix.approval import DecisionError, package_hash
from corroborix.casework import CaseService
from corroborix.intake import IntakeError

START = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)
PASSWORD = "only-used-in-tests"


def at(minutes: float) -> str:
    return (START + timedelta(minutes=minutes)).isoformat()


def metric(component: str, name: str, values: list[float]) -> dict[str, Any]:
    return {"name": name, "component": component, "samples": [{"timestamp": at(i), "value": value} for i, value in enumerate(values)]}


def runs(job: str, results: str, error: str = "") -> list[dict[str, Any]]:
    """One run a minute. S is a success, F a failure."""

    return [{"run_id": f"{job}-{i}", "job": job, "started_at": at(i), "ended_at": at(i + 0.2), "status": "SUCCESS" if code == "S" else "FAILED",
             **({"error_message": error} if code == "F" else {})} for i, code in enumerate(results)]


def change(key: str, component: str, minute: float, parameter: str, old: Any, new: Any) -> dict[str, Any]:
    return {"change_id": key, "component": component, "timestamp": at(minute), "change_type": "config", "parameter": parameter, "old_value": old, "new_value": new}


def alert(component: str, name: str, minute: float) -> dict[str, Any]:
    return {"alert": {"name": name, "component": component, "timestamp": at(minute), "severity": "high"}}


def edges(*pairs: tuple[str, str]) -> dict[str, Any]:
    return {"edges": [{"from": a, "to": b} for a, b in pairs]}


def spans(database_ms: list[float], drop_parent: bool = False) -> dict[str, Any]:
    found = []
    for i, slow in enumerate(database_ms):
        for key, parent, service, name, ms in (("w", "", "web", "GET /price", slow + 40), ("p", "w", "pricing", "POST /price", slow + 20), ("d", "p", "rates-db", "SELECT rates", slow)):
            if drop_parent and key == "p":
                continue
            found.append({"trace_id": f"t{i}", "span_id": f"{key}{i}", "parent_span_id": f"{parent}{i}" if parent else "", "service": service, "operation": name,
                          "start_time": at(i), "duration_ms": ms, "status": "OK"})
    return {"spans": found}


@pytest.fixture
def service(tmp_path: Path) -> CaseService:
    made = CaseService(tmp_path / "work")
    made.accounts.add("asha", "Asha Rao", "approver", PASSWORD)
    made.accounts.add("reader", "A Reader", "viewer", PASSWORD)
    return made


@pytest.fixture
def case(service: CaseService, tmp_path: Path) -> Any:
    def investigate(**files: Any) -> dict[str, Any]:
        folder = tmp_path / "incident"
        folder.mkdir(exist_ok=True)
        for name, body in files.items():
            (folder / f"{name}.json").write_text(body if isinstance(body, str) else json.dumps(body), encoding="utf-8")
        package = service.investigate_path(folder)
        assert package["package_sha256"] == package_hash(package)
        return package
    return investigate


def signal(package: dict[str, Any], name: str) -> dict[str, Any]:
    return next(item for item in package["anomalies"] if item["signal"] == name)


POOL = {"runs": {"runs": runs("pricing", "SSSSSSFFFF", "connection pool exhausted: 9 connections requested, limit 3")},
        "changes": {"changes": [change("chg-7", "pricing", 5.5, "db.max_connections", 20, 3)]}, "alert": alert("pricing", "run failures", 10)}


# 1
def test_normal_operation_is_not_an_incident(case: Any) -> None:
    package = case(alert=alert("api", "http_error_rate", 12), metrics={"series": [metric("api", "http_error_rate", [0.01] * 12)]}, runs={"runs": runs("api", "S" * 12)})
    assert package["verdict"] == "FALSE_ALARM" and not package["findings"] and package["detection_confidence"]["grade"] == "NONE"


# 2
def test_sudden_latency_increase(case: Any) -> None:
    package = case(alert=alert("api", "request_latency_ms", 18), metrics={"series": [metric("api", "request_latency_ms", [100, 104, 98, 101] * 3 + [800] * 6)]})
    found = signal(package, "request_latency_ms")
    assert found["class"] == "latency" and found["persistence"] == "PERSISTENT" and found["first_deviation"] == "2026-12-01T10:12:00Z"
    assert found["baseline"] < found["threshold"] < found["observed"]


# 3
def test_gradual_latency_degradation(case: Any) -> None:
    package = case(alert=alert("api", "request_latency_ms", 20), metrics={"series": [metric("api", "request_latency_ms", [100.0] * 8 + [100 + 30 * n for n in range(1, 13)])]})
    assert package["verdict"] == "CONFIRMED_INCIDENT"
    assert "2026-12-01T10:08:00Z" < signal(package, "request_latency_ms")["first_deviation"] < "2026-12-01T10:12:00Z"  # early in the climb


# 4
def test_database_dependency_failure(case: Any) -> None:
    package = case(alert=alert("web", "slow page", 20), traces=spans([100] * 12 + [900] * 8),
                   changes={"changes": [change("chg-9", "rates-db", 11.5, "rates.index_enabled", True, False)]})
    finding = package["findings"][0]
    assert finding["component"] == "rates-db" and "chg-9" in finding["root_cause"]
    assert [step["service"] for step in package["traces"]["critical_path"]] == ["web", "pricing", "rates-db"]


# 5
def test_cascading_service_failure(case: Any) -> None:
    files = {name: {"runs": runs(name, "SSSSSS" + "S" * late + "F" * (6 - late), error)} for name, late, error in (
        ("pricing", 0, "connection pool exhausted: 9 connections requested, limit 3"), ("warehouse", 1, "upstream pricing failed"), ("reports", 2, "upstream warehouse failed"))}
    package = case(**files, alert=alert("reports", "run failures", 12), dependencies=edges(("pricing", "warehouse"), ("warehouse", "reports")), changes=POOL["changes"])
    assert len(package["findings"]) == 1
    finding = package["findings"][0]
    assert finding["component"] == "pricing" and "chg-7" in finding["root_cause"]
    assert {item["component"] for item in finding["recommendation"]["impact"]["failing_downstream"]} == {"warehouse", "reports"}
    assert next(item for item in package["anomalies"] if item["earliest"])["component"] == "pricing"


# 6
def test_error_rate_rises_without_total_failure(case: Any) -> None:
    package = case(alert=alert("api", "http_error_rate", 18), metrics={"series": [metric("api", "http_error_rate", [0.01] * 12 + [0.2] * 6)]})
    assert package["verdict"] == "CONFIRMED_INCIDENT" and signal(package, "http_error_rate")["class"] == "error rate"


# 7
def test_resource_utilisation_spike(case: Any) -> None:
    package = case(alert=alert("api", "cpu_utilization", 18), metrics={"series": [metric("api", "cpu_utilization", [0.3] * 12 + [0.97] * 6)]})
    assert signal(package, "cpu_utilization")["class"] == "resource use" and package["findings"][0]["root_cause_status"] != "IDENTIFIED"


# 8
def test_intermittent_network_failure(case: Any) -> None:
    package = case(alert=alert("sync", "run failures", 14), runs={"runs": runs("sync", "SSSSSSFSFSSFSF", "connection reset by peer")})
    assert package["verdict"] == "CONFIRMED_INCIDENT"
    found = signal(package, "failed runs")
    assert found["persistence"] == "INTERMITTENT" and found["first_deviation"].startswith("2026-12-01T10:06")


# 9
def test_missing_trace_information_is_reported(case: Any) -> None:
    package = case(alert=alert("web", "slow page", 20), traces=spans([100] * 12 + [900] * 8, drop_parent=True))
    assert package["traces"]["problems"] and not package["dependency_graph"]
    checks = {row["check"]: row["result"] for finding in package["findings"] for row in finding["verification"]["checks"]}
    assert checks.get("a broken trace is not relied on") == "WARN"


# 10
def test_conflicting_evidence_lowers_confidence(case: Any) -> None:
    plain = case(**POOL)["findings"][0]
    package = case(**POOL, logs=[{"timestamp": at(8), "level": "INFO", "service": "pricing", "message": "connection pool healthy: 1 of 20 connections in use"}],
                   config={"pricing": {"db.max_connections": 20}})
    finding = package["findings"][0]
    assert finding["confidence"]["score"] <= plain["confidence"]["score"]
    assert finding["contradicting_evidence"] or finding["root_cause_status"] != "IDENTIFIED"


# 11
def test_multiple_plausible_causes_are_not_decided_by_guessing(case: Any) -> None:
    package = case(alert=POOL["alert"], runs={"runs": runs("pricing", "SSSSSSFFFF", "TimeoutError: could not get a database connection")},
                   changes={"changes": [change("chg-7", "pricing", 5.4, "db.max_connections", 20, 3), change("chg-8", "pricing", 5.5, "db.connection_wait_s", 5, 0.1)]})
    finding = package["findings"][0]
    open_ones = [row for row in finding["hypotheses"] if row["status"] in ("UNRESOLVED", "LEADING", "SELECTED")]
    assert finding["root_cause_status"] != "IDENTIFIED" and len(open_ones) >= 2
    assert finding["recommendation"]["kind"] == "READ_ONLY_CHECKS"


# 12
def test_insufficient_evidence_stays_inconclusive(case: Any) -> None:
    package = case(alert=alert("api", "customer complaint", 5), notes=[{"message": "a customer said the page felt slow"}])
    assert package["verdict"] == "INSUFFICIENT_EVIDENCE" and not package["findings"] and package["missing_evidence"]


# 13
def test_duplicate_signals_count_once(case: Any, service: CaseService) -> None:
    one = case(**POOL)
    again = case(**POOL)
    assert again["package_id"] == one["package_id"] and len(service.store.list_cases()) == 1  # the same evidence is the same case
    doubled = case(**{**POOL, "runs": {"runs": POOL["runs"]["runs"] * 3}, "alert": [POOL["alert"]["alert"]] * 3})  # type: ignore[index]
    assert signal(doubled, "failed runs")["observed"] == signal(one, "failed runs")["observed"]
    assert doubled["findings"][0]["confidence"]["score"] == one["findings"][0]["confidence"]["score"]
    assert any("repeated" in source["detail"] for source in doubled["sources"])


# 14
def test_malformed_input(case: Any, service: CaseService, tmp_path: Path) -> None:
    package = case(**POOL, metrics='{"series": [', traces={"spans": [{"trace_id": 5}, "x", None, {"duration_ms": "fast"}]},
                   deep="[" * 100_000)
    assert package["findings"][0]["component"] == "pricing"  # the good files still count
    assert next(source for source in package["sources"] if source["source_id"] == "metrics.json")["status"] == "unreadable"
    for body in (b'{"alert": ', b"\xff\xfe\x00", b"[" * 200_000):
        with pytest.raises(IntakeError):
            service.investigate_upload(body, "x.json")


# 15
def test_rejected_package(case: Any, service: CaseService) -> None:
    package = case(**POOL)
    outcome = service.decide(package["case_id"], 1, decision="REJECTED", username="asha", reason="Wrong maintenance window", package_sha256=package["package_sha256"])
    assert outcome["next_package"] is None and outcome["decision"]["reason"] == "Wrong maintenance window"
    assert service.store.approval(package["case_id"], 1) == {"valid": False, "reason": "The decision was REJECTED."}
    with pytest.raises(DecisionError):
        service.decide(package["case_id"], 1, decision="APPROVED", username="asha", reason="Changed my mind", package_sha256=package["package_sha256"])


# 16
def test_package_modified_after_approval(case: Any, service: CaseService) -> None:
    package = case(**POOL)
    service.decide(package["case_id"], 1, decision="APPROVED", username="asha", reason="Looks right", package_sha256=package["package_sha256"])
    assert service.store.approval(package["case_id"], 1, package["package_sha256"])["valid"]
    package["findings"][0]["recommendation"]["action"]["proposed_value"] = "500"
    assert package_hash(package) != package["package_sha256"]
    assert not service.store.approval(package["case_id"], 1, package_hash(package))["valid"]
    with service.store.open() as db:  # someone with access to the database file
        db.execute("DROP TRIGGER packages_no_update")
        db.execute("UPDATE packages SET body = ?", (json.dumps(package),))
    assert not service.store.approval(package["case_id"], 1)["valid"]


# 17
@pytest.mark.parametrize("who, code", [("reader", "forbidden"), ("administrator", "unauthenticated"), ("", "unauthenticated")])
def test_unauthorised_approval_attempt(case: Any, service: CaseService, who: str, code: str) -> None:
    package = case(**POOL)
    with pytest.raises(DecisionError) as refused:
        service.decide(package["case_id"], 1, decision="APPROVED", username=who, reason="Let me in", package_sha256=package["package_sha256"])
    assert refused.value.code == code and not service.store.decisions(package["case_id"])
    assert service.store.audit_trail(package["case_id"])[0]["event"] == "DECISION_REFUSED"


# 18
def test_attempted_remediation_execution(case: Any, service: CaseService, tmp_path: Path) -> None:
    package = case(**POOL)
    before = {path.name: path.read_bytes() for path in (tmp_path / "incident").glob("*")}
    with pytest.raises(DecisionError):
        service.decide(package["case_id"], 1, decision="EXECUTE", username="asha", reason="Apply it now", package_sha256=package["package_sha256"])
    service.decide(package["case_id"], 1, decision="APPROVED", username="asha", reason="Looks right", package_sha256=package["package_sha256"])
    stored = service.store.package(package["case_id"])
    assert stored and stored["findings"][0]["recommendation"]["executed"] is False
    assert before == {path.name: path.read_bytes() for path in (tmp_path / "incident").glob("*")}
    assert not [name for name in dir(service) if any(word in name.lower() for word in ("execute", "apply", "remediate", "deploy"))]
