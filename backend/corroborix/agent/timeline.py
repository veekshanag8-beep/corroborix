"""Put the evidence in order, and say where the order is not known.

The order is a description. Whether something was a cause is decided in ``reasoning.causal``,
whose clock limit is used here.
"""

from __future__ import annotations

import statistics
from collections import defaultdict
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from corroborix.intake.model import Observation
from corroborix.reasoning.causal import CLOCK_SKEW

MAX_EVENTS = 60
_IDENTITY = ("run_id", "change_id", "deployment_id", "incident_id")


def _stamp(value: datetime) -> str:
    return value.strftime("%Y-%m-%dT%H:%M:%SZ")


def _witness(item: Observation) -> str:
    return item.origin or item.source_id


def review(observations: Sequence[Observation], only: set[str] | None = None) -> dict[str, Any]:
    """Events in order, quiet stretches, and records that disagree about a time.

    ``only`` limits the events that are listed. Gaps and conflicts are looked for in all records.
    """

    usable = [item for item in observations if not item.flagged and item.kind not in ("context", "edge")]
    dated = sorted((item for item in usable if item.ts), key=lambda item: (item.ts, item.id))  # type: ignore[arg-type, return-value]
    listed = [item for item in dated if only is None or item.id in only]
    events = [{"at": _stamp(item.ts), "evidence": item.id, "origin": _witness(item), "component": item.component, "kind": item.kind,  # type: ignore[arg-type]
               "order": _order(listed[index - 1] if index else None, item)} for index, item in enumerate(listed[:MAX_EVENTS])]
    moving = {"config", "schema", "code"}  # these describe a state and need no time
    return {"events": events, "events_left_out": max(0, len(listed) - MAX_EVENTS), "gaps": _gaps(dated), "conflicts": _conflicts(dated),
            "undated": sum(1 for item in usable if item.ts is None and item.kind not in moving),
            "clock_limit_minutes": CLOCK_SKEW.total_seconds() / 60,
            "note": "Order alone is not a cause. UNCERTAIN means that two clocks recorded the events too close together to say which came first."}


def _order(before: Observation | None, item: Observation) -> str:
    if before is None or before.ts is None or item.ts is None:
        return "FIRST"
    if before.ts == item.ts:
        return "SAME_TIME" if _witness(before) == _witness(item) else "UNCERTAIN"
    return "AFTER" if _witness(before) == _witness(item) or item.ts - before.ts > CLOCK_SKEW else "UNCERTAIN"


def _gaps(dated: Sequence[Observation]) -> list[dict[str, Any]]:
    """Where a source that records regularly recorded nothing for far longer than usual."""

    lines: dict[tuple[str, str], list[Observation]] = defaultdict(list)
    for item in dated:
        if item.kind in ("log", "run", "metric", "trace"):
            lines[item.source_id, str(item.data.get("name", "")) if item.kind == "metric" else item.comp].append(item)
    found: list[tuple[float, str, dict[str, Any]]] = []
    for (source, _), items in lines.items():
        pauses = [(b.ts - a.ts).total_seconds() for a, b in zip(items, items[1:]) if a.ts and b.ts]
        if len(pauses) < 4:
            continue
        usual = statistics.median(pauses)
        for (a, b), pause in zip(zip(items, items[1:]), pauses):
            if pause > max(5 * usual, CLOCK_SKEW.total_seconds()):
                found.append((-pause, source, {"source": source, "component": a.component, "from": _stamp(a.ts), "to": _stamp(b.ts),  # type: ignore[arg-type]
                                               "minutes": round(pause / 60, 1), "evidence": [a.id, b.id]}))
    return [row for _, _, row in sorted(found, key=lambda item: item[:2])[:5]]


def _conflicts(dated: Sequence[Observation]) -> list[dict[str, Any]]:
    """The same run or change, stamped with times that differ by more than clocks may."""

    known: dict[tuple[str, str], list[Observation]] = defaultdict(list)
    for item in dated:
        if item.kind not in ("run", "change"):
            continue
        for key in _IDENTITY:
            if isinstance(value := item.data.get(key), (str, int)):
                known[key, str(value)].append(item)
                break
    found = []
    for (key, value), items in sorted(known.items()):
        first, last = items[0], items[-1]
        if _witness(first) != _witness(last) and first.ts and last.ts and last.ts - first.ts > CLOCK_SKEW:
            found.append({"what": f"{key} {value}", "from": _stamp(first.ts), "to": _stamp(last.ts), "evidence": [first.id, last.id]})
    return found[:5]
