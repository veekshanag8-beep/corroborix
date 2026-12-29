"""Test whether a change caused a mechanism. "It happened before" is never enough.

Four checks, each with its own cited evidence:

* order          - the change took effect before the first failure
* place          - the change touched the failing component or something feeding it
* compatibility  - this kind of change can produce this kind of failure
* counterfactual - without the change, the failure would not have happened
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime, timedelta
from typing import Any, Literal

from corroborix.intake.model import Observation, norm
from corroborix.intake.parse import number, parse_time
from corroborix.topology import DependencyGraph, naming, relation, same_component

from .access import SERVICE_HOST, role_covered, uses_credential
from .acts import gives_access, leaves_alone, what_was_done
from .backing import Backing, backing, place
from .effects import brought_type, describe, gone_elsewhere, harmful, repeats_setting, moved, moved_with_it, names_the_difference, reached_new_limit, suffices
from .flow import queue_balance
from .facts import Series, error_text, failed_at, is_failure, is_health
from .identity import INERT, Moment, index_owner, whole
from .knowledge import Mechanism
from .occurrence import completed_parts
from .undone import undone

Verdict = Literal["PASS", "SUPPORTED", "UNKNOWN", "FAIL"]
RANK = {"PASS": 3, "SUPPORTED": 2, "UNKNOWN": 1, "FAIL": 0}
LOOKBACK = timedelta(hours=72)
# Review policy: the clocks of two recorders may differ by this much, so a smaller gap does not prove an order.
CLOCK_SKEW = timedelta(minutes=5)
_COMMON = {
    "error", "failed", "failure", "status", "reason", "message", "request", "response", "service", "column",
    "table", "field", "value", "query", "string", "job", "task", "pipeline", "component", "instance", "level",
    "timestamp", "version", "config", "configuration", "update", "updated", "change", "changed", "deploy",
    "deployed", "deployment", "release", "production", "staging", "expected", "found", "missing", "after", "before",
    "code", "info", "warn", "exit", "true", "false", "null", "none", "with", "from", "that", "this", "while",
    "transform", "transformation", "data", "type", "name", "path", "line", "file", "main", "connection",
}


def _length(seconds: float) -> str:
    return f"{seconds:.0f} s" if seconds < 90 else f"{seconds / 60:.0f} min"


@dataclass
class Check:
    name: str
    result: Verdict
    explanation: str
    evidence: list[str] = field(default_factory=list)
    calculation: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Trigger:
    """One change examined as a possible cause, whether or not it was accepted."""

    change: Observation
    checks: list[Check]
    shared: list[str]
    accepted: bool
    same_place: bool
    gap_s: float
    linked: bool = True  # something beyond the timing connects the change with this failure
    two_clocks: bool = False  # it came first only by the clocks of two sources, which may differ by more than the gap
    plausible: bool = False  # its value moved the harmful way, whether or not anything shows that it was enough
    undecided: str = ""  # why the order cannot be known, for a change that fits in every other way
    doubtful: bool = False  # nothing shows that it was carried out, and nothing denies it
    grounds: Backing | None = None  # what shows that it was in effect

    def check(self, name: str) -> Check:
        return next(item for item in self.checks if item.name == name)

    @property
    def rank(self) -> tuple[int, int, int]:
        return RANK[self.check("counterfactual").result], 2 if self.shared else 1 if self.linked else 0, 1 if self.same_place else 0

    def describe(self) -> str:
        return describe_change(self.change)


def change_values(change: Observation) -> tuple[str, Any, Any]:
    data = {str(key).lower(): value for key, value in change.data.items()}

    def first(*names: str) -> Any:
        return next((data[name] for name in names if data.get(name) not in (None, "")), None)

    parameter = first("parameter", "setting", "key", "config_key", "field", "property", "name", "path")
    old = first("old_value", "previous_value", "old", "before", "from", "from_value", "previous", "previous_version", "from_version")
    new = first("new_value", "current_value", "new", "after", "to", "to_value", "current", "value", "version", "new_version", "to_version")
    if isinstance(data.get("diff"), dict):
        old = old if old is not None else data["diff"].get("before", data["diff"].get("old"))
        new = new if new is not None else data["diff"].get("after", data["diff"].get("new"))
    if old is None and new is None:
        text = "; ".join(completed_parts(change_text(change, between="\n")))
        match = re.search(r"([\w.\-]+)[\"']?\s*(?:was |is |changed |reduced |lowered |increased |raised |set |updated )*"
                          r"(?:from|:)\s*([\d.]+\s?\w{0,3})\s*(?:to|->|=>)\s*([\d.]+\s?\w{0,3})", text, re.I)
        if match:
            parameter = parameter or match.group(1)
            old, new = match.group(2).strip(), match.group(3).strip()
    return (str(parameter) if parameter is not None and not isinstance(parameter, (dict, list)) else ""), old, new


def change_label(change: Observation) -> str:
    for key in ("change_id", "commit", "commit_id", "sha", "deployment_id", "release_id", "id", "pr", "revision"):
        value = change.data.get(key)
        if isinstance(value, (str, int)) and str(value):
            return str(value)
    return change.id


def describe_change(change: Observation) -> str:
    parameter, old, new = change_values(change)
    where = f" on {change.component}" if change.component else ""
    if parameter and old is not None and new is not None:
        return f"{change_label(change)} changed {parameter}{where} from {old} to {new}"
    summary = change.text.strip().rstrip(".")
    return f"{change_label(change)}{where}: {summary[:160]}"


def change_text(change: Observation, related: Sequence[Observation] = (), between: str = " ") -> str:
    parts: list[str] = []

    def walk(value: Any, key: str = "") -> None:
        if isinstance(value, dict):
            for name, item in value.items():
                walk(item, str(name))
        elif isinstance(value, list):
            for item in value:
                walk(item, key)
        elif value is not None and not re.search(r"(?i)time|_at$|author|actor|reviewer|^by$", key):
            parts.append(str(value))
    walk(change.data)
    parts.extend(error_text(item) + " " + str(item.data.get("snippet") or item.data.get("diff") or "") for item in related)
    return between.join(parts)


def related_code(change: Observation, observations: Sequence[Observation]) -> list[Observation]:
    """Diffs and config records that describe the same change."""

    ids = {str(change.data.get(key)) for key in ("commit", "commit_id", "sha", "change_id") if change.data.get(key)}
    found = []
    for item in observations:
        if item.kind != "code" or item.flagged:
            continue
        own = {str(item.data.get(key)) for key in ("commit", "commit_id", "sha", "change_id") if item.data.get(key)}
        near = item.ts and change.ts and abs((item.ts - change.ts).total_seconds()) < 3600
        if ids & own or (near and same_component(item.component, change.component)):
            found.append(item)
    return found


_EXTENSION = re.compile(r"(?i)sql|py|ipynb|json|ya?ml|csv|tsv|parquet|avro|java|scala|kt|go|ts|js|sh|tf|toml|xml|txt")


def _shared_names(left: str, right: str, exclude: Sequence[str | None]) -> set[str]:
    """Whole names in both texts, or a container in one of them that the other names on its own, such as a dropped schema."""

    ours, theirs = identifiers(left, exclude), identifiers(right, exclude)
    return ours & theirs | ours & identifiers(right, exclude, containers=True) | identifiers(left, exclude, containers=True) & theirs


def identifiers(text: str, exclude: Sequence[str | None], containers: bool = False) -> set[str]:
    """Distinctive names: quoted words and tokens with separators, digits or camel case. ``containers`` adds what they lie in."""

    skip = {part for name in exclude if name for part in [name.lower(), *re.split(r"[\W_]+", name.lower())]}
    found: set[str] = set()
    for quoted in re.findall(r"[`'\"]([A-Za-z_][\w.\-]{2,80})[`'\"]", text):
        found.add(quoted.lower())
    for token in re.findall(r"[A-Za-z_][\w]*(?:[.\-/][A-Za-z_]\w*)*", text):
        if re.search(r"_|\.|\d|[a-z][A-Z]|/|-", token) and len(token) >= 4:
            found.add(token.lower())
            parts = re.split(r"[./]", token)
            if len(parts) > 1 and _EXTENSION.fullmatch(parts[-1]):
                parts = parts[:-1]
            # "stg_mart.sales" and "stg_mart.costs" are two tables: what they lie in is not a name they share.
            found.update(part.lower() for part in (parts[:-1] if containers else parts[-1:]) if "_" in part and len(part) >= 4)
    return {token for token in found if token not in _COMMON and token not in skip
            and not re.fullmatch(r"\d{4}-\d\d.*|t?\d+z?|v?\d+(?:\.\d+)*", token)}


def _fmt(value: float, sized: bool = False) -> str:
    """A readable number. ``sized`` means bytes; other counts keep their plain value."""

    if sized:
        for size, unit in ((1e12, "TB"), (1e9, "GB"), (1e6, "MB"), (1e3, "KB")):
            if value >= size:
                return f"{round(value / size, 1):g} {unit}"
        return f"{value:g} bytes"
    return f"{value:.0f}" if value >= 100 or value == int(value) else f"{value:.1f}"


def unit_scale(name: str) -> float:
    """Base units per unit named by a suffix: ``memory_limit_mb`` counts in megabytes."""

    match = re.search(r"(?i)(?:^|[_.\-])([kmgt])i?b$", name)
    return {"k": 1e3, "m": 1e6, "g": 1e9, "t": 1e12}[match.group(1).lower()] if match else 1.0


def scaled(name: str, raw: Any) -> float | None:
    """A value in base units. A unit written with the value wins over the name's."""

    value = number(raw)
    if value is None or (isinstance(raw, str) and re.search(r"[A-Za-z]", raw)):
        return value
    return value * unit_scale(name)


