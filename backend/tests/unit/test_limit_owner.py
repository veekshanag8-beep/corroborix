"""Whose limit is it? A number that equals the new value proves nothing if it belongs to another setting.

Written before the correction it tests. All evidence is SIMULATED and none of it is taken from an evaluation set.
"""

from __future__ import annotations

import time
from types import SimpleNamespace
from typing import Any

import pytest
from corroborix.reasoning.effects import reached_new_limit
from corroborix.reasoning.knowledge import load_mechanisms
from test_episode_attribution import NO_MEMORY, alert, case, change, crash, log  # noqa: F401
from test_false_attribution import clears, convicts, judge

HEAP = ("jvm.max_heap_mb", 8192, 1024)
POOL = "could not obtain connection from pool"


def heap(stated: str) -> dict[str, Any]:
    return crash(f"{NO_MEMORY}: {stated}", change("SET", 18, *HEAP))


@pytest.mark.parametrize("stated", [
    "retry limit 1024", "batch size 1024", "page size 1024", "file size 1024 KB", "retries max 1024", "retry_limit=1024", "batch_size=1024", "max_retries 1024", "max_batch_size=1024", "retryLimit: 1024", "maxRetries 1024", "pagesize 1024",
    "retry limit is 1024", "the retry limit of 1024", "row limit 1024 reached", "thread max 1024", "queue capacity 1024", "heap dump size 1024", "heap page size 1024", "non-heap limit 1024 MB", "off heap limit 1024 MB",
    "SELECT id FROM orders LIMIT 1024", "max_heap_kb=1024", "metaspace limit 1024 MB"])
def test_the_limit_of_another_setting_proves_nothing(case: Any, stated: str) -> None:  # noqa: F811
    package = case(**heap(stated))
    clears(package)
    assert judge(package)[0] == "SUSPECTED" and "reports the new limit" not in str(package["findings"][0]["cause_checks"])


@pytest.mark.parametrize("stated", [
    "heap limit 1024 MB", "Heap limit: 1024 MB", "heap size 1024 MB", "java heap limit 1024 MB", "heap_limit=1024", "max_heap 1024", "maxHeap 1024", "heap max 1024 MB", "heap capacity of 1024 MB", "max_heap_mb=1024", "jvm.max_heap_mb: 1024", "breached limit 1024 MB",
    "limit 1024 MB", "limit is 1024 MB", "the limit of 1024 MB", "reached limit 1024 MB", "over the limit 1024", "new limit 1024 MB", "allocation failed (limit 1024)", "size 1024", "max 1024 MB", "maximum 1024"])
def test_the_limit_of_this_setting_or_one_that_names_no_other_still_counts(case: Any, stated: str) -> None:  # noqa: F811
    package = case(**heap(stated))
    convicts(package)
    assert "reports the new limit of 1024" in str(package["findings"][0]["cause_checks"])


@pytest.mark.parametrize(("stated", "found"), [("retry limit 1024, heap limit 1024 MB", True), ("batch size 1024 (limit 1024 MB)", True), ("retry limit 1024, page size 1024", False), ("retry limit 1024, heap limit 8192 MB", False)])
def test_every_stated_number_is_looked_at(case: Any, stated: str, found: bool) -> None:  # noqa: F811
    (convicts if found else clears)(case(**heap(stated)))


@pytest.mark.parametrize(("parameter", "stated", "found"), [
    ("db.max_connections", "limit 5", True), ("db.max_connections", "connection limit 5", True), ("db.max_connections", "max_connections=5", True), ("db.max_connections", "retry limit 5", False), ("db.max_connections", "pool_max=5", True), ("db.max_connections", "pool limit 5", True), ("db.pool_size", "connection limit 5", True), ("db.pool_size", "connection retry limit 5", False), ("db.max_connections", "batch size 5", False),
    ("db.pool_size", "pool_max=5", True), ("db.pool_size", "pool size 5", True), ("db.pool_size", "QueuePool limit of size 5 overflow 0 reached", True), ("db.pool_size", "page size 5", False)])
def test_other_settings_are_judged_the_same_way(case: Any, parameter: str, stated: str, found: bool) -> None:  # noqa: F811
    (convicts if found else clears)(case(**crash(f"{POOL}: {stated}", change("SET", 18, parameter, 40, 5))))


@pytest.mark.parametrize("stated", ["limit 1024 MB", "heap limit 1024 MB"])
def test_the_other_conditions_still_hold(case: Any, stated: str) -> None:  # noqa: F811
    """It has to have worked under the old value, and the value has to have been lowered to this one."""

    files = heap(stated)
    files["logs"] = files["logs"][1:]
    clears(case(**files))
    for old, new in ((512, 1024), (8192, 2048)):
        package = case(logs=[log(2, "INFO", "run completed successfully"), log(20, "ERROR", f"{NO_MEMORY}: {stated}")], changes={"changes": [change("SET", 18, "jvm.max_heap_mb", old, new)]}, alert=alert("run failed", 21))
        assert judge(package)[0] != "IDENTIFIED" and judge(package)[2] != "PROPOSED_CHANGE"


@pytest.mark.parametrize("text", ["retry limit 1024 " * 20_000, "a" * 200_000 + " limit 1025", "a_" * 100_000 + "limit 1024", "word " * 50_000 + "limit 1024", "limit " * 50_000, "x limit 1024," * 20_000],
                         ids=["many limits", "one long word", "many parts", "many words", "no number", "many short parts"])
def test_a_long_line_is_read_in_a_moment(text: str) -> None:
    memory = next(item for item in load_mechanisms() if item.id == "memory_exhaustion")
    began = time.perf_counter()
    assert reached_new_limit(memory, *HEAP, [SimpleNamespace(text=text)]) is None  # type: ignore[list-item]
    assert time.perf_counter() - began < 3
