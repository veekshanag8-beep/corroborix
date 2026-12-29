"""Three faults of the first version of the adaptive loop, each written as a failing test before it was fixed.

D1: an answer was accepted while records that disagree with it were still unread and the budget was not used.
D2: rival causes were searched before it was known whether anything had failed.
D3: one finding's view of a change replaced another finding's view of the same change.

All evidence is SIMULATED and none of it is taken from an evaluation set.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

import pytest
from adaptive_helpers import POOL_ERROR, look, noisy, pool_incident, reads
from test_scenarios import alert, at, change, runs

from corroborix.approval import build_package
from corroborix.approval.render import render_markdown

RIVAL = {"feeds", "refute", "contradict"}


def _failing_log(service: str = "pricing") -> dict[str, Any]:
    return {"logs": [{"timestamp": at(minute), "level": "ERROR", "service": service, "emitter": "zuul", "message": POOL_ERROR} for minute in (6, 7, 8, 9)]}


def _calm_alert() -> dict[str, Any]:
    return {"alert.json": alert("pricing", "run failures", 10), "runs.json": {"runs": runs("pricing", "SSSSSSSSSS")}}


def _numbered(count: int) -> dict[str, Any]:
    """Unrelated services whose files do not say whose they are."""

    files: dict[str, Any] = {}
    for number in range(count):
        files[f"logs/{number:03d}.json"] = {"logs": [{"timestamp": at(m), "level": "INFO", "service": f"other{number}", "message": "request completed ok"} for m in range(3)]}
        files[f"changes/{number:03d}.json"] = {"changes": [change(f"oth-{number}", f"other{number}", 4, "log.retention_days", 7, 14)]}
    return files


# -- D1 ----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("strangers", [5, 12])
def test_d1_a_false_alarm_is_not_accepted_while_a_failure_record_is_unread(tmp_path: Path, strangers: int) -> None:
    run = look(tmp_path, {**noisy(_calm_alert(), strangers), "zuul/logs.json": _failing_log()})
    assert "zuul/logs.json" in reads(run), f"stopped after {len(run.steps)} of 20 reads: {run.stop['code']}"
    assert run.assessment.triage != "FALSE_ALARM"


def test_d1_a_cause_is_not_accepted_while_contradicting_runs_are_unread(tmp_path: Path) -> None:
    run = look(tmp_path, {**noisy(pool_incident(), 5), "zuul/runs.json": {"runs": runs("pricing", "SSSSSSSSSS")}})
    primary = run.assessment.primary
    assert "zuul/runs.json" in reads(run), f"stopped after {len(run.steps)} of 20 reads: {run.stop['code']}"
    assert primary is None or primary.root_status != "IDENTIFIED"


def test_d1_a_true_false_alarm_is_still_one(tmp_path: Path) -> None:
    run = look(tmp_path, noisy(_calm_alert(), 12))
    assert run.assessment.triage == "FALSE_ALARM" and not run.unread


# -- D2 ----------------------------------------------------------------------------------------------------
def test_d2_no_rival_is_searched_before_an_incident_is_established(tmp_path: Path) -> None:
    run = look(tmp_path, {"alert.json": alert("pricing", "run failures", 10), **_numbered(40)})
    early = [step.source for step in run.steps if step.gap in RIVAL and "CONFIRMED" not in step.before and "pricing:" not in step.before]
    assert run.assessment.triage == "INSUFFICIENT_EVIDENCE" and len(run.steps) == 20
    assert not early, f"{len(early)} of 20 reads looked for a rival cause of an unconfirmed incident"


def test_d2_the_failure_question_is_not_set_aside_while_a_log_is_unread(tmp_path: Path) -> None:
    run = look(tmp_path, {"alert.json": alert("pricing", "run failures", 10), **_numbered(10), "logs/999.json": _failing_log(),
                          "changes/999.json": {"changes": [change("chg-7", "pricing", 5.5, "db.max_connections", 20, 3)]}})
    asked = Counter(step.gap for step in run.steps)
    assert run.assessment.triage == "CONFIRMED_INCIDENT", f"no failure found; reads per question: {dict(asked)}"
    confirmed = next(step.n for step in run.steps if step.source == "logs/999.json")
    assert all(step.gap not in RIVAL for step in run.steps[:confirmed])


# -- D3 ----------------------------------------------------------------------------------------------------
def _two_findings() -> dict[str, Any]:
    denied = "403 Forbidden: orders-db.reader role does not allow access"
    return {"alert.json": alert("pricing", "run failures", 10), "runs.json": {"runs": [*runs("pricing", "SSSSSSFFFF", POOL_ERROR), *runs("billing", "SSSSSSFFFF", denied)]},
            "changes.json": {"changes": [change("chg-7", "pricing", 5.5, "db.max_connections", 20, 3), change("chg-8", "billing", 5.5, "orders-db.reader", "granted", "revoked")]}}


def test_d3_each_finding_keeps_its_own_view_of_a_change(tmp_path: Path) -> None:
    run = look(tmp_path, _two_findings())
    package = build_package(run, case_id="case")
    assert len(package["findings"]) == 2
    kept = Counter((row["statement"], row["status"]) for row in run.ledger)
    for finding in package["findings"]:
        for row in finding["hypotheses"]:
            assert kept[row["statement"], row["status"]], f"{finding['component']} says {row['status']}, the ledger does not: {row['statement']}"


def test_d3_the_report_does_not_reject_what_a_finding_selected(tmp_path: Path) -> None:
    package = build_package(look(tmp_path, _two_findings()), case_id="case")
    second = next(row for row in package["findings"][1]["hypotheses"] if row["status"] in ("SELECTED", "LEADING", "UNRESOLVED") and "chg-" in row["statement"])
    change_id = "chg-8" if "chg-8" in second["statement"] else "chg-7"
    lines = [line for line in render_markdown(package, None).split("### How the explanations changed")[1].split("###")[0].splitlines() if change_id in line]
    assert any(second["status"].lower() in line.lower() for line in lines), lines


def test_d3_two_failures_of_one_component_stay_apart(tmp_path: Path) -> None:
    files = _two_findings()
    files["runs.json"] = {"runs": runs("pricing", "SSSSSSFFFF", POOL_ERROR)}
    files["logs.json"] = {"logs": [{"timestamp": at(m), "level": "ERROR", "service": "pricing", "message": "403 Forbidden: orders-db.reader role does not allow access"} for m in (6, 7, 8)]}
    files["changes.json"]["changes"][1]["component"] = "pricing"
    run = look(tmp_path, files)
    package = build_package(run, case_id="case")
    assert [finding["component"] for finding in package["findings"]] == ["pricing", "pricing"]
    kept = Counter((row["statement"], row["status"]) for row in run.ledger)
    assert all(kept[row["statement"], row["status"]] for finding in package["findings"] for row in finding["hypotheses"])
    assert len({row["id"] for row in run.ledger}) == len(run.ledger)


def test_d1_strangers_do_not_take_the_budget_from_an_unnamed_file(tmp_path: Path) -> None:
    """A side effect of reading strangers to the end: files whose name says nothing were no longer reached."""

    run = look(tmp_path, {**noisy(_calm_alert(), 40), "calendar.txt": "Planned maintenance window for pricing from 10:00 to 11:00\n"})
    assert "calendar.txt" in reads(run)


def test_d1_everything_about_the_alerted_component_is_read_whatever_its_name_suggests(tmp_path: Path) -> None:
    """``reports.json`` looks like a repository to the parser's name hints. It holds the runs of the component that raised the alert."""

    files = {"alert.json": alert("reports", "run failures", 12), "pricing.json": {"runs": runs("pricing", "SSSSSSFFFFFF", POOL_ERROR)},
             "reports.json": {"runs": runs("reports", "SSSSSSSSFFFF", "upstream pricing failed")}, "dependencies.json": {"edges": [{"from": "pricing", "to": "reports"}]},
             "changes.json": {"changes": [change("chg-7", "pricing", 5.5, "db.max_connections", 20, 3)]}}
    assert "reports.json" in reads(look(tmp_path, files))


