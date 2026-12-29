"""What was the case when it failed? Routes and index owners at the time of the failure, and long names that must not slow it down.

Written before the changes they test. All evidence is SIMULATED and none of it is taken from an evaluation set.
The credential is replaced, or the index dropped, at minute 18. The failure comes at minute 20. ``logs`` share the clock of the failure.
"""

from __future__ import annotations

import time
from typing import Any

import pytest
from corroborix.reasoning.identity import _names_another
from test_episode_attribution import case, change, crash, log  # noqa: F401
from test_false_attribution import clears, convicts, judge, typed
from test_gateway_route import ADDRESS, REFUSED, ROTATED, edges
from test_whole_identity import SCAN, tables

ON, OFF = "tariffs is routed through partner-gateway", "tariffs is no longer routed through partner-gateway"
GATEWAY, DIRECT = "https://partner-gateway/v2", "https://tariffs.example/v2"


def suspects(package: dict[str, Any]) -> None:
    clears(package)
    assert judge(package)[0] == "SUSPECTED"


def route(*said: tuple[float, str], moved: tuple[tuple[float, str, str], ...] = (), elsewhere: tuple[tuple[float, str], ...] = (), **files: Any) -> dict[str, Any]:
    """``said`` in the log of the failing service, ``elsewhere`` in the log of another recorder, ``moved`` as changes of the address."""

    evidence = crash(REFUSED, typed(ROTATED, "secret"), *(change(f"MOVE-{i}", m, "tariffs.base_url", old, new) for i, (m, old, new) in enumerate(moved)))
    evidence["logs"] += [log(m, "INFO", line) for m, line in said]
    if elsewhere:
        files["router"] = {"logs": [log(m, "INFO", line, "partner-gateway") for m, line in elsewhere]}
    return {**evidence, **files}


@pytest.mark.parametrize("files", [
    route((5, ON)), route((5, ON), (30, OFF)), route((5, OFF), (12, ON)), route((30, OFF), **ADDRESS), route(moved=((10, DIRECT, GATEWAY),)), route(moved=((30, GATEWAY, DIRECT),), **ADDRESS),
    route(moved=((8, GATEWAY, DIRECT), (12, DIRECT, GATEWAY))), route((5, ON), (8, OFF), (12, ON), (30, OFF)), route((5, ON), moved=((30, GATEWAY, DIRECT),)),
    route(elsewhere=((10, ON),)), route((4, "tariffs is routed through edge-gateway"), moved=((10, "https://edge-gateway/v1", GATEWAY),)),
    route((4, "tariffs is routed through edge-gateway"), (6, "tariffs is no longer routed through edge-gateway"), (8, ON)), route((30, "tariffs is routed through edge-gateway"), (5, ON))],
    ids=["active", "ended after", "ended and restored before", "undated, ended after", "moved to it before", "undated, moved away after", "moved away and back", "on off on, off after",
         "moved away after", "other clock, long before", "moved from another gateway", "the other route had ended", "another route only after"])
def test_a_route_that_was_active_at_the_failure_connects(case: Any, files: dict[str, Any]) -> None:  # noqa: F811
    convicts(case(**files))


@pytest.mark.parametrize("files", [
    route((30, ON)), route((5, ON), (10, OFF)), route((5, ON), (19, OFF)), route((5, OFF), (30, ON)), route((10, OFF), **ADDRESS), route(moved=((10, GATEWAY, DIRECT),), **ADDRESS),
    route(moved=((30, DIRECT, GATEWAY),)), route(moved=((30, DIRECT, GATEWAY),), **ADDRESS), route((5, ON), (12, OFF), (30, ON)), route((-170000, OFF), **ADDRESS), route((5, ON), moved=((10, GATEWAY, DIRECT),)),
    route((5, ON), (10, "tariffs is routed through edge-gateway")), route(elsewhere=((30, ON),))],
    ids=["first recorded after", "ended before", "ended between rotation and failure", "restored only after", "undated, ended before", "undated, moved away before", "moved to it after",
         "undated, moved to it after", "on off, on after", "ended long ago", "log, then moved away", "a second route before", "other clock, first recorded after"])
def test_a_route_that_was_not_shown_active_at_the_failure_does_not_connect(case: Any, files: dict[str, Any]) -> None:  # noqa: F811
    suspects(case(**files))


@pytest.mark.parametrize("files", [
    route(elsewhere=((17, ON),)), route(elsewhere=((22, ON),)), route((5, ON), elsewhere=((17, OFF),)), route((5, ON), elsewhere=((22, OFF),)), route(elsewhere=((22, OFF),), **ADDRESS),
    route((10, ON), elsewhere=((8, OFF),)), route((8, OFF), elsewhere=((10, ON),)), route((10, ON), (10, OFF))],
    ids=["recorded 3 min before", "recorded 2 min after", "ended 3 min before", "ended 2 min after", "undated, ended 2 min after", "on just after off", "off just before on", "both at once"])
def test_an_order_that_two_clocks_cannot_tell_leaves_a_suspect(case: Any, files: dict[str, Any]) -> None:  # noqa: F811
    package = case(**files)
    suspects(package)
    assert "not known" in str(package["findings"][0]["cause_checks"])


def test_two_clocks_that_agree_leave_no_doubt(case: Any) -> None:  # noqa: F811
    convicts(case(**route((5, ON), elsewhere=((17, ON),))))
    convicts(case(**route((5, OFF), (15, ON), elsewhere=((4, OFF),))))