# -- counterfactuals -----------------------------------------------------------
# A queue length counts waiting items, not the workers or slots that would serve them.
_QUEUE = re.compile(r"(?i)lag|backlog|undelivered|unacked|queue|oldest|depth")


def demand_estimates(component: str | None, resource: re.Pattern[str], old: float, new: float,
                     changed_at: datetime | None, observations: Sequence[Observation],
                     series: Sequence[Series], since: datetime | None = None) -> list[dict[str, Any]]:
    """Estimate demand in the limit's own units, saying how each number was obtained."""

    found: list[dict[str, Any]] = []
    for item in observations:
        if item.flagged or item.kind not in ("log", "run", "note") or not same_component(item.component, component):
            continue
        data = {key.lower(): scaled(key, value) for key, value in item.data.items()}
        waiting = next((data[k] for k in data if re.search(r"wait(?:ers|ing)|queued|pending", k) and data[k] is not None), None)
        size = next((data[k] for k in data if re.search(r"max|size|limit|capacity", k) and resource.search(k)
                     and data[k] is not None), None)
        if waiting and resource.search(item.text):
            holding = size if size is not None else new
            found.append({"demand": waiting + holding, "evidence": [item.id], "censored": False,
                          "method": f"{_fmt(waiting)} waiting + {_fmt(holding)} already in use"})
        for key, value in data.items():
            if value and re.search(r"(?:in_?use|active|used|requested|required|peak|needed|demand|rss)", key) \
                    and resource.search(key + " " + item.text) and not re.search(r"ratio|pct|percent|util", key):
                found.append({"demand": value, "evidence": [item.id], "censored": value == new, "method": f"{key} in a log record"})
        ratio = re.search(r"([\d.]+ ?[KMGT]i?B) (?:of|/) [\d.]+ ?[KMGT]i?B", item.text)
        if ratio and resource.search(item.text) and number(ratio.group(1)):
            found.append({"demand": number(ratio.group(1)), "evidence": [item.id], "censored": False, "method": f"{ratio.group(1)} in use when it failed"})
        sized = re.search(r"(?:need(?:s|ed)?|requir(?:es|ed)|requested|using|used|peak(?:ed at)?)\s+(?:about |up to )?([\d.]+\s?[A-Za-z]{0,3})\b", item.text)
        if sized and resource.search(item.text) and number(sized.group(1)):
            found.append({"demand": number(sized.group(1)), "evidence": [item.id], "censored": False, "method": "stated in a log record"})
    for line in series:
        if not same_component(line.component, component) or not resource.search(line.name) or _QUEUE.search(line.name):
            continue
        scale = unit_scale(line.name)
        before = [p for p in line.points if changed_at and p.ts and p.ts <= changed_at and (since is None or p.ts > since)]
        after = [p for p in line.points if not (changed_at and p.ts and p.ts <= changed_at)]
        if re.search(r"(?i)util|ratio|percent|pct|saturation", line.name):
            if before:
                top = max(before, key=lambda p: float(p.data["value"]))
                share = float(top.data["value"])
                share = share / 100 if share > 1.5 or re.search(r"(?i)pct|percent", line.name) else share
                found.append({"demand": share * old, "evidence": [top.id], "censored": False,
                              "method": f"{share:.0%} of the old limit of {_fmt(old)} was in use before the change"})
        elif not re.search(r"(?i)limit|max|capacity|quota$|size$", line.name):
            for group, label in ((after, "after"), (before, "before")):
                if group:
                    top = max(group, key=lambda p: float(p.data["value"]))
                    value = float(top.data["value"]) * scale
                    if value > 0:
                        found.append({"demand": value, "evidence": [top.id], "censored": label == "after" and value == new,
                                      "method": f"peak {line.name} {label} the change"})
    return found


