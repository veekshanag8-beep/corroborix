"""DEVELOPMENT cases for the evidence that shows a change was in effect. A description alone carries a diagnosis only if every word of it is understood.

Written together with the rules, so that they pass says nothing about records of others. All evidence is SIMULATED.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest
from adaptive_helpers import write
from test_change_statements import _status
from test_scenarios import alert, at, runs

from corroborix.agent import investigate
from corroborix.intake import open_bundle
from corroborix.intake.model import Observation
from corroborix.reasoning.backing import backing, place, recorded_values
from corroborix.reasoning.occurrence import doubted, judge, limited, outside, plain

COLUMN, TYPE, POOL = "column stop_seq does not exist", "cannot cast column stop_seq from TEXT to INTEGER", "could not obtain a connection: connection pool exhausted (size 5)"
CLEAR, WIDE, ODD = "Dropped column stop_seq", "Dropped column stop_seq for the stakeholders", "Column stop_seq bit the dust"
STRANGE = "Dropped column stop_seq, zorblaxly"  # a word that is not understood, and no phrase that may say where
DIFF, OTHER_DIFF = "--- a/feed.sql\n+++ b/feed.sql\n-  stop_seq,\n+  -- gone\n", "-  bay_no,\n+  -- gone\n"
VALUES = {"parameter": "db.pool_size", "old_value": 40, "new_value": 5}

RELIED_ON = ["Dropped {} from the feed", "Drop {} from the export table", "Removed {} from the payload yesterday", "{} was removed from the feed on Monday", "Renamed {} to seal_ref in production", "The removal of {} went live at 09:10", "Changed {} from integer to text in the loader",
             "We dropped {} because nobody read it", "Bob dropped {}", "Dropped {} in release 7", "Rewrite the parser of {} for speed", "Dropped {} and bay_no from the feed", "fix: drop {}", "Drop unused column {} (OPS-12)", "Dropped {} on all hosts", "Dropped {} and added tests", "Dropped {} but kept bay_no",
             "Did not touch bay_no; dropped {}", "Dropped {}, although one reviewer objected"]
NEEDS_A_FACT = ["Dropped {} during the offsite", "Dropped {} for the photo", "Dropped {} in our thoughts", "Dropped {} for a colleague", "Dropped {} using a toy", "Dropped {} with the emulator", "Dropped {} for EMEA", "Dropped {} on the shadow pipeline", "Dropped {} in the blue environment", "Dropped {} for ten minutes",
                "Dropped {} for an hour", "Dropped {} to see what happens", "Dropped {}; it was only a joke", "Dropped {}. Just kidding.", "Dropped {} from memory", "Dropped {} in the old cluster", "Dropped {} on the empty table", "Dropped {} on the backup host", "Dropped {} in the archive",
                "Dropped {} from the temporary table", "Dropped {} because the simulator complained", "Dropped {} in region two of twelve", "Dropped {} on 1 of 3 nodes", "Dropped {} for one customer", "Dropped {} for the length of the call"]


@pytest.mark.parametrize("name", ["seal_no", "stop_seq", "test_ref"])
def test_a_description_alone_is_relied_on_only_if_all_of_it_is_understood(name: str) -> None:
    def relied(said: str) -> bool:
        return judge(said.format(name), [name]).shown and plain(said.format(name), [name])

    assert [said for said in RELIED_ON if not relied(said)] == [] and [said for said in NEEDS_A_FACT if relied(said)] == []


def test_a_word_of_the_evidence_is_known_and_a_long_text_is_not_plain() -> None:
    assert not plain("Rotated the key for the zorblax feed") and plain("Rotated the key for the zorblax feed", known={"zorblax"})
    assert not plain("Dropped seal_no " + "from the feed " * 60, ["seal_no"])


@pytest.mark.parametrize(("error", "said", "record", "found"), [
    # the sentence alone
    (COLUMN, CLEAR, {}, True), (COLUMN, WIDE, {}, False), (COLUMN, ODD, {}, False), (COLUMN, "Dropped column stop_seq during the hackathon", {}, False),
    # a fact of its own beside a sentence that is not fully understood
    (COLUMN, STRANGE, {}, False), (COLUMN, STRANGE, {"status": "deployed"}, True), (COLUMN, WIDE, {"environment": "production"}, True), (COLUMN, STRANGE, {"diff": DIFF}, True),
    # a phrase that may say where it was made needs a record of where
    (COLUMN, WIDE, {"status": "deployed"}, False), (COLUMN, WIDE, {"diff": DIFF}, False), (COLUMN, WIDE, {"status": "deployed", "diff": DIFF}, True), (COLUMN, WIDE, {"diff": OTHER_DIFF}, False), (COLUMN, WIDE, {"status": "merged"}, False),
    # a sentence that does not state it needs to know what was changed and that it was deployed
    (COLUMN, ODD, {"diff": DIFF}, False), (COLUMN, ODD, {"status": "deployed"}, False), (COLUMN, ODD, {"diff": DIFF, "status": "deployed"}, True), (COLUMN, "Talked through dropping column stop_seq", {"diff": DIFF}, False),
    # words that place it elsewhere, limit it or deny it
    (COLUMN, "Dropped column stop_seq in my branch", {"status": "deployed"}, False), (COLUMN, "Dropped column stop_seq in the simulator", {"diff": DIFF, "status": "deployed"}, False), (COLUMN, "Dropped column stop_seq as a pilot", {"status": "deployed"}, False),
    (COLUMN, "Dropped column stop_seq only on paper", {"diff": DIFF, "status": "deployed"}, False), (COLUMN, "Dropped column stop_seq for one customer", {"status": "deployed"}, False), (COLUMN, "Drop column stop_seq: vetoed by the data team", {"diff": DIFF, "status": "deployed"}, False),
    # what the record itself holds against it
    (COLUMN, CLEAR, {"environment": "staging"}, False), (COLUMN, CLEAR, {"environment": "pre-production"}, False), (COLUMN, CLEAR, {"environment": "PROD"}, True), (COLUMN, CLEAR, {"labels": {"env": "qa"}}, False), (COLUMN, CLEAR, {"environment": "staging", "diff": DIFF}, False),
    (COLUMN, CLEAR, {"branch": "feature/x"}, False), (COLUMN, CLEAR, {"branch": "main"}, True), (COLUMN, CLEAR, {"branch": "feature/x", "status": "deployed"}, True), (COLUMN, CLEAR, {"dry_run": True}, False), (COLUMN, CLEAR, {"rollout_percent": 5}, False),
    (COLUMN, CLEAR, {"rollout_percent": 100}, True), (COLUMN, CLEAR, {"deployed_at": at(9.5)}, False), (COLUMN, CLEAR, {"deployed_at": at(5.6)}, True), (COLUMN, CLEAR, {"scheduled_for": "2026-12-02T12:00:00Z"}, False),
    # recorded values
    (POOL, "Lower the pool", VALUES, True), (POOL, "Cost saving", VALUES, True), (POOL, "Tuned things for the stakeholders", VALUES, True), (POOL, "Lower the pool in staging", VALUES, False), (POOL, "Lower the pool for the pilot customer", VALUES, False), (POOL, "Probably lowered the pool", VALUES, False),
    (POOL, "Probably lowered the pool", {**VALUES, "status": "applied"}, True), (POOL, "Lower the pool", {**VALUES, "environment": "staging"}, False), (POOL, "Lower the pool", {**VALUES, "dry_run": True}, False), (POOL, "Lower the pool", {**VALUES, "branch": "feature/pool"}, False),
    (POOL, "Tuned things for the stakeholders", {"parameter": "db.pool_size", "new_value": 5}, False),
    # numbers that only the sentence states are not recorded values
    (POOL, "Lower db.pool_size from 40 to 5", {}, True), (POOL, "Lower db.pool_size from 40 to 5 during the hackathon", {}, False), (POOL, "Lower db.pool_size from 40 to 5 for the stakeholders", {"parameter": "db.pool_size"}, False),
    (TYPE, "Schema work for the stakeholders", {"field": "stop_seq", "old_value": "integer", "new_value": "text"}, True), (TYPE, "Change stop_seq from integer to text in the simulator", {"status": "deployed"}, False)])
def test_what_shows_that_a_change_was_in_effect(tmp_path: Path, error: str, said: str, record: dict[str, Any], found: bool) -> None:
    assert (_status(tmp_path, error, said, "pricing" if error == POOL else "feed", **record) == "IDENTIFIED") is found


def test_facts_do_not_make_a_change_the_cause(tmp_path: Path) -> None:
    facts = {"status": "deployed", "environment": "production"}
    assert _status(tmp_path / "a", COLUMN, "Dropped column bay_no", "feed", **facts) != "IDENTIFIED"
    assert _status(tmp_path / "b", COLUMN, "Tidy column stop_seq", "feed", **facts) != "IDENTIFIED"
    assert _status(tmp_path / "c", POOL, "Raise the pool", "pricing", **facts, parameter="db.pool_size", old_value=5, new_value=40) != "IDENTIFIED"
    assert _status(tmp_path / "d", COLUMN, CLEAR, "stranger", **facts) != "IDENTIFIED"


def _primary(folder: Path, change: dict[str, Any], **where: str) -> Any:
    record = {"change_id": "rel-1", "component": "feed", "timestamp": at(5.5), "change_type": "deploy", **change}
    failed = [{**run, **where} for run in runs("pricing", "SSSSSSFF", COLUMN)]
    files = {"alert.json": alert("pricing", "errors", 10), "runs.json": {"runs": failed}, "edges.json": {"edges": [{"from": "feed", "to": "pricing"}]}, "changes.json": {"changes": [record]}}
    with open_bundle(write(folder, files)) as evidence:
        return investigate(evidence).assessment


def test_the_environment_of_the_change_has_to_be_that_of_the_failure(tmp_path: Path) -> None:
    for n, (made, failed, status) in enumerate((("staging", "staging", True), ("staging", "production", False), ("production", "staging", False), ("prod", "production", True))):
        primary = _primary(tmp_path / str(n), {"summary": CLEAR, "environment": made}, environment=failed).primary
        assert (primary.root_status == "IDENTIFIED") is status, (made, failed)


def test_a_suspicion_says_what_would_settle_it(tmp_path: Path) -> None:
    found = _primary(tmp_path, {"summary": WIDE})
    assert found.primary.root_status == "SUSPECTED" and found.primary.trigger and found.primary.trigger.doubtful and found.primary.grade == "LOW"
    assert "not all of it is understood" in found.primary.trigger.check("compatibility").explanation
    assert any("deployment status, the old and the new value, or its diff" in item for item in found.missing)


def test_a_diff_counts_only_if_it_belongs_to_the_change_and_touches_the_thing() -> None:
    def level(change: dict[str, Any], code: dict[str, Any]) -> str:
        made = Observation("c1", "change", "changes.json", ts=datetime(2027, 1, 4, tzinfo=timezone.utc), component="feed", data={"summary": STRANGE, **change})
        return backing(made, [Observation("d1", "code", "x.diff", data=code)], ["stop_seq"], ["stop_seq"], set(), None, set()).level

    assert level({"commit": "abc"}, {"commit": "abc", "diff": DIFF}) == "RECORDED"
    assert level({"commit": "abc"}, {"commit": "def", "diff": DIFF}) == level({"commit": "abc"}, {"diff": DIFF}) == level({"commit": "abc"}, {"commit": "abc", "diff": OTHER_DIFF}) == "OPEN"
    assert level({"files": ["models/stop_seq.sql"]}, {}) == "RECORDED" and level({"files": ["models/bay_no.sql"]}, {}) == "OPEN"


def test_the_level_follows_from_the_record() -> None:
    def level(**data: Any) -> str:
        return backing(Observation("c1", "change", "changes.json", ts=datetime(2027, 1, 4, tzinfo=timezone.utc), component="feed", data={"summary": CLEAR, **data}), [], ["stop_seq"], ["stop_seq"], set(), None, set()).level

    assert (level(), level(status="deployed"), level(summary=WIDE), level(status="cancelled"), level(status="rolled_back"), level(status="failed")) == ("PLAIN", "RECORDED", "OPEN", "DENIED", "DENIED", "DENIED")
    assert (level(summary=WIDE, new_value=5), level(summary=WIDE, old_value=5, new_value=5), level(summary=WIDE, old_value=40, new_value=5)) == ("OPEN", "OPEN", "RECORDED")
    assert level(summary="Lower stop_seq from 40 to 5 for the stakeholders") == "OPEN"


def test_unknown_words_may_name_the_object_but_not_follow_the_thing() -> None:
    assert plain("Join zorblax rates without seal_no", ["seal_no"]) and not plain("Dropped seal_no from the zorblax", ["seal_no"])
    assert not plain("Dropped seal_no; zorblax complained", ["seal_no"])


def test_the_small_questions() -> None:
    change = Observation("c1", "change", "changes.json", data={"summary": "from 40 to 5", "parameter": "x"})
    assert recorded_values(change) == (None, None)
    assert [place(Observation("c", "change", "x", data=data)) for data in ({"env": "PRD"}, {"stage": "Staging"}, {"metadata": {"environment": "eu-prod-1"}}, {"environment": "blue"}, {"environment": "non-prod"})] == ["production", "staging", "production", "", "non-prod"]
    assert outside("Lowered it in the sandbox") and not outside("Lowered it in staging and production") and not outside("Lowered it in the feed")
    assert (limited("Dropped it only on paper"), limited("Dropped it for one customer"), limited("Dropped it from the feed")) == ("PLACED", "PARTLY", "")
    assert doubted("Probably lowered it") and not doubted("Cost saving") and not doubted("Lowered it")
