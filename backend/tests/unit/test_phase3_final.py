"""Changes taken back, one read budget for a case, long lines, incomplete change history, unread changes. All evidence is SIMULATED."""

from __future__ import annotations

import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

from corroborix.agent import investigate
from corroborix.approval import render_markdown
from corroborix.casework import CASE_READS, CaseService
from corroborix.intake import open_bundle
from corroborix.intake.parse import MAX_RUN, bounded, parse_source


START = datetime(2027, 3, 4, 8, tzinfo=timezone.utc)
MISSING = "column stop_seq does not exist"
POOL = "could not obtain a connection: connection pool exhausted (size 5)"


def at(minutes: float) -> str:
    return (START + timedelta(minutes=minutes)).isoformat().replace("+00:00", "Z")


def change(name: str, minute: float | None, summary: str, component: str = "feed", **more: Any) -> dict[str, Any]:
    return {"change_id": name, "component": component, "change_type": "deploy", "summary": summary, **({"timestamp": at(minute)} if minute is not None else {}), **more}


def files(changes: Any, error: str = MISSING, good: tuple[float, ...] = (2, 10, 20, 30), bad: tuple[float, ...] = (60, 62), **more: Any) -> dict[str, Any]:
    made = [{"run_id": f"r{m}", "job": "pricing", "started_at": at(m), "ended_at": at(m + 0.1), "status": "FAILED" if m in bad else "SUCCESS",
             **({"error_message": error} if m in bad else {})} for m in (*good, *bad)]
    return {"alert.json": {"alert": {"name": "errors", "component": "pricing", "timestamp": at(max(bad) + 1), "severity": "high"}}, "runs.json": {"runs": made},
            "edges.json": {"edges": [{"from": "feed", "to": "pricing"}]}, "changes.json": changes if isinstance(changes, dict) else {"changes": changes}, **more}


def write(folder: Path, content: dict[str, Any]) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    for name, body in content.items():
        (folder / name).write_text(body if isinstance(body, str) else json.dumps(body), encoding="utf-8")
    return folder


def primary(folder: Path, content: dict[str, Any]) -> Any:
    with open_bundle(write(folder, content)) as evidence:
        return investigate(evidence).assessment.primary


DROP = change("REL-1", 40, "Dropped column stop_seq")


# -- 2: a change that was taken back ---------------------------------------------------------------
def test_the_change_is_the_cause_if_nothing_took_it_back(tmp_path: Path) -> None:
    assert primary(tmp_path, files([DROP])).root_status == "IDENTIFIED"


UNDONE = [change("REL-9", 50, "Rolled back REL-1"), change("REL-9", 50, "Rollback of REL-1: restored column stop_seq"), change("REL-9", 50, "Restored column stop_seq"), change("REL-9", 50, "Revert REL-1", "gitops"),
          change("REL-9", 50, "Emergency fix", reverts="REL-1"), change("REL-9", 50, "Re-added stop_seq", status="deployed"), change("REL-1", 50, "Dropped column stop_seq", status="rolled_back"),
          change("REL-9", 50, "REL-1 was reverted by the on-call engineer"), change("REL-9", 50, "Undid REL-1 and REL-3"), change("REL-9", 50, "Rolled REL-1 back"), change("REL-9", 50, "Backout of REL-1 complete"), change("REL-9", 50, "Reversed REL-1"), change("REL-9", 50, "Removed the change REL-1"), change("REL-9", 50, "Removed REL-1"), change("REL-9", 50, "REL-1 was removed"), change("REL-9", 50, "Backed out REL-1 because of the null values")]


@pytest.mark.parametrize("back", UNDONE, ids=lambda item: item["summary"][:40])
def test_a_change_that_was_taken_back_in_time_is_not_blamed(tmp_path: Path, back: dict[str, Any]) -> None:
    found = primary(tmp_path, files([DROP, back]))
    assert found.root_status != "IDENTIFIED" and found.grade == "LOW" and not (found.trigger and found.trigger.change.data["change_id"] == "REL-1")
    assert any("no longer in force" in item.check("order").explanation for item in found.ruled_out)


