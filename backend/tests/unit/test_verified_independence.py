"""HIGH needs two origins whose independence is verified, and a refused request is the caller's failure, in traces as in logs.

All evidence is SIMULATED.
"""

from __future__ import annotations

import importlib
import json
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from adaptive_helpers import POOL_ERROR, write
from test_scenarios import alert, at, change, runs

from corroborix.casework import CaseService
from corroborix.independence import IndependenceConfig, IndependenceDeclaration, classify_origins
from corroborix.intake import open_bundle
from corroborix.intake.model import Observation
from corroborix.reasoning.assess import _verified_pair, assess

reasoning = importlib.import_module("corroborix.reasoning.assess")  # the package exports a function of the same name
STATES = ("DEPENDENT", "UNKNOWN", "DECLARED_INDEPENDENT", "VERIFIED_INDEPENDENT")
FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "mvp_incident"


def _records(folder: Path) -> list[Observation]:
    with open_bundle(folder) as evidence:
        return [item for source in evidence.sources() for item in evidence.read(source.id)]


def _relate(monkeypatch: pytest.MonkeyPatch, state: Callable[[str, str], str]) -> None:
    """Relate different origins as told. One origin always stays dependent on itself."""

    def classify(left: Any, right: Any, config: IndependenceConfig) -> tuple[str, str]:
        return ("DEPENDENT", "same_source") if left.source_id == right.source_id else (state(left.source_id, right.source_id), "test")
    monkeypatch.setattr(reasoning, "classify_origins", classify)


# -- the rule ----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("state", STATES)
def test_only_verified_origins_reach_high(monkeypatch: pytest.MonkeyPatch, state: str) -> None:
    items = _records(FIXTURE)
    _relate(monkeypatch, lambda *_: state)
    primary = assess(items).primary
    assert primary and (primary.grade == "HIGH") is (state == "VERIFIED_INDEPENDENT")
    assert primary.unverified is (state in ("UNKNOWN", "DECLARED_INDEPENDENT"))


@pytest.mark.parametrize("state", STATES[:3])
def test_counting_every_record_as_a_witness_does_not_reach_high_either(monkeypatch: pytest.MonkeyPatch, state: str) -> None:
    items = _records(FIXTURE)
    _relate(monkeypatch, lambda *_: state)
    assert all(finding.grade != "HIGH" for finding in assess(items, independent=False).findings)


def test_a_real_declaration_by_an_operator_is_not_verification(monkeypatch: pytest.MonkeyPatch) -> None:
    items = _records(FIXTURE)
    origins = sorted({item.origin or item.source_id for item in items})
    declared = [IndependenceDeclaration(lineages=[a, b], reason="said so") for i, a in enumerate(origins) for b in origins[i + 1:]]
    config = IndependenceConfig(declared_independent=declared, declared_may_support_high=True)
    monkeypatch.setattr(reasoning, "IndependenceConfig", lambda: config)
    first, second = (reasoning._reference(next(item for item in items if (item.origin or item.source_id) == name)) for name in origins[:2])
    assert classify_origins(first, second, config)[0] == "DECLARED_INDEPENDENT"
    primary = assess(items).primary
    assert primary and primary.grade == "MEDIUM" and primary.unverified


def test_without_a_verifier_nothing_is_high() -> None:
    primary = assess(_records(FIXTURE)).primary
    assert primary and primary.root_status == "IDENTIFIED" and primary.score >= 0.85 and primary.grade == "MEDIUM" and primary.unverified


def _log(origin: str, text: str, number: int) -> Observation:
    return Observation(f"{origin}#{number}", "log", f"{origin}.json", None, "a", text, {}, False, origin)


