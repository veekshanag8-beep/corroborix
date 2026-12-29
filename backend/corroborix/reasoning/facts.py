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

from .knowledge import UNIT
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


# "run 429 failed" counts runs. Only the counter is dropped: a status in the same message is still read.
_COUNTER = re.compile(r"(?i)(?<![\w-])(run|job|task|batch|attempt|iteration|step|line|row)(\s+(?:no\.?|number)?\s*#?)[45]\d\d(?![\w-]|\.\d|" + UNIT + ")")


@_once
def error_text(item: Observation) -> str:
    """The words that may describe a failure, including nested error fields."""

    parts = [item.text]
    for key, value in item.data.items():
        if re.search(r"(?i)error|reason|exception|cause|detail|message|output|failure|stack|description|summary|name|code", key):
            parts.append(value if isinstance(value, str) else
                         " ".join(str(v) for v in value.values()) if isinstance(value, dict) else str(value))
    text = _COUNTER.sub(r"\1", " ".join(dict.fromkeys(part for part in parts if part)))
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

# -- what a metric means ---------------------------------------------------------------
# A share of work that failed, or that succeeded. One point more failures matters however small the usual
# level is, so both are judged by the failed part: 99.9% available is 0.1% failed.
_SHARE = r"(?:^|[^a-z])(?:rate|ratio|share|fraction|percent|percentage|pct)(?:[^a-z]|$)"
_NO_SHARE = r"(?:^|[^a-z])(?:per_?(?:s|sec|second|min|minute|hour|day)|rps|qps|seconds|bytes|count|total|budget|remaining)(?:[^a-z]|$)"
_SUCCEEDED = re.compile(r"(?i)(?<!un)(?:availability|success)|uptime")
_FAILED = re.compile(r"(?i)err|fail|5xx|4xx|reject|timeout|downtime|unavailability|unsuccess")
_UNITS = {"%": "percent", "percent": "percent", "percentage": "percent", "pct": "percent",
          "ratio": "ratio", "fraction": "ratio", "share": "ratio", "1": "ratio"}
# Review policy, as parts of all work.
FAILED_STEP = 0.005  # this much more failed work is not noise
OTHER_STEP = 0.05  # for any other share, such as utilisation or empty values
UNHEALTHY = 0.05  # with this much failing, a level is no example of normal
MIN_LASTING = 3  # readings in a row, when a step is too small to be believed at once


def outcome_of(name: str) -> str:
    """ "failed" or "succeeded" when the metric is a share of work with that outcome, otherwise empty."""

    if re.search(_NO_SHARE, name, re.I) or not (re.search(_SHARE, name, re.I) or re.search(r"(?i)(?:^|[^a-z])availability$", name)):
        return ""
    return "succeeded" if _SUCCEEDED.search(name) else "failed" if _FAILED.search(name) else ""


def stated_unit(data: dict[str, Any], name: str = "") -> str:
    """The unit that the record or the name states: "percent", "ratio" or empty."""

    if unit := _UNITS.get(str(data.get("unit") or "").strip().lower()):
        return unit
    return "percent" if re.search(r"(?i)percent|pct", name) else "ratio" if re.search(r"(?i)(?:^|[^a-z])(?:ratio|fraction|share)(?:[^a-z]|$)", name) else ""


def _usual_unit(name: str, level: float) -> str:
    """The unit of a share that states none. By convention that is a ratio, unless its usual level rules a ratio out.

    Only the usual level is asked, never the reading under test. So one metric keeps one unit however bad it gets.
    """

    outcome = outcome_of(name)
    if not outcome and not re.search(r"(?i)rate|util", name):
        return ""
    if level <= 1:
        return "ratio"
    return "percent" if level <= 100 and (outcome == "succeeded" or "util" in name.lower()) else ""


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
    unit: str = ""  # "percent" or "ratio" for a share, empty when it is neither or cannot be known
    doubt: str = ""  # why "nothing is wrong" cannot be said, although no lasting deviation was found
    vouched: bool = False  # something shows that the usual level is a healthy one
    small_step: bool = False  # a few points more failures: real if it lasts, but easily chance while little is known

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
        percent = self.unit == "percent" or not self.unit and self.peak > 1.5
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


