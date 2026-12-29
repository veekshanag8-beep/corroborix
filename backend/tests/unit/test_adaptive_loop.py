"""Does the investigation adapt to what it finds, and does it stop for a stated reason?

Written before the changes it tests. All evidence is SIMULATED and none of it is taken from an evaluation set.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import pytest

from corroborix.agent import investigate
from corroborix.casework import CaseService
from corroborix.intake import open_bundle

from adaptive_helpers import POOL_ERROR, Wrapped, look, noisy, passed_on, pool_incident, reads, write
from test_scenarios import alert, at, change, metric, runs

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "mvp_incident"


def _codes(run: Any) -> str:
    return run.stop["code"]


# -- A to D: hypotheses change as evidence arrives ---------------------------------------------
def test_the_cause_takes_several_reads_that_follow_from_each_other(tmp_path: Path) -> None:
    run = look(tmp_path, passed_on())
    primary = run.assessment.primary
    assert primary and primary.component == "pricing" and primary.root_status == "IDENTIFIED"
    seen = reads(run)
    assert seen.index("web/dependencies.json") < seen.index("pricing/runs.json") < seen.index("pricing/changes.json")
    assert sum(step.changed for step in run.steps) >= 3


def _two_witnesses() -> dict[str, Any]:
    files = pool_incident()
    files["logs.json"] = {"logs": [{"timestamp": at(minute), "level": "ERROR", "service": "pricing", "emitter": "pool-proxy", "message": POOL_ERROR} for minute in (6, 7, 8)]}
    return files


def test_new_evidence_strengthens_a_hypothesis(tmp_path: Path) -> None:
    run = look(tmp_path, _two_witnesses())
    entry = next(item for item in run.ledger if "chg-7" in item["statement"])
    assert [item["status"] for item in entry["history"]] == ["LESS_LIKELY", "SELECTED"]
    step = run.steps[entry["history"][-1]["step"] - 1]
    assert step.evidence and step.hypotheses_before[entry["id"]] == "LESS_LIKELY" and step.hypotheses_after[entry["id"]] == "SELECTED"
    assert "[LOW" in step.before and "[MEDIUM" in step.after


def test_contradicting_evidence_weakens_a_hypothesis_during_the_run(tmp_path: Path) -> None:
    files = pool_incident()
    files["config.json"] = {"component": "pricing", "timestamp": at(9), "settings": {"db.max_connections": 20}}
    run = look(tmp_path, files)
    entry = next(item for item in run.ledger if "chg-7" in item["statement"])
    assert [item["status"] for item in entry["history"]] == ["SELECTED", "WITHDRAWN"]
    step = next(step for step in run.steps if step.source == "config.json")
    assert step.changed and entry["history"][-1]["step"] == step.n
    assert run.assessment.triage != "CONFIRMED_INCIDENT"  # one witness, and the live configuration disagrees


def test_a_leading_explanation_is_replaced_and_kept_on_record(tmp_path: Path) -> None:
    run = look(tmp_path, passed_on())
    leaders = [item["component"] for item in run.leaders]
    assert leaders[0] == "web" and leaders[-1] == "pricing"
    assert any("leading explanation changed" in step.effect for step in run.steps)


def test_a_rejected_hypothesis_stays_in_the_ledger(tmp_path: Path) -> None:
    files = pool_incident()
    files["changes.json"]["changes"].append(change("chg-9", "pricing", 9.5, "db.max_connections", 3, 2))
    run = look(tmp_path, files)
    late = next(item for item in run.ledger if "chg-9" in item["statement"])
    assert late["status"] in ("REJECTED", "LESS_LIKELY") and late["history"][0]["step"] >= 1


def test_an_open_hypothesis_leads_to_a_question(tmp_path: Path) -> None:
    """Before, an explanation could stay unresolved, say what it lacked, and never cause a read."""

    run = look(tmp_path, _two_witnesses())
    asked = [step for step in run.steps if step.gap == "hypothesis"]
    assert asked and asked[0].hypothesis in {item["statement"] for item in run.ledger}


# -- E, F, G: what is read, and what is not ----------------------------------------------------------
def test_the_next_read_depends_on_what_was_found(tmp_path: Path) -> None:
    """The same sources, with one different answer, lead to a different next read."""

    failing, slow = passed_on(), passed_on()
    slow["web/runs.json"] = {"runs": runs("web", "SSSSSSSFFFF", POOL_ERROR)}
    first, second = reads(look(tmp_path / "a", failing)), reads(look(tmp_path / "b", slow))
    split = next(i for i, (a, b) in enumerate(zip(first, second)) if a != b)
    assert first[:split] == second[:split] and "web/runs.json" in first[:split]


def test_a_copy_is_not_read_again(tmp_path: Path) -> None:
    folder = tmp_path / "case"
    shutil.copytree(FIXTURE, folder)
    for number in range(6):
        shutil.copy(folder / "metrics.json", folder / f"copy{number}-metrics.json")
    with open_bundle(FIXTURE) as evidence:
        plain = investigate(evidence)
    with open_bundle(folder) as evidence:
        store = Wrapped(evidence)
        run = investigate(store)
    assert len([name for name in store.calls if "metrics" in name]) == 1
    assert len(run.duplicates) == 6 and all(item["same_as"] for item in run.duplicates)
    assert run.assessment.primary and plain.assessment.primary
    assert (run.assessment.primary.grade, run.assessment.primary.score) == (plain.assessment.primary.grade, plain.assessment.primary.score)


def test_equal_files_of_two_services_are_not_copies(tmp_path: Path) -> None:
    text = f"{at(8)} ERROR request failed\n"
    files = {"alert.json": alert("pricing", "errors", 10), "pricing.log": text, "billing.log": text}
    run = look(tmp_path, files)
    assert {"pricing.log", "billing.log"} <= set(reads(run)) and not run.duplicates


def test_sections_of_one_file_are_not_copies(tmp_path: Path) -> None:
    files = pool_incident()
    run = look(tmp_path, {"case.json": {"alert": files["alert.json"]["alert"], "runs": files["runs.json"]["runs"], "changes": files["changes.json"]["changes"]}})
    assert len(run.steps) == 3 and not run.duplicates


@pytest.mark.parametrize("fault", [TimeoutError("db.internal secret-host"), RuntimeError("x"), OSError("x")], ids=["timeout", "error", "os error"])
def test_a_source_that_fails_does_not_end_the_investigation(tmp_path: Path, fault: Exception) -> None:
    def act(name: str) -> None:
        if name == "runs.json":
            raise fault
    with open_bundle(write(tmp_path, pool_incident())) as evidence:
        store = Wrapped(evidence, act)
        run = investigate(store)
    assert store.calls.count("runs.json") == 1
    step = next(step for step in run.steps if step.source == "runs.json")
    assert step.outcome == "FAILED" and not step.evidence and "secret-host" not in str(step.to_dict())
    assert next(item for item in run.sources if item.id == "runs.json").status == "unreadable"
    assert run.assessment.triage != "CONFIRMED_INCIDENT"


def test_a_source_that_stays_unread_is_asked_once(tmp_path: Path) -> None:
    with open_bundle(write(tmp_path, pool_incident())) as evidence:
        store = Wrapped(evidence, lambda name: [] if name == "runs.json" else None)
        run = investigate(store)
    assert store.calls.count("runs.json") == 1 and len(run.steps) == 3


def test_records_that_claim_another_source_are_not_used(tmp_path: Path) -> None:
    with open_bundle(write(tmp_path, pool_incident())) as evidence:
        stolen = evidence.read("runs.json")
        evidence._sources["runs.json"].status = "unread"
        run = investigate(Wrapped(evidence, lambda name: stolen if name == "changes.json" else None))
    step = next(step for step in run.steps if step.source == "changes.json")
    assert step.outcome == "REJECTED" and not step.evidence


# -- the budget goes to what matters ------------------------------------------------------------------
@pytest.mark.parametrize("count", [30, 60])
def test_many_unrelated_services_do_not_crowd_out_the_incident(tmp_path: Path, count: int) -> None:
    folder = tmp_path / "case"
    shutil.copytree(FIXTURE, folder)
    with open_bundle(FIXTURE) as evidence:
        plain = investigate(evidence).assessment.primary
    write(folder, noisy({}, count))
    with open_bundle(folder) as evidence:
        run = investigate(evidence)
    assert {"logs/events.log", "config/app.yaml", "metrics.json", "changes.json"} <= set(reads(run))
    assert plain and run.assessment.primary and run.assessment.primary.key == plain.key and run.assessment.primary.score == plain.score


def test_changes_upstream_are_read_before_the_blast_radius_is_mapped(tmp_path: Path) -> None:
    files = passed_on()
    files["pricing/dependencies.json"] = {"edges": [{"from": "tariffs", "to": "pricing"}]}
    files["tariffs/changes.json"] = {"changes": [change("chg-1", "tariffs", 1, "log.retention_days", 7, 14)]}
    for number in range(8):
        files[f"reader{number}/dependencies.json"] = {"edges": [{"from": "web", "to": f"reader{number}"}]}
    seen = reads(look(tmp_path, files))
    others = [seen.index(name) for name in seen if name.startswith("reader")]
    assert seen.index("tariffs/changes.json") < sorted(others)[1]


# -- H, I: stopping ---------------------------------------------------------------------------------------
def test_it_stops_when_nothing_unread_can_change_the_answer(tmp_path: Path) -> None:
    """What is left cannot show another cause or contradict this one. Unread logs, runs and changes could, so they do not allow a stop."""

    files = pool_incident()
    for number in range(40):
        files[f"bystander{number:02d}/metrics.json"] = {"series": [metric(f"bystander{number:02d}", "cpu_percent", [20] * 12)]}
    run = look(tmp_path, files)
    assert run.assessment.primary and run.assessment.primary.root_status == "IDENTIFIED"
    assert _codes(run) == "NO_USEFUL_ACTION" and len(run.steps) == 3
    assert set(run.stop["not_read"]) == {item.id for item in run.unread} and len(run.unread) == 40


def test_an_unproven_cause_uses_the_budget_before_it_gives_up(tmp_path: Path) -> None:
    files = noisy(pool_incident(), 40)
    files.pop("changes.json")
    run = look(tmp_path, files)
    primary = run.assessment.primary
    assert run.assessment.triage == "CONFIRMED_INCIDENT" and primary and primary.root_status != "IDENTIFIED" and primary.grade != "HIGH"
    assert _codes(run) == "READ_BUDGET" and len(run.steps) == 20 and run.stop["open_questions"]


def test_a_spent_budget_names_the_open_questions_and_raises_nothing(tmp_path: Path) -> None:
    run = look(tmp_path, pool_incident(), budget=2)
    assert _codes(run) == "READ_BUDGET" and run.stop["open_questions"] and run.stop["not_read"]
    assert run.assessment.primary is None or run.assessment.primary.grade != "HIGH"


def test_a_time_limit_is_optional_and_stated(tmp_path: Path) -> None:
    ticks = iter(range(0, 10_000, 5))
    run = look(tmp_path, noisy(pool_incident(), 10), time_limit_s=20, timer=lambda: float(next(ticks)))
    assert _codes(run) == "TIME_BUDGET" and "20" in run.stopped
    assert _codes(look(tmp_path / "b", pool_incident())) != "TIME_BUDGET"


def test_needed_sources_that_cannot_be_read_are_the_stated_reason(tmp_path: Path) -> None:
    def act(name: str) -> None:
        if name != "alert.json":
            raise TimeoutError
    with open_bundle(write(tmp_path, pool_incident())) as evidence:
        run = investigate(Wrapped(evidence, act))
    assert _codes(run) == "SOURCES_UNAVAILABLE" and run.assessment.triage == "INSUFFICIENT_EVIDENCE"


# -- K, L: more reading never invents a result ---------------------------------------------------------------
def test_many_calm_sources_never_confirm_an_incident(tmp_path: Path) -> None:
    files = {"alert.json": alert("pricing", "run failures", 10), "runs.json": {"runs": runs("pricing", "SSSSSSSSSS")}}
    run = look(tmp_path, noisy(files, 20))
    assert run.assessment.triage == "FALSE_ALARM" and all("CONFIRMED" not in step.after for step in run.steps)


def test_a_model_planner_is_never_used_by_default(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CORROBORIX_PLANNER", raising=False)
    package = CaseService(tmp_path / "work").investigate_path(write(tmp_path / "in", pool_incident()))
    assert package["investigation"]["model_usage"]["model"] is None
    assert {step["planner"] for step in package["investigation"]["steps"]} == {"rules"}
