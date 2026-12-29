"""Changes that look like a cause and are not, each next to one that is.

Written before the rules they test. All evidence is SIMULATED and none of it is taken from an evaluation set.
A negative control must never be IDENTIFIED or lead to a proposed change. A positive control must stay IDENTIFIED.
"""

from __future__ import annotations

from typing import Any

import pytest
from test_episode_attribution import BUSY, alert, case, change, crash, deploy, log, readings, runs, watched  # noqa: F401

DUPLICATES = "duplicate rows detected: 482 duplicate values for key order_id"
TYPE_ERROR = "TypeError in build_label: unsupported operand"


def judge(package: dict[str, Any]) -> tuple[str, str, str]:
    finding = package["findings"][0]
    return finding["root_cause_status"], finding["confidence"]["grade"], finding["recommendation"]["kind"]


def clears(package: dict[str, Any]) -> None:
    status, grade, advice = judge(package)
    assert status != "IDENTIFIED" and grade != "HIGH" and advice != "PROPOSED_CHANGE", (status, package["findings"][0]["root_cause"])
    assert "SET" in str(package["findings"][0]), "a doubtful change stays visible"


def convicts(package: dict[str, Any]) -> None:
    status, _, _ = judge(package)
    assert status == "IDENTIFIED" and "SET" in package["findings"][0]["root_cause"], (status, package["findings"][0]["root_cause"])


def typed(summary: str, kind: str = "deployment", **more: Any) -> dict[str, Any]:
    return {**deploy("SET", 18, summary), "change_type": kind, **more}


def _where(summary: str) -> dict[str, str]:
    """These phrases may say where a change was made, so the record has to say it."""

    return {"environment": "production"} if summary.endswith((" for the dashboard", " from the feed", " in production")) else {}


# -- 1: a shared name --------------------------------------------------------------------------
@pytest.mark.parametrize("summary", ["docs: describe order_id in the readme", "Add a chart of order_id to the dashboard", "Add unit tests for order_id",
                                     "Add unit tests for the unique order_id check", "Fix typo in comment about order_id", "Release 3.2: log order_id on success",
                                     "Show order_id in the page footer", "Export order_id to the audit trail", "Remove the tooltip for order_id"])
def test_a_change_that_only_mentions_the_name_is_not_the_cause(case: Any, summary: str) -> None:  # noqa: F811
    clears(case(**crash(DUPLICATES, typed(summary))))


@pytest.mark.parametrize("summary", ["Drop dedup step on order_id to speed up the model", "Join tariffs without order_id", "Replace unique check of order_id by a sample",
                                     "Retry inserts of order_id after a timeout"])
def test_a_change_to_what_keeps_the_name_unique_is_still_the_cause(case: Any, summary: str) -> None:  # noqa: F811
    convicts(case(**crash(DUPLICATES, typed(summary))))


@pytest.mark.parametrize("summary", ["docs: document build_label", "Add unit tests for build_label", "test(labels): cover build_label"])
def test_documenting_or_testing_a_function_does_not_break_it(case: Any, summary: str) -> None:  # noqa: F811
    clears(case(**crash(TYPE_ERROR, typed(summary))))


@pytest.mark.parametrize("summary", ["Refactor build_label", "Support two currencies in build_label", "Fix rounding in build_label and add tests", "Fix build_label for the dashboard"])
def test_a_release_that_changed_the_crashing_function_is_still_the_cause(case: Any, summary: str) -> None:  # noqa: F811
    convicts(case(**crash(TYPE_ERROR, typed(summary, **_where(summary)))))


# -- 2: a filler word is not a name ------------------------------------------------------------
@pytest.mark.parametrize(("message", "summary", "kind"), [
    ("required column not found in input", "Do not cache results in the export field", "schema"),
    ("required field is missing", "Field help text is shorter", "schema"),
    ("column could not be read, field missing", "Form field could be hidden", "schema")])
def test_a_filler_word_is_not_the_name_of_a_column(case: Any, message: str, summary: str, kind: str) -> None:  # noqa: F811
    clears(case(**crash(message, typed(summary, kind))))


@pytest.mark.parametrize(("message", "summary"), [("column region not found in input", "Drop column region"), ("column `is_open` not found", "Rename column is_open to open_flag"),
                                                  ("column 'use' not found in input", "Drop column 'use' from the feed")])