def test_every_record_of_both_witnesses_must_be_verified(monkeypatch: pytest.MonkeyPatch) -> None:
    three = [_log("x", "1", 1), _log("y", "2", 2), _log("z", "3", 3)]
    _relate(monkeypatch, lambda a, b: "VERIFIED_INDEPENDENT" if {a, b} == {"x", "y"} else "UNKNOWN")
    assert _verified_pair(three) and not _verified_pair(three[1:]) and not _verified_pair(three[:1]) and not _verified_pair([])
    # y and z depend on each other, so they are one witness, and x is not verified against all of it.
    _relate(monkeypatch, lambda a, b: "VERIFIED_INDEPENDENT" if {a, b} == {"x", "y"} else "DEPENDENT" if {a, b} == {"y", "z"} else "UNKNOWN")
    assert not _verified_pair(three)


def test_an_unverified_second_record_of_the_change_does_not_tip_the_score(monkeypatch: pytest.MonkeyPatch) -> None:
    """The failure is only logged as warnings, so HIGH is reached only with the points for a second record of the change."""

    items = [item for item in _records(FIXTURE) if item.kind != "run" and "ERROR" not in str(item.data.get("level")) and item.kind != "metric"]
    warnings = [item for item in items if item.kind == "log" and item.data.get("level") == "WARN"]
    copy = [replace(item, id=f"{item.id}-b", source_id="b.log", origin="other", text=f"{item.text} (seen by the caller)") for item in warnings]
    metrics = [item for item in _records(FIXTURE) if item.kind == "metric"]
    monkeypatch.setattr(reasoning, "BAD_LEVEL", frozenset())
    monkeypatch.setattr(reasoning, "_series_hits", lambda *_: 0.0)
    _relate(monkeypatch, lambda *_: "VERIFIED_INDEPENDENT")
    evidence = [*items, *copy, *metrics]
    primary = assess(evidence).primary
    assert primary and primary.grade == "HIGH" and 0.85 <= primary.score < 0.95 and len(primary.origins["trigger"]) >= 2
    real = reasoning._verified_pair
    monkeypatch.setattr(reasoning, "_verified_pair", lambda found: real(found) and not any(item.kind == "change" for item in found))
    again = assess(evidence).primary
    assert again and again.grade == "MEDIUM" and again.unverified


# -- names of files ------------------------------------------------------------------------------------------
def _one_service() -> dict[str, Any]:
    """Everything here is recorded by one service, so there is one witness."""

    fail = [{"timestamp": at(minute), "level": "ERROR", "service": "pricing", "message": POOL_ERROR} for minute in (6, 7, 8)]
    use = [{"timestamp": at(step), "value": value} for step, value in enumerate((.7, .72, .7, .71, .7, .7, 1.0, 1.0, 1.0))]
    return {"logs": {"logs": fail}, "runs": {"runs": runs("pricing", "SSSSSSFF", POOL_ERROR)}, "changes": {"changes": [change("chg-1", "pricing", 5.5, "db.max_connections", 20, 3)]},
            "config": {"component": "pricing", "config": {"db.max_connections": 3}},
            "metrics": {"series": [{"name": "db_connection_pool_utilization", "component": "pricing", "samples": use}]}}


LAYOUTS = {"folder": "pricing/{kind}.json", "numbered": "{number:03d}.json", "kinds": "{kind}/{number}.json", "misleading": "client-{number}/x.json"}


@pytest.mark.parametrize("manifest", [True, False])
def test_file_names_or_a_lost_manifest_never_give_a_high_grade(tmp_path: Path, manifest: bool) -> None:
    """Without a manifest nothing says that the files come from one service. Each looks like an origin of its own."""

    grades = {}
    for layout, name in LAYOUTS.items():
        files = {name.format(kind=kind, number=number): value for number, (kind, value) in enumerate(_one_service().items())}
        if manifest:
            files["manifest.json"] = {"sources": [{"locator": locator, "emitter_id": "pricing"} for locator in files]}
        package = CaseService(tmp_path / f"work-{layout}").investigate_path(write(tmp_path / layout, {"alert.json": alert("pricing", "run failures", 10), **files}))
        finding = package["findings"][0]
        assert "chg-1" in finding["root_cause"] and finding["root_cause_status"] == "IDENTIFIED", layout
        grades[layout] = finding["confidence"]["grade"]
    assert set(grades.values()) == {"MEDIUM"}, grades


