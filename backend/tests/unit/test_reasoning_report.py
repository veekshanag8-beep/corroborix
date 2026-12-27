"""What the package says about its own reasoning: signals, hypotheses, checks and two kinds of confidence."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

from corroborix.agent import investigate
from corroborix.approval import render_markdown
from corroborix.casework import CaseService
from corroborix.intake import open_bundle
from corroborix.reasoning.verify import verify
from corroborix.remediation import recommend

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "mvp_incident"
START = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)


def at(seconds: float) -> str:
    return (START + timedelta(seconds=seconds)).isoformat()


@pytest.fixture(scope="module")
def package(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    return CaseService(tmp_path_factory.mktemp("cases")).investigate_path(FIXTURE)


def investigated(tmp_path: Path, **files: Any) -> dict[str, Any]:
    folder = tmp_path / "in"
    folder.mkdir()
    for name, body in files.items():
        (folder / f"{name}.json").write_text(json.dumps(body), encoding="utf-8")
    return CaseService(tmp_path / "cases").investigate_path(folder)


def line(component: str, name: str, values: list[float]) -> dict[str, Any]:
    return {"name": name, "component": component, "samples": [{"timestamp": at(i * 10), "value": v} for i, v in enumerate(values)]}


def test_each_abnormal_signal_says_what_was_expected(package: dict[str, Any]) -> None:
    for item in package["anomalies"]:
        assert item["first_deviation"] and item["evidence"] and item["why"] and item["observed"] != item["baseline"] and item["threshold"]
    assert [item["earliest"] for item in package["anomalies"]].count(True) == 1
    assert {item["class"] for item in package["anomalies"]} == {"latency", "error rate", "resource use"}


def test_every_id_in_the_package_resolves(package: dict[str, Any]) -> None:
    known, used = {item["id"] for item in package["evidence"]}, set()

    def walk(value: Any, key: str = "") -> None:
        if isinstance(value, dict):
            for name, child in value.items():
                walk(child, name)
        elif isinstance(value, list):
            if key in ("evidence", "supporting_evidence", "contradicting_evidence") and all(isinstance(i, str) for i in value):
                used.update(value)
            for child in value:
                walk(child, key)
    walk({key: value for key, value in package.items() if key != "evidence"})
    assert used and used <= known


def test_alternatives_are_compared_with_evidence_for_and_against(package: dict[str, Any]) -> None:
    rows = package["findings"][0]["hypotheses"]
    assert rows[0]["status"] == "SELECTED" and rows[0]["supporting_evidence"] and len(rows) >= 2
    rejected = [row for row in rows if row["status"] == "REJECTED"]
    assert rejected and all(row["contradicting_evidence"] and row["reason"] for row in rejected)
    assert all(row["missing"] for row in rows if row["status"] == "UNRESOLVED" and not row["supporting_evidence"])


def test_facts_and_conclusions_are_kept_apart(package: dict[str, Any]) -> None:
    known = package["findings"][0]["knowledge"]
    assert all(row["evidence"] for row in known["observed_facts"]) and known["assumptions"] and known["unknowns"]
    assert not {row["statement"] for row in known["observed_facts"]} & {row["statement"] for row in known["inferences"]}


def test_sure_that_it_is_broken_but_not_why(tmp_path: Path) -> None:
    metrics = {"series": [line("api", "request_latency_ms", [100.0] * 12 + [900.0] * 6)]}
    second = {"series": [line("api", "http_error_rate", [0.01] * 12 + [0.4] * 6)]}
    found = investigated(tmp_path, metrics=metrics, telemetry=second,
                         alert={"alert": {"name": "request_latency_ms", "component": "api", "timestamp": at(175)}})
    assert found["detection_confidence"]["grade"] == "HIGH"
    assert found["findings"][0]["confidence"]["grade"] == "LOW" and found["findings"][0]["recommendation"]["kind"] == "READ_ONLY_CHECKS"


def test_no_confidence_is_claimed_without_an_incident(tmp_path: Path) -> None:
    found = investigated(tmp_path, alert={"alert": {"name": "odd", "component": "api", "timestamp": at(10)}}, notes=[{"message": "someone said it felt slow"}])
    assert found["verdict"] == "INSUFFICIENT_EVIDENCE" and found["detection_confidence"]["grade"] == "NONE"


def test_a_healthy_upstream_is_ruled_out_with_evidence(tmp_path: Path) -> None:
    def run(job: str, n: int, bad: bool) -> dict[str, Any]:
        return {"run_id": f"{job}{n}", "job": job, "started_at": at(n * 10), "ended_at": at(n * 10 + 2), "status": "FAILED" if bad else "SUCCESS",
                **({"error_message": "KeyError: 'zone'"} if bad else {})}
    found = investigated(tmp_path, runs={"runs": [run(job, n, job == "report" and n > 5) for n in range(10) for job in ("loader", "report")]},
                         dependencies={"edges": [{"from": "loader", "to": "report"}]})
    row = next(row for row in found["findings"][0]["hypotheses"] if row["component"] == "loader")
    assert row["status"] == "REJECTED" and row["contradicting_evidence"]


def test_a_claim_that_cites_nothing_real_blocks_the_recommendation() -> None:
    with open_bundle(FIXTURE) as evidence:
        run = investigate(evidence)
    finding = run.assessment.findings[0]
    good = verify(finding, run.assessment, run.observations, run.sources)
    assert good["result"] == "PASS" and recommend(finding, run.assessment, run.observations, {}, good)["kind"] == "PROPOSED_CHANGE"
    finding.chain[0].evidence.append("invented.json#1")
    bad = verify(finding, run.assessment, run.observations, run.sources)
    advice = recommend(finding, run.assessment, run.observations, {}, bad)
    assert bad["result"] == "FAIL" and advice["kind"] == "READ_ONLY_CHECKS" and "every citation exists" in advice["reason"]


def test_the_recommendation_covers_every_part_of_the_brief(package: dict[str, Any]) -> None:
    advice = package["findings"][0]["recommendation"]
    assert [area["area"] for area in advice["risk"]["areas"]] == ["service disruption", "data loss", "performance", "security", "dependency failures",
                                                                  "unintended side effects", "irreversibility"]
    assert all(area["reason"] and area["basis"] for area in advice["risk"]["areas"])
    assert all(row["evidence"] for row in advice["impact"]["observed"]["statements"]) and advice["impact"]["estimated"]["basis"]
    for row in advice["validation"]["after"]:
        assert row["now"] and row["pass_if"] and row["fail_if"] and row["evidence"]
    assert advice["validation"]["signals"] and advice["validation"]["watch_for"] and advice["validation"]["fail_rule"]
    back = advice["rollback"]
    assert back["known_good"]["value"] == "50" and back["limitations"] and back["when"] and back["steps"] and back["verify"]


def test_a_fix_cannot_pass_while_detection_would_still_call_it_abnormal(package: dict[str, Any]) -> None:
    limits = {f"{item['signal']} on {item['component']}": item["threshold"] for item in package["anomalies"]}
    checked = 0
    for row in package["findings"][0]["recommendation"]["validation"]["after"]:
        if row["measure"] in limits:
            assert float(row["pass_if"].split()[-1]) <= limits[row["measure"]] * 1.01
            checked += 1
    assert checked


def test_the_six_stages_end_at_the_approval_gate(package: dict[str, Any]) -> None:
    assert len(package["workflow"]) == 6 and not any(stage["uses_model"] for stage in package["workflow"])
    assert "A person decides" in package["workflow"][-1]["did"]
    text = render_markdown(package)
    for heading in ("Abnormal signals", "Explanations compared", "Not known", "What could go wrong", "Evidence check", "known-good"):
        assert heading in text