def test_a_log_may_tell_that_it_was_taken_back(tmp_path: Path) -> None:
    assert primary(tmp_path / "a", files([DROP], **{"deploy.log": f"{at(50)} INFO deployer: rolled back REL-1 successfully\n"})).root_status != "IDENTIFIED"
    assert primary(tmp_path / "b", files([{**DROP, "rolled_back_at": at(50)}])).root_status != "IDENTIFIED"


def test_a_value_that_was_set_back_is_no_longer_the_cause(tmp_path: Path) -> None:
    lower = change("REL-1", 40, "Lower the pool", "pricing", parameter="db.pool_size", old_value=40, new_value=5)
    assert primary(tmp_path / "a", files([lower], POOL)).root_status == "IDENTIFIED"
    assert primary(tmp_path / "b", files([lower, change("REL-9", 50, "Raise the pool", "pricing", parameter="db.pool_size", old_value=5, new_value=40)], POOL)).root_status != "IDENTIFIED"


STILL_ON = [change("REL-9", 50, "Plan to roll back REL-1"), change("REL-9", 50, "Rollback of REL-1 failed"), change("REL-9", 50, "Rolled back REL-1", status="cancelled"), change("REL-9", 61, "Rolled back REL-1"),
            change("REL-9", 50, "Rolled back REL-7"), change("REL-9", 50, "Rolled back to REL-1"), change("REL-9", 50, "We did not roll back REL-1"), change("REL-9", 50, "Rolled back REL-7 and deployed REL-1"),
            change("REL-9", 50, "Restored column bay_no"), change("REL-9", 50, "Rolled back REL-12"), change("REL-9", 50, "Rollback script for REL-1"), change("REL-9", 50, "Plan to remove the change REL-1"), change("REL-9", 50, "Removed the change REL-7"), change("REL-9", 50, "Rolled back REL-2, REL-1 stays"), change("REL-9", 50, "Tested the rollback of REL-1"), change("REL-9", 50, "Rolled back everything except REL-1")]


@pytest.mark.parametrize("other", STILL_ON, ids=lambda item: item["summary"][:40])
def test_a_rollback_that_did_not_happen_in_time_or_was_of_something_else_clears_nothing(tmp_path: Path, other: dict[str, Any]) -> None:
    found = primary(tmp_path, files([DROP, other]))
    assert found.root_status == "IDENTIFIED" and found.trigger.change.data["change_id"] == "REL-1"


OPEN = [change("REL-9", 50, "Partially rolled back REL-1"), change("REL-9", 57, "Rolled back REL-1"), change("REL-9", None, "Rolled back REL-1"), change("REL-9", 50, "Rolled back the last release"),
        change("REL-9", 50, "Attempted rollback of REL-1"), change("REL-9", 50, "Rolled back REL-1", environment="staging"), change("REL-9", 50, "Rolled back REL-1 on one host"), change("REL-9", 50, "Rolled back REL-1", status="in_progress")]


@pytest.mark.parametrize("other", OPEN, ids=lambda item: item["summary"][:40] + str(item.get("environment", item.get("status", ""))))
def test_a_rollback_that_leaves_doubt_makes_it_a_suspicion(tmp_path: Path, other: dict[str, Any]) -> None:
    found = primary(tmp_path, files([DROP, other]))
    assert found.root_status != "IDENTIFIED" and found.grade == "LOW" and any(item.change.data["change_id"] == "REL-1" for item in [*found.undecided, *([found.trigger] if found.trigger else [])])


def test_a_change_that_was_put_in_force_again_is_the_cause(tmp_path: Path) -> None:
    back = change("REL-9", 45, "Rolled back REL-1", "gitops")
    assert primary(tmp_path / "a", files([DROP, back, change("REL-10", 50, "Re-applied REL-1", "gitops")])).root_status == "IDENTIFIED"
    assert primary(tmp_path / "b", files([DROP, back, change("REL-10", 50, "Reverted REL-9", "gitops")])).root_status == "IDENTIFIED"


