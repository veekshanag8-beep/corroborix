"""What each observation shows: failure, health, or a metric leaving its normal range."""

from __future__ import annotations

import re
import statistics
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from functools import wraps
from typing import Any, TypeVar

from corroborix.intake.model import Observation, norm
from corroborix.intake.parse import number, parse_time

from .wording import only_mentions, plain_matches, reports_failure

T = TypeVar("T")
# A fault that comes and goes: this many separate failures among this many runs.
FLAKY_WINDOW, FLAKY_SPELLS = 10, 3
BAD_LEVEL = {"ERROR", "SEVERE", "CRITICAL", "FATAL", "ALERT", "EMERGENCY", "PANIC"}
WARN_LEVEL = {"WARN", "WARNING"}
_HEALTHY = re.compile(
    r"(?i)\b(?:no (?:errors?|failures?|issues?|anomal\w+|impact)|0 (?:errors?|failed|failures?)|health ?check (?:ok|passed)|"
    r"healthy|succeeded|success(?:ful(?:ly)?)?|completed (?:normally|ok|in\b)|within (?:normal|threshold|sla|limits?)|"
    r"recovered|resolved|operating normally|all checks passed|status[=: ]+(?:ok|200|success\w*)|reachable)\b")
_NOT_HEALTHY = re.compile(r"(?i)\b(?:not|un|never|without|failed to be|isn't|wasn't|longer)\s*(?:healthy|succe\w+|recovered|resolved|reachable)")
_FAIL_WORD = re.compile(
    r"(?i)\b(?:error|fail(?:ed|ure|s|ing)?|exception|denied|refused|timed? ?out|exceeded|crash\w*|killed|aborted|"
    r"terminated|rejected|unavailable|violat\w+|invalid|missing|mismatch|exhausted)\b")
_BAD_STATUS = re.compile(r"(?i)^(?:fail\w*|error\w*|timed?_?out|timeout|killed|abort\w*|crash\w*|upstream_failed|"
                         r"cancel\w*|unhealthy|down|breach\w*|violated|degraded|critical|red|skipped|false)$")
_GOOD_STATUS = re.compile(r"(?i)^(?:success\w*|succeeded|ok|pass\w*|complete\w*|healthy|up|done|green|finished|true)$")
UP_IS_BAD = re.compile(r"(?i)err|fail|latenc|duration|timeout|lag|backlog|5xx|4xx|reject|retr|null|invalid|duplicat|"
                       r"stale|delay|lateness|throttl|drop|undeliver|pending|in_?flight|waiter|queue|util|usage|dead|unacked|restart|oom")
DOWN_IS_BAD = re.compile(r"(?i)success|availab|uptime|throughput|row|record|complete|fresh(?!ness)|healthy|volume|written")

# How much work arrives. A sudden fall is a fault nobody logs; a rise is only context.
TRAFFIC = re.compile(r"(?i)requests?_?(?:per|rate|count|total)|\b(?:rps|qps)\b|traffic|calls_?per|messages?_?(?:in|per)")
SLOW = re.compile(r"(?i)duration|latenc|elapsed|response_?time")
# The run time of a batch step jitters by milliseconds. Below a tenth of a second it is noise.
_STEP_TIME = re.compile(r"(?i)(?:run|job|task|step|batch)_?duration_?(s|sec|seconds|ms|millis\w*)$")


def _once(read: Callable[[Observation], T]) -> Callable[[Observation], T]:
    """Remember the answer on the record. Records never change, and are asked about many times."""

    slot = f"_{read.__name__}"

    @wraps(read)
    def remembered(item: Observation) -> T:
        if slot not in item.__dict__:
            item.__dict__[slot] = read(item)
        return item.__dict__[slot]  # type: ignore[no-any-return]
    return remembered


def status_of(item: Observation) -> str:
    for key in ("status", "state", "result", "outcome", "conclusion", "passed", "success"):
        for name, value in item.data.items():
            if name.lower() == key and isinstance(value, (str, bool, int)):
                return str(value)
    return ""


@_once
def error_text(item: Observation) -> str:
    """The words that may describe a failure, including nested error fields."""

    parts = [item.text]
    for key, value in item.data.items():
        if re.search(r"(?i)error|reason|exception|cause|detail|message|output|failure|stack|description|summary|name|code", key):
            parts.append(value if isinstance(value, str) else
                         " ".join(str(v) for v in value.values()) if isinstance(value, dict) else str(value))
    text = " ".join(dict.fromkeys(part for part in parts if part))
    return f"{text} {text.replace('_', ' ')}" if "_" in text else text


