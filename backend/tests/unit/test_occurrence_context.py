"""DEVELOPMENT sentences: written together with the rules, so that they pass says nothing about sentences of others.

What stands behind the thing can take a statement back, and every completed form of a change reaches the rules that ask what kind of change it was.
All evidence is SIMULATED.
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest
from test_change_statements import _status
from test_occurrence import COLUMN, KEY, REFUSED, SLOW, TYPE

from corroborix.reasoning.occurrence import as_action, completed_parts, hide, judge, occurrence

MADE = [
    "Dropped column {} from the feed yesterday", "Dropped column {} in production", "Dropped column {} in prod at 09:10", "Dropped column {} on the reporting cluster", "Dropped column {} on all hosts",
    "Dropped column {} from the nightly export", "Removed {} from the customer payload", "Dropped column {} in release 7", "Dropped column {} during the maintenance window", "Dropped column {} on Monday", "Dropped column {} last week",
    "Dropped column {} two days ago", "Dropped column {} by accident", "Dropped column {} with the new loader", "Dropped column {} for performance", "Dropped column {} everywhere", "Dropped column {} for all customers",
    "Dropped column {} in both regions", "Drop column {} from the feed", "Drop column {} in release 7", "Drop column {} from the ledger table and reload it", "Drop column {} with the 7.1 rollout",
    "Changed {} from integer to text in the feed", "Changed {} from integer to text on 3 March", "Renamed {} to crate_no in the export", "Moved {} into the header record", "{} was dropped in production this morning",
    "{} was dropped on 2027-03-03 at 08:00", "{} was removed from the feed by the producer", "The removal of {} went live in production at 08:10", "The removal of {} is done on all nodes", "Deployed the removal of {} to the live cluster",
    "In production we dropped {}", "On Tuesday the team dropped {}", "This morning Ana removed {} from the feed", "Dropped column {} in staging and in production", "Dropped {} from staging tables and production tables", "Lower {} to 5",
    "Set {} to 5 on all workers", "Lowered {} from 40 to 5 for cost reasons", "Reduced {} by half", "Dropped {} without a fallback", "Reduce {} pool size", "Tightened {} access rules", "Removed {} from the group",
    "Dropped {} per ticket OPS-9", "Dropped {} from invoices", "Dropped {} from dim table gates", "Dropped {} from the parcels feed after the review", "Dropped {} on the primary", "Dropped {} from the API response",
    "Dropped {} at the producer", "Dropped {} upstream", "{} dropped upstream", "Dropped {} in version 4", "Dropped {} as requested by the owners", "Dropped {} at the request of finance", "Dropped {} to save space",
    "Dropped {} in favour of dock_no", "Dropped {} in one go", "Dropped {} in place", "Dropped {} in the night of 3 March", "Dropped {} at the same time as bay_no", "Dropped {} in line with the contract", "Dropped {} on request",
    "Dropped {} right away", "Dropped {} with immediate effect", "Dropped {} in the course of the cleanup", "The feed team dropped {} in the 7.2 release", "Changed the type of {} to text", "Changed {} to text in the loader",
    "Rotated key {} on the gateway", "Rotated {} in the vault", "Revoked access of {} to shipments in production", "Dropped the index on {} in the orders database", "{} was dropped along with its index",
    "{} was dropped from the feed, the loader still reads it", "Replaced {} with dock_no in the export", "Replaced {} by dock_no", "Dropped {} in the live environment", "Dropped {} for real",
    "Dropped {} from the shipments topic on 4 March at 07:30", "Dropped {} from production for good", "The removal of {} from the feed is live", "The rename of {} to route was released in 6.1",
    "Renaming {} to route is done in all consumers", "Ana dropped {} in production after a review", "We removed {} from the feed and reloaded the table", "Dropped {} and bay_no from the feed", "Deployed to production: drop {}",
    "Rolled out to all regions: {} removed", "Dropped {} in production, staging follows tomorrow", "Dropped {} in production; the docs will follow", "Dropped {} from the schema registry", "Took {} out of the feed",
    "Changed {} from integer to text for all consumers", "{} was changed from integer to text by the producer in release 6", "Set the type of {} to text", "Revoked {} on the live cluster", "Lowered the limit of {} from 40 to 5",
    "The limit of {} was lowered from 40 to 5 on all hosts", "Dropped {} from the shipment records in production", "Dropped {} from the customs interface", "Dropped {} on the message bus", "Dropped {} from the data contract",
    "Dropped {} from the header", "Dropped {} from the serializer", "Dropped {} for legal reasons", "Dropped {} through the admin console", "Dropped {} over the API", "Dropped {} in two steps", "Dropped {} after three warnings",
    "Dropped {} in week 9", "Dropped {} in both exports", "Dropped {} from the main feed", "Changed {} from integer to text in the source system", "{} removed from production tables"]
NOT_MADE = [  # not in production, not yet, not really, or not clear
    "Dropped column {} on a feature branch", "Dropped column {} on my laptop", "Dropped column {} on the test cluster", "Dropped column {} in the dev database", "Dropped column {} in UAT", "Dropped column {} for the demo",
    "Dropped column {} in the mock-up", "Dropped column {} in the spec", "Dropped column {} from the proposal", "Dropped column {} from the requirements", "Dropped column {} from the wishlist",
    "Dropped column {} from the agenda of Friday", "Dropped column {} from our plans", "Dropped column {} from the minutes", "Dropped column {} from the slide", "Dropped column {} in the migration draft",
    "Dropped column {} in the local copy", "Dropped column {} in theory", "Dropped column {} in principle", "Dropped column {} in spirit", "Dropped column {} in our heads", "Dropped column {} on a whiteboard",
    "Dropped column {} in the pull request", "Dropped column {} in the feature flag preview", "Dropped column {} on a replica used for tests", "Dropped column {} for one test run", "Dropped column {} as an experiment",
    "Dropped column {} as a thought experiment", "Dropped column {} under a flag that is off", "Dropped column {} behind a disabled flag", "Drop column {} on Monday", "Drop column {} this weekend", "Drop column {} at midnight",
    "Drop column {} during the May freeze", "Drop column {} within the week", "Drop column {} in two weeks", "Drop column {} after go-live", "Drop column {} before Easter", "Drop column {} in phase two",
    "Drop column {} as soon as possible", "Drop column {} when convenient", "Drop column {} for discussion", "Drop column {} from scope", "Drop column {} under discussion", "Drop column {} subject to review",
    "Drop column {} against advice?", "In my fork we dropped {}", "In the draft, {} was dropped", "On the test cluster {} was dropped", "In staging the team removed {}", "{} was dropped on the test cluster", "{} was dropped in the design",
    "{} was removed from the backlog", "The removal of {} is done in staging", "The removal of {} went live in the sandbox", "Deployed the removal of {} to staging", "Rolled out the removal of {} to the canary",
    "Changed {} from integer to text in the design", "Changed {} from integer to text in my branch", "Revoked access to {} in the test account", "Dropped {} from the conversation", "Moved {} to the backlog", "Moved {} to the next sprint",
    "Moved {} to Friday", "Set {} to be dropped", "Dropped {} from the shortlist", "Dropped {} from my notes", "Dropped {} from the estimate", "Dropped {} from the drawing", "Dropped {} from the roadmap for 2027",
    "Dropped {} in the sprint", "Dropped {} in the workshop", "Dropped {} in the simulator", "Dropped {} on a test instance", "Dropped {} on the staging cluster", "Dropped {} on the QA host", "Dropped {} on the sandbox database",
    "Dropped {} in the test feed", "Dropped {} in the demo environment", "Dropped {} in the training environment", "Dropped {} in non-production", "Dropped {} in pre-production", "Dropped {} in preprod", "Dropped {} outside production",
    "Dropped {} in the shadow table only", "Dropped {} in a scratch schema", "Dropped {} in a temporary copy", "Dropped {} in a forked repo", "Dropped {} in the PR", "Dropped {} in the merge request",
    "Dropped {} in our proposal to finance", "Dropped {} in a hypothetical setup", "Dropped {} in the worst case", "Dropped {} in a dream", "Dropped {} for argument's sake", "Dropped {} for the exercise", "Dropped {} as part of a drill",
    "Dropped {} as part of the test", "Dropped {} by way of example", "Dropped {} with the flag off", "Drop {} next", "Drop {} first thing tomorrow", "Drop {} in the May release", "Drop {} in the next version",
    "Drop {} in an upcoming release", "Drop {} in future", "Drop {} at some point", "Drop {} in due course", "Drop {} on demand", "Drop {} for now?", "Drop {} per default in v9 (planned)", "{} dropped in staging",
    "{} was dropped in pre-production", "{} was dropped on a clone of production", "{} is dropped on Friday", "{} gets dropped on Friday", "The removal of {} went live in pre-production", "The removal of {} is live on the test cluster",
    "Changed the type of {} to text in staging", "Rotated key {} in the test vault", "Revoked access of {} in the sandbox", "Dropped {} in staging, production follows tomorrow", "Dropped {} in staging; production is next",
    "Dropped {} in my branch and opened a pull request", "Dropped {} in the branch, merge is pending", "Deployed to staging: drop {}", "Rolled out to the sandbox: {} removed", "Dropped {} in the config of the test cluster",
    "Dropped {} from the feed in my branch", "Dropped {} from the feed on staging", "Dropped {} from the feed for the test", "Drop {} from the feed tonight", "Drop {} from the feed on Friday", "Dropped {} from the feed in the design",
    "The removal of {} from the feed went live on staging", "{} was removed from the feed in the prototype", "{} removed from the feed in my fork", "Changed {} from integer to text on the test cluster",
    "Changed {} from integer to text in the branch for release 7", "Locally dropped {}", "Dropped {} locally", "Dropped {} virtually", "Dropped {} temporarily in a notebook", "Dropped {} experimentally", "Dropped {} (branch only)",
    "Dropped {} [staging]", "Dropped {} - on staging", "Dropped {}, on staging only", "Dropped {}, but only in my branch", "Dropped {}. Only in staging so far.", "Dropped {}. Production is still to come.", "[staging] Dropped {}",
    "staging: dropped {}", "Test: dropped {}", "Branch feature-x: drop {}", "PR (draft): drop {}", "Not in production yet: drop {}", "Dropped {}, not in production", "Dropped {} everywhere but in production",
    "Dropped {} except in production", "Dropped {} from the kickoff deck", "Dropped {} from the wording", "Dropped {} from the user story", "Dropped {} from the acceptance criteria", "Dropped {} from the backlog table",
    "Dropped {} from the ticket fields", "Dropped {} from the test data", "Dropped {} in the test table", "Dropped {} in the draft schema", "Dropped {} in the proposed schema", "Dropped {} in the planned release",
    "Dropped {} in the target design", "Dropped {} in the future schema", "Dropped {} in the example payload", "Dropped {} in the mocked API", "Dropped {} in the documentation of the feed", "Dropped {} in the comments of the code",
    "Dropped {} in the archived version", "Dropped {} in the staging tables", "Dropped {} from the dev feed", "Dropped {} on dev and test", "Dropped {} on the dev, test and QA clusters", "Dropped {} from the copy of the feed",
    "Dropped {} on the disaster recovery drill cluster", "Dropped {} in the customer's test system", "Dropped {} in the vendor's sandbox", "Dropped {} in the unreleased build", "Dropped {} in the unmerged change",
    "Dropped {} in an open change", "Dropped {} in a rejected commit", "Dropped {} in a commit that was never deployed", "Dropped {} in version 9, which is not out yet", "Dropped {} in release 9 (unreleased)",
    "Dropped {} in the release candidate", "Dropped {} in the beta", "Dropped {} in the pilot release", "Dropped {} in a private build"]


@pytest.mark.parametrize("name", ["pallet_no", "stop_seq", "plan_ref"])
def test_a_place_or_time_that_fits_keeps_a_change_completed(name: str) -> None:
    assert [said for said in MADE if not judge(said.format(name), [name]).shown] == []


@pytest.mark.parametrize("name", ["pallet_no", "stop_seq", "plan_ref"])
def test_any_other_place_or_time_leaves_it_open(name: str) -> None:
    assert [said for said in NOT_MADE if judge(said.format(name), [name]).shown] == []


def test_an_unknown_place_is_not_guessed() -> None:
    for place in ("in the flurb", "from the gronk", "on a zibble", "at the blee"):
        assert occurrence(f"Dropped column pallet_no {place}", ["pallet_no"]) == "UNCERTAIN", place


def test_the_place_belongs_to_its_own_action() -> None:
    said = "Dropped bay_no in my branch; dropped hs_code in production"
    assert (occurrence(said, ["bay_no"]), occurrence(said, ["hs_code"])) == ("UNCERTAIN", "COMPLETED")
    said = "Dropped bay_no from the feed but not hs_code"
    assert (occurrence(said, ["bay_no"]), occurrence(said, ["hs_code"])) == ("COMPLETED", "NOT_COMPLETED")


def test_a_number_is_not_a_hidden_name() -> None:
    assert hide("Drop stop_seq: 0 of 3 steps", ["stop_seq"]) == "Drop øøøøøøøø: 0 of 3 steps" and hide("Ø stop", []) == "O stop"
    assert occurrence("Drop stop_seq: 0 of 3 steps done", ["stop_seq"]) != "COMPLETED"


# -- the same change in other words -------------------------------------------------------------------------
USED = [
    (TYPE, "feed", [
        "The change of stop_seq from integer to text went live", "The change of stop_seq from integer to text is complete", "Executed the change of stop_seq from integer to text",
        "Our operator changed stop_seq from integer to text on 3 March", "The migration that changed stop_seq from integer to text finished", "stop_seq was changed from integer to text", "stop_seq has been converted from integer to text",
        "The conversion of stop_seq from integer to text is done", "The type of stop_seq was changed from integer to text", "Rolled out the switch of stop_seq from integer to text", "stop_seq is now sent as text instead of integer",
        "The producer now emits stop_seq as text instead of integer", "Ana switched stop_seq from integer to text", "The type change of stop_seq from integer to text took effect",
        "Deployed release 9, which changes stop_seq from integer to text", "Type change of stop_seq from integer to text"]),
    (REFUSED, "pricing", [
        "The revocation of write on shipments from rw_plan went live", "The revocation of write on shipments from rw_plan was deployed", "Write on shipments was revoked from rw_plan", "Write on shipments is now revoked from rw_plan",
        "Write access on shipments was withdrawn from rw_plan", "rw_plan lost write access on shipments", "The removal of write access on shipments from rw_plan is complete", "Withdrew write on shipments from rw_plan",
        "Took write access on shipments away from rw_plan", "Ana revoked write on shipments from rw_plan", "Executed the revocation of write on shipments from rw_plan", "Revocation of write on shipments from rw_plan",
        "The migration that revoked write on shipments from rw_plan finished"]),
    (KEY, "pricing", [
        "The rotation of API key ledger-key is complete", "API key ledger-key was rotated", "Rolled out the rotation of API key ledger-key", "The replacement of API key ledger-key went live", "Ana replaced API key ledger-key",
        "API key ledger-key has been renewed", "Revoked API key ledger-key", "The revocation of API key ledger-key took effect"]),
    (SLOW, "pricing", [
        "The removal of the index on shipments went live", "The index on shipments was dropped", "The index on shipments is gone", "Executed the removal of the index on shipments", "The deletion of the index on shipments is done",
        "Ana deleted the index on shipments", "The drop of the index on shipments took effect", "The migration that dropped the index on shipments finished"]),
    (COLUMN, "feed", [
        "The removal of column stop_seq went live", "Column stop_seq is gone from the feed", "The renaming of column stop_seq is complete", "The deletion of column stop_seq took effect"])]
NO_CAUSE = [  # the other direction, another thing, work about it, or not made
    (TYPE, "feed", [
        "The change of stop_seq from text to integer went live", "The documentation of the change of stop_seq from integer to text is complete", "The test of stop_seq from integer to text is done",
        "Logged the change of stop_seq from integer to text", "The change of stop_seq from integer to text is ready", "The change of bay_no from integer to text went live, stop_seq is as before",
        "The change of the label of stop_seq went live", "The change of stop_seq from integer to text went live in staging", "The change of stop_seq from date to boolean went live", "Validated stop_seq from integer to text"]),
    (REFUSED, "pricing", [
        "The grant of write on shipments to rw_plan went live", "Granted write on shipments to rw_plan", "The revocation of read on audits from rw_other went live", "The revocation of write on shipments from rw_plan is ready",
        "The review of write access on shipments for rw_plan is done", "rw_plan got write access on shipments"]),
    (KEY, "pricing", [
        "The rotation of API key mirror-key is complete", "The rotation of API key ledger-key is overdue", "Documented the rotation of API key ledger-key", "The backup of API key ledger-key is complete"]),
    (SLOW, "pricing", [
        "The creation of the index on shipments went live", "The removal of the index on visits went live", "Added an index on shipments", "The index on shipments was rebuilt", "The removal of the index on shipments was postponed"])]


@pytest.mark.parametrize(("error", "owner", "forms"), USED, ids=["type", "access", "credential", "index", "column"])
def test_every_completed_form_reaches_the_rules_for_its_kind(tmp_path: Path, error: str, owner: str, forms: list[str]) -> None:
    assert [said for n, said in enumerate(forms) if _status(tmp_path / str(n), error, said, owner) != "IDENTIFIED"] == []


@pytest.mark.parametrize(("error", "owner", "forms"), NO_CAUSE, ids=["type", "access", "credential", "index"])
def test_a_completed_change_of_another_kind_is_no_cause(tmp_path: Path, error: str, owner: str, forms: list[str]) -> None:
    assert [said for n, said in enumerate(forms) if _status(tmp_path / str(n), error, said, owner) == "IDENTIFIED"] == []


def test_the_plain_form_of_what_was_done() -> None:
    for said, plain in {"The removal of the index on shipments went live": "remove the index on shipments", "Write on shipments is now revoked from rw_plan": "revoke Write on shipments from rw_plan", "Ana dropped stop_seq": "drop stop_seq",
                        "rw_plan lost write access": "revoke write access from rw_plan", "Drop stop_seq": "Drop stop_seq", "stop_seq: int -> text": "stop_seq: int -> text"}.items():
        assert as_action(said, ["stop_seq", "rw_plan", "shipments"]) == plain


@pytest.mark.parametrize("unit", ["in prod ", "by ", "last ", "at 5 ", "with a ", "drop ", "x_y was ", "the removal of ", "dropped x_y ", "and then ", ", ", "(draft ", "two days ago "])
def test_a_hostile_text_does_not_take_long(unit: str) -> None:
    for text in (unit * (4000 // len(unit)), "dropped x_y " + unit * (3900 // len(unit)), unit * (3900 // len(unit)) + " x_y went live"):
        begun = time.perf_counter()
        judge(text, ["x_y"])
        completed_parts(text, ["x_y"])
        assert time.perf_counter() - begun < 5