def test_a_rollback_can_itself_be_the_cause_if_the_numbers_show_it(tmp_path: Path) -> None:
    more = change("REL-1", 5, "Raise the pool", "pricing", parameter="db.pool_size", old_value=5, new_value=40)
    back = change("REL-2", 40, "Rolled back REL-1", "pricing", parameter="db.pool_size", old_value=40, new_value=5)
    used = {"series": [{"name": "db_pool_in_use", "component": "pricing", "samples": [{"timestamp": at(m), "value": 22 if m < 40 else 5} for m in range(6, 62, 2)]}]}
    found = primary(tmp_path, files([more, back], POOL, **{"metrics.json": used}))
    assert found.root_status == "IDENTIFIED" and found.trigger.change.data["change_id"] == "REL-2"


# -- 3: one budget for the whole case --------------------------------------------------------------
def _back(service: CaseService, package: dict[str, Any]) -> dict[str, Any]:
    if not service.accounts.exists():
        service.accounts.add("asha", "Asha Rao", "approver", "Correct-Horse-9-battery")
    return service.decide(package["case_id"], package["revision"], decision="SENT_BACK", username="asha", reason="Did the change apply?", package_sha256=package["package_sha256"])


def _noisy(folder: Path) -> Path:
    return write(folder, files([DROP], **{f"n{i:03d}.json": {"logs": [{"timestamp": at(1), "level": "INFO", "service": f"svc{i}", "message": f"ok {i}"}]} for i in range(60)}))


def test_all_rounds_of_a_case_share_the_reads(tmp_path: Path) -> None:
    service, path = CaseService(tmp_path / "w"), _noisy(tmp_path / "in")
    first = service.investigate_path(path)
    assert first["investigation"]["reads_used"] == 20 and first["investigation"]["reads_in_total"] == 20
    second = _back(service, first)["next_package"]
    used = second["investigation"]
    assert (used["reads_used"], used["reads_in_earlier_rounds"], used["reads_in_total"], used["read_limit_in_total"]) == (5, 20, 25, 25)
    assert "25 was used up: 20 read(s) in earlier rounds and 5 in this one" in used["stopped_because"] and "25 of at most 25 for the whole case" in render_markdown(second)
    third = _back(service, second)
    assert third["next_package"] is None and "all 25 reads" in third["next_error"] and third["decision"]["decision"] == "SENT_BACK"
    assert service.reads(first["case_id"]) == CASE_READS == 25


def test_a_small_case_can_be_sent_back_until_the_reads_are_used(tmp_path: Path) -> None:
    service = CaseService(tmp_path / "w")
    package: Any = service.investigate_path(write(tmp_path / "in", files([DROP])))
    rounds = 1
    while (after := _back(service, package))["next_package"]:
        package, rounds = after["next_package"], rounds + 1
        assert package["investigation"]["reads_in_total"] <= 25
    assert rounds == 7 and service.reads(package["case_id"]) == 25  # 4 reads a round, then the one that was left


def test_investigating_the_same_evidence_again_does_not_start_a_new_budget(tmp_path: Path) -> None:
    service, path = CaseService(tmp_path / "w"), _noisy(tmp_path / "in")
    second = _back(service, service.investigate_path(path))["next_package"]
    assert service.investigate_path(path)["package_sha256"] == second["package_sha256"] and service.reads(second["case_id"]) == 25
    assert CaseService(tmp_path / "x").investigate_path(path, budget=400)["investigation"]["reads_used"] == 25


# -- 4: long lines -----------------------------------------------------------------------------------
SHAPES = {"letters": "x", "dots": "a.", "dashes": "a-", "underscores": "a_", "equals": "a=", "digits": "1", "spaces": " ", "quotes": "a=\"", "apostrophes": "'", "at": "a@a.", "secret": "token_", "json": "{\"a\":", "base64": "Qk9+/", "slashes": "/a",
          "words": "ab cd ", "pairs": "ab=cd ", "commas": "a,", "unicode": "é"}