def _analyse(series: Series, stated: float | None = None, below: bool = False) -> None:
    """Find the usual level, what left it and for how long. ``stated`` is a limit that an alert gives for this metric."""

    if all(item.ts for item in series.points):
        series.points.sort(key=lambda item: item.ts)  # type: ignore[arg-type, return-value]
    values = series.values
    outcome = "" if series.derived else outcome_of(series.name)
    bad_up, bad_down = bool(UP_IS_BAD.search(series.name)), bool(DOWN_IS_BAD.search(series.name))
    if series.derived or outcome:  # a duration, or a share of failed or successful work, whatever other words the name contains
        bad_up, bad_down = outcome != "succeeded", outcome == "succeeded"
    limits = [number(item.data.get("threshold") or item.data.get("limit") or item.data.get("max")) if not series.derived else None
              for item in series.points]
    given = None if series.derived else number(series.points[0].data.get("baseline") or series.points[0].data.get("expected"))
    head = values[:max(1, len(values) // 3)]
    series.baseline = base = given if given is not None else statistics.median(head)
    if not series.derived:
        series.unit = stated_unit(series.points[0].data, series.name) or _usual_unit(series.name, base)
    whole = {"percent": 100.0, "ratio": 1.0}.get(series.unit, 0.0)
    noise = 4 * 1.4826 * statistics.median(abs(value - base) for value in head)
    size, floor = abs(base), 1e-9  # how large the usual level is, and the smallest step that means anything
    if outcome and whole:
        size, floor = max(0.0, whole - base) if bad_down else size, FAILED_STEP * whole
        # With little traffic one failure moves the share by a visible step, and most readings show none. So the second
        # largest movement counts as noise too. The largest does not, since one spike says nothing about normal.
        noise = max(noise, 2 * sorted((abs(value - base) for value in head), reverse=True)[1] if len(head) > 1 else 0.0)
    elif whole and re.search(r"(?i)rate|ratio|share|percent|pct|util", series.name):
        floor = OTHER_STEP * whole
    if step := _STEP_TIME.search(series.name):
        floor = max(floor, 100 if step.group(1).lower().startswith("m") else 0.1)
    if series.derived:
        floor = max(floor, 10.0)  # milliseconds: below this, scheduling noise
    margin, slight = max(noise, 0.5 * size, floor), max(noise, 0.2 * size, floor / 5)

    def crossed(index: int) -> bool:
        """Beyond a stated limit?"""

        if limits[index] is not None:
            return values[index] < limits[index] if bad_down and not bad_up else values[index] > limits[index]  # type: ignore[operator]
        return stated is not None and (values[index] < stated if below else values[index] > stated)

    breaches = {index for index in range(len(values)) if crossed(index)}
    if stated is not None:  # a level that is normal here may brush against a tight limit: only a lasting breach counts then
        for run in _unbroken(sorted(breaches)):
            if len(run) < MIN_LASTING and all(abs(values[index] - base) <= slight for index in run):
                breaches -= set(run)
    hits: list[int] = []
    start = 0 if given is not None else len(head)
    for index, value in enumerate(values):
        up, down = value - base > margin, base - value > margin
        left = index >= start and ((up and (bad_up or not bad_down)) or (down and (bad_down or not bad_up)))
        if index in breaches or (left and limits[index] is None):
            hits.append(index)
    series.margin, series.vouched = margin, given is not None or stated is not None or any(limit is not None for limit in limits)
    series.doubt = _doubt(series, hits, start, slight, outcome, whole, bad_up, bad_down)
    if outcome and whole and not series.doubt:
        series.vouched = True
    if not hits:
        series.peak = values[-1]
        return
    series.current = now = _current_run(hits)
    series.peak = max((values[index] for index in now), key=lambda value: abs(value - base))
    if bad_up:
        series.peak = max(values[index] for index in now)
    named_bad = bad_up or bad_down or (bool(TRAFFIC.search(series.name)) and series.peak < base)
    series.moved, series.hits = True, hits
    series.abnormal = named_bad or bool(breaches)
    tail = len(values) - 1
    series.sustained = len(hits) >= 2 or hits[-1] == tail
    if not breaches:
        series.small_step = bool(outcome and whole) and abs(series.peak - base) <= OTHER_STEP * whole
        if series.small_step:
            series.sustained = len(now) >= MIN_LASTING
        if given is None and hits[0] < 2:  # one reading does not show what is normal
            series.sustained = False
            series.doubt = f"Only one reading of {series.name} came before it changed, which does not show what is normal."
    series.direction = "up" if series.peak > base else "down"
    told = limits[now[0]] if limits[now[0]] is not None else stated if now[0] in breaches else None
    if told is not None and series.peak == base:
        series.direction = "up" if series.peak > told else "down"
    series.limit_given = told is not None
    series.threshold = told if told is not None else base + margin if series.direction == "up" else base - margin
    series.onset = series.points[now[0]].ts
    series.evidence = [series.points[index].id for index in now[:4]]
    if start and series.points[start - 1].id not in series.evidence:
        series.evidence.insert(0, series.points[start - 1].id)
    if not series.sustained and not series.doubt and hits[-1] == tail:
        series.doubt = f"The last reading of {series.name} is out of range, and nothing later shows whether that lasted."
    elif not series.sustained and not series.doubt:
        series.vouched = True  # it left its usual level and came back to it


def _unbroken(indexes: list[int]) -> list[list[int]]:
    runs: list[list[int]] = []
    for index in indexes:
        if runs and index == runs[-1][-1] + 1:
            runs[-1].append(index)
        else:
            runs.append([index])
    return runs


def _doubt(series: Series, hits: list[int], start: int, slight: float, outcome: str, whole: float, bad_up: bool, bad_down: bool) -> str:
    """Why the readings do not show that all is well, even if none is out of range."""

    values, base = series.values, series.baseline or 0.0
    if bad_up == bad_down:
        return ""
    worse = [(value - base) * (1 if bad_up else -1) for value in values]
    if outcome and whole and (base if bad_up else whole - base) >= UNHEALTHY * whole:
        return f"{series.name} was already at {base:g} when the readings begin, so they do not show what is normal."
    ending = worse[-max(1, len(worse) // 3):]
    if start and len(values) > MIN_LASTING and not hits and -statistics.median(ending) > max(series.margin, 0.5 * abs(base) if bad_up else 0):
        return f"{series.name} was worse when the readings begin ({base:g}) than later, so its first level was not normal."
    if len(values) - start >= MIN_LASTING and min(worse[-MIN_LASTING:]) > slight:
        return f"{series.name} moved from {base:g} to {values[-1]:g} and stayed there. That is less than an incident needs and more than its normal changes."
    return ""


def alerted_lines(signal: Observation, series: list[Series]) -> list[Series]:
    """The metrics that an alert is about. Equal names count before similar ones, and its own component before others."""

    names = [norm(str(signal.data[key])) for key in ("name", "metric", "metric_name", "alert_name") if signal.data.get(key)]
    found = [line for line in series if norm(line.name) in names] or [line for line in series if any(norm(line.name) in name for name in names)]
    if signal.component:
        found = [line for line in found if norm(line.component) == norm(signal.component)] or found
    return found


def apply_alert_limits(signals: list[Observation], series: list[Series]) -> list[str]:
    """Judge each metric by the limit that its alert states. Returns why some breach cannot be called over.

    A limit is used only if it is clear which metric it belongs to and in which scale it is written.
    """

    doubts: list[str] = []
    for signal in signals:
        raw = next((signal.data[key] for key in ("threshold", "limit") if signal.data.get(key) not in (None, "")), None)
        limit, value = number(raw), number(signal.data.get("value"))
        if limit is None:
            continue
        name = str(signal.data.get("metric") or signal.data.get("metric_name") or signal.data.get("name") or "the metric")
        lines = [line for line in alerted_lines(signal, series) if not line.derived]
        below = _limit_is_lower(signal, lines[0].name if lines else name, limit, value)
        breached = value is not None and (value < limit if below else value > limit)
        if not lines:
            if breached:
                doubts.append(f"The alert reports {name} at {value:g}, beyond its limit of {limit:g}, and no reading shows that this is over.")
            continue
        if len(lines) > 1 or (signal.component and norm(lines[0].component) != norm(signal.component)):
            for line in lines:
                line.doubt = line.doubt or f"The alert's limit of {limit:g} fits more than one metric, or another component's, so it was not applied."
            continue
        line = lines[0]
        unit = "ratio" if isinstance(raw, str) and raw.strip().endswith("%") else stated_unit(signal.data)
        if unit and line.unit and unit != line.unit:
            scale = 100.0 if line.unit == "percent" else 0.01
            limit, value = limit * scale, value * scale if value is not None else None
        elif not unit and value and line.unit and _other_scale(value, line.values):
            line.doubt = f"The alert reports {value:g} where {line.name} reads about {line.values[-1]:g}. They may use another scale, so its limit was not applied."
            continue
        _analyse(line, limit, below)
        newest = line.points[-1].ts
        if breached and not line.sustained and not line.doubt and not (newest and signal.ts and newest >= signal.ts - _spacing(line)):
            line.doubt = f"The alert reports {line.name} at {value:g}, beyond its limit of {limit:g}, and no later reading shows that this is over."
    return doubts


def _limit_is_lower(signal: Observation, name: str, limit: float, value: float | None) -> bool:
    """Is it bad to fall below this limit?"""

    said = " ".join(str(signal.data.get(key) or "") for key in ("comparator", "operator", "comparison", "condition")).lower()
    if re.search(r"<|\b(?:lte?|less|below|under|min\w*)\b", said):
        return True
    if re.search(r">|\b(?:gte?|greater|more|above|over|max\w*)\b", said):
        return False
    outcome = outcome_of(name)
    return outcome == "succeeded" or not outcome and bool(DOWN_IS_BAD.search(name)) and not UP_IS_BAD.search(name)


def _other_scale(value: float, readings: list[float]) -> bool:
    """Do the readings match the alert's value only after moving the decimal point by two places?"""

    def close(wanted: float) -> bool:
        return any(abs(reading - wanted) <= 0.1 * abs(wanted) for reading in readings)
    return not close(value) and (close(value * 100) or close(value / 100))


def _spacing(line: Series) -> timedelta:
    """One and a half times the usual time between two readings."""

    stamps = [point.ts for point in line.points if point.ts]
    gaps = [(b - a).total_seconds() for a, b in zip(stamps, stamps[1:])]
    return timedelta(seconds=1.5 * statistics.median(gaps) if gaps else 0)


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