def capacity_counterfactual(component: str | None, mechanism: Mechanism, change: Observation,
                            observations: Sequence[Observation], series: Sequence[Series]) -> Check | None:
    """Would the observed demand have fitted the previous limit?"""

    parameter, old_raw, new_raw = change_values(change)
    old, new = number(old_raw), number(new_raw)
    if old is None or new is None or mechanism.resource is None or not parameter:
        return None
    if old == new:
        return Check("counterfactual", "FAIL", f"{parameter} did not change in value.", [change.id])
    if mechanism.relation == "duration":
        return _duration(component, mechanism, change, observations, series, parameter, old, new)
    if new > old and mechanism.id == "rate_limited" and same_component(change.component, component):
        return _caller_demand(change, mechanism, observations, parameter, old, new)
    if not mechanism.resource.search(parameter):
        return None
    sized = mechanism.id in ("memory_exhaustion", "storage_exhaustion")
    old, new = scaled(parameter, old_raw) or old, scaled(parameter, new_raw) or new
    if new > old:
        return Check("counterfactual", "FAIL",
                     f"{parameter} was raised from {old_raw} to {new_raw}. More capacity does not cause exhaustion.", [change.id])
    # A share of the old limit only means something while that limit was in force.
    since = max((item.ts for item in observations if item.kind == "change" and item.ts and change.ts and item.ts < change.ts
                 and same_component(item.component, change.component) and change_values(item)[0] == parameter), default=None)
    estimates = demand_estimates(component, mechanism.resource, old, new, change.ts, observations,
                                 [line for line in series if not repeats_setting(line, parameter, old_raw, new_raw)], since)
    # What a queue of work needed is a matter of what arrived and what was processed.
    enough, balance, cited, sums = queue_balance(component, change.ts, old, new, series) if mechanism.flow and change.ts else (False, "", [], None)
    if enough:
        return Check("counterfactual", "PASS", balance, [change.id, *cited], sums)
    if not estimates:
        if balance:
            return Check("counterfactual", "UNKNOWN", f"{parameter} fell from {old_raw} to {new_raw}. {balance}", [change.id])
        return Check("counterfactual", "UNKNOWN",
                     f"{parameter} fell from {old_raw} to {new_raw}, but nothing retrieved shows how much was needed.", [change.id])
    exact = [item for item in estimates if not item["censored"]]
    best = max(exact or estimates, key=lambda item: item["demand"])
    demand = best["demand"]
    calculation = {"parameter": parameter, "old_limit": old, "new_limit": new, "demand": round(demand, 2),
                   "demand_method": best["method"], "share_of_old_limit": round(demand / old, 3) if old else None,
                   "share_of_new_limit": round(demand / new, 3) if new else None,
                   "estimates": [{**item, "demand": round(item["demand"], 2)} for item in estimates[:6]]}
    cited = list(dict.fromkeys([change.id, *best["evidence"]]))
    if demand > old:
        return Check("counterfactual", "FAIL",
                     f"Demand of about {_fmt(demand, sized)} is above the old limit of {_fmt(old, sized)} as well, so the failure "
                     "would have happened without this change.", cited, calculation)
    if demand > new or (best["censored"] and demand >= new):
        return Check("counterfactual", "PASS",
                     f"Demand of about {_fmt(demand, sized)} ({best['method']}) fits the old limit of {_fmt(old, sized)} "
                     f"({demand / old:.0%} used) but not the new limit of {_fmt(new, sized)}.", cited, calculation)
    return Check("counterfactual", "FAIL",
                 f"Demand of about {_fmt(demand, sized)} still fits the new limit of {_fmt(new, sized)}, so this change does not "
                 "explain the exhaustion.", cited, calculation)


_PARALLEL = re.compile(r"(?i)parallel|concurren|in.?flight|simultaneous")


def _caller_demand(change: Observation, mechanism: Mechanism, observations: Sequence[Observation], parameter: str,
                   old: float, new: float) -> Check | None:
    """The caller asked for more. Does a limit stated in the evidence lie between the two values?"""

    period = re.search(r"(?i)(?:per|/)[ _]?(second|sec|minute|min|hour|day)", parameter)
    if not _PARALLEL.search(parameter) and not (period and re.search(r"(?i)request|call|quer|rate", parameter)):
        return None  # other settings are not in the same unit as the limit
    for item in observations:
        text = error_text(item)
        stated = re.search(r"(?i)\blimit(?: (?:of|is))?[ :=]*(\d+(?:\.\d+)?)\b", text)
        same_unit = re.search(rf"(?i)(?:per|/)[ _]?{period.group(1)[:3]}", text) if period else _PARALLEL.search(text)
        if item.flagged or not stated or not same_unit or not mechanism.evidence.search(text):
            continue
        limit = float(stated.group(1))
        what = f"requests per {period.group(1).lower()}" if period else "parallel requests"
        calculation = {"parameter": parameter, "old_demand": old, "new_demand": new, "limit": limit, "demand_method": "limit stated in a log record"}
        if old <= limit < new:
            return Check("counterfactual", "PASS", f"{_fmt(old)} {what} fit the stated limit of {_fmt(limit)}. {_fmt(new)} do not.",
                         [change.id, item.id], calculation)
        if old > limit:
            return Check("counterfactual", "FAIL", f"{_fmt(old)} {what} were already above the stated limit of {_fmt(limit)}.",
                         [change.id, item.id], calculation)
    return None