@pytest.mark.parametrize("size", [20_000, 40_000, 2_000_000])
@pytest.mark.parametrize("shape", SHAPES)
def test_a_long_line_takes_little_time_and_hides_nothing_else(tmp_path: Path, shape: str, size: int) -> None:
    line = (SHAPES[shape] * size)[:size]
    began = time.perf_counter()
    found = primary(tmp_path, files([DROP], **{"app.log": f"{at(60)} ERROR pricing: {MISSING}\n{at(60)} ERROR pricing: {line}\n{line}\n"}))
    assert time.perf_counter() - began < 15 and found.root_status == "IDENTIFIED"


@pytest.mark.parametrize("holder", ["message", "error_message", "status", "summary"])
def test_a_long_value_in_json_is_bounded_too(tmp_path: Path, holder: str) -> None:
    began = time.perf_counter()
    primary(tmp_path, files([DROP], **{"logs.json": {"logs": [{"timestamp": at(60), "level": "ERROR", "service": "pricing", holder: "x" * 2_000_000}]}}))
    assert time.perf_counter() - began < 15


def test_what_is_left_out_is_said_and_no_part_of_a_secret_stays(tmp_path: Path) -> None:
    secret = "eyJhbGciOiJIUzI1NiJ9." + "Zm9vYmFy" * 400 + ".c2ln"
    parsed = parse_source("app.log", "app.log", f"{at(1)} ERROR pricing: {MISSING} {secret} code=7")
    assert MISSING in parsed.items[0].text and "Zm9v" not in str(parsed.items[0]) and "characters left out" in parsed.items[0].text and parsed.items[0].data["code"] == "7"
    assert parsed.warnings == ["text that was too long was left out"]
    assert bounded("x" * (MAX_RUN - 1)) == "x" * (MAX_RUN - 1) and parse_source("a.log", "a.log", "level=INFO a.b-c=1 9z=2").items[0].data["a.b-c"] == "1"


# -- 5: the change history --------------------------------------------------------------------------
KEPT = [change("N-1", 20, "Raised log retention", "pricing"), change("N-2", 20, "Raised log retention", "feed")]


def _coverage(tmp_path: Path, content: dict[str, Any]) -> dict[str, Any]:
    return CaseService(tmp_path / "w").investigate_path(write(tmp_path / "in", content))["investigation"]["change_history"][0]


def test_a_history_that_was_seen_is_complete(tmp_path: Path) -> None:
    assert _coverage(tmp_path, files(KEPT))["coverage"] == "COMPLETE"


@pytest.mark.parametrize("name", ["changes-2.json", "deployments.log", "zz.txt"])
def test_an_empty_or_broken_source_keeps_the_history_from_being_complete(tmp_path: Path, name: str) -> None:
    for number, body in enumerate(("", "  \n", "{\"changes\": [{\"change_id\"" if name.endswith(".json") else "")):
        history = _coverage(tmp_path / str(number), files(KEPT, **{name: body}))
        assert history["coverage"] == "PARTIAL" and name in history["missing"][-1]


PERIODS = [{"period": {"from": at(0), "to": at(25)}}, {"period": {"start": at(0), "end": at(25)}}, {"window": {"since": at(0), "until": at(25)}}, {"period": f"{at(0)}/{at(25)}"}, {"period": [at(0), at(25)]},
           {"coverage": {"period": {"from": at(0), "to": at(25)}}}, {"from": at(0), "to": at(25)}, {"period": {"from": at(45), "to": at(90)}}, {"period": {"from": "last week", "to": "today"}}, {"period": "Q1"}]


@pytest.mark.parametrize("period", PERIODS, ids=str)
def test_a_period_that_does_not_reach_the_failure_is_not_complete(tmp_path: Path, period: dict[str, Any]) -> None:
    assert _coverage(tmp_path, files({**period, "changes": KEPT}))["coverage"] == "UNKNOWN"


@pytest.mark.parametrize("period", [{"period": {"from": at(0), "to": at(90)}}, {"period": f"{at(0)}/{at(90)}"}, {"period": {"from": at(0)}}, {"services": ["pricing", "feed"], "period": {"from": at(0), "to": at(90)}}], ids=str)
def test_a_period_that_reaches_the_failure_is(tmp_path: Path, period: dict[str, Any]) -> None:
    assert _coverage(tmp_path, files({**period, "changes": KEPT if "services" not in period else []}))["coverage"] == "COMPLETE"