@_once
def is_failure(item: Observation) -> bool:
    if "dependency_status" in item.data:
        return False  # a neighbour's state: a possible cause, not this component's failure
    if item.kind == "run":
        return bool(_BAD_STATUS.match(status_of(item)))
    if item.kind == "quality":
        return bool(_BAD_STATUS.match(status_of(item)))
    if item.kind == "trace":
        code = number(item.data.get("http_status") or item.data.get("status_code") or 0) or 0
        if 400 <= code < 500 and re.fullmatch(r"(?i)(?:span_kind_)?server|2", str(item.data.get("span_kind") or item.data.get("kind") or "")):
            return False  # OpenTelemetry: the server answered. Being refused is the caller's failure.
        return code >= 500 or code in (401, 403, 429) or bool(_BAD_STATUS.match(status_of(item))) \
            or item.data.get("error") is True
    if item.kind in ("log", "note"):
        level = str(item.data.get("level") or item.data.get("severity") or "").upper()
        if level in BAD_LEVEL:
            return True
        if _HEALTHY.search(item.text) and not _NOT_HEALTHY.search(item.text):
            return False
        if only_mentions(item.text) and not _BAD_STATUS.match(status_of(item)):
            return False
        if level in WARN_LEVEL:
            return bool(_FAIL_WORD.search(item.text)) or bool(plain_matches(item.text)) or bool(re.search(r"(?i)slow|waiter|retry|high|lag", item.text))
        return not level and (bool(_BAD_STATUS.match(status_of(item))) or reports_failure(item.text))
    return False


@_once
def is_health(item: Observation) -> bool:
    """Positive evidence that something worked. Silence is never health."""

    if "dependency_status" in item.data:
        return False

    if item.kind in ("run", "quality", "trace"):
        return bool(_GOOD_STATUS.match(status_of(item)))
    if item.kind in ("log", "note"):
        return not is_failure(item) and bool(_HEALTHY.search(item.text)) and not _NOT_HEALTHY.search(item.text)
    return False


def failed_at(item: Observation) -> datetime | None:
    """When the failure showed. A run fails when it ends, not when it starts."""

    if item.kind == "run" and is_failure(item):
        return parse_time(item.data.get("ended_at") or item.data.get("end_time") or item.data.get("finished_at")) or item.ts
    if item.kind == "trace" and item.ts:  # a span is stamped with its start, and fails at its end
        return item.ts + timedelta(milliseconds=max(0.0, number(item.data.get("duration_ms")) or 0.0))
    return item.ts


MIN_SLOW_CALLS = 3


@dataclass
class Series:
    """One metric of one component, compared with its own earlier values."""

    component: str
    name: str
    points: list[Observation] = field(default_factory=list)
    baseline: float | None = None
    peak: float | None = None
    abnormal: bool = False
    moved: bool = False  # left its normal range, whatever the metric is called
    sustained: bool = False
    direction: str = ""
    onset: datetime | None = None
    evidence: list[str] = field(default_factory=list)
    hits: list[int] = field(default_factory=list)  # which points were out of range
    current: list[int] = field(default_factory=list)  # the unbroken run of hits that is the incident
    threshold: float | None = None  # the edge of the normal range that was crossed
    margin: float = 0.0
    limit_given: bool = False  # the threshold is stated in the evidence, not learned
    derived: str = ""  # how the values were calculated, when they are not readings

    @property
    def values(self) -> list[float]:
        return [float(item.data["value"]) for item in self.points]

    @property
    def level(self) -> float | None:
        """The usual value during the incident. One extreme reading does not move it, unlike the peak."""

        return statistics.median(self.values[index] for index in self.current) if self.current else self.peak

    def ratio(self) -> float | None:
        """Peak as a 0-1 share, only for metrics that are named as one."""

        if self.peak is None or self.derived or not re.search(r"(?i)util|ratio|percent|pct|share|saturation|usage", self.name):
            return None
        percent = re.search(r"(?i)pct|percent", self.name) or self.peak > 1.5
        return self.peak / 100 if percent else self.peak


def metric_series(observations: list[Observation], default_component: str) -> list[Series]:
    grouped: dict[tuple[str, str], Series] = {}
    for item in observations:
        if item.kind != "metric" or item.flagged:
            continue
        value = number(item.data.get("value"))
        name = str(item.data.get("name") or item.data.get("metric") or item.data.get("metric_name") or "")
        if value is None or not name:
            continue
        component = item.component or default_component
        series = grouped.setdefault((norm(component), name), Series(component, name))
        if not isinstance(item.data.get("value"), float):
            item.data["value"] = value
        series.points.append(item)
    for series in grouped.values():
        _analyse(series)
    return list(grouped.values())


def _current_run(hits: list[int]) -> list[int]:
    """The run of abnormal readings that is the incident. A blip well before it is not its start.

    One or two normal readings do not end a run. Single readings scattered over time are one
    flapping problem, so then every one counts.
    """

    runs: list[list[int]] = []
    for index in hits:
        if runs and index - runs[-1][-1] <= 3:
            runs[-1].append(index)
        else:
            runs.append([index])
    run = next((run for run in reversed(runs) if len(run) >= 2), hits)
    if len(run) >= 4 and run[1] - run[0] > 1 and run[3] - run[1] == 2:
        return run[1:]  # one reading, back to normal, then a lasting change: the first was a blip
    return run