def test_d2_rival_changes_wait_until_the_failure_is_found_elsewhere(tmp_path: Path) -> None:
    """Many change files that name nobody, and the only record of the failure in the folder of another service."""

    files = {name: body for name, body in _numbered(30).items() if name.startswith("changes/")}
    run = look(tmp_path, {"alert.json": alert("pricing", "run failures", 10), **files, "zuul/logs.json": _failing_log()})
    assert run.assessment.triage == "CONFIRMED_INCIDENT"
    assert reads(run)[1] == "zuul/logs.json"


def test_d2_the_question_whether_anything_failed_is_never_set_aside() -> None:
    from corroborix.agent.planner import Question
    from corroborix.agent.quality import Quality

    quality, failure, cause = Quality(), Question("failure", "Did it fail?", ("log",), "pricing"), Question("trigger", "What set it off?", ("change",), "pricing")
    for _ in range(10):
        quality.note(failure, False)
        quality.note(cause, False)
    assert not quality.aside(failure) and quality.aside(cause)


# -- one kind of evidence must not use up the budget -------------------------------------------------------
@pytest.mark.parametrize("own", ["runs.json", "quality.json"])
def test_calm_logs_do_not_keep_the_question_from_other_evidence(tmp_path: Path, own: str) -> None:
    body = {"runs": runs("pricing", "SSSSSSFFFF", POOL_ERROR)} if own == "runs.json" else {
        "results": [{"check": "row_count", "component": "pricing", "timestamp": at(minute), "status": "FAILED", "message": "expected 100 rows, found 0"} for minute in (7, 8, 9)]}
    run = look(tmp_path, {"alert.json": alert("pricing", "run failures", 10), **_numbered(40), own: body})
    assert run.assessment.triage == "CONFIRMED_INCIDENT"
    assert reads(run).index(own) <= 7  # the alert, then at most three logs and three of the kind after them


def test_the_order_of_evidence_is_unchanged_while_it_is_useful() -> None:
    from corroborix.agent.planner import Question
    from corroborix.agent.quality import Quality

    quality, asked = Quality(), Question("failure", "Did it fail?", ("log", "run", "quality"), "pricing")
    firsts = []
    for helped in (False, False, False, False, True, False):
        firsts.append(quality.turn(asked).kinds[0])
        quality.note(asked, helped)
    assert firsts == ["log", "log", "log", "run", "run", "log"]
    assert set(quality.turn(asked).kinds) == set(asked.kinds)
