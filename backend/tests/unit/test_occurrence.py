"""COMPLETED needs a statement that the thing itself was done. What is not understood stays UNCERTAIN, and a completed change is not yet a cause.

All evidence is SIMULATED.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest
from adaptive_helpers import write
from test_change_statements import _status
from test_scenarios import alert, at

from corroborix.agent import investigate
from corroborix.intake import open_bundle
from corroborix.reasoning.acts import what_was_done
from corroborix.reasoning.occurrence import completed_parts, judge, occurrence, recorded_status

C, N, U = "COMPLETED", "NOT_COMPLETED", "UNCERTAIN"
ABOUT = {
    C: ["The planned removal of column {} is done", "Drop column {} now, not later", "The change was completed successfully", "Skip the check of {}", "Tidy {} grants", "Got rid of column {}", "Column {} was removed as requested", "Went ahead and dropped {}",
        "The proposal to drop {} was carried out", "We have now removed {}", "{} has since been dropped", "{} was removed by mistake", "The change that renamed {} is live", "We were asked to keep {} but dropped it", "Dropped {} (ticket OPS-12)", "Removal of {} from the export",
        "The vendor removed {}", "After a long debate we finally removed {}", "Dropping {} was completed at 09:12", "This release drops {}", "We no longer export {}", "Drop {}. Deployed.", "The removal of {}: done", "The removal of {}. Deployed at noon.", "Dropped {} because nobody read it", "Not only bay_no but also {} was dropped",
        "Applied the migration that drops {}", "Deployed release 9, which drops {}", "{}: dropped on 3 March", "OPS-12: drop {}", "The export stopped sending {}", "Access to {} was withdrawn", "{} now arrives as text", "Phased out {}"],
    N: ["Drop column {} is on the roadmap", "The team approved the change but has not deployed it", "{} was never dropped", "Dropping {} is planned", "{} will be dropped", "Drop {} after the freeze ends in March", "Dropped bay_no, leaving {} as it was", "Plan to drop bay_no and rename {}",
        "Removed everything except {}", "{} was kept", "Drop {}: declined", "Nobody has dropped {}", "If approved, {} is dropped", "Drop {}, to be done by ops", "Dropping {} failed", "We refused to drop {}", "Skipped: drop {}", "The removal of {} was cancelled", "Drop {}, eventually", "Drop {} by end of quarter", "Had we dropped {}, the load would fail", "Drop {} on hold", "{} will be dropped, the docs are updated"],
    U: ["Drop column {}: vetoed by the data team", "Talked through dropping column {}", "The removal of {}", "The review of the removal of {} is done", "The plan to drop {} is complete", "Dropped {} in staging", "Hypothesis: drop {}", "The report says we dropped {}", "Dropped {}, not applied",
        "{} is being dropped", "Fixed the bug that dropped {}", "Dropped the plan to remove {}", "Added a task to drop {}", "Approved dropping {}", "The removal of {} was approved", "Dropped {} from the list of candidates for deletion", "Drop {}: approved by the owners", "Drop {} (needs sign-off)",
        "Raised a ticket for dropping {}", "Probably dropped {}", "Drop {}?", "Drop {} was a mistake", "Option B: drop {}", "Milestone: {} dropped", "Drop {}, assigned to Ana", "Drop {} expired without action", "Dropped a note about {}", "Rotation of {} skipped this month", "Merged a PR that drops {}"]}
HARD = {"Drop column {}: vetoed by the data team", "Drop {} (needs sign-off)", "The removal of {} was approved", "Hypothesis: drop {}", "The plan to drop {} is complete"}  # both labels that support nothing are right


@pytest.mark.parametrize("name", ["weight_g", "stop_seq", "skip_count", "drop_zone", "removed_qty", "done_flag"])
@pytest.mark.parametrize("label", [C, N, U])
def test_a_statement_is_labelled_by_what_it_says_of_the_thing(label: str, name: str) -> None:
    for form in ABOUT[label]:
        found = occurrence(form.format(name), [name])
        assert found == label or form in HARD and found in (N, U), (form, found)


def test_each_action_of_a_mixed_sentence_has_its_own_label() -> None:
    for said, labels in {"Dropped bay_no but cancelled the removal of hs_code": (C, N), "Did not drop bay_no; dropped hs_code": (N, C), "Dropped bay_no, not hs_code": (C, N), "Dropped bay_no without touching hs_code": (C, N), "bay_no was removed, hs_code was not": (C, N),
                         "Cancelled the removal of bay_no and dropped hs_code": (N, C), "Dropped bay_no and hs_code": (C, C), "Do not drop bay_no and hs_code": (N, N), "Added bay_no and removed hs_code": (C, C), "Dropped bay_no; hs_code will follow": (C, N)}.items():
        assert (occurrence(said, ["bay_no"]), occurrence(said, ["hs_code"])) == labels, said
    assert completed_parts("Did not drop bay_no; dropped hs_code", ["bay_no"]) == ["dropped hs_code"]
    for said in ("Fixed the bug that dropped weight_g", "Dropped weight_g and rolled it back", "Talked through dropping column weight_g"):
        assert completed_parts(said) == [], said
    assert completed_parts("Fixed bay_no after weight_g was dropped", ["weight_g"]) == [] != completed_parts("Fixed bay_no after weight_g was dropped", ["bay_no"])
    assert what_was_done("Talked through dropping column weight_g", ["weight_g"], code=False, own=re.compile("column"), acts=["defines"]) == "mentions"


@pytest.mark.parametrize(("tense", "label"), [("We dropped {}", C), ("We have dropped {}", C), ("{} is now dropped", C), ("{} had been dropped", C), ("We drop {} tomorrow", N), ("We are going to drop {}", N), ("We will have dropped {}", N), ("{} is to be dropped", N), ("{} would have been dropped", N)])
def test_the_tense_decides(tense: str, label: str) -> None:
    assert occurrence(tense.format("weight_g"), ["weight_g"]) == label


def test_what_was_taken_back_took_place_but_is_not_shown_to_be_in_effect() -> None:
    for said in ("The change was deployed and later reverted", "Dropped weight_g and rolled it back", "weight_g was dropped. Reverted an hour later."):
        found = judge(said, ["weight_g"])
        assert (found.label, found.undone, found.shown) == (C, True, False), said


def test_dates_and_the_status_of_the_record() -> None:
    made = datetime(2027, 3, 4, tzinfo=timezone.utc)
    assert judge("Drop weight_g on 2027-03-20", ["weight_g"], recorded=made).label == N and judge("Drop weight_g on 2027-03-04", ["weight_g"], recorded=made).label == C
    assert judge("Dropped weight_g on 2027-03-20", ["weight_g"], recorded=made).label == U and judge("Extend the lease until 2028-01-01", recorded=made).label == C
    assert [occurrence("Drop weight_g", ["weight_g"], status) for status in ("cancelled", "Scheduled", "in_progress", "deployed", "blue")] == [N, N, U, C, C]
    assert occurrence("We dropped weight_g", ["weight_g"], "cancelled") == U == occurrence("weight_g was not dropped", ["weight_g"], "deployed")  # they contradict each other
    assert recorded_status({"State": "ROLLED_BACK"}) == "UNDONE" and recorded_status({"status": 7, "note": "cancelled"}) == ""


COLUMN, TYPE = "column stop_seq does not exist", "cannot cast column stop_seq from TEXT to INTEGER"
REFUSED, KEY, SLOW = "access denied: role rw_plan may not write to table shipments", "authentication failed: API key ledger-key is not valid", "slow query: Seq Scan on shipments, sequential scan took 9000 ms"
KINDS = [(COLUMN, "drop column stop_seq", "dropped column stop_seq", "the removal of column stop_seq"), (TYPE, "change stop_seq from integer to text", "changed stop_seq from integer to text", "the change of stop_seq from integer to text"),
         (REFUSED, "revoke write on shipments from rw_plan", "revoked write on shipments from rw_plan", "the revocation of write on shipments from rw_plan"), (KEY, "rotate API key ledger-key", "rotated API key ledger-key", "the rotation of API key ledger-key"),
         (SLOW, "drop the index on shipments", "dropped the index on shipments", "the removal of the index on shipments")]


@pytest.mark.parametrize(("error", "do", "did", "event"), KINDS, ids=["column", "type", "access", "credential", "index"])
def test_every_path_accepts_only_a_completed_change(tmp_path: Path, error: str, do: str, did: str, event: str) -> None:
    owner = "feed" if "column" in error else "pricing"
    for n, said in enumerate((do, did, f"We {did} this week")):
        assert _status(tmp_path / f"c{n}", error, said[0].upper() + said[1:], owner) == "IDENTIFIED", said
    for n, said in enumerate((f"{do}: vetoed by the owners", f"{do} is on the roadmap", f"talked about whether to {do}", f"{event} was called off", f"{did} and rolled it back", f"never {did}", f"probably {did}", f"{event} was approved")):
        assert _status(tmp_path / f"n{n}", error, said[0].upper() + said[1:], owner) != "IDENTIFIED", said
    for n, status in enumerate(("cancelled", "planned", "rolled_back", "failed")):
        assert _status(tmp_path / f"s{n}", error, do, owner, status=status) != "IDENTIFIED", status
    assert _status(tmp_path / "s", error, do, owner, status="deployed") == "IDENTIFIED"


@pytest.mark.parametrize("more", [{"status": "cancelled"}, {"state": "PLANNED"}, {"summary": "Not applied: lower db.pool_size"}, {"summary": "Lower db.pool_size, reverted"}])
def test_recorded_values_do_not_make_up_for_a_change_that_was_not_made(tmp_path: Path, more: dict[str, str]) -> None:
    values: dict[str, Any] = {"parameter": "db.pool_size", "old_value": 40, "new_value": 5}
    assert _status(tmp_path / "a", "connection pool exhausted (size 5)", "Lower db.pool_size", **values) == "IDENTIFIED"
    assert _status(tmp_path / "b", "connection pool exhausted (size 5)", more.get("summary", "Lower db.pool_size"), **values, **{key: value for key, value in more.items() if key != "summary"}) != "IDENTIFIED"


@pytest.mark.parametrize(("error", "said", "owner"), [
    (TYPE, "Skip the check of stop_seq", "feed"), (COLUMN, "Tidy column stop_seq", "feed"), (COLUMN, "Tidy column stop_seq; raise the log retention", "feed"), ("access denied to table shipments", "Tidy shipments grants", "pricing"), (COLUMN, "Restored column stop_seq after it was dropped", "feed"), (TYPE, "Skipped the review of column stop_seq", "feed")])
def test_a_completed_change_is_not_a_cause_by_that(tmp_path: Path, error: str, said: str, owner: str) -> None:
    assert occurrence(said, ["stop_seq", "shipments"]) == C
    assert _status(tmp_path, error, said, owner) != "IDENTIFIED"


def test_skipping_the_check_that_kept_out_the_fault_can_be_the_cause(tmp_path: Path) -> None:
    assert _status(tmp_path, "null values found in field stop_seq: 640 rows", "Skip the null check of stop_seq", "feed") == "IDENTIFIED"


def test_a_later_date_and_values_in_a_refused_sentence_are_no_evidence(tmp_path: Path) -> None:
    assert _status(tmp_path / "a", COLUMN, "Drop column stop_seq on 2035-01-01", "feed") != "IDENTIFIED"
    assert _status(tmp_path / "b", "connection pool exhausted (size 5)", "Lower db.pool_size from 40 to 5: vetoed by the owners") != "IDENTIFIED"
    assert _status(tmp_path / "d", "connection pool exhausted (size 5)", "Probably lowered db.pool_size from 40 to 5") != "IDENTIFIED"
    assert _status(tmp_path / "e", REFUSED, "Revoked roles; talked about the rw_plan role") != "IDENTIFIED"
    assert _status(tmp_path / "f", SLOW, "Drop unused index; talked about the index on shipments") != "IDENTIFIED"
    assert _status(tmp_path / "c", "connection pool exhausted (size 5)", "Lower db.pool_size from 40 to 5") == "IDENTIFIED"


def test_a_change_that_is_left_open_keeps_the_data_from_being_blamed(tmp_path: Path) -> None:
    error = "unique check failed: 9 duplicate rows for key stop_seq"
    found = {}
    for n, said in enumerate(("Raise the log retention", "Probably removed the dedup step on stop_seq")):
        record = {"change_id": "rel-1", "component": "pricing", "timestamp": at(5.5), "change_type": "deploy", "summary": said}
        files = {"alert.json": alert("pricing", "errors", 10), "checks.log": f"{at(8)} ERROR pricing: {error}\n", "edges.json": {"edges": [{"from": "pricing", "to": "web"}]}, "changes.json": {"changes": [record]}}
        with open_bundle(write(tmp_path / str(n), files)) as evidence:
            primary = investigate(evidence).assessment.primary
        assert primary
        found[n] = primary.root_status
    assert found[0] == "IDENTIFIED" and found[1] != "IDENTIFIED"