def _switched_off(parameter: str, old: Any, new: Any) -> bool:
    words = {"true": True, "on": True, "yes": True, "enabled": True, "1": True, "false": False, "off": False, "no": False, "disabled": False, "0": False}
    before, after = words.get(str(old).lower()), words.get(str(new).lower())
    if re.search(r"(?i)disabled|paused|maintenance", parameter):
        return before is False and after is True
    return bool(re.search(r"(?i)enabled|active|available|running|online", parameter)) and before is True and after is False


def _as_done(change: Observation, names: Sequence[str]) -> Observation:
    """The change with only those parts of its description that record something as done. Everything else on record stays."""

    texts = {key: "; ".join(completed_parts(change.data[key], names)) for key in ("summary", "title", "message", "description") if isinstance(change.data.get(key), str)}
    return replace(change, text="; ".join(completed_parts(change.text, names)), data={**change.data, **texts})


def _described_act(change: Observation, mechanism: Mechanism, shared: Sequence[str], code: Sequence[Observation]) -> str:
    """What a change without values, files or code says it did to the name it shares with the error. Empty if the record shows it itself."""

    parameter, old, _ = change_values(change)
    if code or parameter or old is not None or not shared or any(re.fullmatch(r"(?i)files?|paths?|changed_files|filename|diff", str(key)) for key in change.data):
        return ""
    said = next((str(change.data[key]) for key in ("summary", "title", "message", "description") if change.data.get(key)), "")
    return what_was_done(said, shared, code=mechanism.any_trigger or mechanism.domain == "application_defect",
                         own=None if mechanism.any_trigger else mechanism.triggers, acts=mechanism.acts)


def _began_before(run: Observation, change: Observation) -> bool:
    started = parse_time(run.data.get("started_at") or run.data.get("start_time"))
    return bool(started and change.ts and started < change.ts)


def _duration(component: str | None, mechanism: Mechanism, change: Observation, observations: Sequence[Observation],
              series: Sequence[Series], parameter: str, old: float, new: float) -> Check | None:
    if not re.search(r"(?i)time_?out|deadline|ttl", parameter):
        return None
    if new > old:
        return Check("counterfactual", "FAIL", f"{parameter} was made longer, which does not cause earlier timeouts.", [change.id])
    unit = 0.001 if re.search(r"(?i)_ms$|millis", parameter) else 1.0
    old_s, new_s = old * unit, new * unit
    found: list[tuple[float, str]] = []
    for line in series:
        if same_component(line.component, component) and re.search(r"(?i)latenc|duration|elapsed|_time", line.name):
            scale = 0.001 if re.search(r"(?i)ms|milli", line.name) else 1.0
            before = [p for p in line.points if change.ts and p.ts and p.ts <= change.ts] or line.points
            top = max(before, key=lambda p: float(p.data["value"]))
            found.append((float(top.data["value"]) * scale, top.id))
    for item in observations:
        if item.kind == "run" and is_health(item) and same_component(item.component, component):
            for key, value in item.data.items():
                if re.search(r"(?i)duration|elapsed", key) and number(value):
                    found.append(((number(value) or 0) * (0.001 if re.search(r"(?i)ms|milli", key) else 1), item.id))
    if not found:
        return Check("counterfactual", "UNKNOWN",
                     f"{parameter} was shortened, but no normal duration was retrieved to compare with it.", [change.id])
    normal, citation = max(found)
    calculation = {"parameter": parameter, "old_limit": old_s, "new_limit": new_s, "demand": round(normal, 3), "unit": "seconds",
                   "demand_method": "longest normal duration observed before the change"}
    if new_s < normal <= old_s:
        return Check("counterfactual", "PASS", f"Normal work takes up to {normal:g} s. That fits the old timeout of "
                     f"{old_s:g} s but not the new one of {new_s:g} s.", [change.id, citation], calculation)
    verdict = "already exceeded the old timeout" if normal > old_s else "still fits the new timeout"
    return Check("counterfactual", "FAIL", f"Normal work of up to {normal:g} s {verdict}.", [change.id, citation], calculation)


def contrast(component: str | None, change: Observation, failures: Sequence[Observation], observations: Sequence[Observation],
             series: Sequence[Series]) -> tuple[bool, list[str]]:
    """Working before the change and failing after it, on the same component."""

    if change.ts is None:
        return False, []
    good = [item for item in observations if item.ts and item.ts <= change.ts and not item.flagged
            and same_component(item.component, component) and is_health(item)]
    normal = [line for line in series if line.abnormal and line.onset and line.onset > change.ts
              and same_component(line.component, component) and line.points[0].ts and line.points[0].ts <= change.ts]
    failed_before = [item for item in failures if (at := failed_at(item)) and at <= change.ts]
    if failed_before or not (good or normal):
        return False, [item.id for item in failed_before[:2]]
    cited = [item.id for item in sorted(good, key=lambda item: item.ts, reverse=True)[:1]]  # type: ignore[arg-type, return-value]
    cited += [normal[0].points[0].id] if normal and not cited else []
    return True, cited


def _normal_after(change: Observation, component: str | None, onset: datetime, series: Sequence[Series]) -> list[Observation]:
    """Normal readings between the change and the first abnormal one. A few are allowed, since readings lag."""

    for line in series:
        if line.abnormal and line.onset == onset and same_component(line.component, component):
            calm = [item for index, item in enumerate(line.points) if index not in line.hits and item.ts and change.ts
                    and change.ts < item.ts < onset]
            return calm if len(calm) > 3 else []
    return []


# -- when the order cannot be known ----------------------------------------------
def _recorder(onset: datetime | None, hits: Sequence[Observation], component: str | None, series: Sequence[Series]) -> str:
    """Who recorded the first sign. Records of one recorder share one clock."""

    first = next((item for item in hits if failed_at(item) == onset), None)
    if first is None:
        line = next((line for line in series if line.onset == onset and same_component(line.component, component)), None)
        first = line.points[-1] if line else None
    return first.origin if first else ""


def one_clock(change: Observation, recorder: str) -> bool:
    return bool(recorder) and change.origin == recorder


def _reports_new_value(change: Observation, mechanism: Mechanism, hits: Sequence[Observation]) -> Observation | None:
    """A failure that shows the value the change set. It cannot have come before the change, whatever the times say."""

    parameter, old, new = change_values(change)
    if new is None or old is None or str(old) == str(new):
        return None
    leaf = re.split(r"[.\[\]]", parameter)[-1].lower()
    for item in hits:
        for key, value in item.data.items():
            name = key.lower()
            limit = mechanism.resource is not None and mechanism.resource.search(name) and re.search(r"max|size|limit|capacity", name)
            if (name == leaf or limit) and str(value).lower() == str(new).lower():
                return item
    return None


