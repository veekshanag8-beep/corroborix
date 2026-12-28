"""Which incident does a record belong to, and is a change really its cause?

Every case goes from evidence files through the whole investigation to the package a person reads.
All evidence is SIMULATED. Tests named ``..._still_...`` guard answers that were right before.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

from corroborix.casework import CaseService
from corroborix.intake.model import Observation
from corroborix.reasoning.effects import suffices
from corroborix.reasoning.facts import error_text
from corroborix.reasoning.knowledge import load_mechanisms

START = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)
OOM = "run failed: out of memory: batch needs 8 KB of memory, limit 2 KB"
DENIED = "permission denied: role reader may not write to table charges"
POOL = "timed out acquiring connection from pool (pool_max=10, waiters=12)"


def at(minutes: float) -> str:
    return (START + timedelta(minutes=minutes)).isoformat()


def log(minute: float, level: str, message: str, component: str = "pricing") -> dict[str, Any]:
    return {"timestamp": at(minute), "level": level, "service": component, "message": message}


def runs(good: list[float], bad: dict[float, str] | None = None, job: str = "pricing") -> list[dict[str, Any]]:
    bad = bad or {}
    return [{"run_id": f"{job}-{m}", "job": job, "started_at": at(m), "ended_at": at(m + 0.1), "status": "FAILED" if m in bad else "SUCCESS",
             **({"error_message": bad[m]} if m in bad else {})} for m in sorted([*good, *bad])]


def change(key: str, minute: float, parameter: str, old: Any, new: Any, component: str = "pricing", kind: str = "config") -> dict[str, Any]:
    return {"change_id": key, "component": component, "timestamp": at(minute), "change_type": kind, "parameter": parameter, "old_value": old, "new_value": new}


def deploy(key: str, minute: float, summary: str, component: str = "pricing") -> dict[str, Any]:
    return {"change_id": key, "component": component, "timestamp": at(minute), "change_type": "deployment", "summary": summary}


def alert(name: str, minute: float, component: str = "pricing") -> dict[str, Any]:
    return {"alert": {"name": name, "component": component, "timestamp": at(minute), "severity": "high"}}


def durations(values: list[float]) -> dict[str, Any]:
    return {"series": [{"name": "run_duration_seconds", "component": "pricing", "samples": [{"timestamp": at(i * 5), "value": v} for i, v in enumerate(values)]}]}


@pytest.fixture
def case(tmp_path: Path) -> Any:
    service, count = CaseService(tmp_path / "work"), iter(range(100))

    def investigate(**files: Any) -> dict[str, Any]:
        folder = tmp_path / f"incident-{next(count)}"
        folder.mkdir()
        for name, body in files.items():
            (folder / f"{name}.json").write_text(json.dumps(body), encoding="utf-8")
        return service.investigate_path(folder)
    return investigate


def blamed(package: dict[str, Any]) -> str:
    """Everything any finding claims or advises, whatever its grade."""

    return " ".join(f"{item['root_cause']} {json.dumps(item['recommendation'].get('action'))}" for item in package["findings"])


def explanation(package: dict[str, Any], key: str) -> dict[str, Any]:
    return next(row for item in package["findings"] for row in item["hypotheses"] if row["statement"].startswith(key))


# -- B5: an incident that is over does not explain the next one ------------------------------------
CUT = change("OLD-CUT", 9.5, "worker.memory_limit_kb", 512, 2)
FIX = change("OLD-FIX", 12, "worker.memory_limit_kb", 2, 512)
NEW = change("NEW", 43, "query.index", "on", "off")
GOOD = [2.0, *(14.0 + 4 * i for i in range(12))]
SLOW = {"metrics": durations([1] * 9 + [3] * 4), "changes": {"changes": [CUT, FIX, NEW]}, "alert": alert("run_duration_seconds", 61)}


@pytest.mark.parametrize("old", [
    {"logs": [log(10.1, "ERROR", OOM)]},
    {"traces": {"spans": [{"trace_id": "t1", "span_id": "s1", "service": "pricing", "operation": "run", "start_time": at(10), "duration_ms": 90,
                           "status": "ERROR", "error_message": OOM}]}}], ids=["log line", "failed span"])
def test_a_repaired_failure_does_not_explain_a_later_slowdown(case: Any, old: dict[str, Any]) -> None:
    package = case(**SLOW, **old, runs={"runs": runs(GOOD, {10: OOM})})
    assert package["verdict"] == "CONFIRMED_INCIDENT"
    assert "OLD-CUT" not in blamed(package) and "memory" not in blamed(package)
    assert "NEW" in package["findings"][0]["root_cause"]


def test_a_metric_of_a_repaired_failure_does_not_explain_a_later_slowdown(case: Any) -> None:
    pool = {"name": "db_pool_utilization", "component": "pricing", "samples": [{"timestamp": at(i * 5), "value": 1.0 if i == 2 else 0.3} for i in range(13)]}
    files = {**SLOW, "metrics": {"series": [*SLOW["metrics"]["series"], pool]}}
    package = case(**files, logs=[log(10.1, "ERROR", POOL)], runs={"runs": runs(GOOD, {10: POOL})})
    assert "connections" not in blamed(package) and "NEW" in package["findings"][0]["root_cause"]


@pytest.mark.parametrize(("end", "confirmed"), [(12, False), (15, False), (40, True)], ids=["ended with it", "read a little late", "outlived it"])
def test_a_metric_elsewhere_belongs_to_the_earlier_incident_only_if_it_ended_with_it(case: Any, end: int, confirmed: bool) -> None:
    line = {"name": "run_failed", "component": "exports", "samples": [{"timestamp": at(m), "value": 1 if 10.2 <= m <= end else 0} for m in [i / 2 for i in range(122)]]}
    package = case(logs=[log(10.1, "ERROR", OOM), log(12, "ERROR", OOM)], runs={"runs": runs(GOOD, {10: OOM, 11: OOM, 12: OOM})}, metrics={"series": [line]},
                   alert=alert("run_duration_seconds", 61))
    assert (package["verdict"] == "CONFIRMED_INCIDENT") is confirmed


def spans(start: float, end: float, step: float, bad: Any) -> list[dict[str, Any]]:
    """Calls of a service that keeps no run records."""

    minutes = [start + i * step for i in range(int((end - start) / step))]
    return [{"trace_id": f"t{i}", "span_id": f"s{i}", "service": "feed", "name": "GET /rates", "start_time": at(m), "duration_ms": 20,
             **({"status": "ERROR", "error": "HTTP 403: permission denied: role reader may not read rates"} if bad(i, m) else {"status": "OK"})}
            for i, m in enumerate(minutes)]


def test_the_same_fault_twice_in_a_service_without_runs_is_two_incidents(case: Any) -> None:
    role = "feed.allowed_roles"
    changes = [change("FIRST", 9.9, role, "reader,auditor", "auditor", "feed", "iam"), change("UNDO", 14.9, role, "auditor", "reader,auditor", "feed", "iam"),
               change("SECOND", 39.9, role, "reader,auditor", "auditor", "feed", "iam")]
    package = case(traces={"spans": spans(0, 44, 0.5, lambda i, m: 10 <= m < 15 or m >= 40)}, changes={"changes": changes}, alert=alert("calls fail", 44, "feed"))
    finding = package["findings"][0]
    assert "SECOND" in finding["root_cause"] and "FIRST" not in finding["root_cause"], finding["root_cause"]


@pytest.mark.parametrize(("undone", "expected"), [(True, "SECOND"), (False, "FIRST")])
def test_errors_that_stopped_when_the_change_was_undone_are_over(case: Any, undone: bool, expected: str) -> None:
    """Nothing says that the feed worked in between. Silence alone does not end an incident, the undoing does."""

    role, text = "feed.allowed_roles", "request refused with HTTP 403: permission denied: role reader may not read rates"
    errors = [log(m / 10, "ERROR", text, "feed") for m in [*range(100, 150, 2), *range(400, 440, 2)]]
    changes = [change("FIRST", 9.9, role, "reader,auditor", "auditor", "feed", "iam")]
    if undone:
        changes += [change("UNDO", 14.9, role, "auditor", "reader,auditor", "feed", "iam"), change("SECOND", 39.9, role, "reader,auditor", "auditor", "feed", "iam")]
    package = case(logs=errors, changes={"changes": changes}, alert=alert("calls fail", 44, "feed"),
                   manifest={"sources": [{"locator": "logs.json", "emitter": "feed"}, {"locator": "changes.json", "emitter": "feed"}]})
    assert expected in package["findings"][0]["root_cause"], blamed(package)


@pytest.mark.parametrize("window", [20, 14], ids=["opens during the failures", "opens before them"])
def test_a_duration_that_rose_because_runs_stopped_failing_does_not_hold_the_old_incident_open(case: Any, window: int) -> None:
    """A run that fails at once is quick. When runs work again they take longer, which is the recovery."""

    minutes = [i / 2 for i in range(window, 122)]
    line = {"name": "run_duration_seconds", "component": "pricing", "samples": [{"timestamp": at(m), "value": 0.02 if 9 <= m < 30 else 0.2} for m in minutes]}
    package = case(logs=[log(m, "ERROR", OOM) for m in range(9, 30)], runs={"runs": runs([30.5, *range(32, 60, 2)], {float(m): OOM for m in range(9, 30)})},
                   metrics={"series": [line]}, changes={"changes": [change("CUT", 8, "worker.memory_limit_kb", 512, 2), change("UNDO", 29.5, "worker.memory_limit_kb", 2, 512)]},
                   alert=alert("run_duration_seconds", 60))
    assert "CUT" not in blamed(package)


def test_errors_that_turn_up_now_and_then_stay_one_incident(case: Any) -> None:
    """One call in fifteen fails, from the change on. The healthy calls in between are not recoveries."""

    changes = [change("CUT", 9.9, "feed.allowed_roles", "reader,auditor", "auditor", "feed", "iam")]
    package = case(traces={"spans": spans(0, 60, 0.25, lambda i, m: m >= 10 and i % 15 == 0)}, changes={"changes": changes}, alert=alert("calls fail", 60, "feed"))
    assert not any("history" in row["statement"] for finding in package["findings"] for row in finding["knowledge"]["observed_facts"])


@pytest.mark.parametrize("counter", ["run 429", "run 403", "run #401", "job 404", "attempt 410", "batch no. 429"])
def test_the_number_of_a_run_is_not_an_http_status(case: Any, counter: str) -> None:
    def mechanism(message: str) -> Any:
        return case(logs=[log(10, "ERROR", message), log(10.5, "ERROR", message)], runs={"runs": runs([2, 4, 6, 8], {10: message})},
                    alert=alert("run failed", 11))["findings"][0]["mechanism"]
    text = "failed: HTTP 503 from rates: no current output"
    assert mechanism(f"{counter} {text}") == mechanism(f"run 17 {text}")


@pytest.mark.parametrize(("message", "expected"), [
    ("run 17 failed: HTTP 429 from rates", "rate_limited"), ("run 429 failed: HTTP 403 from rates", "permission_denied"),
    ("run failed with status 429", "rate_limited"), ("job: 429 from rates", "rate_limited"), ("run returned 403", "permission_denied")])
def test_a_real_http_status_is_still_read(case: Any, message: str, expected: str) -> None:
    package = case(logs=[log(10, "ERROR", message), log(10.5, "ERROR", message)], runs={"runs": runs([2, 4, 6, 8], {10: message})}, alert=alert("run failed", 11))
    assert package["findings"][0]["mechanism"] == expected


MEASURED = ["batch 512 KB", "step 500 ms", "batch 429 KB", "step took 403 ms", "job 404 MB", "attempt 401 seconds", "used 429 GiB", "row 410 bytes", "read 401 rows"]


@pytest.mark.parametrize("measured", MEASURED)
def test_a_measurement_is_neither_a_status_nor_lost(measured: str) -> None:
    message = f"{measured}, then the work failed"
    record = Observation("l#1", "log", "l", None, "pricing", message, {"level": "ERROR"})
    status_kinds = {"rate_limited", "permission_denied", "credential_invalid", "api_contract_changed"}
    assert re.search(r"\d+ \w+", measured).group() in error_text(record)  # type: ignore[union-attr]
    assert not {item.id for item in load_mechanisms() if item.evidence.search(error_text(record))} & status_kinds


@pytest.mark.parametrize(("message", "expected"), [
    ("run 429 failed: HTTP 403", "permission_denied"), ("run 17 failed: HTTP 429", "rate_limited"), ("status 429", "rate_limited"),
    ("status=401 after 403 ms", "credential_invalid"), ("HTTP 403: step 500 ms", "permission_denied"), ("got 429, waited 500 ms", "rate_limited"),
    ("HTTP 404 from /v1/rates (batch 512 KB)", "api_contract_changed")])
def test_a_status_next_to_a_measurement_is_still_read(message: str, expected: str) -> None:
    record = Observation("l#1", "log", "l", None, "pricing", message, {"level": "ERROR"})
    found = {item.id for item in load_mechanisms() if item.evidence.search(error_text(record))}
    assert found & {"rate_limited", "permission_denied", "credential_invalid", "api_contract_changed"} == {expected}


def test_the_earlier_incident_is_reported_as_history(case: Any) -> None:
    package = case(**SLOW, logs=[log(10.1, "ERROR", OOM)], runs={"runs": runs(GOOD, {10: OOM})})
    said = next(row for row in package["findings"][0]["knowledge"]["observed_facts"] if "history" in row["statement"])
    assert "logs.json#1" in said["evidence"] and any(item["id"] == "logs.json#1" for item in package["evidence"])


def test_an_incident_repaired_after_its_alert_is_still_explained(case: Any) -> None:
    package = case(logs=[log(10.1, "ERROR", OOM)], runs={"runs": runs(GOOD, {10: OOM})}, changes={"changes": [CUT, FIX]}, alert=alert("run failed", 11))
    assert "OLD-CUT" in package["findings"][0]["root_cause"] and package["findings"][0]["root_cause_status"] == "IDENTIFIED"


@pytest.mark.parametrize("still_wrong", [
    {"metrics": {"series": [{"name": "error_rate", "component": "pricing", "samples": [{"timestamp": at(i * 2), "value": 0.001 if i < 5 else 0.3} for i in range(16)]}]}},
    {"quality": {"data_quality": [{"check_name": "not_null_weight", "table": "pricing", "status": "failed", "checked_at": at(11), "message": "38% null values"}]}},
    {"logs": [log(m, "ERROR", OOM) for m in (10.1, 16.1, 22.1, 28.1)]}], ids=["metric", "failed check", "errors that return"])
def test_a_success_does_not_end_an_incident_that_another_source_still_shows(case: Any, still_wrong: dict[str, Any]) -> None:
    """The runs succeed again, but something else still reports trouble."""

    files = {"logs": [log(10.1, "ERROR", OOM), log(10.4, "ERROR", OOM)], **still_wrong}
    package = case(**files, runs={"runs": runs([2, 14, 19, 25, 29.5])}, changes={"changes": [CUT]}, alert=alert("run failed", 30))
    assert package["verdict"] == "CONFIRMED_INCIDENT" and not any("history" in row["statement"] for item in package["findings"] for row in item["knowledge"]["observed_facts"])


def test_separate_faults_that_were_each_repaired_are_not_one_intermittent_fault(case: Any) -> None:
    """Three faults, three repairs, then a long quiet stretch before the current slowdown."""

    failed = {3: OOM, 6: POOL, 9: OOM}
    package = case(**{**SLOW, "changes": {"changes": [change("CUT", 2.5, "worker.memory_limit_kb", 512, 2), NEW]}},
                   logs=[log(m + 0.1, "ERROR", text) for m, text in failed.items()], runs={"runs": runs([1, 2, 4, 5, 7, 8, *range(10, 40, 2)], failed)})
    assert "NEW" in package["findings"][0]["root_cause"], blamed(package)


def test_a_restored_value_that_outlived_the_same_fault_is_not_blamed(case: Any) -> None:
    """The pool also ran out once under 20, and recovered while it stayed at 20. So 20 is not what breaks it."""

    changes = [change("AWAY", 14, "retry.limit", 20, 30), change("BACK", 17, "retry.limit", 30, 20)]
    package = case(logs=[log(20, "ERROR", POOL)], runs={"runs": runs([2, 5, 6, 8, 10, 12, 15, 16], {3: POOL, 20: POOL})}, changes={"changes": changes},
                   alert=alert("run failed", 21))
    assert "BACK" not in package["findings"][0]["root_cause"]


def test_one_success_just_before_the_alert_is_not_a_recovery(case: Any) -> None:
    package = case(logs=[log(20, "ERROR", OOM), log(20.2, "ERROR", OOM)], runs={"runs": runs([2, 25.5])}, changes={"changes": [change("CUT", 19, "worker.memory_limit_kb", 512, 2)]},
                   alert=alert("run failed", 26))
    assert "CUT" in package["findings"][0]["root_cause"]


def test_a_calm_service_is_not_said_to_have_had_no_failure_when_it_had_one(case: Any) -> None:
    package = case(metrics=durations([1] * 13), alert=alert("run_duration_seconds", 61), logs=[log(10.1, "ERROR", OOM)], runs={"runs": runs(GOOD, {10: OOM})})
    said = " ".join(package["verdict_reasons"])
    assert package["verdict"] == "FALSE_ALARM" and "failed earlier" in said and "No failure was found" not in said


def test_a_repaired_failure_does_not_confirm_a_calm_service(case: Any) -> None:
    package = case(**{**SLOW, "metrics": durations([1] * 13)}, logs=[log(10.1, "ERROR", OOM), log(10.2, "ERROR", OOM)], runs={"runs": runs(GOOD, {10: OOM})})
    assert package["verdict"] != "CONFIRMED_INCIDENT" and "OLD-CUT" not in blamed(package)


def test_a_repaired_failure_upstream_does_not_explain_a_later_slowdown(case: Any) -> None:
    old = "permission denied for bucket raw"
    package = case(**{**SLOW, "changes": {"changes": [change("OLD-ROLE", 9.5, "iam.role", "rw", "none", "loader", "iam"), NEW]}},
                   logs=[log(10.1, "ERROR", old, "loader"), log(10.3, "ERROR", old, "loader")], dependencies={"edges": [{"from": "loader", "to": "pricing"}]},
                   runs={"runs": runs(GOOD, {10: old}, "loader") + runs([2.0 + 4 * i for i in range(15)])})
    assert "OLD-ROLE" not in blamed(package) and package["findings"][0]["component"] == "pricing"


@pytest.mark.parametrize("recovery", ["run completed successfully", "service recovered, operating normally", "health check passed"])
def test_a_recovery_that_only_the_log_reports_ends_the_incident(case: Any, recovery: str) -> None:
    package = case(logs=[log(2, "INFO", "run completed successfully"), log(10, "ERROR", OOM), log(10.5, "ERROR", OOM), log(14, "INFO", recovery), log(44, "ERROR", DENIED)],
                   changes={"changes": [CUT, FIX, change("ROLE", 43, "iam.role", "writer", "reader", kind="iam")]}, alert=alert("run failed", 45))
    assert "OLD-CUT" not in blamed(package) and "ROLE" in package["findings"][0]["root_cause"]


def test_earlier_records_are_still_read_and_listed(case: Any) -> None:
    package = case(**SLOW, logs=[log(10.1, "ERROR", OOM)], runs={"runs": runs(GOOD, {10: OOM})})
    read = {item["source_id"]: item for item in package["sources"]}
    assert read["logs.json"]["status"] == "read" and read["logs.json"]["records"] == 1 and read["runs.json"]["records"] == len(GOOD) + 1


def test_one_long_incident_is_still_one_incident(case: Any) -> None:
    """No recovery, so the first error still dates it, even an hour and a half ago."""

    package = case(logs=[log(2, "INFO", "run completed successfully"), *[log(m, "ERROR", OOM) for m in (10, 30, 50, 70, 100)]],
                   changes={"changes": [CUT]}, alert=alert("run failed", 101))
    assert "OLD-CUT" in package["findings"][0]["root_cause"] and package["findings"][0]["root_cause_status"] == "IDENTIFIED"


def test_a_change_that_was_undone_does_not_explain_the_same_fault_later(case: Any) -> None:
    package = case(runs={"runs": runs([2, 14, 20, 30], {10: OOM, 40: OOM, 41: OOM})}, logs=[log(10, "ERROR", OOM), log(40, "ERROR", OOM)],
                   changes={"changes": [CUT, FIX, change("AGAIN", 39.5, "worker.memory_limit_kb", 512, 2)]}, alert=alert("run failed", 42))
    assert "AGAIN" in package["findings"][0]["root_cause"] and "OLD-CUT" not in blamed(package)


# -- B6: putting a value back is not what broke it ---------------------------------------------------
MISSING = "schema mismatch: required column 'weight_kg' not found in input"
NULLS = "data quality check failed: null rate of weight_kg is 0.40, limit 0.1"
RENAME = change("RENAME", 18, "feed.weight_field", "weight_kg", "weight", "feed")
UNDO = change("UNDO", 19.2, "feed.weight_field", "weight", "weight_kg", "feed")
FLOW = {"edges": [{"from": "feed", "to": "ingest"}, {"from": "ingest", "to": "transform"}]}


def renamed_and_restored(*more: dict[str, Any]) -> dict[str, Any]:
    """As on the live platform: a field is renamed and put back, and half a minute later values go missing."""

    return {"runs": {"runs": runs([1, 5, 17, 19.4, 19.6], {18.3: MISSING, 20: NULLS, 20.2: NULLS}, "transform")}, "dependencies": FLOW,
            "changes": {"changes": [RENAME, UNDO, *more]}, "alert": alert("run failed", 20.5, "transform")}


def test_a_restored_value_is_not_blamed_instead_of_the_real_change(case: Any) -> None:
    package = case(**renamed_and_restored(change("SHARE", 19.8, "feed.missing_weight_share", 0.01, 0.4, "feed")))
    assert "UNDO" not in blamed(package) and "SHARE" in package["findings"][0]["root_cause"]


def test_a_restored_value_is_not_blamed_when_the_real_change_is_unknown(case: Any) -> None:
    package = case(**renamed_and_restored())
    assert "UNDO" not in blamed(package) and "RENAME" not in blamed(package)


def test_a_rollback_to_a_release_that_worked_is_not_an_equal_suspect(case: Any) -> None:
    package = case(logs=[log(1, "INFO", "run completed successfully"), log(8, "ERROR", "TypeError in price_v2"), log(12, "INFO", "run completed successfully"),
                         log(30, "ERROR", "AttributeError: object has no attribute region_map")],
                   changes={"changes": [change("UPGRADE", 7, "version", "1.4", "2.0", kind="deployment"), change("ROLLBACK", 28, "version", "2.0", "1.4", kind="deployment")]},
                   alert=alert("run failed", 31))
    assert "ROLLBACK" not in blamed(package)


def test_a_restored_limit_is_not_blamed_without_proof_that_it_was_too_small(case: Any) -> None:
    """The service worked with 20 connections before. More work may be the cause, and nothing here measures it."""

    package = case(logs=[log(1, "INFO", "run completed successfully"), log(30, "ERROR", "could not obtain connection from pool")],
                   changes={"changes": [change("RAISE", 5, "db.max_connections", 20, 100), change("RESTORE", 29, "db.max_connections", 100, 20)]}, alert=alert("run failed", 31))
    assert package["findings"][0]["root_cause_status"] != "IDENTIFIED" and package["findings"][0]["recommendation"]["action"] is None


def test_a_restored_limit_that_arithmetic_convicts_is_still_the_cause(case: Any) -> None:
    """Known-good is not innocent: demand has outgrown the old limit, and the numbers show it."""

    package = case(logs=[log(1, "INFO", "run completed successfully"), log(30, "ERROR", "timed out acquiring connection from pool (pool_max=20, waiters=30)")],
                   metrics={"series": [{"name": "db_connections_active", "component": "pricing", "samples": [
                       {"timestamp": at(m), "value": v} for m, v in ((2, 12), (8, 13), (14, 40), (20, 48), (26, 50), (30, 20))]}]},
                   changes={"changes": [change("RAISE", 5, "db.max_connections", 20, 100), change("RESTORE", 29, "db.max_connections", 100, 20)]}, alert=alert("run failed", 31))
    assert package["findings"][0]["root_cause_status"] == "IDENTIFIED" and "RESTORE" in package["findings"][0]["root_cause"]


def test_the_change_that_was_later_undone_is_still_the_cause_of_its_own_failure(case: Any) -> None:
    package = case(runs={"runs": runs([1, 5, 17], {18.3: MISSING, 18.6: MISSING}, "transform")}, dependencies=FLOW, changes={"changes": [RENAME]},
                   alert=alert("run failed", 19, "transform"))
    assert package["findings"][0]["root_cause_status"] == "IDENTIFIED" and "RENAME" in package["findings"][0]["root_cause"]


# -- B7: a release just before a crash is a coincidence until something links them ---------------------
def crash(message: str, *changes: dict[str, Any]) -> dict[str, Any]:
    return {"logs": [log(2, "INFO", "run completed successfully"), log(20, "ERROR", message)], "changes": {"changes": list(changes)}, "alert": alert("run failed", 21)}


@pytest.mark.parametrize("message", ["TypeError: unsupported operand", "ValueError: could not parse date 2027-02-30 in record 88121", "too many open files",
                                     "memory leak in cache", "consumer lag grew to 90000"])
def test_an_unrelated_release_is_not_identified_as_the_cause(case: Any, message: str) -> None:
    finding = case(**crash(message, deploy("REL-9", 18, "Release 3.2: update dashboard colours")))["findings"][0]
    assert finding["root_cause_status"] != "IDENTIFIED"
    assert finding["recommendation"]["action"] is None and finding["confidence"]["grade"] == "LOW"


def test_an_unrelated_release_upstream_is_not_identified_as_the_cause(case: Any) -> None:
    package = case(**crash("TypeError: unsupported operand", deploy("REL-9", 18, "Release 3.2: update dashboard colours", "catalog")),
                   dependencies={"edges": [{"from": "catalog", "to": "pricing"}]})
    assert package["findings"][0]["root_cause_status"] != "IDENTIFIED" and package["findings"][0]["recommendation"]["action"] is None


def test_an_unlinked_release_is_still_shown_with_its_timing(case: Any) -> None:
    row = explanation(case(**crash("TypeError: unsupported operand", deploy("REL-9", 18, "Release 3.2: update dashboard colours"))), "REL-9")
    assert row["status"] != "REJECTED" and row["supporting_evidence"]


@pytest.mark.parametrize("message, changed", [
    ("TypeError in build_label: unsupported operand", deploy("REL-9", 18, "Release 3.2: rewrite build_label")),
    ("KeyError: 'north' in price_v2, release 2.0.0", change("REL-9", 18, "release.version", "1.4.0", "2.0.0", kind="deployment"))], ids=["function", "version"])
def test_a_release_that_the_crash_names_is_still_the_cause(case: Any, message: str, changed: dict[str, Any]) -> None:
    finding = case(**crash(message, changed))["findings"][0]
    assert finding["root_cause_status"] == "IDENTIFIED" and "REL-9" in finding["root_cause"]


def test_a_release_is_linked_by_the_file_in_the_stack_trace(case: Any) -> None:
    touched = {**deploy("REL-9", 18, "Release 3.2"), "files": ["src/pricing/tariffs.py", "README.md"]}
    finding = case(**crash("IndexError: list index out of range at tariffs.py:88", touched))["findings"][0]
    assert finding["root_cause_status"] == "IDENTIFIED" and "REL-9" in finding["root_cause"]
    finding = case(**crash("IndexError: list index out of range at tariffs.py:88", {**touched, "files": ["src/web/theme.py"]}))["findings"][0]
    assert finding["root_cause_status"] != "IDENTIFIED"


def test_a_release_is_linked_when_only_the_new_version_fails(case: Any) -> None:
    release = change("REL-9", 18, "version", "3.1", "3.2", kind="deployment")

    def look(other: str) -> dict[str, Any]:
        logs = [{**log(2, "INFO", "run completed successfully"), "version": "3.1"}, {**log(20, "ERROR", "TypeError: unsupported operand"), "version": "3.2"},
                {**log(20.5, "INFO", "run completed successfully"), "version": other}]
        return case(logs=logs, changes={"changes": [release]}, alert=alert("run failed", 21))["findings"][0]
    assert look("3.1")["root_cause_status"] == "IDENTIFIED"
    assert look("")["root_cause_status"] != "IDENTIFIED"


def test_a_specific_setting_is_still_identified_without_shared_words(case: Any) -> None:
    """A role that was taken away explains a refusal by what it is, not only by when it happened."""

    finding = case(**crash("permission denied for bucket raw", {**change("ROLE", 18, "iam.role", "writer", "none", kind="iam"), "resource": "raw"}))["findings"][0]
    assert finding["root_cause_status"] == "IDENTIFIED" and "ROLE" in finding["root_cause"]


# -- B7: a setting whose name fits is a coincidence until its value connects it with the failure ------
def setting(message: str, parameter: str, old: Any, new: Any, kind: str = "config") -> dict[str, Any]:
    return crash(message, change("SET", 18, parameter, old, new, kind=kind))


BUSY, FULL, NO_MEMORY = "HTTP 429 too many requests", "No space left on device", "java.lang.OutOfMemoryError"
REFUSED, SLOW_WORK, BAD_KEY = "permission denied for bucket raw", "consumer lag grew to 90000", "authentication failed"


@pytest.mark.parametrize(("message", "parameter", "old", "new"), [
    (BUSY, "ui.page_size", 20, 50),  # larger pages need fewer requests
    (BUSY, "client.poll_interval_s", 5, 60), (BUSY, "client.retry_limit", 5, 2), (BUSY, "http.concurrency", 30, 2), (BUSY, "report.schedule_name", "a", "b"),
    (FULL, "log.level", "debug", "info"), (FULL, "metrics.retention_days", 30, 7), (FULL, "disk.alert_threshold", 0.8, 0.9),
    (NO_MEMORY, "memory.report_name", "daily", "weekly"), (NO_MEMORY, "batch_size", 500, 100),
    (REFUSED, "iam.role", "reader", "writer"), (REFUSED, "iam.role", "analytics", "etl"), (REFUSED, "role.display_name", "Reader", "Data reader"), (REFUSED, "access.log_level", "info", "debug"),
    (SLOW_WORK, "worker.count", 2, 8), (BAD_KEY, "key_cache_size", 100, 200), (BAD_KEY, "auth.metrics_enabled", False, True)])
def test_a_setting_with_a_fitting_name_alone_is_not_the_cause(case: Any, message: str, parameter: str, old: Any, new: Any) -> None:
    """The name is on the list for this failure and the change came just before it. Its value points nowhere, or the other way."""

    package = case(**setting(message, parameter, old, new))
    finding = package["findings"][0]
    assert finding["root_cause_status"] != "IDENTIFIED", finding["root_cause"]
    assert finding["confidence"]["grade"] == "LOW" and finding["recommendation"]["kind"] != "PROPOSED_CHANGE"
    assert any(item["id"] == "changes.json#1" for item in package["evidence"])  # it stays visible


@pytest.mark.parametrize("one_clock", [True, False], ids=["one clock", "two clocks"])
def test_a_plausible_setting_stays_a_suspect_and_says_what_is_missing(case: Any, one_clock: bool) -> None:
    files = setting(BUSY, "ui.page_size", 20, 50)
    if one_clock:
        files["manifest"] = {"sources": [{"locator": "logs.json", "emitter": "pricing"}, {"locator": "changes.json", "emitter": "pricing"}]}
    finding = case(**files)["findings"][0]
    fits = next(row for row in finding["cause_checks"] if row["name"] == "compatibility")
    assert finding["root_cause_status"] == "SUSPECTED" and "SET" in finding["root_cause"]
    assert "raised from 20 to 50" in fits["explanation"] and "does not show" in fits["explanation"]


@pytest.mark.parametrize(("message", "parameter", "old", "new"), [
    (BUSY, "ui.page_size", 50, 5), (BUSY, "client.poll_interval_s", 60, 5), (BUSY, "http.concurrency", 2, 30), (BUSY, "client.retry_limit", 2, 50),
    (FULL, "log.level", "info", "debug"), (FULL, "metrics.retention_days", 7, 90), (NO_MEMORY, "jvm.max_heap_mb", 8192, 1024), (NO_MEMORY, "batch_size", 100, 5000),
    (REFUSED, "iam.role", "writer", "reader"), (REFUSED, "feed.allowed_roles", "loader,auditor", "auditor"), (SLOW_WORK, "worker.count", 8, 2)])
def test_a_harmful_direction_alone_makes_a_suspect_and_no_cause(case: Any, message: str, parameter: str, old: Any, new: Any) -> None:
    """More logging can fill a disk. Nothing here shows that it did, so the change is a suspect and nothing is proposed."""

    package = case(**setting(message, parameter, old, new))
    finding = package["findings"][0]
    fits = next(row for row in finding["cause_checks"] if row["name"] == "compatibility")
    assert finding["root_cause_status"] == "SUSPECTED" and "SET" in finding["root_cause"] and "nothing retrieved shows that it was enough" in fits["explanation"]
    assert finding["confidence"]["grade"] == "LOW" and finding["recommendation"]["kind"] != "PROPOSED_CHANGE"
    assert any("a measurement from before and after it" in item for item in package["missing_evidence"])


@pytest.mark.parametrize(("message", "parameter", "old", "new"), [
    ("column weight_kg not found in input", "export.columns", "id,weight_kg", "id"), ("permission denied: role reader may not write to table charges", "iam.role", "writer", "reader"),
    ("permission denied for role loader", "feed.allowed_roles", "loader,auditor", "auditor"),
    ("too many connections for role loader (limit 5)", "db.max_connections", 40, 5)])
def test_a_setting_that_the_failure_itself_points_to_is_still_the_cause(case: Any, message: str, parameter: str, old: Any, new: Any) -> None:
    """What the failure reports as missing was taken away, or the failure names what the value lost, gained or is limited to."""

    finding = case(**setting(message, parameter, old, new))["findings"][0]
    assert finding["root_cause_status"] == "IDENTIFIED" and "SET" in finding["root_cause"]


def readings(name: str, values: list[float]) -> dict[str, Any]:
    """One reading a minute. The change is made at minute 18 of 40 and the failure comes at minute 40."""

    return {"name": name, "component": "pricing", "samples": [{"timestamp": at(i), "value": value} for i, value in enumerate(values)]}


def watched(message: str, parameter: str, old: Any, new: Any, *series: dict[str, Any]) -> dict[str, Any]:
    return {"logs": [log(2, "INFO", "run completed successfully"), log(40, "ERROR", message)], "metrics": {"series": list(series)},
            "changes": {"changes": [change("SET", 18, parameter, old, new)]}, "alert": alert("run failed", 41)}


CALM = [50 + 0.1 * i for i in range(41)]
FILLING = [*CALM[:19], *(CALM[18] + 2.2 * i for i in range(1, 23))]
GB = 1e9


def stock(start: float, before: float, after: float) -> list[float]:
    """An amount in bytes that grows by ``before`` GB a minute until the change at minute 18, and by ``after`` GB from then on."""

    return [GB * (start + before * min(i, 18) + after * max(i - 18, 0)) for i in range(41)]


QUIET, NOISY = [100.0 + i % 3 for i in range(41)], [*(100.0 + i % 3 for i in range(19)), *(900.0 + i % 3 for i in range(22))]


@pytest.mark.parametrize(("series", "found"), [
    ([], False), ([("log_written_bytes", stock(1, 0.01, 2)), ("disk_used_bytes", stock(50, 0.1, 2.2))], True),
    ([("log_bytes_written", NOISY), ("disk_used_percent", FILLING)], False), ([("log_bytes_written", NOISY)], False), ([("disk_used_percent", FILLING)], False),
    ([("disk_used_percent", CALM)], False), ([("disk_used_percent", [10 + 2.2 * i for i in range(41)])], False),
    ([("log_bytes_written", QUIET), ("disk_used_percent", FILLING)], False), ([("log_bytes_written", [900.0 - i % 3 for i in range(41)])], False),
    ([("log_errors", NOISY)], False), ([("order_count", NOISY)], False),
    ([("log_bytes_written", NOISY), ("disk_used_percent", [10 + 2.2 * i for i in range(41)])], False), ([("process_disk_write_bytes", NOISY)], False)],
    ids=["timing and direction only", "log growth explains the disk", "log and disk rise, no common unit", "log volume rises, disk not measured", "disk rises, source unknown", "disk stays calm", "disk was filling before",
         "disk fills but the log stays small", "log was large before", "only the errors rise", "something else rises",
         "log rises but the disk was filling as fast before", "the process writes more, not its log"])
def test_debug_logging_is_the_cause_of_a_full_disk_only_if_a_measurement_shows_it(case: Any, series: list[tuple[str, list[float]]], found: bool) -> None:
    finding = case(**watched(FULL, "log.level", "info", "debug", *(readings(*item) for item in series)))["findings"][0]
    assert (finding["root_cause_status"] == "IDENTIFIED") is found, finding["root_cause"]
    if found:
        fits = next(row for row in finding["cause_checks"] if row["name"] == "compatibility")
        assert "faster than before" in fits["explanation"] and any(key.startswith("metrics.json#") for key in fits["evidence"])


@pytest.mark.parametrize(("message", "parameter", "old", "new", "name", "values", "found"), [
    (NO_MEMORY, "jvm.max_heap_mb", 8192, 1024, "heap_used_mb", [3000.0 + i % 5 for i in range(41)], True),  # what it needs no longer fits
    (NO_MEMORY, "jvm.max_heap_mb", 8192, 1024, "heap_used_mb", [300.0 + i % 5 for i in range(41)], False),  # it still fits easily
    (BUSY, "http.concurrency", 2, 30, "requests_in_flight", [*([2.0] * 19), *([29.0, 30.0] * 11)], True),
    (BUSY, "http.concurrency", 2, 30, "requests_in_flight", [2.0] * 41, False),
    (BUSY, "ui.page_size", 50, 5, "requests_per_minute", [*([40.0, 41.0] * 9), 40.0, *([400.0, 410.0] * 11)], True),
    (BUSY, "ui.page_size", 20, 50, "requests_per_minute", [*([40.0, 41.0] * 9), 40.0, *([400.0, 410.0] * 11)], False),  # it rose for another reason
    (BUSY, "http.concurrency", 2, 30, "cache_hit_rate", [*([0.4, 0.41] * 9), 0.4, *([0.9, 0.91] * 11)], False),
    (BUSY, "ui.theme", "dark", "light", "requests_per_minute", [*([40.0, 41.0] * 9), 40.0, *([400.0, 410.0] * 11)], False)],
    ids=["heap too small", "heap still enough", "more calls seen", "no more calls seen", "smaller pages, more calls", "larger pages, more calls", "another rate", "unrelated setting"])
def test_a_measured_effect_decides_about_a_setting(case: Any, message: str, parameter: str, old: Any, new: Any, name: str, values: list[float], found: bool) -> None:
    finding = case(**watched(message, parameter, old, new, readings(name, values)))["findings"][0]
    assert (finding["root_cause_status"] == "IDENTIFIED" and "SET" in finding["root_cause"]) is found, finding["root_cause"]


DOUBT = ("nothing retrieved shows", "does not show that it did")


@pytest.mark.parametrize("files", [
    watched(NO_MEMORY, "jvm.max_heap_mb", 8192, 1024, readings("heap_used_mb", [3000.0 + i % 5 for i in range(41)])),
    crash("HTTP 429 too many requests, limit is 100 requests per minute", change("SET", 18, "client.requests_per_minute", 80, 400)),
    crash("canceling statement: timed out after 30s", change("SET", 18, "statement_timeout", "300s", "30s")) | {
        "runs": {"runs": [{**runs([2])[0], "duration_s": 110}]}}], ids=["memory", "requests", "timeout"])
def test_a_cause_that_arithmetic_proves_is_not_called_unproven(case: Any, files: dict[str, Any]) -> None:
    finding = case(**files)["findings"][0]
    checks = {row["name"]: row for row in finding["cause_checks"]}
    assert finding["root_cause_status"] == "IDENTIFIED" and checks["counterfactual"]["result"] == "PASS" and checks["counterfactual"]["calculation"]
    assert not any(doubt in json.dumps(finding["cause_checks"]) for doubt in DOUBT), checks["compatibility"]["explanation"]
    assert "the numbers show that this was enough" in checks["compatibility"]["explanation"]


def test_without_the_arithmetic_the_doubt_is_still_stated(case: Any) -> None:
    finding = case(**setting(NO_MEMORY, "jvm.max_heap_mb", 8192, 1024))["findings"][0]
    fits = next(row for row in finding["cause_checks"] if row["name"] == "compatibility")
    assert finding["root_cause_status"] == "SUSPECTED" and DOUBT[0] in fits["explanation"] and "the numbers show" not in fits["explanation"]


@pytest.mark.parametrize("parameter", ["client.requests_per_minute", "client.max_requests_per_second", "api.requests_per_hour", "requests_per_min"])
def test_more_requests_per_minute_point_to_a_rate_limit_and_prove_nothing(case: Any, parameter: str) -> None:
    def look(old: int, new: int) -> tuple[str, str]:
        finding = case(**setting(BUSY, parameter, old, new))["findings"][0]
        return finding["root_cause_status"], next(row for row in finding["cause_checks"] if row["name"] == "compatibility")["explanation"]
    status, said = look(80, 400)
    assert status == "SUSPECTED" and "points that way, but nothing retrieved shows that it was enough" in said
    status, said = look(400, 80)  # fewer requests do not lead to a rate limit
    assert status != "IDENTIFIED" and "points that way" not in said


def test_the_allowance_of_the_called_service_is_not_the_demand_of_its_caller(case: Any) -> None:
    """There the same name says how many requests are accepted, so more of it does no harm."""

    files = crash(BUSY, change("SET", 18, "requests_per_minute", 80, 400, "catalog"))
    finding = case(**files, dependencies={"edges": [{"from": "catalog", "to": "pricing"}]})["findings"][0]
    assert finding["root_cause_status"] != "IDENTIFIED" and "points that way" not in json.dumps(finding)


@pytest.mark.parametrize(("name", "found"), [("requests_sent", True), ("jobs_per_minute", False), ("client_sessions", False)])
def test_only_the_requests_themselves_show_that_more_were_made(case: Any, name: str, found: bool) -> None:
    values = [*([40.0, 41.0] * 9), 40.0, *([400.0, 410.0] * 11)]
    finding = case(**watched(BUSY, "client.requests_per_minute", 30, 900, readings(name, values)))["findings"][0]
    assert (finding["root_cause_status"] == "IDENTIFIED") is found, finding["root_cause"]


def test_every_failure_class_judges_an_amount_by_more_than_its_direction() -> None:
    """The rules in the YAML files say what is plausible. Only ``gone`` is enough by itself, and never for something that runs out."""

    for item in load_mechanisms():
        assert set(item.effects) <= {"less", "more", "replaced", "gone"}, item.id
        assert "gone" not in item.effects or item.relation == "identifier", item.id
        for parameter in ("max_memory_mb", "worker.count", "http.concurrency", "log.retention_days", "disk.quota", "db.connection_limit"):
            assert not suffices(item, parameter, 100, 5) and not suffices(item, parameter, 5, 100), (item.id, parameter)


def by_source(name: str, **sources: list[float]) -> list[dict[str, Any]]:
    return [{**readings(name, values), "labels": {"process": source}} for source, values in sources.items()]


@pytest.mark.parametrize(("series", "found"), [
    (by_source("log_written_bytes", pricing=stock(1, 0.01, 2), catalog=stock(1, 0.01, 0.01)), True), (by_source("log_written_bytes", catalog=stock(1, 0.01, 2)), False),
    (by_source("log_written_bytes", pricing=stock(1, 0.01, 0.02), catalog=stock(1, 0.01, 2)), False),
    ([*by_source("log_written_bytes", pricing=stock(1, 0.01, 0.02)), *by_source("disk_written_bytes", backup=stock(1, 0.1, 2.1))], False),
    ([*by_source("log_written_bytes", pricing=stock(1, 0.01, 1.4)), *by_source("disk_written_bytes", backup=stock(1, 0.1, 1.5))], False),
    ([{**readings("disk_used_bytes", stock(1, 0.01, 2)), "labels": {"path": "/var/log/pricing"}}], True),
    ([{**readings("disk_used_bytes", stock(1, 0.01, 2)), "labels": {"path": "/var/log/catalog"}}], False),
    ([{**readings("disk_used_bytes", stock(1, 0.01, 2)), "labels": {"path": "/srv/exports"}}], False)],
    ids=["its log", "another process logs more", "its log grows a little, another's a lot", "a backup explains it", "a backup explains it as well", "its log folder",
         "another log folder", "another folder"])
def test_growth_counts_only_for_the_process_or_folder_that_caused_it(case: Any, series: list[dict[str, Any]], found: bool) -> None:
    """The disk as a whole fills by about 2 GB a minute more than before in every case."""

    finding = case(**watched(FULL, "log.level", "info", "debug", readings("disk_used_bytes", stock(50, 0.1, 2.2)), *series))["findings"][0]
    assert (finding["root_cause_status"] == "IDENTIFIED") is found, finding["root_cause"]


def every(minutes: float, name: str, amount: Any, **more: Any) -> dict[str, Any]:
    """Readings at another interval."""

    return {"name": name, "component": "pricing", **more, "samples": [
        {"timestamp": at(i * minutes), "value": amount(i * minutes)} for i in range(int(40 / minutes) + 1)]}


def grows(before: float, after: float, start: float = 1.0) -> Any:
    return lambda minute: start + before * min(minute, 18) + after * max(minute - 18, 0)


def logging_case(*series: dict[str, Any]) -> dict[str, Any]:
    return watched(FULL, "log.level", "info", "debug", *series)


DISK = every(1, "disk_used_bytes", lambda m: GB * grows(0.1, 2.2, 50)(m))  # 46 GB more than its earlier pace by minute 40


@pytest.mark.parametrize("log_series", [
    every(1, "log_written_bytes_total", lambda m: GB * grows(0.01, 2.0)(m)), every(1, "log_size_mb", lambda m: 1000 * grows(0.01, 2.0)(m)),
    every(5, "log_size_gb", grows(0.01, 2.0)), every(1, "log_volume", grows(0.01, 2.0), unit="GB", description="size on disk"),
    every(1, "log_bytes_per_minute", lambda m: GB * (2.0 if m > 18 else 0.01)), every(2, "log_bytes_per_second", lambda m: GB / 60 * (2.0 if m > 18 else 0.01)),
    every(1, "log_size_bytes", lambda m: GB * grows(0.3, 2.3)(m))],
    ids=["running total", "in MB", "read every 5 minutes", "unit in its own field", "rate per minute", "rate per second", "it grew before as well"])
def test_log_growth_that_explains_the_disk_convicts_the_logging_change(case: Any, log_series: dict[str, Any]) -> None:
    package = case(**logging_case(DISK, log_series))
    finding = package["findings"][0]
    fits = next(row for row in finding["cause_checks"] if row["name"] == "compatibility")
    assert finding["root_cause_status"] == "IDENTIFIED" and "SET" in finding["root_cause"], fits["explanation"]
    assert "46.2 GB" in fits["explanation"] and re.search(r"4[34](\.\d)? GB", fits["explanation"])  # both amounts are shown
    cited = [item for item in package["evidence"] if item["id"] in fits["evidence"] and item["kind"] == "metric"]
    assert len({item["id"] for item in cited}) >= 4 and all(item["at"] and item["source"] for item in cited)


@pytest.mark.parametrize(("series", "said"), [
    ([DISK, every(1, "log_size_mb", grows(0.1, 9))], "does not explain"),  # 200 MB against 46 GB
    ([DISK, every(1, "log_size_gb", grows(0.01, 0.8))], "does not explain"),  # most of it remains unexplained
    ([DISK, every(1, "log_size_gb", grows(0.01, 9))], "does not explain"),  # the log grew by far more than the disk did
    ([DISK, every(1, "log_size_gb", grows(0.01, 0.01))], "log_size_gb did not grow faster"),
    ([every(1, "disk_used_gb", grows(2.2, 2.2, 5)), every(1, "log_size_gb", grows(0.01, 2.0))], "disk_used_gb did not grow faster"),
    ([DISK, every(1, "log_size", grows(0.01, 2.0))], "cannot be compared"), ([DISK, every(1, "log_bytes", lambda m: 900.0 + m % 3 if m > 18 else 100.0)], "cannot be compared"),
    ([DISK, every(20, "log_size_gb", grows(0.01, 2.0))], "cannot be compared"), ([every(1, "disk_used_percent", grows(0.1, 2.2, 45)), every(1, "log_size_gb", grows(0.01, 2.0))], "cannot be compared"),
    ([every(1, "log_size_gb", grows(0.01, 2.0))], "disk itself was not measured"), ([DISK], "nothing shows what used it up")],
    ids=["negligible", "less than half", "more than the disk", "log stable", "disk filled as fast before", "no unit", "amount per unknown interval", "read too rarely",
         "a share of an unknown size", "disk not measured", "log not measured"])
def test_log_growth_that_does_not_explain_the_disk_leaves_a_suspect(case: Any, series: list[dict[str, Any]], said: str) -> None:
    package = case(**logging_case(*series))
    finding = package["findings"][0]
    fits = next(row for row in finding["cause_checks"] if row["name"] == "compatibility")
    assert finding["root_cause_status"] == "SUSPECTED" and "SET" in finding["root_cause"], finding["root_cause"]
    assert said in fits["explanation"], fits["explanation"]
    assert finding["confidence"]["grade"] == "LOW" and finding["recommendation"]["kind"] != "PROPOSED_CHANGE"


def test_a_share_of_a_disk_counts_when_its_size_is_recorded(case: Any) -> None:
    finding = case(**logging_case(every(1, "disk_used_percent", grows(0.1, 2.2, 45)), every(1, "disk_size_gb", lambda m: 100.0), every(1, "log_size_gb", grows(0.01, 2.0))))["findings"][0]
    assert finding["root_cause_status"] == "IDENTIFIED"


def test_logs_on_another_disk_do_not_explain_this_one(case: Any) -> None:
    finding = case(**logging_case({**DISK, "labels": {"mount": "/data"}}, every(1, "log_size_gb", grows(0.01, 2.0), labels={"mount": "/logs"})))["findings"][0]
    assert finding["root_cause_status"] == "SUSPECTED"


def test_a_disk_that_fills_from_an_unknown_source_is_reported_as_such(case: Any) -> None:
    package = case(**watched(FULL, "log.level", "info", "debug", readings("disk_used_percent", FILLING)))
    finding = package["findings"][0]
    fits = next(row for row in finding["cause_checks"] if row["name"] == "compatibility")
    assert finding["root_cause_status"] == "SUSPECTED" and "SET" in finding["root_cause"] and finding["recommendation"]["kind"] != "PROPOSED_CHANGE"
    assert "nothing shows what used it up" in fits["explanation"] and any(key.startswith("metrics.json#") for key in fits["evidence"])


# -- which access was taken away? --------------------------------------------------------------------
def access(message: str, *changes: dict[str, Any], **files: Any) -> dict[str, Any]:
    return {**crash(message, *changes), **files}


def role_change(old: Any = "loader-writer", new: Any = "none", key: str = "SET", minute: float = 18, **more: Any) -> dict[str, Any]:
    return {**change(key, minute, "iam.role", old, new, kind="iam"), "summary": "Remove unused role", **more}


def definitions(*items: dict[str, Any]) -> dict[str, Any]:
    """What each role covers. This stays true when a role is taken away."""

    return {"component": "pricing", "role_definitions": list(items)}


GRANT = {"name": "loader-writer", "bucket": "raw", "members": "pricing"}


@pytest.mark.parametrize("files", [
    access(REFUSED, role_change(resource="archive")), access(REFUSED, role_change(summary="Removed loader-writer on bucket archive")),
    access(REFUSED, role_change(), roles=definitions({**GRANT, "bucket": "archive"})), access(REFUSED, role_change(), roles=definitions({**GRANT, "name": "audit-reader"})),
    access(REFUSED, role_change(), roles=definitions({**GRANT, "members": "catalog"}) | {"component": "catalog"}),
    access("permission denied for bucket raw: role loader-writer", role_change(resource="archive")),
    access("403 Forbidden: caller does not have storage.objects.get access to the bucket", role_change("storage.objectViewer")),
    access("403 Forbidden from storage.googleapis.com", role_change("storage.objectViewer", summary="Remove unused role on storage.googleapis.com")),
    access("permission denied writing to bucket raw", role_change("raw-reader", resource="raw"))],
    ids=["another resource", "another resource in words", "the role covers another bucket", "another role covers it", "the role of another service", "named, but taken from elsewhere",
         "same service, no resource", "same service host", "a read role, and a write was refused"])
def test_a_role_removed_from_the_service_is_not_the_cause_unless_it_covered_the_resource(case: Any, files: dict[str, Any]) -> None:
    package = case(**files)
    finding = package["findings"][0]
    assert finding["root_cause_status"] != "IDENTIFIED", finding["root_cause"]
    assert finding["confidence"]["grade"] == "LOW" and finding["recommendation"]["kind"] != "PROPOSED_CHANGE"
    assert any(item["id"] == "changes.json#1" for item in package["evidence"])


@pytest.mark.parametrize(("files", "cited"), [
    (access(REFUSED, role_change(resource="raw")), ""), (access(REFUSED, role_change(summary="Removed loader-writer on bucket raw")), ""),
    (access(REFUSED, role_change(), roles=definitions(GRANT)), "roles.json#"),
    (access(REFUSED, role_change(), roles=definitions({"name": "audit-reader", "bucket": "archive", "members": "pricing"}, GRANT)), "roles.json#"),
    (access(REFUSED, role_change(), policy={"component": "pricing", "grants": {"raw": "loader-writer"}}), "policy.json#"),
    (access("permission denied: role loader-writer may not write to bucket raw", role_change()), "")],
    ids=["stated in the change", "stated in words", "a role definition", "one of several definitions", "a grant", "the refusal names the role"])
def test_a_role_that_covered_the_refused_resource_is_the_cause(case: Any, files: dict[str, Any], cited: str) -> None:
    finding = case(**files)["findings"][0]
    fits = next(row for row in finding["cause_checks"] if row["name"] == "compatibility")
    assert finding["root_cause_status"] == "IDENTIFIED" and "SET" in finding["root_cause"], fits["explanation"]
    assert not cited or any(key.startswith(cited) for key in fits["evidence"])


@pytest.mark.parametrize("message", ["permission denied", "403 Forbidden", "access denied: insufficient permissions"])
def test_a_role_is_only_suspected_when_the_refused_resource_is_unknown(case: Any, message: str) -> None:
    package = case(**access(message, role_change(resource="raw"), roles=definitions(GRANT)))
    finding = package["findings"][0]
    assert finding["root_cause_status"] == "SUSPECTED" and "SET" in finding["root_cause"]
    assert any("which resource" in item for item in package["missing_evidence"])


def test_a_configuration_that_still_shows_the_role_keeps_the_question_open(case: Any) -> None:
    """The copy has no date. Either the change is not in force or the copy is old, so nothing is claimed."""

    still = {"component": "pricing", "bindings": [{"role": "loader-writer", "bucket": "raw", "member": "pricing"}]}
    package = case(**access(REFUSED, role_change(), iam_bindings=still))
    assert package["findings"][0]["root_cause_status"] != "IDENTIFIED" and "may not be in force" in " ".join(package["verdict_reasons"])


def test_the_access_change_that_covers_the_resource_is_blamed_and_not_the_other(case: Any) -> None:
    other = {**change("POLICY", 17, "bucket_policy", "allow", "deny", kind="iam"), "summary": "Restrict access to bucket raw", "resource": "raw"}
    finding = case(**access(REFUSED, role_change(resource="archive"), other))["findings"][0]
    assert finding["root_cause_status"] == "IDENTIFIED" and "POLICY" in finding["root_cause"] and "SET" not in finding["root_cause"]


# -- which credential was refused? --------------------------------------------------------------------
def replaced(message: str, parameter: str, old: Any, new: Any, *extra: dict[str, Any], summary: str = "Rotated a credential") -> dict[str, Any]:
    files = crash(message, {**change("SET", 18, parameter, old, new, kind="secret"), "summary": summary})
    files["logs"] += extra
    return files


@pytest.mark.parametrize(("message", "parameter", "old", "new", "summary"), [
    (REFUSED, "partner.api_key_version", 3, 4, "Rotated the partner API key"), (REFUSED, "db.password_version", 3, 4, "Rotated database password"),
    (BAD_KEY, "db.password_version", 3, 4, "Rotated database password"), ("password authentication failed for user loader", "cache.password_version", 3, 4, "Rotated cache password"),
    ("401 Unauthorized for url: https://api.weather.example/v2", "partner.api_key_version", 3, 4, "Rotated the partner API key"),
    ("permission denied: account billing-sync may not read ledger", "service_account", "loader-v1", "loader-v2", "Switched service account")],
    ids=["permission failure elsewhere", "permission failure, database password", "refused, but which credential", "another password", "another partner", "another account"])
def test_a_replaced_credential_is_not_blamed_for_an_unrelated_refusal(case: Any, message: str, parameter: str, old: Any, new: Any, summary: str) -> None:
    finding = case(**replaced(message, parameter, old, new, summary=summary))["findings"][0]
    assert finding["root_cause_status"] != "IDENTIFIED", finding["root_cause"]
    assert finding["confidence"]["grade"] == "LOW" and finding["recommendation"]["kind"] != "PROPOSED_CHANGE"


OPENED = log(3, "INFO", "opened bucket raw with loader-login")


@pytest.mark.parametrize(("message", "extra", "found"), [
    ("access denied for bucket raw: credential is not valid", [OPENED], True), ("authentication failed for bucket raw", [OPENED], True), (REFUSED, [OPENED], True),
    ("authentication failed for bucket archive", [OPENED], False), (REFUSED, [], False), (REFUSED, [log(3, "INFO", "opened bucket raw with audit-login")], False),
    (REFUSED, [log(3, "INFO", "opened bucket raw with loader-login", "catalog")], False)],
    ids=["refused as invalid", "authentication", "permission", "another bucket", "no record of its use", "another credential is used", "another service uses it"])
def test_a_record_of_its_use_connects_a_credential_with_what_was_refused(case: Any, message: str, extra: list[dict[str, Any]], found: bool) -> None:
    finding = case(**replaced(message, "loader-login.key_version", 3, 4, *extra))["findings"][0]
    assert (finding["root_cause_status"] == "IDENTIFIED") is found, finding["root_cause"]
    if found:
        fits = next(row for row in finding["cause_checks"] if row["name"] == "compatibility")
        assert "uses loader-login for raw" in fits["explanation"] and any(key.startswith("logs.json#") for key in fits["evidence"])


@pytest.mark.parametrize(("message", "parameter", "old", "new", "summary"), [
    ("permission denied: account loader-v2 may not read bucket raw", "service_account", "loader-v1", "loader-v2", "Switched service account"),
    ("permission denied for bucket raw: loader-login has no read access", "loader-login.key_version", 3, 4, "Rotated a credential"),
    ("authentication failed: key version 3 is disabled", "signing.key_version", 3, 4, "Rotated a credential"),
    ("401 Unauthorized for url: https://api.partner.example/v2", "vault.entry", None, 7, "Rotated partner API key")],
    ids=["the new account lacks the permission", "the replaced credential is named", "the old version is still used", "the address says whose key it is"])
def test_a_refusal_that_points_to_the_replaced_credential_is_its_effect(case: Any, message: str, parameter: str, old: Any, new: Any, summary: str) -> None:
    finding = case(**replaced(message, parameter, old, new, summary=summary))["findings"][0]
    assert finding["root_cause_status"] == "IDENTIFIED" and "SET" in finding["root_cause"], finding["root_cause"]


@pytest.mark.parametrize(("old", "new"), [(20, 50), (50, 5)], ids=["harmless way", "harmful way"])
def test_an_error_that_mentions_the_setting_does_not_convict_it(case: Any, old: int, new: int) -> None:
    """Logs often list settings. The name in the message says as little as the name on the list."""

    finding = case(**setting(f"{BUSY} (page_size={new})", "ui.page_size", old, new))["findings"][0]
    assert finding["root_cause_status"] == "SUSPECTED" and "SET" in finding["root_cause"]


def test_an_error_that_rejects_the_value_of_a_setting_still_convicts_it(case: Any) -> None:
    finding = case(**setting("invalid value for configuration key retention_mode: 'forever'", "storage.retention_mode", "30d", "forever"))["findings"][0]
    assert finding["root_cause_status"] == "IDENTIFIED" and "SET" in finding["root_cause"]


@pytest.mark.parametrize(("old", "new"), [("0 7 * * *", "@hourly"), ("0 7 * * *", None), (["a"], {"b": 1}), ("", "x"), (None, None), (True, "maybe"), ("5m", "a,b")])
def test_values_that_cannot_be_compared_prove_nothing(case: Any, old: Any, new: Any) -> None:
    files = crash("upstream file not found: partition 2027-01-04 is missing", change("SET", 18, "schedule.cron", old, new, "catalog"))
    package = case(**files, dependencies={"edges": [{"from": "catalog", "to": "pricing"}]})
    assert package["findings"][0]["root_cause_status"] != "IDENTIFIED"


def test_the_data_is_not_blamed_while_a_change_is_still_a_suspect(case: Any) -> None:
    finding = case(**setting("duplicate rows detected: 482 duplicate values for key id", "model.sql", "SELECT * FROM a JOIN b ON a.x = b.x AND a.y = b.y",
                             "SELECT * FROM a JOIN b ON a.x = b.x", kind="sql"))["findings"][0]
    assert finding["root_cause_status"] == "SUSPECTED" and "SET" in finding["root_cause"]


def test_a_new_value_that_the_error_names_is_evidence(case: Any) -> None:
    """The query is replaced in both cases. Only in one does the error name what the new text brought in."""

    def look(new: str) -> dict[str, Any]:
        return case(**setting("SQL compilation error: no such column: wt", "report.query", "SELECT id, weight_kg FROM shipments", new))["findings"][0]
    assert look("SELECT id, wt FROM shipments")["root_cause_status"] == "IDENTIFIED"
    assert look("SELECT id, weight_kg FROM shipments LIMIT 100")["root_cause_status"] != "IDENTIFIED"


@pytest.mark.parametrize(("message", "summary", "found"), [
    ("connection to partner timed out: network is unreachable", "Tightened egress firewall allow-list", False),
    ("connection to partner timed out: network is unreachable", "Renamed the firewall dashboard", False),
    (BAD_KEY, "Rotated partner API key", False), (BAD_KEY, "Add a chart of API key usage", False),
    (REFUSED, "Removed the writer role", False), (REFUSED, "Switched to another role", False), (REFUSED, "Revoke usage on bucket raw", True), (REFUSED, "Revoke usage on bucket archive", False), (REFUSED, "Document the role model", False)])
def test_a_change_without_values_counts_by_what_was_done(case: Any, message: str, summary: str, found: bool) -> None:
    finding = case(**crash(message, {**deploy("SET", 18, summary), "change_type": "config"}))["findings"][0]
    assert (finding["root_cause_status"] == "IDENTIFIED") is found, finding["root_cause"]


# -- W5: clocks of different sources may disagree ----------------------------------------------------
def cut_at(minute: float, message: str = "could not obtain connection from pool", **more: Any) -> dict[str, Any]:
    return {**crash(message, change("POOL-CUT", minute, "db.max_connections", 50, 10)), **more}


@pytest.mark.parametrize("late", [1 / 60, 0.5, 3])
def test_a_change_stamped_shortly_after_the_failure_is_not_ruled_out(case: Any, late: float) -> None:
    row = explanation(case(**cut_at(20 + late)), "POOL-CUT")
    assert row["status"] != "REJECTED" and "clock" in json.dumps(row).lower()


def test_an_error_that_quotes_the_new_value_shows_that_the_clocks_disagree(case: Any) -> None:
    """The failure reports pool_max=10. That value did not exist before the change, so the change cannot be the later one."""

    package = case(**cut_at(23, POOL))
    row = explanation(package, "POOL-CUT")
    assert row["status"] != "REJECTED" and "clock" in json.dumps(row).lower()


def test_an_uncertain_order_is_never_enough_for_a_claim(case: Any) -> None:
    finding = case(**cut_at(20.5))["findings"][0]
    assert finding["root_cause_status"] != "IDENTIFIED" and finding["recommendation"]["action"] is None


def test_a_success_that_another_clock_puts_after_the_change_does_not_clear_it_silently(case: Any) -> None:
    row = explanation(case(**cut_at(18, runs={"runs": runs([1, 18.2])})), "POOL-CUT")
    assert row["status"] != "REJECTED" or "clock" in json.dumps(row).lower()


def test_times_without_a_zone_are_reported(case: Any) -> None:
    """Read as UTC, a local time can move by hours. The reader has to know that this was assumed."""

    files = cut_at(18)
    for item in files["logs"]:
        item["timestamp"] = item["timestamp"].removesuffix("+00:00")
    package = case(**files)
    assert "time zone" in json.dumps([package["findings"][0]["knowledge"], package["missing_evidence"], package["sources"]]).lower()


def test_a_change_stamped_during_a_slowdown_by_another_source_stays_open(case: Any) -> None:
    values = [0.25] * 12 + [0.8] * 12
    package = case(metrics={"series": [{"name": "request_duration_seconds", "component": "pricing", "samples": [
        {"timestamp": at(i / 6), "value": v} for i, v in enumerate(values)]}]}, alert=alert("request_duration_seconds", 3.9),
        changes={"changes": [change("LATE", 2.6, "client.version", "1", "2", kind="deployment")]})
    row = explanation(package, "LATE")
    assert row["status"] == "UNRESOLVED" and "clock" in row["reason"] and package["findings"][0]["root_cause_status"] != "IDENTIFIED"


TIMING_ONLY = ["TypeError: unsupported operand", "too many open files", "out of memory", "No space left on device", "HTTP 429 too many requests",
               "permission denied", "request timed out after 30s", "could not obtain connection from pool", "HTTP 503 service unavailable"]


@pytest.mark.parametrize("minute", [18, 19.9, 20.5, 23], ids=["2 min before", "6 s before", "30 s after", "3 min after"])
@pytest.mark.parametrize("message", TIMING_ONLY)
def test_an_uncertain_order_and_nothing_else_is_never_a_cause(case: Any, message: str, minute: float) -> None:
    """The release is close in time by another clock. Nothing else connects it with the failure."""

    package = case(**crash(message, deploy("REL-9", minute, "Release 3.2: update dashboard colours")))
    finding = package["findings"][0]
    assert "REL-9" not in finding["root_cause"] or finding["root_cause_status"] == "SUSPECTED"
    assert finding["recommendation"]["kind"] != "PROPOSED_CHANGE" and finding["confidence"]["grade"] == "LOW"
    assert any(item["id"] == "changes.json#1" for item in package["evidence"])  # it is still there to see


@pytest.mark.parametrize("files", [
    crash("could not obtain connection from pool, waiters=12", change("CAUSE", 18, "db.max_connections", 50, 10)),
    crash("permission denied for bucket raw", {**change("CAUSE", 18, "iam.role", "writer", "none", kind="iam"), "resource": "raw"}),
    crash("IndexError: list index out of range at tariffs.py:88", {**deploy("CAUSE", 18, "Release 3.2"), "files": ["src/tariffs.py"]}),
    crash("TypeError in build_label: unsupported operand", deploy("CAUSE", 18, "Release 3.2: rewrite build_label"))], ids=["setting", "role", "file", "function"])
def test_an_uncertain_order_with_real_evidence_still_finds_the_cause_and_says_so(case: Any, files: dict[str, Any]) -> None:
    package = case(**files)
    finding = package["findings"][0]
    order = finding["cause_checks"][0]
    assert finding["root_cause_status"] == "IDENTIFIED" and "CAUSE" in finding["root_cause"]
    assert order["name"] == "order" and "clocks of two sources" in order["explanation"]
    assert next(row for row in finding["verification"]["checks"] if row["check"] == "the cause came first")["result"] == "WARN"
    assert any("proof of the order" in item for item in package["missing_evidence"])
    recorded = next(item["at"] for item in package["evidence"] if item["id"] == "changes.json#1")
    assert datetime.fromisoformat(recorded) == START + timedelta(minutes=18)  # the time as it was recorded


def test_one_clock_leaves_no_doubt_about_the_order(case: Any) -> None:
    one = {"sources": [{"locator": "logs.json", "emitter": "pricing"}, {"locator": "changes.json", "emitter": "pricing"}]}
    package = case(**cut_at(18, "could not obtain connection from pool, waiters=12", manifest=one))
    finding = package["findings"][0]
    assert finding["root_cause_status"] == "IDENTIFIED" and "two sources" not in finding["cause_checks"][0]["explanation"]
    assert next(row for row in finding["verification"]["checks"] if row["check"] == "the cause came first")["result"] == "PASS"
    assert not any("proof of the order" in item for item in package["missing_evidence"])


@pytest.mark.parametrize("message", ["could not obtain connection from pool", POOL])
def test_a_fitting_change_stamped_after_the_failure_stays_open_and_visible(case: Any, message: str) -> None:
    package = case(**cut_at(20.5, message))
    finding, row = package["findings"][0], explanation(package, "POOL-CUT")
    assert row["status"] == "UNRESOLVED" and "clocks" in row["reason"] and finding["root_cause_status"] != "IDENTIFIED"
    assert finding["recommendation"]["action"] is None and any("proof of the order" in item for item in package["missing_evidence"])


def test_a_close_order_is_marked_as_resting_on_two_clocks(case: Any) -> None:
    def order(message: str) -> dict[str, Any]:
        finding = case(**cut_at(18, message))["findings"][0]
        return next(row for row in finding["verification"]["checks"] if row["check"] == "the cause came first")
    assert order("could not obtain connection from pool")["result"] == "WARN"
    assert order(POOL)["result"] == "PASS"  # the failure shows the new value, which proves the order without a clock


def test_a_wrong_time_zone_is_pointed_out_when_the_failure_shows_the_new_value(case: Any) -> None:
    row = explanation(case(**cut_at(20 + 330, POOL)), "POOL-CUT")
    assert row["status"] == "REJECTED" and "time zones" in row["reason"]


def test_a_change_long_after_the_failure_is_still_ruled_out(case: Any) -> None:
    row = explanation(case(**cut_at(50)), "POOL-CUT")
    assert row["status"] == "REJECTED" and "after the first failure" in row["reason"]


def test_records_of_one_process_still_order_events_exactly(case: Any) -> None:
    """One recorder has one clock, so nothing is uncertain about its order."""

    row = explanation(case(**cut_at(20.5), manifest={"sources": [{"locator": "logs.json", "emitter": "pricing"}, {"locator": "changes.json", "emitter": "pricing"}]}), "POOL-CUT")
    assert row["status"] == "REJECTED"
