"""Where in a call tree is the time really spent, and what does a trace not say?"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

from corroborix.casework import CaseService
from corroborix.intake.parse import parse_source
from corroborix.reasoning.facts import is_failure
from corroborix.reasoning.traces import TraceStudy, study

START = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)


def stamp(seconds: float) -> str:
    return (START + timedelta(seconds=seconds)).isoformat()


def span(trace: str, key: str, parent: str, service: str, name: str, at: float, ms: float, **more: Any) -> dict[str, Any]:
    return {"trace_id": trace, "span_id": key, "parent_span_id": parent, "service": service, "operation": name,
            "start_time": stamp(at), "duration_ms": ms, "status": "OK", **more}


def request(number: int, database_ms: float) -> list[dict[str, Any]]:
    at, trace = number * 10.0, f"t{number}"
    return [span(trace, f"w{number}", "", "web", "GET /invoice", at, database_ms + 40),
            span(trace, f"a{number}", f"w{number}", "pricing", "POST /price", at + 0.01, database_ms + 20),
            span(trace, f"d{number}", f"a{number}", "rates-db", "SELECT rates", at + 0.02, database_ms)]


def read(spans: list[dict[str, Any]]) -> TraceStudy:
    return study(parse_source("traces.json", "traces.json", json.dumps({"spans": spans})).items)


SLOWING = [item for n in range(20) for item in request(n, 100 if n < 12 else 900)]


def test_only_the_service_that_spends_the_time_is_abnormal() -> None:
    result = read(SLOWING)
    assert {(line.component, line.abnormal) for line in result.series} == {("web", False), ("pricing", False), ("rates-db", True)}
    assert set(result.edges) == {("pricing", "web"), ("rates-db", "pricing")}
    assert [step["service"] for step in result.to_dict()["critical_path"]] == ["web", "pricing", "rates-db"]


def test_parallel_children_are_not_added_up() -> None:
    spans = [span("t", "p", "", "api", "work", 0, 100), *[span("t", f"c{n}", "p", "db", "SELECT x", 0.01, 60) for n in range(5)]]
    own = {item.id: item.own_ms for item in read(spans).spans}
    assert own["p"] == pytest.approx(40, abs=0.01)


def test_a_caller_with_a_wrong_clock_does_not_change_the_own_time() -> None:
    spans = [span("t", "p", "", "api", "work", 0, 100), span("t", "c", "p", "db", "SELECT x", 7, 60)]
    assert {item.id: item.own_ms for item in read(spans).spans}["p"] == pytest.approx(40, abs=0.01)


def test_a_database_that_sends_no_spans_is_still_found() -> None:
    spans = [span(f"t{n}", f"s{n}", "", "pricing", "SELECT rates", n * 10, 100 if n < 12 else 900, peer_service="rates-db") for n in range(20)]
    result = read(spans)
    assert [(line.component, line.abnormal) for line in result.series] == [("rates-db", True)]
    assert set(result.edges) == {("rates-db", "pricing")}


def test_an_error_is_placed_where_it_began() -> None:
    spans = [span("t", "w", "", "web", "GET /", 0, 50, status="ERROR"), span("t", "a", "w", "pricing", "price", 0, 40, status="ERROR"),
             span("t", "d", "a", "rates-db", "SELECT", 0, 30, status="ERROR", error_message="disk full"), span("t", "c", "a", "cache", "GET", 0, 1)]
    assert [item["service"] for item in read(spans).to_dict()["errors_began_in"]] == ["rates-db"]


def test_missing_and_malformed_spans_are_reported_not_guessed() -> None:
    spans = [span("t", "a", "gone", "api", "x", 0, 10), span("t", "a", "gone", "api", "x", 0, 10), span("t", "b", "c", "api", "x", 0, 10),
             span("t", "c", "b", "db", "x", 0, 10), span("t", "e", "", "api", "x", 0, -5), {"trace_id": "t", "service": "api", "duration_ms": 4}]
    result = read(spans)
    text = " ".join(item["statement"] for item in result.problems)
    for part in ("not retrieved", "recorded twice", "own ancestor", "end before they start", "no span ID"):
        assert part in text
    assert not result.edges


def otlp(spans: list[dict[str, Any]]) -> dict[str, Any]:
    def nanos(text: str, ms: float = 0) -> str:
        return str(int(datetime.fromisoformat(text).timestamp() * 1000 + ms) * 1_000_000)
    groups = []
    for name in dict.fromkeys(item["service"] for item in spans):
        groups.append({"resource": {"attributes": [{"key": "service.name", "value": {"stringValue": name}}]}, "scopeSpans": [{"spans": [
            {"traceId": s["trace_id"], "spanId": s["span_id"], "parentSpanId": s["parent_span_id"], "name": s["operation"], "kind": 2,
             "startTimeUnixNano": nanos(s["start_time"]), "endTimeUnixNano": nanos(s["start_time"], s["duration_ms"]), "status": {}}
            for s in spans if s["service"] == name]}]})
    return {"resourceSpans": groups}


@pytest.mark.parametrize("form", [lambda s: {"spans": s}, otlp], ids=["flat", "opentelemetry"])
def test_a_slow_page_is_traced_to_the_database_behind_it(tmp_path: Path, form: Any) -> None:
    (tmp_path / "in").mkdir()
    (tmp_path / "in" / "traces.json").write_text(json.dumps(form(SLOWING)), encoding="utf-8")
    (tmp_path / "in" / "alert.json").write_text(json.dumps(
        {"alert": {"name": "slow invoices", "component": "web", "timestamp": stamp(200), "severity": "high"}}), encoding="utf-8")
    (tmp_path / "in" / "changes.json").write_text(json.dumps({"changes": [
        {"change_id": "chg-9", "component": "rates-db", "timestamp": stamp(115), "change_type": "config", "parameter": "rates.index_enabled",
         "old_value": True, "new_value": False},
        {"change_id": "chg-8", "component": "web", "timestamp": stamp(114), "change_type": "config", "parameter": "theme", "old_value": "a",
         "new_value": "b"}]}), encoding="utf-8")
    package = CaseService(tmp_path / "cases").investigate_path(tmp_path / "in")
    finding = package["findings"][0]
    assert finding["component"] == "rates-db" and finding["root_cause_status"] == "IDENTIFIED", finding["root_cause"]
    assert "chg-9" in finding["root_cause"]
    assert {edge["from"] for edge in package["dependency_graph"]} == {"rates-db", "pricing"}


@pytest.mark.parametrize("kind, code, failed", [("SERVER", 429, False), (2, 404, False), ("CLIENT", 429, True), ("SERVER", 503, True)])
def test_a_server_that_refuses_a_request_has_not_failed(kind: Any, code: int, failed: bool) -> None:
    item = parse_source("t.json", "traces.json", json.dumps({"spans": [span("t", "a", "", "partner", "GET /data", 0, 5, kind=kind, http_status=code, status="ERROR")]})).items[0]
    assert is_failure(item) is failed


def test_a_noisy_span_does_not_backdate_what_a_metric_measured(tmp_path: Path) -> None:
    (tmp_path / "in").mkdir()
    spans = [span(f"t{n}", f"s{n}", "", "loader", "run", n * 10, 100 if n < 10 else 180 if n < 13 else 900) for n in range(20)]
    metric = {"name": "run_duration_ms", "component": "loader", "samples": [{"timestamp": stamp(n * 10 + 1), "value": 100 if n < 13 else 900} for n in range(20)]}
    files = {"traces": {"spans": spans}, "metrics": {"series": [metric]}, "alert": {"alert": {"name": "run_duration_ms", "component": "loader", "timestamp": stamp(200)}},
             "changes": {"changes": [{"change_id": "chg-3", "component": "loader", "timestamp": stamp(125), "change_type": "config", "parameter": "client.parallel_requests", "old_value": 8, "new_value": 1}]}}
    for name, body in files.items():
        (tmp_path / "in" / f"{name}.json").write_text(json.dumps(body), encoding="utf-8")
    finding = CaseService(tmp_path / "cases").investigate_path(tmp_path / "in")["findings"][0]
    assert "chg-3" in finding["root_cause"] and finding["root_cause_status"] in ("SUSPECTED", "IDENTIFIED"), finding["ruled_out"]


@pytest.mark.parametrize("call_ms, blamed", [(700, "rates-db"), (170, "pricing")])
def test_a_dependency_is_blamed_only_if_its_delay_is_large_enough(tmp_path: Path, call_ms: float, blamed: str) -> None:
    (tmp_path / "in").mkdir()
    spans = [span(f"t{n}", f"s{n}", "", "pricing", "SELECT rates", n * 10, 100 if n < 12 else call_ms, peer_service="rates-db") for n in range(20)]
    metric = {"name": "run_duration_ms", "component": "pricing", "samples": [{"timestamp": stamp(n * 10 + 1), "value": 120 if n < 12 else 720} for n in range(20)]}
    for name, body in {"traces": {"spans": spans}, "metrics": {"series": [metric]},
                       "alert": {"alert": {"name": "run_duration_ms", "component": "pricing", "timestamp": stamp(200)}}}.items():
        (tmp_path / "in" / f"{name}.json").write_text(json.dumps(body), encoding="utf-8")
    assert CaseService(tmp_path / "cases").investigate_path(tmp_path / "in")["findings"][0]["component"] == blamed


def test_a_callers_own_work_is_not_an_effect_of_a_slow_dependency(tmp_path: Path) -> None:
    (tmp_path / "in").mkdir()
    spans = []
    for n in range(20):
        slow = n >= 12
        spans += [span(f"t{n}", f"a{n}", "", "pricing", "run", n * 10, 720 if slow else 120),
                  span(f"t{n}", f"b{n}", f"a{n}", "pricing", "SELECT rates", n * 10, 700 if slow else 100, peer_service="rates-db"),
                  span(f"u{n}", f"c{n}", "", "report", "run", n * 10, 20 if slow else 4)]
    metric = {"name": "run_duration_ms", "component": "pricing", "samples": [{"timestamp": stamp(n * 10 + 1), "value": 120 if n < 12 else 720} for n in range(20)]}
    for name, body in {"traces": {"spans": spans}, "metrics": {"series": [metric]}, "dependencies": {"dependencies": [{"from": "pricing", "to": "report"}]},
                       "alert": {"alert": {"name": "run_duration_ms", "component": "pricing", "timestamp": stamp(200)}}}.items():
        (tmp_path / "in" / f"{name}.json").write_text(json.dumps(body), encoding="utf-8")
    finding = CaseService(tmp_path / "cases").investigate_path(tmp_path / "in")["findings"][0]
    impact = finding["recommendation"]["impact"]
    assert finding["component"] == "rates-db" and [item["component"] for item in impact["failing_downstream"]] == ["pricing"]
    assert [item["component"] for item in impact["at_risk_downstream"]] == ["report"]


def test_a_hiccup_does_not_outweigh_the_slow_database(tmp_path: Path) -> None:
    (tmp_path / "in").mkdir()
    spans = []
    for n in range(20):
        slow = n >= 12
        spans += [span(f"t{n}", f"b{n}", "", "pricing", "SELECT rates", n * 10, 300 if slow else 100, peer_service="rates-db"),
                  span(f"u{n}", f"c{n}", "", "transform", "run", n * 10, 900 if n == 19 else 8)]
    metric = {"name": "run_duration_ms", "component": "pricing",
              "samples": [{"timestamp": stamp(n * 10 + 1), "value": 120 if n < 12 else 1500 if n == 19 else 320} for n in range(20)]}
    for name, body in {"traces": {"spans": spans}, "metrics": {"series": [metric]}, "dependencies": {"dependencies": [{"from": "transform", "to": "pricing"}]},
                       "alert": {"alert": {"name": "run_duration_ms", "component": "pricing", "timestamp": stamp(200)}}}.items():
        (tmp_path / "in" / f"{name}.json").write_text(json.dumps(body), encoding="utf-8")
    assert CaseService(tmp_path / "cases").investigate_path(tmp_path / "in")["findings"][0]["component"] == "rates-db"


def test_a_gradual_slowdown_is_traced_as_soon_as_the_caller_shows_it(tmp_path: Path) -> None:
    (tmp_path / "in").mkdir()
    query = [250] * 14 + [340, 372, 385, 400]  # only the last two are above its own limit of 375
    spans = [span(f"t{n}", f"b{n}", "", "pricing", "SELECT rates", n * 10, ms, peer_service="rates-db") for n, ms in enumerate(query)]
    metric = {"name": "run_duration_seconds", "component": "pricing",
              "samples": [{"timestamp": stamp(n * 10 + 1), "value": (ms + (16 if n < 14 else 60)) / 1000} for n, ms in enumerate(query)]}
    decoy = {"change_id": "chg-9", "component": "pricing", "timestamp": stamp(135), "change_type": "config", "parameter": "log.retention_days", "old_value": 14, "new_value": 30}
    for name, body in {"traces": {"spans": spans}, "metrics": {"series": [metric]}, "changes": {"changes": [decoy]},
                       "alert": {"alert": {"name": "run_duration_seconds", "component": "pricing", "timestamp": stamp(180)}}}.items():
        (tmp_path / "in" / f"{name}.json").write_text(json.dumps(body), encoding="utf-8")
    finding = CaseService(tmp_path / "cases").investigate_path(tmp_path / "in")["findings"][0]
    assert finding["component"] == "rates-db" and "chg-9" not in finding["root_cause"]


def test_a_call_whose_span_has_not_arrived_is_not_the_callers_own_work() -> None:
    spans = []
    for n in range(20):
        spans.append(span(f"t{n}", f"a{n}", "", "transform", "run", n * 10, 210))
        if n < 16:  # the last four spans of ingest are late
            spans.append(span(f"t{n}", f"b{n}", f"a{n}", "ingest", "GET /output", n * 10, 200))
    items = parse_source("t.json", "traces.json", json.dumps({"spans": spans})).items
    own = next(line for line in study(items).series if line.component == "transform")
    assert not own.abnormal and max(own.values) < 20 and len(own.points) == 16
