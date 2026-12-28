"""Does the text say what the verdict says, and does it ask only for what is missing? And is a stated limit read as one?

Written before the corrections they test. All evidence is SIMULATED and none of it is taken from an evaluation set.
"""

from __future__ import annotations

from typing import Any

import pytest
from corroborix.reasoning.effects import reached_new_limit
from corroborix.reasoning.knowledge import load_mechanisms
from test_episode_attribution import BUSY, NO_MEMORY, alert, case, change, crash, log, readings, watched  # noqa: F401
from test_false_attribution import TYPE_ERROR, clears, convicts, judge, typed

DOUBT = ("does not show that it did", "nothing retrieved shows that it was enough", "does not say what it did")
RELEASE = change("SET", 18, "version", "4.6", "4.7", kind="deployment")


def text(package: dict[str, Any], name: str = "compatibility") -> str:
    return next(row["explanation"] for row in package["findings"][0]["cause_checks"] if row["name"] == name)


# -- 1: the text agrees with the verdict -------------------------------------------------------
@pytest.mark.parametrize("message", [f"{TYPE_ERROR} (version 4.7)", f"{TYPE_ERROR} in release 4.7", "KeyError: 'zone' [build=4.7]", "ValueError in v4.7: bad literal"])
def test_an_error_that_names_the_new_version_is_said_to_do_so(case: Any, message: str) -> None:  # noqa: F811
    package = case(**crash(message, RELEASE))
    convicts(package)
    said = text(package)
    assert "4.7" in said and "error names" in said and not any(doubt in said for doubt in DOUBT), said


@pytest.mark.parametrize("message", [TYPE_ERROR, f"{TYPE_ERROR} (version 4.6)", f"{TYPE_ERROR} (version 4.71)", f"{TYPE_ERROR} (version 14.7)", f"{TYPE_ERROR} after 4.7 s"],
                         ids=["no version", "old version", "longer version", "other version", "a duration"])
def test_without_the_new_version_in_the_error_the_doubt_is_still_stated(case: Any, message: str) -> None:  # noqa: F811
    package = case(**crash(message, RELEASE))
    clears(package)
    assert any(doubt in text(package) for doubt in DOUBT) and "error names" not in text(package)


def test_a_failure_of_the_new_version_alone_is_not_called_unproven(case: Any) -> None:  # noqa: F811
    logs = [{**log(2, "INFO", "run completed successfully"), "version": "4.6"}, {**log(20, "ERROR", TYPE_ERROR), "version": "4.7"}, {**log(20.5, "INFO", "run completed successfully"), "version": "4.6"}]
    package = case(logs=logs, changes={"changes": [RELEASE]}, alert=alert("run failed", 21))
    convicts(package)
    assert not any(doubt in text(package) for doubt in DOUBT) and "Only the new version" in text(package, "counterfactual")


@pytest.mark.parametrize(("files", "sure"), [
    (crash(f"{TYPE_ERROR} (version 4.7)", RELEASE), True), (crash(TYPE_ERROR, RELEASE), False), (crash(TYPE_ERROR, typed("Refactor build_label")), True), (crash(TYPE_ERROR, typed("docs: document build_label")), False),
    (crash(NO_MEMORY, change("SET", 18, "jvm.max_heap_mb", 8192, 1024)), False), (crash(f"{NO_MEMORY}: max heap 1024 MB", change("SET", 18, "jvm.max_heap_mb", 8192, 1024)), True),
    (watched(NO_MEMORY, "jvm.max_heap_mb", 8192, 1024, readings("heap_used_mb", [3000.0 + i % 5 for i in range(41)])), True), (crash(BUSY, change("SET", 18, "http.concurrency", 2, 30)), False)],
    ids=["version named", "no link", "function named", "only documented", "heap lowered", "heap limit stated", "heap measured", "more calls"])
def test_the_text_doubts_exactly_when_the_verdict_does(case: Any, files: dict[str, Any], sure: bool) -> None:  # noqa: F811
    package = case(**files)
    doubted = any(doubt in text(package) for doubt in DOUBT) or "is about its documentation" in text(package)
    assert (judge(package)[0] == "IDENTIFIED") is sure and doubted is not sure, (judge(package), text(package))


# -- 2: only what is missing is asked for ------------------------------------------------------
EARLIER, AMOUNT = "behaviour before the change", "how much was needed or allowed"


def asked(package: dict[str, Any], what: str) -> bool:
    return any(item.startswith(what) for item in package["missing_evidence"])


@pytest.mark.parametrize("changed", [typed("Release 5.0"), RELEASE, typed("Rotated the partner key", "secret")])
def test_an_earlier_success_that_is_cited_is_not_asked_for(case: Any, changed: dict[str, Any]) -> None:  # noqa: F811
    package = case(**crash("401 Unauthorized calling rates" if changed["change_type"] == "secret" else TYPE_ERROR, changed))
    counter = next(row for row in package["findings"][0]["cause_checks"] if row["name"] == "counterfactual")
    assert counter["result"] == "SUPPORTED" and "worked before the change" in counter["explanation"] and "logs.json#1" in counter["evidence"]
    assert not asked(package, EARLIER) and not asked(package, AMOUNT)


@pytest.mark.parametrize("good", [None, 19], ids=["no success at all", "a success of another service after the change"])
def test_earlier_behaviour_is_still_asked_for_when_none_was_retrieved(case: Any, good: float | None) -> None:  # noqa: F811
    files = crash(TYPE_ERROR, typed("Refactor build_label"))  # the name connects it, so the change is named without an earlier success
    files["logs"] = [*([log(good, "INFO", "run completed successfully", "exports")] if good else []), files["logs"][-1]]
    assert asked(case(**files), EARLIER)


