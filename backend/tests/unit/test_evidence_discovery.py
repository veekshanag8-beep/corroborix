"""An answer may not rest on evidence that was never read, and evidence is found by what it holds, not by what its file is called.

All evidence is SIMULATED and none of it is taken from an evaluation set.
"""

from __future__ import annotations

import json
from collections.abc import Collection
from pathlib import Path
from typing import Any

import pytest
from adaptive_helpers import POOL_ERROR, Wrapped, look, reads, write
from test_scenarios import alert, at, change, runs

from corroborix.agent import investigate
from corroborix.agent.planner import Question, RulePlanner
from corroborix.casework import CaseService
from corroborix.intake import open_bundle
from corroborix.intake.model import OTHER, OWN, UNKNOWN

DUPLICATES = "unique check failed: 37 duplicate rows for key order_id"


class Indexed(Wrapped):
    def closeness(self, source_id: str, components: Collection[str]) -> int:
        return self.inner.closeness(source_id, components)

    def kinds_inside(self, source_id: str) -> tuple[str, ...]:
        return self.inner.kinds_inside(source_id)


def _log(service: str, message: str, level: str = "ERROR", minutes: tuple[int, ...] = (6, 7, 8)) -> dict[str, Any]:
    return {"logs": [{"timestamp": at(minute), "level": level, "service": service, "message": message} for minute in minutes]}


def _bad_data() -> dict[str, Any]:
    """The table holds duplicates. An unrelated change is on record, and so is one to the table's own job."""

    return {"alert.json": alert("orders", "duplicate rows", 10), "checks.log": f"{at(8)} ERROR orders: {DUPLICATES}\n",
            "audit-trail.json": {"changes": [change("chg-1", "billing", 4, "log.retention_days", 7, 14)]},
            "deploys.json": {"changes": [{"change_id": "rel-2", "component": "orders", "timestamp": at(5), "change_type": "deploy", "summary": "New join with tariffs"}]}}


# -- absence is not proof ------------------------------------------------------------------------------------
@pytest.mark.parametrize("lost", ["fails", "budget"])
def test_the_data_is_not_blamed_while_a_change_to_the_component_is_unread(tmp_path: Path, lost: str) -> None:
    files = _bad_data()

    def act(name: str) -> None:
        if name == "deploys.json":
            raise TimeoutError
    if lost == "budget":  # only the unrelated change can be reached
        files["deploys.json"]["padding"] = "x" * 500
    with open_bundle(write(tmp_path, files)) as evidence:
        run = investigate(Wrapped(evidence, act if lost == "fails" else None), budget=20 if lost == "fails" else 3)
    assert "deploys.json" not in [step.source for step in run.steps if step.outcome == "READ"] and "audit-trail.json" in reads(run)
    primary = run.assessment.primary
    assert primary and primary.root_status != "IDENTIFIED", primary.root_cause if primary else ""
    assert any("change" in text for text in run.assessment.missing)


def test_the_data_is_still_blamed_once_every_change_was_read(tmp_path: Path) -> None:
    files = _bad_data()
    files.pop("deploys.json")
    files["audit-trail.json"]["changes"].append(change("rel-0", "orders", -60, "log.retention_days", 7, 14))
    files["edges.json"] = {"edges": [{"from": "orders", "to": "web"}]}
    primary = look(tmp_path, files).assessment.primary
    assert primary and primary.root_status == "IDENTIFIED" and primary.self_rooted


def test_an_unread_change_of_somebody_else_does_not_hold_the_answer_back(tmp_path: Path) -> None:
    files = _bad_data()
    files["deploys.json"] = {"changes": [change("rel-0", "orders", -60, "log.retention_days", 7, 14)]}  # its own history was read
    files["edges.json"] = {"edges": [{"from": "orders", "to": "web"}]}
    for number in range(30):
        files[f"changes/{number:03d}.json"] = {"changes": [change(f"o{number}", f"other{number}", 4, "a.b", 1, 2)]}
    run = look(tmp_path, files)
    assert run.unread and run.assessment.primary and run.assessment.primary.root_status == "IDENTIFIED"


def test_a_change_is_not_called_unrelated_while_the_dependencies_are_unread(tmp_path: Path) -> None:
    files = _bad_data()
    files.pop("deploys.json")
    files["feed.json"] = {"changes": [change("chg-9", "supplier", 5, "feed.mode", "full", "delta")]}
    files["map.json"] = {"edges": [{"from": "supplier", "to": "orders"}]}

    def act(name: str) -> None:
        if name in ("map.json", "feed.json"):
            raise TimeoutError
    with open_bundle(write(tmp_path, files)) as evidence:
        primary = investigate(Indexed(evidence, act)).assessment.primary
    assert primary and primary.root_status != "IDENTIFIED", primary.root_cause if primary else ""