def test_a_period_is_no_change_of_its_own(tmp_path: Path) -> None:
    with open_bundle(write(tmp_path, files({"period": {"from": at(0), "to": at(90)}, "changes": KEPT}))) as evidence:
        assert sum(item.kind == "change" for item in investigate(evidence).observations) == 2


def test_other_gaps_are_not_complete(tmp_path: Path) -> None:
    alone = files(KEPT)
    del alone["edges.json"]
    assert _coverage(tmp_path / "a", alone)["coverage"] == "PARTIAL" and _coverage(tmp_path / "b", files([]))["coverage"] == "UNKNOWN" and _coverage(tmp_path / "c", files(KEPT[:1]))["coverage"] == "PARTIAL"


EMPTY_VALUES = "null values found in field unit_price: 640 rows"


def test_no_change_found_shows_nothing_if_a_log_is_empty_or_of_another_time(tmp_path: Path) -> None:
    """Without a fitting change this failure is put down to the data itself. That needs a change log that could have shown one."""

    assert primary(tmp_path / "a", files(KEPT, EMPTY_VALUES)).self_rooted
    for number, content in enumerate((files(KEPT, EMPTY_VALUES, **{"changes-2.json": ""}), files({"period": {"from": at(0), "to": at(25)}, "changes": KEPT}, EMPTY_VALUES))):
        assert (found := primary(tmp_path / str(number), content)).root_status == "MECHANISM_ONLY" and not found.self_rooted


# -- 6: changes that were not read -------------------------------------------------------------------
def _crowd(count: int = 40) -> dict[str, Any]:
    return {f"a{i:03d}.json": {"changes": [change(f"N-{i}", 10 + i / 100, "Raised log retention")]} for i in range(count)}


def test_a_change_that_names_what_failed_is_read_before_other_changes(tmp_path: Path) -> None:
    big = {"changes": [DROP], "note": "y " * 5_000}
    with open_bundle(write(tmp_path, {**files([]), **_crowd(), "zz.json": big})) as evidence:
        run = investigate(evidence)
    assert "zz.json" in [step.source for step in run.steps] and len(run.steps) == 20
    assert run.assessment.primary.trigger.change.data["change_id"] == "REL-1"  # type: ignore[union-attr]


def test_a_cause_is_only_a_suspicion_while_relevant_changes_are_unread(tmp_path: Path) -> None:
    with open_bundle(write(tmp_path, {**files([DROP]), **_crowd()})) as evidence:
        run = investigate(evidence)
    found = run.assessment.primary
    assert found and found.root_status == "SUSPECTED" and found.grade == "LOW" and "were not read" in found.root_cause and found.past.coverage != "COMPLETE"


@pytest.mark.parametrize("body", ["", '{"changes": [{"change_id"'], ids=["empty", "broken"])
def test_so_it_is_if_a_change_log_gave_no_answer(tmp_path: Path, body: str) -> None:
    assert primary(tmp_path / "a", files([DROP], **{"changes-2.json": body})).root_status == "SUSPECTED"
    assert primary(tmp_path / "b", files([DROP], **{"n.json": {"logs": [{"timestamp": at(1), "level": "INFO", "service": "other", "message": "ok"}]}})).root_status == "IDENTIFIED"


def test_an_incomplete_history_is_told_beside_a_named_cause(tmp_path: Path) -> None:
    package = CaseService(tmp_path / "w").investigate_path(write(tmp_path / "in", files([DROP])))
    assert package["findings"][0]["root_cause_status"] == "IDENTIFIED" and any("history behind the named cause is not complete" in item for item in package["investigation"]["known_limitations"])