def test_a_success_of_another_service_does_not_count_as_earlier_behaviour(case: Any) -> None:  # noqa: F811
    files = crash(TYPE_ERROR, typed("Refactor build_label"))
    files["logs"][0]["service"] = "exports"
    assert asked(case(**files), EARLIER)


@pytest.mark.parametrize(("message", "changed"), [(NO_MEMORY, change("SET", 18, "jvm.max_heap_mb", 8192, 1024)), (BUSY, change("SET", 18, "http.concurrency", 2, 30))])
def test_the_amount_is_asked_for_when_only_the_amount_is_missing(case: Any, message: str, changed: dict[str, Any]) -> None:  # noqa: F811
    package = case(**crash(message, changed))
    assert judge(package)[0] == "SUSPECTED" and asked(package, AMOUNT) and not asked(package, EARLIER)


def test_nothing_about_before_is_asked_for_when_the_arithmetic_is_done(case: Any) -> None:  # noqa: F811
    package = case(**watched(NO_MEMORY, "jvm.max_heap_mb", 8192, 1024, readings("heap_used_mb", [3000.0 + i % 5 for i in range(41)])))
    assert not asked(package, EARLIER) and not asked(package, AMOUNT)


# -- 3: a stated limit -------------------------------------------------------------------------
HEAP = ("jvm.max_heap_mb", 8192, 1024)


@pytest.mark.parametrize(("stated", "setting"), [
    ("max heap 1024 MB", HEAP), ("max heap: 1024MB", HEAP), ("maximum heap size of 1024 MB", HEAP), ("max heap 1 GB", HEAP), ("max heap space is 1024 MiB", HEAP), ("max heap 1024", HEAP), ("max_heap 1024 MB", HEAP),
    ("max heap 2 GB", ("jvm.max_heap", "8g", "2g")), ("max memory 2Gi", ("resources.max_memory", "8Gi", "2Gi")), ("limit 1024 MB", HEAP), ("heap limit 1024 MB", HEAP)])
def test_a_heap_limit_in_the_error_that_equals_the_new_value_connects(case: Any, stated: str, setting: tuple[Any, ...]) -> None:  # noqa: F811
    package = case(**crash(f"{NO_MEMORY}: {stated}", change("SET", 18, *setting)))
    convicts(package)
    assert "reports the new limit" in text(package)


@pytest.mark.parametrize("stated", [
    "max retries 1024", "max retries 5", "max heap 8192 MB", "max heap 512 MB", "max heap 1000 MB", "max heap 1024 KB", "max heap 1024 GB", "max heap 10240 MB", "max heap 1024.5 MB", "max non-heap 1024 MB", "max off heap 1024 MB",
    "max heap dumps 1024", "max heap used 1024 MB", "max heap usage 1024 MB", "max metaspace 1024 MB", "max threads 1024", "max batch 1024 MB", "heap 1024 MB", "used heap 1024 MB", "max pause 1024 ms", "after 1024 MB were read"])
def test_another_number_is_not_taken_for_the_heap_limit(case: Any, stated: str) -> None:  # noqa: F811
    clears(case(**crash(f"{NO_MEMORY}: {stated}", change("SET", 18, *HEAP))))


@pytest.mark.parametrize(("stated", "found"), [("max connections 5", True), ("max open connections 5", False), ("max retries 5", False), ("max connections 5 MB", False), ("max connection 5 reached", True), ("max connections 50", False)])
def test_the_word_between_has_to_be_the_setting(case: Any, stated: str, found: bool) -> None:  # noqa: F811
    package = case(**crash(f"could not obtain connection from pool: {stated}", change("SET", 18, "db.max_connections", 40, 5)))
    (convicts if found else clears)(package)


def test_a_stated_limit_without_an_earlier_success_is_not_enough(case: Any) -> None:  # noqa: F811
    files = crash(f"{NO_MEMORY}: max heap 1024 MB", change("SET", 18, *HEAP))
    files["logs"] = files["logs"][1:]
    clears(case(**files))


@pytest.mark.parametrize(("old", "new"), [(1024, 8192), (1024, 1024)], ids=["raised", "unchanged"])
def test_a_stated_limit_that_was_not_lowered_convicts_nothing(case: Any, old: int, new: int) -> None:  # noqa: F811
    clears_or_silent(case(**crash(f"{NO_MEMORY}: max heap {new} MB", change("SET", 18, "jvm.max_heap_mb", old, new))))


def clears_or_silent(package: dict[str, Any]) -> None:
    assert judge(package)[0] != "IDENTIFIED" and judge(package)[2] != "PROPOSED_CHANGE"


@pytest.mark.parametrize(("message", "changed"), [(NO_MEMORY, change("SET", 18, *HEAP)), ("consumer lag grew to 90000", change("SET", 18, "worker.count", 8, 2)), ("No space left on device", change("SET", 18, "log.level", "info", "debug"))])
def test_a_harmful_direction_alone_is_still_only_a_suspect(case: Any, message: str, changed: dict[str, Any]) -> None:  # noqa: F811
    package = case(**crash(message, changed))
    clears(package)
    assert judge(package)[0] == "SUSPECTED" and "nothing retrieved shows that it was enough" in text(package)


def test_only_a_capacity_failure_has_such_a_limit() -> None:
    crashed = next(item for item in load_mechanisms() if item.id == "code_exception")
    assert reached_new_limit(crashed, *HEAP, []) is None
