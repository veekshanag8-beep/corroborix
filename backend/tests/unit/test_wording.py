"""Everyday sentences: failures are recognised, and mentions of failure are not."""

from __future__ import annotations

import json

import pytest
from corroborix.agent import investigate
from corroborix.intake import open_bundle
from corroborix.reasoning.wording import only_mentions, plain_matches, reports_failure


@pytest.mark.parametrize(("sentence", "domain"), [
    ("The scratch drive has filled up", "infrastructure_config"),
    ("Nobody can get a connection from the pool, 40 of 40 in use, requests fail", "infrastructure_config"),
    ("The bucket refused us because the role lost its access", "auth_connectivity"),
    ("The supplier renamed a field and every row is rejected", "schema_contract"),
    ("The nightly task never started", "data_pipeline"),
])
def test_everyday_failures_are_typed(sentence, domain):
    assert reports_failure(sentence)
    matches = plain_matches(sentence)
    best = max(weight for weight, _ in matches)
    assert domain in {mechanism.domain for weight, mechanism in matches if weight == best}


@pytest.mark.parametrize("sentence", [
    "Error budget review meeting moved to Friday",
    "Raised the timeout setting to 30 seconds",
    "If the vendor API returns 503 we would fail over",
    "The old worker node was killed after being drained",
    "No records were rejected",
])
def test_mentions_are_not_failures(sentence):
    assert not reports_failure(sentence)


@pytest.mark.parametrize("sentence", [
    "Rotated the signing key and now every login is refused",
    "The outage was resolved but orders are still failing",
    "We raised the memory limit. The job was killed again an hour later.",
])
def test_harmless_words_do_not_hide_a_failure(sentence):
    assert reports_failure(sentence)
    assert not only_mentions(sentence)


def test_a_neutral_sentence_is_not_a_harmless_mention():
    """A slow-connection warning says nothing harmless, so it stays evidence."""

    assert not only_mentions("connection acquisition slow elapsed_ms=820 pool_utilization=0.71")


def _run(tmp_path, bundle):
    path = tmp_path / "case.json"
    path.write_text(json.dumps(bundle), encoding="utf-8")
    with open_bundle(path) as evidence:
        return investigate(evidence).assessment


def test_an_error_level_is_never_talked_away(tmp_path):
    result = _run(tmp_path, {"incident": {"id": "x", "name": "check", "component": "loader", "detected_at": "2027-02-03T10:10:00Z"},
                             "logs": [{"timestamp": "2027-02-03T10:05:00Z", "component": "loader", "level": "ERROR",
                                       "message": "Reviewed the error report"}]})
    assert result.triage == "CONFIRMED_INCIDENT"


def test_a_changed_type_beats_a_degraded_neighbour(tmp_path):
    """The contract error names a type. The change names the same field, so it is the cause, not the unwell feed."""

    result = _run(tmp_path, {
        "incident": {"id": "x", "name": "load failed", "component": "loader", "detected_at": "2027-02-03T10:10:00Z"},
        "logs": [{"timestamp": "2027-02-03T10:05:00Z", "component": "loader", "level": "ERROR",
                  "message": "Contract validation failed: column 'gross_mass' expected NUMERIC, received STRING"}],
        "dependencies": [{"name": "feed", "component": "loader", "direction": "upstream", "status": "DEGRADED", "timestamp": "2027-02-03T09:58:00Z"}],
        "changes": [{"change_id": "C-1", "change_type": "schema_migration", "component": "loader", "previous_version": "v1", "version": "v2",
                     "timestamp": "2027-02-03T09:45:00Z", "summary": "Producer now writes gross_mass as quoted text"}]})
    finding = result.primary
    assert finding.mechanism.id == "type_changed"
    assert finding.trigger is not None and "C-1" in finding.trigger.describe()
    assert finding.condition is None