def analyse_derived(series: Series) -> Series:
    """The same test for durations calculated from spans."""

    _analyse(series)
    # One slow call in a trace is a hiccup. The monitor waits for as many readings before it opens a case.
    series.sustained = series.sustained and len(series.current) >= MIN_SLOW_CALLS
    return series


def _analyse(series: Series) -> None:
    if all(item.ts for item in series.points):
        series.points.sort(key=lambda item: item.ts)  # type: ignore[arg-type, return-value]
    values = series.values
    bad_up, bad_down = bool(UP_IS_BAD.search(series.name)), bool(DOWN_IS_BAD.search(series.name))
    if series.derived:  # a duration, whatever words the operation's name contains
        bad_up, bad_down = True, False
    limits = [number(item.data.get("threshold") or item.data.get("limit") or item.data.get("max")) if not series.derived else None
              for item in series.points]
    base_given = None if series.derived else number(series.points[0].data.get("baseline") or series.points[0].data.get("expected"))
    head = values[:max(1, len(values) // 3)]
    series.baseline = base = base_given if base_given is not None else statistics.median(head)
    spread = 1.4826 * statistics.median(abs(value - base) for value in head)
    margin = max(4 * spread, 0.5 * abs(base), 1e-9)
    if re.search(r"(?i)rate|ratio|share|percent|pct|util", series.name):
        # A step of under five points in a share is noise, however small the baseline.
        margin = max(margin, 0.05 * (100 if max(map(abs, values)) > 1.5 else 1))
    if step := _STEP_TIME.search(series.name):
        margin = max(margin, 100 if step.group(1).lower().startswith("m") else 0.1)
    if series.derived:
        margin = max(margin, 10.0)  # milliseconds: below this, scheduling noise
    hits: list[int] = []
    start = 0 if base_given is not None else len(head)
    for index, value in enumerate(values):
        limit = limits[index]
        up, down = value - base > margin, base - value > margin
        breach = limit is not None and (value < limit if bad_down and not bad_up else value > limit)
        if breach or (index >= start and ((up and (bad_up or not bad_down)) or (down and (bad_down or not bad_up)))):
            if limit is not None and not breach:
                continue
            hits.append(index)
    series.margin = margin
    if not hits:
        series.peak = values[-1]
        return
    series.current = now = _current_run(hits)
    series.peak = max((values[index] for index in now), key=lambda value: abs(value - base))
    if bad_up:
        series.peak = max(values[index] for index in now)
    named_bad = bad_up or bad_down or (bool(TRAFFIC.search(series.name)) and series.peak < base)
    series.moved, series.hits = True, hits
    series.abnormal = named_bad or any(limits)
    tail = len(values) - 1
    series.sustained = len(hits) >= 2 or hits[-1] == tail
    series.direction = "up" if series.peak > base else "down"
    stated = limits[now[0]]
    series.limit_given = stated is not None
    series.threshold = stated if stated is not None else base + margin if series.direction == "up" else base - margin
    series.onset = series.points[now[0]].ts
    series.evidence = [series.points[index].id for index in now[:4]]
    if start and series.points[start - 1].id not in series.evidence:
        series.evidence.insert(0, series.points[start - 1].id)


def schema_difference(observations: list[Observation]) -> dict[str, Any] | None:
    """Compare declared and received columns when a source records both."""

    sides: dict[str, dict[str, str]] = defaultdict(dict)
    cited: list[str] = []
    component = None
    for item in observations:
        if item.kind != "schema" or item.flagged:
            continue
        path = str(item.data.get("path") or item.data.get("parameter") or "")
        labels = f"{path} {item.data.get('version_role', '')}".lower()
        side = "old" if re.search(r"expect|previous|before|old|contract|declared|baseline|registered", labels) else \
            "new" if re.search(r"actual|observed|received|current|after|new|incoming|detected|producer", labels) else ""
        if not side:
            continue
        column = item.data.get("column") or item.data.get("field")
        if column is None and item.data.get("name") and item.data.get("type"):
            column = item.data["name"]
        value = item.data.get("value")
        if column is not None:
            sides[side][str(column)] = str(item.data.get("type") or item.data.get("data_type") or "")
        elif isinstance(value, list):
            sides[side].update({str(name): "" for name in value})
        elif isinstance(value, str) and path.rsplit(".", 1)[-1] not in ("version", "table", "dataset", "name", "owner"):
            sides[side][path.rsplit(".", 1)[-1]] = value
        else:
            continue
        cited.append(item.id)
        component = component or item.component
    if not sides.get("old") or not sides.get("new"):
        return None
    old, new = sides["old"], sides["new"]
    removed = sorted(set(old) - set(new))
    changed = sorted(name for name in set(old) & set(new) if old[name] and new[name] and old[name].lower() != new[name].lower())
    if not removed and not changed:
        return None
    return {"removed": removed, "added": sorted(set(new) - set(old)), "component": component,
            "changed": [{"column": name, "old": old[name], "new": new[name]} for name in changed], "evidence": cited}
