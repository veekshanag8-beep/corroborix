"""What was done to the thing that failed, and whether a queue grew because less was processed.

Written before the rules they test. All evidence is SIMULATED and none of it is taken from an evaluation set.
"""

from __future__ import annotations

import re
from typing import Any

import pytest
from test_episode_attribution import case, change, crash, readings, watched  # noqa: F401
from test_false_attribution import DUPLICATES, TYPE_ERROR, clears, convicts, judge, typed

EMPTY = "null values found in field unit_price: 640 rows"
UNKNOWN = "SQL compilation error: invalid identifier 'GROSS_KG'"
CAST = "Bad int64 value: 'none' while evaluating CAST(dock_no AS INT64)"


@pytest.mark.parametrize(("message", "summary"), [
    (DUPLICATES, "Load order_id rows by append"), (DUPLICATES, "Reprocess yesterday's order_id file"), (DUPLICATES, "Stop overwriting order_id partitions"),
    (EMPTY, "Fetch unit_price from the supplier feed"), (EMPTY, "Calculate unit_price without the default"), (EMPTY, "New release: parse unit_price as text"),
    (UNKNOWN, "Replace gross_kg by gross_g"), (UNKNOWN, "Select gross_kg in the weight model"), (CAST, "Send dock_no as free text"),
    (TYPE_ERROR, "Cache the result of build_label"), (TYPE_ERROR, "Show the currency in build_label"), (TYPE_ERROR, "Faster build_label"), (TYPE_ERROR, "Document and rewrite build_label")])
def test_an_act_on_what_failed_is_still_the_cause(case: Any, message: str, summary: str) -> None:  # noqa: F811
    """The change says that it altered how the failing thing is written, read or defined."""

    record = {"environment": "production"} if re.search(r"(?i)\b(?:from the|in the)\b", summary) else {}  # a phrase that may say where needs a record of where
    convicts(case(**crash(message, {**typed(summary), **record})))


@pytest.mark.parametrize(("message", "summary"), [
    (DUPLICATES, "Load order_id into the help page"), (DUPLICATES, "Write a guide on order_id duplicates"), (DUPLICATES, "Merge the order_id paragraphs in the wiki"), (DUPLICATES, "Write order_id to the debug log"),
    (EMPTY, "Read-me: where unit_price comes from"), (EMPTY, "Display unit_price in bold"), (EMPTY, "Fetch the unit_price icon from the design kit"), (EMPTY, "Test what happens when unit_price is null"),
    (UNKNOWN, "Replace the gross_kg screenshot"), (UNKNOWN, "Rename the gross_kg chart"), (TYPE_ERROR, "Annotate build_label"), (TYPE_ERROR, "Log every call of build_label"),
    (TYPE_ERROR, "Update the build_label docstring"), (TYPE_ERROR, "Add benchmarks and tests for build_label")])
def test_an_act_on_its_description_or_display_is_not_the_cause(case: Any, message: str, summary: str) -> None:  # noqa: F811
    """The same verbs, but what they act on is a page, a picture, a log or a test."""

    clears(case(**crash(message, typed(summary))))


@pytest.mark.parametrize("summary", ["Improve order_id", "Touch order_id", "Review of order_id", "Round order_id to the screen width"])
def test_an_act_that_does_not_fit_the_failure_leaves_a_suspect(case: Any, summary: str) -> None:  # noqa: F811
    package = case(**crash(DUPLICATES, typed(summary)))
    clears(package)
    assert judge(package)[0] == "SUSPECTED"


# -- a queue that grows ------------------------------------------------------------------------
BEFORE, AFTER = 19, 22  # one reading a minute, the change comes at minute 18


def queue(per_minute: float) -> dict[str, Any]:
    return readings("queue_depth", [40.0 + i % 3 for i in range(BEFORE)] + [40.0 + per_minute * (i + 1) for i in range(AFTER)])


def rate(name: str, before: float, after: float) -> dict[str, Any]:
    return readings(name, [before + i % 3 for i in range(BEFORE)] + [after + i % 3 for i in range(AFTER)])


def fewer(old: int, new: int, *series: dict[str, Any]) -> dict[str, Any]:
    return watched("processing lag exceeds 10 minutes", "worker.count", old, new, *series)


@pytest.mark.parametrize("series", [
    [queue(300), rate("events_received_per_minute", 400, 400)], [queue(300), rate("events_processed_per_minute", 400, 100)],
    [queue(300), rate("events_received_per_second", 400 / 60, 400 / 60)], [queue(300), rate("events_received_per_minute", 400, 400), rate("events_processed_per_minute", 400, 100)]],
    ids=["as much arrived", "less was processed", "another unit of time", "both"])
def test_a_queue_that_grew_because_fewer_workers_processed_less_convicts_the_cut(case: Any, series: list[dict[str, Any]]) -> None:  # noqa: F811
    package = case(**fewer(8, 2, *series))
    convicts(package)
    check = next(row for row in package["findings"][0]["cause_checks"] if row["name"] == "counterfactual")
    assert check["result"] == "PASS" and any(key.startswith("metrics.json") for key in check["evidence"])


@pytest.mark.parametrize(("old", "new", "series", "said"), [
    (8, 2, [queue(300)], "neither how much arrived nor how much was processed"),
    (8, 2, [queue(300), readings("worker_count", [8.0] * BEFORE + [2.0] * AFTER)], "neither how much arrived nor how much was processed"),
    (8, 6, [queue(900), rate("events_received_per_minute", 400, 1200)], "more arrived"),
    (8, 2, [queue(900), rate("events_processed_per_minute", 400, 100)], "more arrived"),
    (8, 7, [queue(380), rate("events_processed_per_minute", 400, 20)], "each worker did less"),
    (8, 2, [queue(900), rate("events_received_per_minute", 400, 400)], "do not fit together"),
    (8, 2, [queue(300), rate("events_received", 400, 400)], "neither how much arrived nor how much was processed")],
    ids=["queue alone", "queue and repeated setting", "more work", "more work, seen from the output", "slower workers", "impossible numbers", "no unit of time"])
def test_a_queue_that_may_have_grown_for_another_reason_leaves_a_suspect(case: Any, old: int, new: int, series: list[dict[str, Any]], said: str) -> None:  # noqa: F811
    package = case(**fewer(old, new, *series))
    clears(package)
    assert said in str(package["findings"][0]["cause_checks"])


def test_busy_workers_show_that_fewer_are_not_enough(case: Any) -> None:  # noqa: F811
    convicts(case(**fewer(8, 2, readings("worker_utilization", [0.7 + 0.01 * (i % 3) for i in range(BEFORE)] + [1.0] * AFTER))))


def test_more_workers_are_not_blamed_for_a_queue(case: Any) -> None:  # noqa: F811
    package = case(**watched("processing lag exceeds 10 minutes", "worker.count", 2, 8, queue(300), rate("events_processed_per_minute", 400, 100)))
    assert judge(package)[0] != "IDENTIFIED" and change


@pytest.mark.parametrize(("name", "counted"), [("num_undelivered_messages", True), ("messages_unacked", True), ("oldest_unacked_message_age", False), ("queue_wait_seconds", False)])
def test_a_count_of_waiting_messages_is_a_queue_and_their_age_is_not(case: Any, name: str, counted: bool) -> None:  # noqa: F811
    package = case(**fewer(8, 2, {**queue(300), "name": name}, rate("events_received_per_minute", 400, 400)))
    assert (judge(package)[0] == "IDENTIFIED") is counted, package["findings"][0]["root_cause"]
