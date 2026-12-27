"""Read spans as call trees, not as separate records.

A caller waits for what it calls, so one slow database makes every service above it look
slow. *Own time* removes that: it is a span's duration without the time its children were
running. Only the place where time is really spent then stands out.

Nothing is guessed. A span whose parent is missing stays a root, and the gap is reported.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Any

from corroborix.intake.model import Observation, norm
from corroborix.intake.parse import number, parse_time
from .facts import Series, analyse_derived, is_failure

# Fewer calls than this do not show what is normal.
MIN_CALLS = 6


@dataclass
class Span:
    record: Observation
    trace: str
    id: str
    parent: str
    service: str
    operation: str
    start: datetime | None
    ms: float | None
    failed: bool
    consumer: bool
    peer: str  # the service called, when that service sends no spans of its own
    children: list["Span"] = field(default_factory=list)
    own_ms: float | None = None

    @property
    def owner(self) -> str:
        """Where the span's own time is spent: the called service, if only the caller reports the call."""

        return self.peer if self.peer and not self.children else self.service


@dataclass
class TraceStudy:
    spans: list[Span] = field(default_factory=list)
    roots: list[Span] = field(default_factory=list)
    problems: list[dict[str, Any]] = field(default_factory=list)
    edges: dict[tuple[str, str], str] = field(default_factory=dict)  # (called, caller) -> citation
    series: list[Series] = field(default_factory=list)

    def slowest_path(self) -> list[Span]:
        """The chain of calls that decides how long the slowest recent trace takes."""

        timed = [span for span in self.roots if span.ms is not None and span.children]
        recent = sorted(timed, key=lambda span: (span.start is not None, span.start or 0))[-10:]  # type: ignore[arg-type, return-value]
        path: list[Span] = []
        span = max(recent, key=lambda item: item.ms or 0, default=None)
        while span is not None:
            path.append(span)
            span = max((child for child in span.children if child.ms is not None and child.start and child.ms > 0),
                       key=lambda child: (_end(child), child.ms), default=None)
        return path

    def first_failures(self) -> list[Span]:
        """Failed spans with no failed span below them: where each error began."""

        return [span for span in self.spans if span.failed and not any(child.failed for child in span.children)]

    def to_dict(self) -> dict[str, Any]:
        lines = sorted(self.series, key=lambda line: (not line.abnormal, -abs((line.peak or 0) - (line.baseline or 0))))
        return {
            "spans": len(self.spans), "traces": len({span.trace for span in self.spans}),
            "services": sorted({span.owner for span in self.spans} | {span.service for span in self.spans}),
            "problems": self.problems,
            "own_time": [{"service": line.component, "operation": line.derived, "normal_ms": _round(line.baseline), "now_ms": _round(line.peak),
                          "abnormal": line.abnormal, "calls": len(line.points), "evidence": line.evidence[:4] or [line.points[-1].id]}
                         for line in lines[:12]],
            "critical_path": [{"service": span.service, "calls": span.peer or None, "operation": span.operation, "duration_ms": _round(span.ms),
                               "own_ms": _round(span.own_ms), "failed": span.failed, "evidence": [span.record.id]} for span in self.slowest_path()],
            "errors_began_in": [{"service": name, "spans": len(items), "evidence": [item.record.id for item in items[:3]]}
                                for name, items in _by_owner(self.first_failures()).items()],
            "method": "Own time is a span's duration without the time its children were running.",
        }


def _round(value: float | None) -> float | None:
    return None if value is None else round(value, 1)


def _end(span: Span) -> float:
    return (span.start.timestamp() if span.start else 0) + (span.ms or 0) / 1000


def _by_owner(spans: Sequence[Span]) -> dict[str, list[Span]]:
    found: dict[str, list[Span]] = defaultdict(list)
    for span in spans:
        found[span.owner].append(span)
    return dict(sorted(found.items(), key=lambda row: -len(row[1])))


def _get(data: dict[str, Any], *names: str) -> Any:
    """Look a field up whatever its case and separators: ``parentSpanId`` is ``parent_span_id``."""

    flat = {re.sub(r"[^a-z0-9]", "", str(key).lower()): value for key, value in data.items()}
    return next((flat[name] for name in names if flat.get(name) not in (None, "")), None)


def _read(item: Observation) -> Span | None:
    data = item.data
    key = _get(data, "spanid")
    if key is None or not item.component:
        return None
    start = item.ts
    end = parse_time(_get(data, "endtime", "endedat", "finishedat", "endtimeunixnano", "end"))
    ms = number(_get(data, "durationms", "elapsedms", "latencyms"))
    if ms is None and (value := number(_get(data, "durationus", "durationmicros"))) is not None:
        ms = value / 1e3
    if ms is None and (value := number(_get(data, "durationns", "durationnano", "durationnanos"))) is not None:
        ms = value / 1e6
    if ms is None and (value := number(_get(data, "durations", "durationseconds", "durationsec"))) is not None:
        ms = value * 1e3
    if ms is None and start and end:
        ms = (end - start).total_seconds() * 1e3
    parent = str(_get(data, "parentspanid", "parentid") or "")  # some exporters write a root's parent as zeros
    peer = _get(data, "peerservice", "dbname", "dbsystem", "dbsystemname")
    kind = str(_get(data, "spankind", "kind") or "").upper()
    return Span(item, str(_get(data, "traceid") or ""), str(key), "" if not parent.strip("0") else parent, item.component,
                str(_get(data, "operation", "operationname", "spanname", "name") or "call")[:120], start, ms, is_failure(item),
                kind.endswith("CONSUMER") or kind == "5", str(peer) if peer and norm(str(peer)) != item.comp else "")


