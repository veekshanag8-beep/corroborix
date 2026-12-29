"""The shared contract of Phase 4 holds for packages of every kind. All evidence is SIMULATED."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
from pydantic import TypeAdapter, ValidationError
from test_phase3_final import DROP, _back, _noisy, change, files, write

from corroborix.agent import investigate
from corroborix.approval import build_package
from corroborix.casework import CaseService
from corroborix.intake import open_bundle
from corroborix.schemas import package as contract

ROOT = Path(__file__).resolve().parents[3]
QUIET = {"alert.json": {"alert": {"name": "errors", "component": "pricing", "timestamp": "2027-03-04T09:00:00Z", "severity": "high"}}}
CASES: dict[str, dict[str, Any]] = {
    "a cause": files([DROP]), "a suspicion": files([DROP, change("REL-9", 57, "Rolled back REL-1")]), "no cause": files([]), "too little": QUIET,
    "broken, empty and missing sources": {**files([DROP]), "metrics.json": "{\"series\": [", "changes-2.json": "", "manifest.json": {"sources": ["changes.json", "runs.json", "edges.json", "alert.json", "traces.json"]}},
}


def _package(tmp_path: Path, content: dict[str, Any]) -> dict[str, Any]:
    return CaseService(tmp_path / "w").investigate_path(write(tmp_path / "in", content))


def _holds(package: dict[str, Any]) -> None:
    contract.check(package)
    run = package["investigation"]
    actions, reads = run["actions"], [row for row in run["actions"] if row["tool_call"]]
    assert [row["id"] for row in actions] == [f"A{n:03d}" for n in range(1, len(actions) + 1)]
    assert [(row["step"], row["refs"]) for row in reads] == [(step["id"], [step["source"]]) for step in run["steps"]] and len(reads) == run["reads_used"] == run["tool_calls"]
    assert all((row["status"] == "FAILED") is (step["outcome"] in ("UNUSABLE", "FAILED", "REJECTED")) for row, step in zip(reads, run["steps"]))
    assert not any(row["model_call"] for row in actions) and run["model_usage"]["calls"] == 0
    assert sum(row["action"] == "STOP" for row in actions) == 1 and sum(row["action"] == "RECOMMEND" for row in actions) == len(package["findings"])
    known = {item["id"] for item in package["evidence"]}
    assert all(key in known for finding in package["findings"] for link in finding["causal_chain"] for key in link["evidence"])
    assert all(finding["confidence"]["grade"] != "HIGH" and finding["recommendation"]["executed"] is False for finding in package["findings"])


@pytest.mark.parametrize("name", CASES)
def test_every_kind_of_package_keeps_the_contract(tmp_path: Path, name: str) -> None:
    _holds(_package(tmp_path, CASES[name]))


def test_the_recorded_incident_keeps_it(tmp_path: Path) -> None:
    _holds(CaseService(tmp_path).investigate_path(ROOT / "backend" / "fixtures" / "mvp_incident"))


def test_a_source_that_gave_nothing_is_still_there(tmp_path: Path) -> None:
    package = _package(tmp_path, CASES["broken, empty and missing sources"])
    status = {item["source_id"]: item["status"] for item in package["sources"]}
    assert (status["metrics.json"], status["changes-2.json"], status["traces.json"]) == ("unreadable", "empty", "missing")
    failed = [row for row in package["investigation"]["actions"] if row["status"] == "FAILED"]
    assert [row["refs"] for row in failed] == [["metrics.json"]] and "not valid JSON" in failed[0]["detail"]


def test_a_case_that_is_sent_back_keeps_it_until_the_reads_are_used(tmp_path: Path) -> None:
    service = CaseService(tmp_path / "w")
    first = service.investigate_path(_noisy(tmp_path / "in"))
    after = _back(service, first)
    contract.check_decision(after)
    _holds(after["next_package"])
    last = _back(service, after["next_package"])
    contract.check_decision(last)
    assert last["next_package"] is None and "25 reads" in last["next_error"]


def test_the_log_is_the_same_each_time_and_a_package_does_not_change_it(tmp_path: Path) -> None:
    folder = write(tmp_path, files([DROP]))
    runs = []
    for _ in range(2):
        with open_bundle(folder) as evidence:
            runs.append(investigate(evidence))
    before = runs[0].actions.to_list()
    assert before == runs[1].actions.to_list() == [*before]
    assert build_package(runs[0], case_id="c")["investigation"]["actions"] == build_package(runs[0], case_id="c")["investigation"]["actions"]
    assert runs[0].actions.to_list() == before


def test_a_package_that_breaks_it_is_refused(tmp_path: Path) -> None:
    package = _package(tmp_path, CASES["a cause"])
    for broken in ({**package, "verdict": "FIXED"}, {**package, "revision": "1"}, {key: value for key, value in package.items() if key != "sources"},
                   {**package, "findings": [{**package["findings"][0], "recommendation": {**package["findings"][0]["recommendation"], "executed": True}}]}):
        with pytest.raises(ValidationError):
            contract.check(broken)


def test_the_examples_in_the_document_have_the_stated_types() -> None:
    text = (ROOT / "docs" / "PHASE_4_CONTRACT.md").read_text(encoding="utf-8")
    examples = re.findall(r"<!-- example: (\w+) -->\n```json\n(.*?)\n```", text, re.S)
    assert len(examples) == 10
    for name, body in examples:
        TypeAdapter(getattr(contract, name)).validate_python(json.loads(body), strict=True)
