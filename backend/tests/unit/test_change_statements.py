"""Only a sentence that records something as done is evidence of a change. The words of a name are not words of the sentence.

All evidence is SIMULATED.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from adaptive_helpers import write
from test_scenarios import alert, at, change, runs

from corroborix.agent import investigate
from corroborix.intake import open_bundle
from corroborix.reasoning.occurrence import completed_parts as done_parts
from corroborix.reasoning.occurrence import hide, main_clause

DONE = ["Drop column weight_g", "Dropped weight_g; tests will follow", "Skip the dedup step on order_id", "Stop exporting weight_g", "Stop removing duplicate rows of order_id", "Allow null values in weight_g", "Skip the null check on weight_g after the change",
        "Remove weight_g, which was planned for deletion", "Remove weight_g as proposed", "Rename weight_g to mass_g to avoid a clash", "Drop weight_g if exists", "fix(feed): drop weight_g", "Write weight_g as text, not decimal", "Drop weight_g because nobody will use it",
        "Prevent duplicate rows by order_id", "Validate weight_g before the load", "Test-runner: drop weight_g", "Revoke write from the planning role", "Remove the draft column", "Drop weight_g (was proposed in RFC 12)", "Block null values of weight_g", "Remove pending rows",
        "Move to the next version of the driver", "Remove future partitions", "Reject rows without weight_g", "Avoid the full join on weight_g", "Disabled retries of weight_g", "Keep null values of weight_g"]
NOT_DONE = ["Allow a later removal of weight_g", "Skip the removal of weight_g", "Skipped removing weight_g", "Permit weight_g to be dropped", "Approve the removal of weight_g", "Do not drop weight_g", "Don't drop weight_g", "Never drop weight_g", "Decided not to drop weight_g",
            "Plan to drop weight_g", "We plan to drop weight_g and rename bay_no", "Proposal: drop weight_g", "Cancelled: drop weight_g", "Weight_g may be dropped", "weight_g will be dropped", "Dropping weight_g was rejected", "Drop weight_g, not applied", "Drop weight_g. Cancelled.",
            "Drop weight_g (dry run)", "Drop weight_g next sprint", "Drop weight_g once approved", "Drop weight_g unless used", "The removal of weight_g has been postponed", "No change of weight_g", "Revert the removal of weight_g", "Stop the switch of weight_g", "Request to drop weight_g",
            "Block the removal of weight_g", "fix: skip the removal of weight_g", "Drop weight_g - on hold", "Could drop weight_g", "Drop of weight_g is still pending", "Should we drop weight_g?", "Do not drop weight_g, bay_no and hs_code", "The removal of weight_g wasn't deployed",
            "Drop weight_g -- draft", "[WIP] drop weight_g", "Removal of weight_g: rejected", "Removal of weight_g postponed", "If approved, drop weight_g", "Failed to drop weight_g", "Bypass the removal of weight_g", "Pause the change of weight_g", "Tentatively drop weight_g"]
NAMES = ["stop_seq", "plan_id", "cancel_code", "test_score", "next_stop", "skipCount", "undo.level", "will_call", "draft2", "if_code", "document_no", "proposal_no", "`stop`"]


@pytest.mark.parametrize("said", DONE)
def test_a_completed_change_is_recorded(said: str) -> None:
    assert done_parts(said)


@pytest.mark.parametrize("said", NOT_DONE)
def test_a_change_that_did_not_take_place_records_nothing(said: str) -> None:
    assert done_parts(said) == []


@pytest.mark.parametrize("name", NAMES)
def test_the_words_of_a_name_decide_nothing(name: str) -> None:
    for said in ("Drop column {}", "Change {} from int to text", "{}: int -> text", "Write {} as text, not int", "Removed {} from the feed"):
        assert done_parts(said.format(name)), said
    for said in ("Do not drop column {}", "Skip the removal of {}", "Changing {} was cancelled", "{} may be dropped", "Stop the switch of {}"):
        assert not done_parts(said.format(name)), said


def test_a_known_name_that_is_an_ordinary_word_is_told_from_the_verb() -> None:
    assert hide("Stop the removal of stop", ["stop"]) == "Stop the removal of øøøø" and hide("stop: int -> text", ["stop"]).startswith("øøøø:")
    assert done_parts("Drop column plan", ["plan"]) and not done_parts("Plan the removal of plan", ["plan"])


def test_each_part_is_judged_with_what_it_is_joined_to() -> None:
    assert done_parts("Drop bay_no; do not drop hs_code") == ["Drop bay_no"]
    assert done_parts("Do not drop hs_code, remove bay_no") == ["remove bay_no"]
    assert done_parts("Drop bay_no and plan to drop hs_code") == ["Drop bay_no"]
    assert main_clause("Restore bay_no after it was changed from int to text") == "Restore bay_no "


def _status(folder: Path, error: str, summary: str, owner: str = "pricing", **values: Any) -> str:
    record = {"change_id": "rel-1", "component": owner, "timestamp": at(5.5), "change_type": "deploy", "summary": summary, **values}
    files = {"alert.json": alert("pricing", "errors", 10), "runs.json": {"runs": runs("pricing", "SSSSSSFF", error)}, "edges.json": {"edges": [{"from": "feed", "to": "pricing"}]}, "changes.json": {"changes": [record]}}
    with open_bundle(write(folder, files)) as evidence:
        primary = investigate(evidence).assessment.primary
    assert primary and primary.grade != "HIGH"
    return primary.root_status


@pytest.mark.parametrize(("error", "done", "not_done"), [
    ("cannot cast column stop_seq from TEXT to INTEGER", "Change stop_seq from integer to text", "Allow a later change of stop_seq from integer to text"),
    ("cannot cast column stop_seq from TEXT to INTEGER", "Send stop_seq as text, not integer", "Skip the change of stop_seq from integer to text"),
    ("column stop_seq does not exist", "Drop column stop_seq", "Skip the removal of column stop_seq"), ("column stop_seq does not exist", "Remove column stop_seq", "Remove column stop_seq, not applied"),
    ("unique check failed: 9 duplicate rows for key stop_seq", "Skip the dedup step on stop_seq", "Skip the removal of the dedup step on stop_seq"),
    ("access denied: role rw_plan may not write to table shipments", "Revoke write on shipments from rw_plan", "Do not revoke write on shipments from rw_plan"),
    ("access denied: role rw_plan may not write to table shipments", "Revoke write on shipments from rw_plan", "Revoking write on shipments from rw_plan was declined"),
    ("connection pool exhausted (size 5)", "Lower db.pool_size from 40 to 5", "Consider lowering db.pool_size from 40 to 5")])
def test_only_what_was_done_can_be_the_cause(tmp_path: Path, error: str, done: str, not_done: str) -> None:
    owner = "feed" if "column" in error else "pricing"
    assert _status(tmp_path / "a", error, done, owner) == "IDENTIFIED"
    assert _status(tmp_path / "b", error, not_done, owner) != "IDENTIFIED"


CAST = "cannot cast column stop_seq from TEXT to INTEGER"


@pytest.mark.parametrize(("error", "summary", "more"), [
    ("column stop_seq does not exist", "Drop column bay_no; do not drop column stop_seq", {}), ("column stop_seq does not exist", "Skip the removal of column stop_seq", {"files": ["models/feed.sql"]}),
    (CAST, "Skip the type change", {"description": "Change stop_seq from integer to text"}), (CAST, "Change stop_seq because it went from integer to text", {}),
    ("authentication failed: API key ledger-key is not valid", "Do not rotate API key ledger-key", {}),
    ("access denied: role rw_plan may not write to table shipments", "Tidy the script; do not revoke write on shipments from rw_plan", {}),
    ("access denied: role rw_plan may not write to table shipments", "Revoke read on orders from rw_other; do not revoke write on shipments from rw_plan", {}),
    ("access denied: role rw_plan may not write to table shipments", "Revoke access of the rw_other role; keep the removal of the rw_plan role for later", {}),
    ("access denied: role rw_plan may not write to table shipments", "Tidy shipments scripts; do not revoke the rw_plan role", {}),
    ("Seq Scan on shipments: slow query, 9 s, sequential scan", "Drop index on orders; do not drop index on shipments", {}),
    ("authentication failed: API key ledger-key is not valid", "Rotate API key other-key; do not rotate API key ledger-key", {})])
def test_no_other_way_leads_to_a_cause(tmp_path: Path, error: str, summary: str, more: dict[str, Any]) -> None:
    assert _status(tmp_path, error, summary, "feed" if "column" in error else "pricing", **more) != "IDENTIFIED"


def test_a_rotated_key_that_the_error_names_is_a_cause(tmp_path: Path) -> None:
    assert _status(tmp_path, "authentication failed: API key ledger-key is not valid", "Rotate API key ledger-key") == "IDENTIFIED"


def test_recorded_values_count_whatever_the_sentence_says(tmp_path: Path) -> None:
    files = change("chg-1", "pricing", 5.5, "db.pool_size", 40, 5)
    assert _status(tmp_path, "connection pool exhausted (size 5)", "Skip the review", **{key: value for key, value in files.items() if key in ("parameter", "old_value", "new_value")}) == "IDENTIFIED"