def test_a_column_that_the_change_dropped_is_still_the_cause(case: Any, message: str, summary: str) -> None:  # noqa: F811
    convicts(case(**crash(message, typed(summary, "schema", **_where(summary)))))


# -- 3: gone, but somewhere else ---------------------------------------------------------------
def off(parameter: str, summary: str = "", **more: Any) -> dict[str, Any]:
    return {**change("SET", 18, parameter, True, False), **({"summary": summary} if summary else {}), **more}


SCAN = "slow query: seq scan on table orders took 48000 ms"


@pytest.mark.parametrize(("message", "changed"), [
    (SCAN, off("db.index")), (SCAN, off("db.index", "Index off on weekends")),  # nothing says which table it was, see test_whole_identity.py
    (SCAN, off("db.index", "Drop index on audit_log")), (SCAN, off("db.index", "Drop index of table audit_log")), (SCAN, off("db.index", table="audit_log")),
    ("duplicate rows detected in table orders: 482 duplicate values", off("load.dedup_enabled", table="returns"))])
def test_what_was_taken_away_from_another_table_is_not_the_cause(case: Any, message: str, changed: dict[str, Any]) -> None:  # noqa: F811
    clears(case(**crash(message, changed)))


@pytest.mark.parametrize(("message", "changed"), [
    (SCAN, off("db.index", "Drop index on orders")), (SCAN, off("db.index", table="orders")),
    ("slow query: seq scan on table orders, filter created_at > now, took 48000 ms", off("db.index", "Drop index on created_at")),
    ("duplicate rows detected in table orders: 482 duplicate values", off("load.dedup_enabled", table="orders"))])
def test_what_was_taken_away_from_the_same_table_is_still_the_cause(case: Any, message: str, changed: dict[str, Any]) -> None:  # noqa: F811
    convicts(case(**crash(message, changed)))


@pytest.mark.parametrize(("old", "new"), [("total,region", "none"), (["total", "region"], [])], ids=["text", "list"])
def test_a_list_that_never_held_the_missing_column_is_not_the_cause(case: Any, old: Any, new: Any) -> None:  # noqa: F811
    clears(case(**crash("column weight_kg not found in input carriers", change("SET", 18, "report.columns", old, new or "none"))))


@pytest.mark.parametrize("message", ["column region not found in input carriers", "required column not found in input"], ids=["it was on the list", "the error names none"])
def test_a_list_that_held_the_missing_column_is_still_the_cause(case: Any, message: str) -> None:  # noqa: F811
    convicts(case(**crash(message, change("SET", 18, "report.columns", "total,region", "none"))))


# -- 4: another credential ---------------------------------------------------------------------
@pytest.mark.parametrize(("message", "summary"), [
    ("401 Unauthorized while loading rates", "Rotated API key for rates dashboard"), ("401 Unauthorized while loading rates", "Rotated the rates dashboard API key"),
    ("401 Unauthorized from payments", "Rotated secret for payments archive")])
def test_a_credential_for_something_similar_is_not_the_cause(case: Any, message: str, summary: str) -> None:  # noqa: F811
    clears(case(**crash(message, typed(summary, "secret"))))


@pytest.mark.parametrize(("message", "summary"), [
    ("401 Unauthorized while loading rates", "Rotated API key for rates"), ("401 Unauthorized from payments", "Routine rotation of the payments API key"),
    ("401 Unauthorized from payments", "Rotated secret for payments in production"), ("401 Unauthorized from the rates dashboard", "Rotated API key for rates dashboard")])
def test_the_credential_that_the_error_is_about_is_still_the_cause(case: Any, message: str, summary: str) -> None:  # noqa: F811
    convicts(case(**crash(message, typed(summary, "secret", **_where(summary)))))


# -- 5: an order that rests on two clocks ------------------------------------------------------
def memory_cut(minute: float, **more: Any) -> dict[str, Any]:
    return {"logs": [log(2, "INFO", "run completed successfully"), log(20, "ERROR", "OOMKilled, exit code 137")], "runs": {"runs": [runs([2])[0], *runs([], {20: "OOMKilled"})]},
            "metrics": {"series": [readings("memory_working_set_bytes", [3e9] * 20 + [2e9] * 2)]},
            "changes": {"changes": [change("SET", minute, "resources.limits.memory", "4Gi", "2Gi")]}, "alert": alert("run failed", 21), **more}