def test_unread_changes_of_what_the_failure_reaches_raise_no_doubt(tmp_path: Path) -> None:
    """What lies downstream of the failure cannot have set it off."""

    content = {**files([DROP]), **{f"a{i:03d}.json": {"changes": [change(f"N-{i}", 10 + i / 100, "Raised log retention", "report")]} for i in range(40)}}
    content["edges.json"] = {"edges": [{"from": "feed", "to": "pricing"}, {"from": "pricing", "to": "report"}]}
    assert primary(tmp_path, content).root_status == "IDENTIFIED"


# -- 7: what the failure itself says -----------------------------------------------------------------
CRASH = "TypeError: 'NoneType' object is not subscriptable at tariffs.py:88"


@pytest.mark.parametrize(("said", "kind", "error", "found"), [
    ("Release 9.2: refactor tariffs lookup", "deployment", CRASH, True), ("Rewrite tariffs parser", "code", 'File "app/tariffs.py", line 12, in load: KeyError', True),
    ("Release 9.2: refactor invoice lookup", "deployment", CRASH, False), ("Refactor tariffs lookup", "config", CRASH, False), ("Document the tariffs module", "deployment", CRASH, False),
    ("Add tests for tariffs", "deployment", CRASH, False), ("Plan to refactor tariffs lookup", "deployment", CRASH, False), ("Release 9.2: refactor tariffs lookup", "deployment", "TypeError: 'NoneType' object is not subscriptable", False),
    ("Release 9.2: rework utils", "deployment", "TypeError: bad operand at utils.py:3", False), ("Release 9.2: rework pricing", "deployment", "TypeError: bad operand at pricing.py:3", False)])
def test_a_code_change_that_names_the_crashing_module_is_linked_to_it(tmp_path: Path, said: str, kind: str, error: str, found: bool) -> None:
    edit = change("REL-1", 40, said, "pricing", change_type=kind)
    assert (primary(tmp_path, files([edit], error)).root_status == "IDENTIFIED") is found


LOGIN = "password authentication failed for user loader"


@pytest.mark.parametrize(("said", "parameter", "error", "found"), [
    ("Rotate database password", "db.password_version", LOGIN, True), ("Rotate database password", "db.password_version", "Access denied for user 'loader'@'10.0.0.1' (using password: YES)", True), ("Rotate cache password", "cache.password_version", LOGIN, False),
    ("Rotate database password", "db.password_version", "HTTP 401 Unauthorized", False), ("Rotate partner API key", "partner.api_key_version", LOGIN, False), ("Rotate the archive database password", "archive.db.password_version", LOGIN, False)])
def test_a_rejected_database_login_is_linked_to_the_database_password_only(tmp_path: Path, said: str, parameter: str, error: str, found: bool) -> None:
    edit = change("SEC-1", 40, said, "pricing", change_type="secret", parameter=parameter, old_value=3, new_value=4)
    assert (primary(tmp_path, files([edit], error)).root_status == "IDENTIFIED") is found


# -- 8: services with similar names --------------------------------------------------------------------
def _alike(count: int, **more: Any) -> dict[str, Any]:
    return {f"feed-{i:02d}/changes.json": {"changes": [change(f"N-{i}", 10 + i / 100, "Raised log retention", f"feed-{i:02d}", **more)]} for i in range(count)}


def test_unread_changes_of_services_with_similar_names_do_not_unmake_a_cause(tmp_path: Path) -> None:
    with open_bundle(write_nested(tmp_path, {**files([DROP]), **_alike(40)})) as evidence:
        run = investigate(evidence)
    found = run.assessment.primary
    assert run.unread and found and found.root_status == "IDENTIFIED" and found.past.coverage != "COMPLETE" and found.past.unread


def test_but_they_do_if_a_record_declares_them_the_same(tmp_path: Path) -> None:
    content = {**files([DROP]), **{name: {**body, "service": f"feed-{name[5:7]}", "aliases": ["feed"]} for name, body in _alike(40).items()}}
    with open_bundle(write_nested(tmp_path, content)) as evidence:
        run = investigate(evidence)
    assert run.unread and run.assessment.primary and run.assessment.primary.root_status != "IDENTIFIED"


def write_nested(folder: Path, content: dict[str, Any]) -> Path:
    for name in content:
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
    return write(folder, content)
