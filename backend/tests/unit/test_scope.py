"""DEVELOPMENT cases: a phrase that says where, for whom or by what means a change was made needs a fact on record. All evidence is SIMULATED."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from test_change_statements import _status

from corroborix.reasoning.occurrence import qualified

COLUMN, POOL = "column stop_seq does not exist", "could not obtain a connection: connection pool exhausted (size 5)"
NAMES_ONLY = ["Dropped {}", "Drop column {}", "{} was dropped", "The removal of {} went live", "Changed {} from integer to text", "Write {} as text instead of integer", "Renamed {} to crate_no", "Renamed {} to crate", "Dropped {} on Monday", "Dropped {} at 08:10 UTC", "Dropped {} on 2027-03-03", "Drop the index on {}",
              "Remove the dedup step on {}", "Lowered {} from 40 to 5", "{} was dropped by the team", "Dropped {} because nobody in the team read it", "Dropped {} and restarted the loader", "Dropped {} as planned", "Dropped {} without a fallback", "Dropped {} after the review", "Dropped {} by accident", "Dropped {}. The docs are in the wiki."]
SAYS_WHERE = ["Dropped {} from the feed", "Dropped {} in production", "Dropped {} on host 7", "Dropped {} in version 9", "Dropped {} for the owners", "Dropped {} using the loader", "Dropped {} via the api", "Dropped {} with the loader", "Dropped {} upstream", "Dropped {} everywhere", "In release 7 we dropped {}",
              "Dropped {} on behalf of the owners", "Dropped {} throughout the feed", "{} was dropped in the new cluster", "The removal of {} went live on zone 3", "Changed {} from integer to text in the loader", "Dropped the index on {} in the new cluster", "Dropped {} from the flurb", "Dropped {} inside the gronk"]


@pytest.mark.parametrize("name", ["pallet_no", "stop_seq", "in_use"])
def test_the_form_of_a_phrase_decides_and_not_its_words(name: str) -> None:
    assert [said for said in NAMES_ONLY if qualified(said.format(name), [name])] == []
    assert [said for said in SAYS_WHERE if not qualified(said.format(name), [name])] == []


def test_the_names_of_the_evidence_are_no_places() -> None:
    assert qualified("Revoked write on shipments from rw_plan", ["rw_plan"]) and not qualified("Revoked write on shipments from rw_plan", ["rw_plan"], ["shipments"])
    assert not qualified("Rotated the key for the partner gateway") and qualified("Rotated the key for the partner gateway on host 7")


@pytest.mark.parametrize(("said", "record", "found"), [
    ("Dropped column stop_seq", {}, True), ("Dropped column stop_seq from the export", {}, False), ("Dropped column stop_seq from the feed", {}, True),  # the changed component is called "feed"
    ("Dropped column stop_seq on host 7", {}, False), ("Dropped column stop_seq in production", {}, False),
    # a status or a diff does not say where. The environment on record does, and so do both of them together
    ("Dropped column stop_seq from the export", {"status": "deployed"}, False), ("Dropped column stop_seq from the export", {"diff": "-  stop_seq,\n"}, False), ("Dropped column stop_seq from the export", {"diff": "-  stop_seq,\n", "status": "deployed"}, True),
    ("Dropped column stop_seq from the export", {"environment": "production"}, True), ("Dropped column stop_seq from the export", {"environment": "staging", "status": "deployed"}, False),
    ("Dropped column stop_seq in my branch", {"environment": "production"}, False), ("Dropped column stop_seq from the export", {"environment": "production", "deployed_at": "2026-12-02T00:00:00Z"}, False)])
def test_a_place_needs_a_fact_that_fits(tmp_path: Path, said: str, record: dict[str, Any], found: bool) -> None:
    assert (_status(tmp_path, COLUMN, said, "feed", **record) == "IDENTIFIED") is found


def test_what_the_failure_names_is_no_place(tmp_path: Path) -> None:
    refused = "permission denied: role rw_plan cannot SELECT on table invoices"
    assert _status(tmp_path / "a", refused, "Revoke select on invoices from rw_plan") == "IDENTIFIED" != _status(tmp_path / "b", refused, "Revoke select on parcels from rw_plan")


def test_recorded_values_need_no_sentence_and_a_fact_is_still_no_cause(tmp_path: Path) -> None:
    assert _status(tmp_path / "a", POOL, "Lower the pool of the loader", parameter="db.pool_size", old_value=40, new_value=5) == "IDENTIFIED"
    assert _status(tmp_path / "b", COLUMN, "Dropped column bay_no from the export", "feed", environment="production", status="deployed") != "IDENTIFIED"