@pytest.mark.parametrize("minute", [15.5, 18, 19.9])
def test_a_close_order_between_two_clocks_is_not_highly_certain(case: Any, minute: float) -> None:  # noqa: F811
    package = case(**memory_cut(minute))
    convicts(package)
    assert judge(package)[1] == "MEDIUM"


@pytest.mark.parametrize("minute", [5, 10, 14.5])
def test_a_clear_order_between_two_clocks_keeps_its_certainty(case: Any, minute: float) -> None:  # noqa: F811
    package = case(**memory_cut(minute))
    convicts(package)
    assert judge(package)[1] == "MEDIUM"
    assert any("Held at MEDIUM" in text for text in package["investigation"]["known_limitations"])  # only for want of verified origins


# -- 6: a metric that repeats the setting ------------------------------------------------------
@pytest.mark.parametrize(("message", "parameter", "old", "new", "name"), [
    ("consumer lag grew to 90000", "worker.count", 8, 2, "worker_count"), (BUSY, "http.concurrency", 2, 30, "http_concurrency"),
    (BUSY, "client.requests_per_minute", 80, 400, "requests_per_minute"),
    ("consumer lag grew to 90000", "worker.count", 8, 2, "active_workers")])
def test_a_metric_that_repeats_the_setting_shows_only_that_it_took_effect(case: Any, message: str, parameter: str, old: float, new: float, name: str) -> None:  # noqa: F811
    package = case(**watched(message, parameter, old, new, readings(name, [float(old)] * 19 + [float(new)] * 22)))
    clears(package)
    assert "took effect" in str(package["findings"][0]["cause_checks"])


@pytest.mark.parametrize("message", ["HTTP 429 too many requests, limit is 100 requests per minute"])
def test_with_the_limit_on_record_the_same_setting_is_still_the_cause(case: Any, message: str) -> None:  # noqa: F811
    convicts(case(**watched(message, "client.requests_per_minute", 80, 400, readings("requests_per_minute", [80.0] * 19 + [400.0] * 22))))


def test_with_the_need_on_record_fewer_workers_are_still_the_cause(case: Any) -> None:  # noqa: F811
    convicts(case(**watched("consumer lag grew to 90000, needs 6 workers", "worker.count", 8, 2, readings("worker_count", [8.0] * 19 + [2.0] * 22))))


@pytest.mark.parametrize("values", [[2.0] * 19 + [30.0] * 22, [*([2.0] * 19), *([29.0, 30.0] * 11)]], ids=["steady", "noisy"])
def test_measured_calls_that_rose_with_the_setting_are_still_evidence(case: Any, values: list[float]) -> None:  # noqa: F811
    """The calls are what the other side limits. Their rise says more than that the setting took effect."""

    convicts(case(**watched(BUSY, "http.concurrency", 2, 30, readings("requests_in_flight", values))))


@pytest.mark.parametrize(("message", "summary", "kind"), [
    ("SQL compilation error: invalid identifier 'SHIP_DATE'", "Rename ship_date to shipped_on", "migration"), ("relation \"stg_rates\" does not exist", "Drop table stg_rates", "ddl"),
    ("SQL compilation error: invalid identifier 'SHIP_DATE'", "Remove unused column ship_date", "migration")])
def test_dropping_or_renaming_the_very_thing_is_still_the_cause(case: Any, message: str, summary: str, kind: str) -> None:  # noqa: F811
    convicts(case(**crash(message, typed(summary, kind))))


def test_a_release_without_a_stated_type_still_explains_the_crash_in_what_it_rewrote(case: Any) -> None:  # noqa: F811
    changed = {key: value for key, value in typed("Rewrite build_label").items() if key != "change_type"}
    convicts(case(**crash(TYPE_ERROR, changed)))


def test_a_measure_of_the_failure_itself_that_followed_the_setting_is_still_evidence(case: Any) -> None:  # noqa: F811
    share = [*(0.01 + 0.001 * (i % 3) for i in range(19)), *(0.6 + 0.01 * (i % 3) for i in range(22))]
    convicts(case(**watched("data quality check failed: null rate of weight_kg is 0.61, limit 0.1", "feed.missing_weight_share", 0.01, 0.6, readings("null_rate", share))))