@pytest.mark.parametrize(("files", "found"), [
    (route((5, ON), services={"tariffs": {"base_url": DIRECT}}), True), (route((5, OFF), **ADDRESS), False), (route((5, ON), **edges(("tariffs", "partner-gateway", "removed"), ("partner-gateway", "pricing"))), True),
    (route(**ADDRESS, config={"tariffs": {"endpoint": DIRECT}}), False), (route(moved=((10, "https://a.example", "https://b.example"),), **ADDRESS), False)],
    ids=["dated on, undated off", "dated off, undated on", "dated on, undated removal", "two undated that disagree", "undated on, dated address elsewhere"])
def test_undated_records_never_outweigh_dated_ones(case: Any, files: dict[str, Any], found: bool) -> None:  # noqa: F811
    (convicts if found else suspects)(case(**files))


def test_a_planned_or_rejected_move_changes_nothing(case: Any) -> None:  # noqa: F811
    files = route((5, ON), moved=((10, GATEWAY, DIRECT),))
    files["changes"]["changes"][1]["status"] = "rejected"
    convicts(case(**files))


def test_the_record_that_decides_is_cited_with_its_own_time(case: Any) -> None:  # noqa: F811
    package = case(**route((5, ON), (8, OFF), (12, ON), (30, OFF)))
    check = next(row for row in package["findings"][0]["cause_checks"] if row["name"] == "compatibility")
    cited = [item for item in package["evidence"] if item["id"] in check["evidence"] and "partner-gateway" in str(item)]
    assert len(cited) == 1 and "10:12:00" in str(cited[0])


# -- whose index was it at the time ------------------------------------------------------------
def plan(table: str) -> str:
    return f"Index Scan using idx_day on {table} took 8 ms"


def index(*said: tuple[float, str], elsewhere: tuple[tuple[float, str], ...] = (), summary: str = "Drop index idx_day", **files: Any) -> dict[str, Any]:
    evidence = crash(SCAN, typed(summary, "ddl"))
    evidence["logs"] += [log(m, "INFO", line) for m, line in said]
    if elsewhere:
        files["planner"] = {"logs": [log(m, "INFO", line, "main-db") for m, line in elsewhere]}
    return {**evidence, **files}


OURS, THEIRS = {"schema": tables(visits=(["day_no"], {"idx_day": ["day_no"]}), staff=(["name"], {}))}, {"schema": tables(visits=(["day_no"], {}), staff=(["name"], {"idx_day": ["name"]}))}


@pytest.mark.parametrize("files", [
    index((5, plan("visits"))), index((5, plan("staff")), (12, plan("visits"))), index((5, plan("visits")), (30, plan("staff"))), index(**OURS), index((30, plan("staff")), **OURS), index((5, plan("visits")), **THEIRS),
    index(elsewhere=((10, plan("visits")),))],
    ids=["before", "last one before", "another table only after", "undated schema", "undated schema, another table after", "dated against undated", "other clock, long before"])
def test_an_index_that_belonged_to_the_slow_table_when_it_was_dropped_connects(case: Any, files: dict[str, Any]) -> None:  # noqa: F811
    convicts(case(**files))


@pytest.mark.parametrize("files", [
    index((30, plan("visits"))), index((5, plan("visits")), (12, plan("staff"))), index((5, plan("staff")), (30, plan("visits"))), index((5, plan("staff")), **OURS), index(**THEIRS),
    index(elsewhere=((22, plan("visits")),)), index(elsewhere=((17, plan("visits")),)), index((10, plan("visits")), elsewhere=((8, plan("staff")),)), index((10, plan("visits")), (10, plan("staff"))),
    index((5, plan("visits")), (19, plan("staff")))],
    ids=["first recorded after", "belonged to another since", "ours only after", "dated against undated", "undated, another table", "other clock, 2 min after", "other clock, 3 min before", "two clocks disagree", "both at once", "name reused a minute after the drop"])
def test_an_index_that_was_not_shown_to_be_of_the_slow_table_does_not_connect(case: Any, files: dict[str, Any]) -> None:  # noqa: F811
    suspects(case(**files))


# -- long names --------------------------------------------------------------------------------
@pytest.mark.parametrize("parts", [22, 26, 28, 50, 500, 50_000])
@pytest.mark.parametrize("part", ["a_", "ab12_", "x-", "word "])
def test_a_long_name_is_read_at_once(part: str, parts: int) -> None:
    for end, expected in (("end", False), ("gateway", True), ("gatewayed", False)):
        began = time.perf_counter()
        assert _names_another(f"via request {part * parts}{end}", ["partner", "gateway"]) is expected
        assert time.perf_counter() - began < 1


@pytest.mark.parametrize("parts", [22, 26, 28, 50, 1_000])  # beyond that, masking secrets in the reader takes most of the time
def test_an_investigation_with_a_long_name_does_not_freeze(case: Any, parts: int) -> None:  # noqa: F811
    began = time.perf_counter()
    convicts(case(**route((5, f"{ON}, trace {'ab12_' * parts}end"))))
    assert time.perf_counter() - began < 5


@pytest.mark.parametrize(("text", "expected"), [
    ("via edge-gateway", True), ("via the edge gateway", True), ("through edge_gateway_2", True), ("via my-edge-gateway-old", True), ("behind a load balancer", False), ("behind the east load-balancer", True), ("via partner-gateway", False),
    ("the gateway", False), ("two gateways", False), ("9 gateway", False), ("proxyless_broker", True), ("via partner gateway or edge gateway", True), ("edge gateway_", False)])
def test_what_counts_as_another_gateway_stays_as_it_was(text: str, expected: bool) -> None:
    assert _names_another(text, ["partner", "gateway"]) is expected