def _own_time(span: Span) -> float | None:
    """Duration minus the union of the children, moved inside the parent when clocks differ."""

    if span.ms is None or not span.start:
        return span.ms
    begin, finish = span.start.timestamp() * 1e3, span.start.timestamp() * 1e3 + span.ms
    parts = []
    for child in span.children:
        if child.ms is None or not child.start or child.consumer:
            continue  # work handed to a queue is not waited for
        at = child.start.timestamp() * 1e3
        if child.ms <= span.ms:
            at = min(max(at, begin), finish - child.ms)
        parts.append((max(at, begin), min(at + child.ms, finish)))
    covered, reached = 0.0, begin
    for low, high in sorted(parts):
        covered += max(0.0, high - max(low, reached))
        reached = max(reached, high)
    return max(0.0, span.ms - covered)


def _usual_calls(spans: Sequence[Span]) -> dict[tuple[str, str], set[str]]:
    """The services that each operation calls in most of its traces."""

    seen: dict[tuple[str, str], list[set[str]]] = defaultdict(list)
    for span in spans:
        if not span.failed:
            seen[norm(span.owner), span.operation].append({norm(child.service) for child in span.children} - {norm(span.service)})
    return {key: {name for name in set().union(*rows) if 2 * sum(name in row for row in rows) > len(rows)} for key, rows in seen.items()}


def study(observations: Sequence[Observation]) -> TraceStudy:
    """Build the call trees, the dependencies they prove, and each operation's own time."""

    records = [item for item in observations if item.kind == "trace" and not item.flagged]
    result = TraceStudy()
    if not records:
        return result

    def problem(count: int, text: str, cited: Sequence[str]) -> None:
        if count:
            result.problems.append({"count": count, "statement": text, "evidence": list(cited)[:3]})

    known: dict[tuple[str, str], Span] = {}
    nameless, repeated = [], []
    for item in records:
        span = _read(item)
        if span is None:
            nameless.append(item.id)
        elif (span.trace, span.id) in known:
            repeated.append(item.id)  # exported twice: the same event, not a second call
        else:
            known[span.trace, span.id] = span
    result.spans = list(known.values())
    orphans, backwards, loops = [], [], []
    for span in result.spans:
        if span.ms is not None and span.ms < 0:
            backwards.append(span.record.id)
            span.ms = None
        parent = known.get((span.trace, span.parent)) if span.parent else None
        if span.parent and parent is None:
            orphans.append(span.record.id)
        above, seen = parent, {span.id}
        while above is not None and above.id not in seen:
            seen.add(above.id)
            above = known.get((above.trace, above.parent)) if above.parent else None
        if above is not None:
            loops.append(span.record.id)
            parent = None
        if parent is None:
            result.roots.append(span)
        else:
            parent.children.append(span)
    problem(len(nameless), "span(s) have no span ID or service, so they could not be placed in a trace.", nameless)
    problem(len(repeated), "span(s) were recorded twice and counted once.", repeated)
    problem(len(orphans), "span(s) name a parent that was not retrieved. Their callers are unknown.", orphans)
    problem(len(loops), "span(s) are their own ancestor. Their links were ignored.", loops)
    problem(len(backwards), "span(s) end before they start. Their duration was ignored.", backwards)

    for span in result.spans:
        span.own_ms = _own_time(span)
        if span.peer and not any(norm(child.service) == norm(span.peer) for child in span.children):
            result.edges.setdefault((span.peer, span.service), span.record.id)
        for child in span.children:
            if norm(child.service) != norm(span.service):
                pair = (span.service, child.service) if child.consumer else (child.service, span.service)
                result.edges.setdefault(pair, child.record.id)
    usual = _usual_calls(result.spans)
    calls: dict[tuple[str, str], dict[str, Span]] = defaultdict(dict)
    names: dict[str, str] = {}
    for span in result.spans:
        if span.own_ms is None or not span.start or span.failed:
            continue  # a failed call may stop early, which is not a normal time
        if usual[norm(span.owner), span.operation] - {norm(child.service) for child in span.children}:
            continue  # the span of a call it always makes has not arrived, so its waiting would pass for its own work
        names.setdefault(norm(span.owner), span.owner)
        row = calls[norm(span.owner), span.operation]
        if span.trace not in row or (row[span.trace].own_ms or 0) < span.own_ms:
            row[span.trace] = span  # of parallel calls in one trace, the slowest is waited for
    for (owner, operation), rows in calls.items():
        if len(rows) < MIN_CALLS:
            continue
        name = f"own duration of {operation} in ms"
        # Stamped with the end of the call: a change can slow a call that had already started.
        points = [replace(span.record, component=names[owner], ts=span.start + timedelta(milliseconds=span.ms or 0),  # type: ignore[operator]
                           data={**span.record.data, "name": name, "value": float(span.own_ms or 0)})
                  for span in rows.values()]
        result.series.append(analyse_derived(Series(names[owner], name, points, derived=operation)))
    return result