# -- whose failure is it ---------------------------------------------------------------------------------------
REFUSED = "service unavailable: the feed is not accepting requests"


def _span(number: int, service: str, parent: int | None, failed: bool, minute: float, error: str = REFUSED) -> dict[str, Any]:
    return {"trace_id": f"t{minute}", "span_id": f"s{number}", "parent_span_id": f"s{parent}" if parent is not None else None, "service": service, "operation": "GET /data",
            "start_time": at(minute), "duration_ms": 50, "status": "ERROR" if failed else "OK", **({"error": error} if failed else {})}


def _outage(spans: list[dict[str, Any]], edges: list[tuple[str, str]] | None = None) -> dict[str, Any]:
    down = "HTTP 503 from feed: service unavailable"
    return {"alert.json": alert("loader", "run failures", 10), "runs.json": {"runs": runs("loader", "SSSSSSFF", down)},
            "loader.json": {"logs": [{"timestamp": at(m), "level": "ERROR", "service": "loader", "message": f"call to feed failed: {down}"} for m in (6, 7)]},
            "changes.json": {"changes": [change("chg-1", "feed", 5.5, "feed.enabled", True, False)]},
            "edges.json": {"edges": [{"from": a, "to": b} for a, b in edges or [("feed", "loader")]]}, "traces.json": {"spans": spans}}


def test_a_span_that_refused_a_request_does_not_hide_the_cause(tmp_path: Path) -> None:
    good = [_span(n, "feed", 100 + n, False, n) for n in range(5)]
    refused = [_span(n, "feed", 100 + n, True, 6 + n / 100) for n in range(10, 16)]
    without = assess(_records(write(tmp_path / "a", _outage(good)))).primary
    primary = assess(_records(write(tmp_path / "b", _outage(good + refused)))).primary
    for found in (without, primary):
        assert found and found.component == "loader" and found.root_status == "IDENTIFIED" and "chg-1" in found.root_cause


def test_a_service_whose_own_call_failed_keeps_its_failure(tmp_path: Path) -> None:
    """The middle service passed on what it received. It is not the one that refused."""

    spans = [_span(1, "loader", None, True, 6), _span(2, "gateway", 1, True, 6), _span(3, "feed", 2, True, 6)]
    failed = [item for item in _records(write(tmp_path, _outage(spans, [("feed", "gateway"), ("gateway", "loader")]))) if item.kind == "trace"]
    answered = {item.component: reasoning._answered(item, failed, {"dependency_outage"}) for item in failed}
    assert answered == {"loader": False, "gateway": False, "feed": True}


def test_other_failures_in_a_span_stay_with_their_service(tmp_path: Path) -> None:
    spans = [_span(1, "loader", None, True, 6), _span(2, "feed", 1, True, 6, "OutOfMemoryError: Java heap space")]
    failed = [item for item in _records(write(tmp_path, _outage(spans))) if item.kind == "trace"]
    assert not any(reasoning._answered(item, failed, {"out_of_memory"}) for item in failed)


def test_a_refusal_with_two_callers_is_not_given_to_either(tmp_path: Path) -> None:
    files = _outage([_span(1, "feed", 90, True, 6), _span(2, "feed", 91, True, 7)], [("feed", "loader"), ("feed", "importer")])
    files["importer.json"] = {"logs": [{"timestamp": at(7), "level": "ERROR", "service": "importer", "message": "call to feed failed: HTTP 503 from feed: service unavailable"}]}
    result = assess(_records(write(tmp_path, files)))
    spans = {item.id for item in _records(tmp_path) if item.kind == "trace"}
    owners = {finding.component for finding in result.findings for hit in (finding.candidate.hits if finding.candidate else []) if hit.id in spans}
    assert owners <= {"feed"}


def test_the_package_explains_a_grade_that_was_held(tmp_path: Path) -> None:
    package = CaseService(tmp_path).investigate_path(FIXTURE)
    assert '"HIGH"' not in json.dumps([finding["confidence"] for finding in package["findings"]])
    assert [text for text in package["investigation"]["known_limitations"] if text.startswith("Held at MEDIUM")]