def test_the_data_is_not_blamed_when_the_dependencies_are_broken_and_a_change_cannot_be_placed(tmp_path: Path) -> None:
    files = _bad_data()
    files.pop("deploys.json")
    files["feed.json"] = {"changes": [change("chg-9", "supplier", 5, "feed.mode", "full", "delta")]}
    files["edges.json"] = '{"edges": [{"from": "supplier", "to": "orders"'  # cut off
    primary = look(tmp_path, files).assessment.primary
    assert primary and primary.root_status != "IDENTIFIED", primary.root_cause if primary else ""


# -- found by content ------------------------------------------------------------------------------------------
def _strangers(folder: str, count: int = 40, says: str = "request completed ok") -> dict[str, Any]:
    if folder == "runs":
        return {f"runs/{n:03d}.json": {"runs": runs(f"other{n}", "SSSSS")} for n in range(count)}
    if folder == "changes":
        return {f"changes/{n:03d}.json": {"changes": [change(f"o{n}", f"other{n}", 4, "a.b", 1, 2)]} for n in range(count)}
    return {f"logs/{n:03d}.json": _log(f"other{n}", says, "INFO", (0, 1, 2)) for n in range(count)}


@pytest.mark.parametrize("own", ["client.log", "logs/loader.log", "other/worker.log"])
@pytest.mark.parametrize("folders", [("logs",), ("runs",), ("changes",), ("logs", "runs", "changes")], ids="+".join)
def test_a_record_of_the_component_is_found_whatever_its_file_is_called(tmp_path: Path, own: str, folders: tuple[str, ...]) -> None:
    files: dict[str, Any] = {"alert.json": alert("pricing", "run failures", 10), own: "".join(f"{at(m)} ERROR pricing: {POOL_ERROR}\n" for m in (6, 7, 8))}
    for folder in folders:
        files.update(_strangers(folder))
    run = look(tmp_path, files)
    assert reads(run).index(own) <= 4 and run.assessment.triage == "CONFIRMED_INCIDENT"


def test_records_of_the_component_come_before_records_that_mention_it(tmp_path: Path) -> None:
    files = {"alert.json": alert("pricing", "run failures", 10), **_strangers("logs", says="request to pricing completed ok"), "zz.json": _log("pricing", POOL_ERROR)}
    files["logs/zz.json"] = files.pop("zz.json")
    assert reads(look(tmp_path, files))[1] == "logs/zz.json"


def test_the_index_answers_where_and_never_what(tmp_path: Path) -> None:
    files: dict[str, Any] = {"alert.json": alert("pricing", "run failures", 10)}
    for number in range(40):
        files[f"logs/{number:03d}.json"] = _log(f"other{number}", f"token hunter{number}value", "INFO", (3,))
    with open_bundle(write(tmp_path / "in", files)) as evidence:
        assert {type(evidence.closeness(source.id, {"pricing"})) for source in evidence.sources()} == {int}
        assert not evidence.sanitize_report().masked and all(source.status == "unread" for source in evidence.sources())
        unread = {source.id for source in investigate(evidence).unread}
    text = json.dumps(CaseService(tmp_path / "work").investigate_path(tmp_path / "in"))
    assert len(unread) >= 20
    assert not [number for number in range(40) if f"logs/{number:03d}.json" in unread and f"hunter{number}value" in text]


def test_a_folder_speaks_for_its_files_only_if_some_record_declares_that_component(tmp_path: Path) -> None:
    files = {"alert.json": alert("pricing", "run failures", 10), "billing/logs.json": _log("billing", "ok", "INFO"), "billing/changes.json": {"changes": []},
             "pricing/dependencies.json": {"edges": []}, "client/changes.json": {"changes": []}, "client/note.txt": "restarted by hand\n"}
    with open_bundle(write(tmp_path, files)) as evidence:
        found = {source.id: evidence.closeness(source.id, {"pricing"}) for source in evidence.sources()}
    assert (found["pricing/dependencies.json"], found["billing/changes.json"], found["client/note.txt"]) == (OWN, OTHER, UNKNOWN)
    assert found["client/changes.json"] == OTHER  # nothing is recorded in it, about anybody


def test_a_neighbour_that_only_mentions_the_component_does_not_answer_for_it(tmp_path: Path) -> None:
    gap = Question("feeds", "What feeds pricing?", ("log",), "pricing", strict=True)
    with open_bundle(write(tmp_path, {"alert.json": alert("pricing", "run failures", 10), "logs/n1.json": _log("billing", "call to pricing completed", "INFO"), "logs/n2.log": f"{at(3)} INFO call to pricing completed\n"})) as evidence:
        unread = {source.id: source for source in evidence.sources()}
        state = {"about": evidence.closeness, "related": {"pricing", "billing"}}
        assert RulePlanner().choose([gap], [unread["logs/n1.json"]], state) is None
        picked = RulePlanner().choose([gap], list(unread.values()), state)
    assert picked and picked.source.id == "logs/n2.log"