# -- a change that is over, or that only put something back -------------------------
def _same_setting(change: Observation, others: Sequence[Observation]) -> list[Observation]:
    parameter = change_values(change)[0]
    return [item for item in others if parameter and item.kind == "change" and item is not change and item.ts and change.ts
            and norm(item.component) == norm(change.component) and change_values(item)[0] == parameter
            and not INERT.match(str(item.data.get("status") or item.data.get("state") or ""))]


def _equal(left: Any, right: Any) -> bool:
    return left is not None and right is not None and str(left).strip().lower() == str(right).strip().lower()


def replaced_by(change: Observation, onset: datetime, observations: Sequence[Observation]) -> Observation | None:
    """The first later change that gave the setting another value before the failure began."""

    new = change_values(change)[2]
    later = [item for item in _same_setting(change, observations) if change.ts < item.ts < onset and not _equal(change_values(item)[2], new)]  # type: ignore[operator]
    return min(later, key=lambda item: item.ts, default=None)  # type: ignore[arg-type, return-value]


def _worked_under(change: Observation, mechanism: Mechanism, component: str | None, observations: Sequence[Observation],
                  series: Sequence[Series]) -> tuple[Observation, Observation] | None:
    """For a change that restores a value: what had replaced that value, and a record of ``component`` working under it.

    Nothing is returned if the same failure was seen under that value and the component did not recover from it
    while the value stayed. Known does not mean good.
    """

    new = change_values(change)[2]
    left = [item for item in _same_setting(change, observations) if item.ts < change.ts and _equal(change_values(item)[1], new)]  # type: ignore[operator]
    if not left:
        return None
    before = max(left, key=lambda item: item.ts)  # type: ignore[arg-type, return-value]
    began = max((item.ts for item in _same_setting(change, observations) if item.ts < before.ts), default=None)  # type: ignore[operator, type-var]
    then = [item for item in observations if item.ts and item.ts <= before.ts and (began is None or item.ts > began)  # type: ignore[operator]
            and not item.flagged and same_component(item.component, component)]
    failed = [at for item in then if is_failure(item) and mechanism.evidence.search(error_text(item)) and (at := failed_at(item))]
    if failed:
        since = [item for item in then if is_health(item) and item.ts and item.ts > max(failed)]
        return (before, since[-1]) if len(since) >= LUCKY_RUNS else None
    good = [item for item in then if is_health(item)] or [
        point for line in series if same_component(line.component, component) for index, point in enumerate(line.points)
        if index not in line.hits and line.abnormal and point.ts and point.ts <= before.ts]  # type: ignore[operator]
    return (before, good[-1]) if good else None


# -- what connects a change with a failure, beyond the time -------------------------
def _changed_files(change: Observation, code: Sequence[Observation], failure_text: str) -> list[str]:
    """Files that the change touched and the error names, as a stack trace does."""

    listed: list[str] = []
    for item in (change, *code):
        for key, value in item.data.items():
            if re.search(r"(?i)^(?:files?|paths?|changed_files|filename)$", key):
                listed += [str(entry.get("path") or entry.get("filename") or "") if isinstance(entry, dict) else str(entry)
                           for entry in (value if isinstance(value, list) else [value])]
    names = {re.split(r"[\\/]", name)[-1] for name in listed}
    return sorted(name.lower() for name in names if re.fullmatch(r"\w[\w\-]*\.[A-Za-z]{1,6}", name)
                  and re.search(rf"(?i)(?<![\w\-]){re.escape(name)}(?![\w\-])", failure_text))


_FRAME = re.compile(r"(?<![\w\-./\\])(?:[\w\-.]+[/\\])*([A-Za-z_]\w{3,})\.(?:py|js|ts|jsx|tsx|java|kt|scala|go|rb|php|cs|rs)(?::|\"?, line |\()\d+")
# Files that every program has. Their names say nothing about which part of it was changed.
_ANY_FILE = {"main", "index", "util", "utils", "common", "helper", "helpers", "base", "core", "server", "client", "handler", "handlers", "model", "models", "views", "test", "tests", "config", "settings", "init", "__init__", "__main__", "service", "worker", "runner"}


def _named_module(change: Observation, failure_text: str, components: Sequence[str | None]) -> list[str]:
    """The module of a stack frame that a code change says it reworked, as in "rates.py:88" and "refactor rates lookup".

    Only a release or a code change can break a module, and a name that is also a component's says nothing about the module.
    """

    if not re.search(r"(?i)deploy|release|code|commit|merge|hotfix", " ".join(str(change.data.get(key) or "") for key in ("change_type", "type", "category"))):
        return []
    known = {part for name in components if name for part in re.split(r"[\W_]+", str(name).lower())}
    said = " ".join(str(change.data[key]) for key in ("summary", "title", "description", "message") if change.data.get(key))
    modules = {name.lower() for name in _FRAME.findall(failure_text)} - _ANY_FILE - _COMMON - known
    return sorted(name for name in modules if whole(name, said))


def _names_version(old: Any, new: Any, failure_text: str) -> bool:
    """Does the error itself say that it happened in the new version?"""

    text = str(new or "")
    return bool(re.search(r"\d", text)) and not _equal(old, new) and bool(re.search(
        rf"(?i)\b(?:release|version|build|revision|v)[ =:]*{re.escape(text)}(?![\w.]*\d)", failure_text))


def _only_new_version_fails(change: Observation, component: str | None, hits: Sequence[Observation], observations: Sequence[Observation]) -> bool:
    """The new version fails while another one, running at the same time, works. Time alone cannot explain that."""

    def version(item: Observation) -> str:
        return next((str(value) for key, value in item.data.items() if re.fullmatch(r"(?i)(?:service[._])?version|release|build|image_tag", key)), "")
    new = str(change_values(change)[2] or change.data.get("version") or "")
    failing = {version(item) for item in hits}
    return bool(new) and failing == {new} and any(
        is_health(item) and item.ts and change.ts and item.ts > change.ts and same_component(item.component, component) and version(item) not in ("", new)
        for item in observations)


def same_change(left: Observation, right: Observation) -> bool:
    """Two sources describing one change, such as a commit and the release that carries it."""

    if left.source_id == right.source_id or not left.ts or not right.ts or not same_component(left.component, right.component):
        return False
    names = [left.component, change_label(left), change_label(right)]
    return abs((left.ts - right.ts).total_seconds()) <= 3600 and bool(
        identifiers(change_text(left), names) & identifiers(change_text(right), names))


# -- the four checks -----------------------------------------------------------
LUCKY_RUNS = 3  # review policy
_SIMULTANEOUS = re.compile(r"(?i)parallel|concurren|connection|pool|thread|worker|in.?flight")


def examine_change(change: Observation, mechanism: Mechanism, component: str | None, hits: Sequence[Observation],
                   onset: datetime | None, observations: Sequence[Observation], series: Sequence[Series],
                   graph: DependencyGraph, undoings: Sequence[Observation] = ()) -> Trigger:
    code = related_code(change, observations)
    text = change_text(change, code)
    parameter, old, new = change_values(change)
    failure_text = " ".join(error_text(item) for item in hits)
    exclude = [component, change.component, change_label(change)]
    shared = sorted(_shared_names(text, failure_text, exclude))
    if not shared:  # a quoted plain word in the error, such as a column called "region"
        quoted = {word.lower() for word in re.findall(r"[`'\"]([A-Za-z]\w{2,60})[`'\"]", failure_text)} - _COMMON
        shared = sorted(word for word in quoted if whole(word, text))
    shared = shared or _changed_files(change, code, failure_text) or _named_module(change, failure_text, [*graph.names, component, change.component])
    if mechanism.access:
        shared = [name for name in shared if not SERVICE_HOST.search(name)]
    checks: list[Check] = []
    between: list[Observation] = []
    recorder, undecided, two_clocks = _recorder(onset, hits, component, series), "", False
    exact = one_clock(change, recorder)
    quoted = _reports_new_value(change, mechanism, hits)
    hops = 0 if same_component(change.component, component) else len(graph.path(change.component, component))

    status = str(change.data.get("status") or change.data.get("state") or "")
    gap = (onset - change.ts).total_seconds() if onset and change.ts else float("inf")
    if INERT.match(status):
        checks.append(Check("order", "FAIL", f"The change is recorded as {status!r}, so it had not taken effect.", [change.id]))
    elif change.ts is None or onset is None:
        checks.append(Check("order", "UNKNOWN", "The change or the first failure has no timestamp.", [change.id]))
    elif gap < 0 and not exact and -gap <= CLOCK_SKEW.total_seconds():
        undecided = f"The change is stamped {_length(-gap)} after the first failure. " + (
            "That failure already reports the new value, so the clocks of the two sources disagree and the order is not known." if quoted else
            "The clocks of the two sources may differ by more than that, so the order is not known.")
        checks.append(Check("order", "UNKNOWN", undecided, [change.id, quoted.id] if quoted else [change.id, *[item.id for item in hits[:1]]]))
    elif gap < 0:
        checks.append(Check("order", "FAIL", f"The change came {_length(abs(gap))} after the first failure."
                            + (" That failure already reports the new value, so check the clocks and time zones of both sources." if quoted else ""),
                            [change.id, *[item.id for item in hits[:1]]]))
    elif gap > LOOKBACK.total_seconds():
        checks.append(Check("order", "FAIL", f"The change came {gap / 3600:.0f} h before the first failure, outside the "
                            f"{LOOKBACK.total_seconds() / 3600:.0f} h window.", [change.id]))
    else:
        between = [item for item in observations if item.kind == "run" and item.ts and change.ts < item.ts < onset
                   and same_component(item.component, component) and is_health(item) and not _began_before(item, change)]
        if not hits:  # a slow run still succeeds, so only normal readings can clear a change
            between = [] if mechanism.relation in ("capacity", "duration") else _normal_after(change, component, onset, series)
        # Data already past the changed component can let one run per step in between succeed.
        # When the error quotes what this change introduced, it cannot be older than the change, however many runs that takes.
        introduced = any(name in str(new).lower() and name not in str(old).lower() for name in shared) and bool(hits)
        if (len(between) <= hops or (hops and introduced)) and all(item.ts - change.ts <= timedelta(minutes=hops) for item in between if item.ts):
            between = []
        after = replaced_by(change, onset, observations)
        # What an undone change let through may still be on its way, unless the component has worked since.
        arrived = after is not None and after.ts is not None and (not hops or onset - after.ts > timedelta(minutes=hops) or any(
            is_health(item) and item.ts and after.ts < item.ts < onset and same_component(item.component, component) for item in observations))
        if after is not None and arrived:
            between = []
            checks.append(Check("order", "FAIL", f"It was no longer in force: {describe_change(after)} before the failure began.", [change.id, after.id]))
        elif between and any(item.origin != change.origin for item in between) and between[-1].ts and max(
                item.ts for item in between if item.ts) - change.ts <= CLOCK_SKEW:
            undecided = (f"{len(between)} {'run(s) succeeded' if hits else 'normal reading(s) came'} within {_length(CLOCK_SKEW.total_seconds())} after the change, "
                         "by the clock of another source. The clocks may differ by more than that, so this does not clear the change.")
            checks.append(Check("order", "UNKNOWN", undecided, [change.id, between[-1].id]))
        elif between:
            checks.append(Check("order", "FAIL", f"{len(between)} {'run(s) succeeded' if hits else 'normal reading(s) came'} after the change and before the "
                                f"{'first failure' if hits else 'first abnormal one'}.",
                                [change.id, between[-1].id]))
        else:
            # Such an order supports a claim, but cannot carry it: ``linked`` below asks for something beyond the time.
            two_clocks = not exact and not quoted and gap <= CLOCK_SKEW.total_seconds()
            checks.append(Check("order", "PASS", f"The change came {_length(gap)} before the first failure."
                                + (" This relies on the clocks of two sources." if two_clocks else ""),
                                [change.id, *[item.id for item in hits[:1]]]))

    if checks[0].result == "PASS" and (back := undone(change, onset, undoings, shared, change_values)):
        if back.state == "UNDONE":
            checks[0] = Check("order", "FAIL", f"It was no longer in force: {back.why}.", [change.id, back.evidence])
        else:
            undecided = f"{back.why[0].upper()}{back.why[1:]}. Whether it was in force when the failure began is not known."
            checks[0] = Check("order", "UNKNOWN", undecided, [change.id, back.evidence])
    same, unsure = same_component(change.component, component), False
    about = None if mechanism.any_trigger else mechanism.triggers
    if same:
        checks.append(Check("place", "PASS", f"The change was made to {component} itself.", [change.id]))
    elif path := graph.path(change.component, component):
        checks.append(Check("place", "PASS", f"{change.component} feeds {component}.", [change.id, *path]))
    elif "NAMED" in (told := {naming(change_text(change, code, "\n"), component, change.component, about, graph.names), naming("\n".join(error_text(item) for item in hits), change.component, component, about, graph.names)}):
        checks.append(Check("place", "PASS", f"The change and the failure name each other's component ({change.component}, {component}).",
                            [change.id, *[item.id for item in hits[:1]]]))
    elif relation(change.component, component, graph.names) == "UNKNOWN":
        checks.append(Check("place", "UNKNOWN", f"{change.component} and {component} have similar names. Nothing retrieved declares them the same service or connects them.",
                            [change.id]))
    elif "UNKNOWN" in told:
        checks.append(Check("place", "UNKNOWN", f"A text holds the name of {' or '.join(filter(None, (component, change.component)))}, but the words beside it may make it a longer name. Nothing retrieved settles "
                            "which service is meant.", [change.id]))
        unsure = True
    elif change.component is None and shared:
        checks.append(Check("place", "PASS", "The change names no component but touches what the error names.", [change.id]))
    elif shared and not graph.knows(change.component):
        checks.append(Check("place", "UNKNOWN", f"No retrieved dependency links {change.component} to {component}.", [change.id]))
    else:
        checks.append(Check("place", "FAIL", f"{change.component or 'The change'} has no known link to {component}.", [change.id]))

    kind_text = f"{parameter} {change.data.get('change_type', '')} {change.data.get('type', '')} {change.data.get('category', '')} " \
                f"{change.text}"
    allowed = mechanism.trigger_kinds is None or bool(mechanism.trigger_kinds.search(kind_text))
    described = f"{kind_text} {text}"
    for name in filter(None, (component, change.component)):  # "x_worker" is a name, not a change to workers
        described = re.sub(re.escape(name), " ", described, flags=re.I)
    term = None if mechanism.any_trigger else mechanism.triggers.search(described)
    # A fitting name makes a candidate, and the harmful direction a plausible one. Whether it was enough has to be shown.
    known = {word.lower() for item in hits for word in re.findall(r"[A-Za-z]\w+", error_text(item))} | {part for name in graph.names for part in re.split(r"[\W_]+", str(name).lower())}
    # Whole names only: the components, and what the failure calls a table, a role or the like.
    anchors = {str(name) for name in (*graph.names, component, change.component) if name} | {
        word for item in hits for word in re.findall(r"(?i)\b(?:table|column|role|bucket|topic|queue|schema|view|index|database|dataset|on(?!\s+(?:the\s+)?(?:table|column|role|bucket|topic|queue|schema|view|index|database|dataset)\b))\s+[\"'`]?([A-Za-z][\w\-]{2,})", error_text(item)) if word.lower() not in _COMMON}
    places = {where for item in [*hits, *(item for item in observations if item.kind in ("signal", "run", "log", "metric") and same_component(item.component, component))] if (where := place(item))}
    grounds = backing(change, code, [*shared, *filter(None, (component, change.component))], shared, known, onset, places, anchors)
    nothing, denied, open_ = not grounds.shown, grounds.level == "DENIED", grounds.why
    acted = _as_done(change, shared)
    fitting = harmful(mechanism, parameter, old, new, acted.text, upstream=bool(hops))
    shown, seen, measured = "", [], None
    stopped: Observation | None = None
    elsewhere = ""
    moment = Moment(onset, recorder, CLOCK_SKEW)
    act = "mentions" if denied or not code and (leaves_alone(acted.text) or mechanism.access and old is None and new is None and gives_access(acted.text)) else _described_act(change, mechanism, shared, code)
    mention = nothing or act in ("describes", "mentions")
    used = uses_credential(acted, parameter, old, new, component, failure_text, observations, graph, moment) if mechanism.credentials else None
    unsettled, used = (used, None) if used and not used[2] else (None, used)
    # Access that a service lost is judged by the resource, not by the service.
    taken = role_covered(acted, old, new, component, hits, observations) if mechanism.access and fitting and not used and moved(old, new) != "replaced" else None
    # An index belongs to one table. If the slow lookup names its table, a record has to connect the two.
    owner = index_owner(acted, parameter, hits, observations, moment) if mechanism.owned and fitting else None
    if used:
        shown, seen = used[0], used[1]
    elif taken:
        shown, seen = taken[0] if taken[2] else "", taken[1]
        shared = shared if taken[2] else []
    elif owner:
        shown, seen = owner[0] if owner[2] else "", owner[1]
        shared, elsewhere = shared if owner[2] else [], "" if owner[2] else owner[0]
    elif brought := None if nothing else brought_type(change_text(change, between="\n"), old, new, failure_text, shared):
        shown = f" It turned {brought[0]} from {brought[2]} into {brought[1]}, and {brought[1]} is what the failure could not turn into {brought[2]}."
    elif name := names_the_difference(old, new, failure_text, "" if parameter or mention else acted.text):
        shown = f" The error blames {name}, which it changed."
    elif suffices(mechanism, parameter, old, new) and not (elsewhere := gone_elsewhere(mechanism, change, old, hits, component)):
        shown = " It took away what the failure reports as missing."
    elif (stopped := reached_new_limit(mechanism, parameter, old, new, hits)) and contrast(component, change, hits, observations, series)[0]:
        shown, seen = f" The failure reports the new limit of {new}, and {component} worked under {old}.", [stopped.id]
    elif fitting and (measured := moved_with_it(mechanism, parameter, old, new, change, component, onset, series)):
        shown, seen = f" {measured.statement}" if measured.proves else "", measured.evidence
    counter = capacity_counterfactual(component, mechanism, change, observations, series) \
        if mechanism.relation in ("capacity", "duration") else None
    proved = counter is not None and counter.result == "PASS"
    if proved and stopped and mechanism.relation == "duration":
        shown, seen = "", []  # arithmetic says more than a quoted limit
    done = describe(old, new)
    if shown:
        weighed = shown
    elif proved:
        weighed = f" It was {done}, and the numbers show that this was enough."
    else:
        weighed = " What was changed does not show that it did." if not done else (
            f" It was {done}, which {'points that way, but nothing retrieved shows that it was enough' if fitting else 'does not show that it did'}.")
        weighed += f" {measured.statement}" if fitting and measured else taken[0] if taken else ""
    # The name of the setting in the error says as little as the name on the list, once its values say which way it moved.
    named = shared
    if mention and not shown:
        shared, weighed = [], (" The change is about its documentation, tests, logging or display." if act == "describes" else
                                f" {open_}" if nothing else
                                " The change does not say what it did to it that could lead to this failure.")
    if not shown and (_names_version(old, new, failure_text) or _only_new_version_fails(change, component, hits, observations)):
        # This connects the two, see ``linked`` below, so the text must not go on doubting it.
        weighed = f" The error names {new}, the version that this change brought." if _names_version(old, new, failure_text) else f" The failing records are of {new}, the version that this change brought."
    if elsewhere:
        weighed += elsewhere
    if unsettled and not shown:
        weighed, seen = weighed + unsettled[0], [*seen, *unsettled[1]]
    if mechanism.effects and moved(old, new) in ("less", "more") and set(shared) <= identifiers(parameter, ()):
        shared = []
    if named:
        checks.append(Check("compatibility", "PASS", f"The error and the change both name {', '.join(named[:3])}." + ("" if shared else weighed),
                            [change.id, *[item.id for item in hits[:1]], *[item.id for item in code[:1]]]))
    elif hops and mechanism.id == "dependency_outage" and _switched_off(parameter, old, new):
        checks.append(Check("compatibility", "PASS", f"The change switched off {change.component}, which {component} calls.", [change.id]))
    elif term or shown:
        checks.append(Check("compatibility", "PASS", (f"A change to '{term.group(0).lower()}' can lead to this failure." if term else "") + weighed, [change.id, *seen]))
    elif mechanism.any_trigger and allowed and same:
        checks.append(Check("compatibility", "UNKNOWN", "The change is of a relevant type, but the error does not name it.", [change.id]))
    else:
        checks.append(Check("compatibility", "FAIL", "This kind of change does not lead to this failure.", [change.id]))

    split = _only_new_version_fails(change, component, hits, observations)
    linked = bool(shared or shown or split) or bool(hops and _switched_off(parameter, old, new)) or _names_version(old, new, failure_text)
    if counter is not None and counter.result == "UNKNOWN":
        worked, cited = contrast(component, change, hits, observations, series)
        if worked:
            counter = Check("counterfactual", "SUPPORTED", f"{counter.explanation} {component} "
                            f"{'worked before the change and failed after it' if hits else 'was normal before the change and not after it'}.",
                            [*counter.evidence, *cited, *[item.id for item in hits[:1]]])
    if counter is None:
        worked, cited = contrast(component, change, hits, observations, series)
        evidence = [change.id, *cited, *[item.id for item in hits[:1]], *[item.id for item in code[:1]]]
        old_text = str(old) if old is not None else ""
        removed = [name for name in shared if old_text and name in old_text.lower() and name not in str(new).lower()]
        if shared and worked:
            counter = Check("counterfactual", "PASS",
                            f"{component} worked before the change. The failure names {', '.join(shared[:2])}, which this change altered.",
                            evidence)
        elif removed:
            counter = Check("counterfactual", "PASS", f"The change removed {', '.join(removed[:2])}, which the failing step needs.", evidence)
        elif shared:
            counter = Check("counterfactual", "SUPPORTED",
                            f"The failure names {', '.join(shared[:2])}, which this change altered. No earlier success was retrieved.", evidence)
        elif worked:
            counter = Check("counterfactual", "SUPPORTED", f"{component} worked before the change and failed after it." if hits else
                            f"{component} was in its normal range before the change and left it afterwards.", evidence)
        else:
            counter = Check("counterfactual", "UNKNOWN", "Nothing retrieved shows how the component behaved before the change.", [change.id])
    if split and counter.result != "FAIL":
        counter = Check("counterfactual", "SUPPORTED", f"Only the new version of {component} fails. Another version, running at the same time, works.", counter.evidence)
    restored = None
    if counter.result != "FAIL" and not (counter.result == "PASS" and counter.calculation):
        restored = _worked_under(change, mechanism, component, observations, series)
    if restored:
        counter = Check("counterfactual", "UNKNOWN", f"It put back a value that {component} worked with before {change_label(restored[0])}. "
                        "Nothing retrieved shows that this value is at fault.", [change.id, restored[0].id, restored[1].id])
    checks.append(counter)
    if hits and between and len(between) <= LUCKY_RUNS and counter.result == "PASS" and counter.calculation and mechanism.relation == "capacity" \
            and not undecided and _SIMULTANEOUS.search(f"{parameter} {text}"):
        # Such a limit is hit only when enough work really overlaps, so a few runs may slip through.
        checks[0] = Check("order", "PASS", f"The change came {_length(gap)} before the first failure. {len(between)} run(s) in between still succeeded, "
                          "which a limit on simultaneous work allows.", [change.id, between[0].id, hits[0].id])

    if denied:  # whatever fits, a change that was not made cannot have caused it
        checks = [Check("compatibility", "UNKNOWN", open_, [change.id]) if check.name == "compatibility" and check.result == "PASS" else check for check in checks]
        shared, linked, fitting = [], False, False
    results = {check.name: check.result for check in checks}
    accepted = results["order"] == "PASS" and results["place"] == "PASS" and results["compatibility"] == "PASS" \
        and results["counterfactual"] != "FAIL" and not restored
    fits = results["place"] == "PASS" and results["compatibility"] == "PASS" and results["counterfactual"] != "FAIL" and not restored
    alike = results["place"] == "UNKNOWN" and results["order"] == "PASS" and results["compatibility"] == "PASS" and results["counterfactual"] != "FAIL" and not restored \
        and (unsure or relation(change.component, component, graph.names) == "UNKNOWN")
    if alike:
        undecided = next(check.explanation for check in checks if check.name == "place")
    return Trigger(change, checks, shared, accepted, same, gap, (linked or bool(counter.calculation)) and not nothing, two_clocks, fitting, undecided if fits or alike else "", grounds.level == "OPEN", grounds)


__all__ = ["CLOCK_SKEW", "Check", "RANK", "Trigger", "change_label", "change_values", "contrast", "describe_change", "examine_change",
           "identifiers", "is_failure"]
