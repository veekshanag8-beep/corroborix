"""What a change did to a value, and what connects that with the failure.

A setting whose name fits a failure is a candidate. A value that moved the harmful way makes it a plausible
one: more logging can fill a disk. That it did needs more, and ``connection`` looks for it: the error names what
the value gained or lost, the failure reports the new limit, or something measured moved with the change.
"""

from __future__ import annotations

import re
import statistics
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from corroborix.intake.model import Observation
from corroborix.intake.parse import number
from corroborix.topology import same_component

from .access import FILLER, refused_resources
from .facts import Series
from .growth import Growth, Reading, explains, growth, in_bytes
from .identity import NAME, whole
from .knowledge import Mechanism
from .occurrence import completed_parts, main_clause

_ON, _OFF = {"true", "on", "yes", "enabled"}, {"false", "off", "no", "disabled"}
_NOTHING = {"", "none", "null", "nil", "[]", "{}"}
# Ordered from less to more: how much is written to a log, and how much a role may do.
_SCALES = (("off", "fatal", "critical", "error", "warning", "warn", "info", "debug", "trace"), ("none", "viewer", "reader", "read", "editor", "writer", "write", "admin", "owner"), ("deny", "allow"))
_PER_TIME = re.compile(r"_per_(?:s|sec|second|min|minute|h|hour|day)$")
_SUFFIX = re.compile(r"_(?:per_(?:s|sec|second|min|minute|h|hour|day)|ms|s|secs?|seconds?|mins?|minutes?|hours?|days?|kb|mb|gb|tb|bytes?|count|number|share|ratio|percent|pct|value|enabled|active|version|id|max|size)$")
_VERBS = {
    "less": r"revok\w*|remov\w*|drop\w*|delet\w*|tighten\w*|restrict\w*|lower\w*|reduc\w*|shr[iu]nk\w*|cut|decreas\w*|disabl\w*|shorten\w*|limit(?:ed|ing)",
    "more": r"rais\w*|increas\w*|more|enabl\w*|extend\w*|expand\w*|doubl\w*",
    "replaced": r"rotat\w*|replac\w*|switch\w*|repoint\w*|migrat\w*|mov(?:e|ed|ing)"}


_NOT_NAMED = FILLER | {"use", "being", "been", "be", "does", "do", "did", "cannot", "must", "should", "missing", "found", "exists", "exist", "expected", "required", "unknown", "invalid",
                       "text", "no", "null"}


def _leaf(parameter: str) -> list[str]:
    """The quantity a setting is about, with and without its unit: ``jvm.max_heap_mb`` is about ``max_heap``."""

    parts = [re.sub(r"\W+", "_", re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", part)).strip("_").lower() for part in re.split(r"[.\[\]/:]", parameter) if part]
    if not parts:
        return []
    names = [parts[-1], *(["_".join(parts[-2:])] if len(parts) > 1 else [])]
    for name in names:  # grows while a unit can still be taken off
        if (short := _SUFFIX.sub("", name)) != name:
            names.append(short)
    return names


def _parts(value: Any) -> set[str]:
    return {str(item).strip().lower() for item in (value if isinstance(value, (list, tuple, set)) else str(value).split(","))} - _NOTHING


def _minutes(value: Any) -> int | None:
    """The time of day of a daily cron expression."""

    match = re.fullmatch(r"(\d{1,2}) (\d{1,2}) \S+ \S+ \S+", str(value).strip())
    return int(match.group(2)) * 60 + int(match.group(1)) if match else None


def moved(old: Any, new: Any) -> str:
    """``less``, ``more``, ``replaced``, or nothing if the values do not say."""

    before, after = str(old).strip().lower(), str(new).strip().lower()
    if before == after or (old is None and new is None):
        return ""
    if new is not None and after in _NOTHING:
        return "less"
    if old is None or new is None:
        return ""
    for low, high in ((number(old), number(new)), (_minutes(old), _minutes(new))):
        if low is not None and high is not None:
            return "more" if high > low else "less" if high < low else ""
    if before in _ON | _OFF and after in _ON | _OFF:
        return "more" if after in _ON else "less"
    for scale in _SCALES:
        if before in scale and after in scale:
            return "more" if scale.index(after) > scale.index(before) else "less"
    if isinstance(old, (list, tuple, set)) or isinstance(new, (list, tuple, set)) or "," in f"{old}{new}":
        first, second = _parts(old), _parts(new)
        if second < first or first < second:
            return "less" if second < first else "more"
    return "replaced"


def names_the_difference(old: Any, new: Any, failure_text: str, text: str = "") -> str:
    """A name that the value gained or lost and that the error blames, such as a column. Without values, one that the change describes."""

    def words(value: Any) -> set[str]:
        return {word.lower() for word in re.findall(NAME, str(value))}
    blamed = re.findall(r"(?i)\b(?:column|field|table|view|relation|function|name|identifier|role|topic|key|schema|bucket|dataset|user|account|principal|identity)s?\W{1,3}(" + NAME + r")"
                        r"|[`'\"](" + NAME + r")[`'\"]", failure_text)
    # "column not found" names no column. A quoted word is a name, whatever it is.
    blamed = [(left if left.lower() not in _NOT_NAMED else "", right) for left, right in blamed]
    changed = words(text) if old is None and new is None else set() if old is None or new is None else words(old) ^ words(new)
    if re.search(r"(?i)\b(?:column|field)", failure_text):  # "loads.net_kg" is the column net_kg
        changed |= {name.rsplit(".", 1)[-1] for name in changed}
    return next(iter(sorted({(left or right).lower() for left, right in blamed if left or right} & changed)), "")


def harmful(mechanism: Mechanism, parameter: str, old: Any, new: Any, text: str, *, upstream: bool) -> bool:
    """Did this change move something the way that leads to this failure?

    The failure class says what has to become less, more, or be replaced. The values decide. Only a change
    that records no values is judged by the words that describe what was done.
    """

    step = moved(old, new)
    if step:
        if upstream and _minutes(old) is not None:  # starting earlier misses the input; an input made later is missed
            step = {"less": "more", "more": "less"}.get(step, step)
        pattern = mechanism.effects.get(step)
        names = _leaf(parameter)
        if upstream and names and _PER_TIME.search(names[0]):
            return False  # what a called service accepts, not what its caller sends
        # A new version of a credential replaces it, although its number only grows.
        if re.search(r"(?i)version$", parameter) and (again := mechanism.effects.get("replaced")) and any(re.search(rf"(?:^|_)(?:{again.pattern})$", name) for name in names):
            return True
        return bool(pattern) and any(re.search(rf"(?:^|_)(?:{pattern.pattern})$", name) for name in names)
    if old is not None and new is not None:
        return False
    return any(re.search(rf"(?i)\b(?:{_VERBS[kind]})\W+(?:[\w\-]+\W+){{0,3}}?(?:[\w\-]*[_\-])?(?:{pattern.pattern.replace('_?', '[ _-]?')})(?![a-z])", text)
               for kind, pattern in mechanism.effects.items() if kind in _VERBS)


# -- was it enough? ----------------------------------------------------------------
_SETTING = re.compile(r"(?i)limit|max|capacity|configured|setting|desired|target|quota|threshold")
_SYMPTOM = re.compile(r"(?i)err|fail|reject|denied|429|4xx|5xx|latenc|duration|lag|wait")
_PLAIN = {"max", "min", "limit", "size", "count", "level", "rate", "time", "interval", "enabled", "mode", "total", "type", "days", "default", "name", "value", "per",
          "sec", "second", "min", "minute", "hour", "day"}


def suffices(mechanism: Mechanism, parameter: str, old: Any, new: Any) -> bool:
    """Was the very thing taken away that the failure reports as missing?

    Less of something may still be enough of it. None of it is not, so no amount has to be measured:
    without the index the lookup reads everything. Access is judged in access.py, by what it was for.
    """

    pattern = mechanism.effects.get("gone")
    return pattern is not None and bool(moved(old, new)) and str(new).strip().lower() in _NOTHING | _OFF and any(
        re.search(rf"(?:^|_)(?:{pattern.pattern})$", name) for name in _leaf(parameter))


def gone_elsewhere(mechanism: Mechanism, change: Observation, old: Any, hits: Sequence[Observation], component: str | None) -> str:
    """What shows that the thing taken away is not the one that is missing: the list never held it, or it belonged to another table."""

    failure = " ".join(item.text for item in hits)
    if isinstance(old, (list, tuple, set)) or "," in str(old):
        missing = {name.lower() for name in re.findall(r"(?i)\b(?:column|field)s?\W{1,3}([A-Za-z_]\w+)", failure)} - _NOT_NAMED
        if missing and not missing & _parts(old):
            return f" It took away {', '.join(sorted(_parts(old))[:3])}, and {sorted(missing)[0]} is missing."
        return ""
    pattern = mechanism.effects["gone"].pattern
    said = " ".join(str(change.data[key]) for key in ("summary", "title", "description", "message") if change.data.get(key))
    about = {str(value).lower() for key, value in change.data.items() if isinstance(value, str) and re.fullmatch(r"(?i)table(?:_?name)?|dataset|view|relation", str(key))}
    about |= {name.lower() for name in re.findall(rf"(?i)\b(?:{pattern})\s+(?:step\s+)?(?:on|of|from)\s+(?:the\s+)?(?:(?:table|view)\s+)?({NAME})", said)}
    failed = refused_resources(hits, component)
    if not failed or not about or any(whole(name, failure) for name in about):
        return ""
    return f" It was about {sorted(about)[0]}, and the failure is about {sorted(failed)[0]}."


def repeats_setting(line: Series, parameter: str, old: Any, new: Any) -> bool:
    """Does this metric only report the configured value? It has the name of the setting and never another value than the old or the new one."""

    low, high = number(old), number(new)
    own = {word.rstrip("s") for word in _own_words(parameter)}
    return bool(own) and own <= {word.rstrip("s") for word in re.split(r"[\W_]+", line.name.lower())} and set(line.values) <= {low, high}


def _broke_from_its_pace(before: Sequence[tuple[float, float]], after: Sequence[tuple[float, float]]) -> bool:
    """Do the readings after the change lie above where the earlier ones were heading? Points are (seconds, value)."""

    if len(before) < 4 or len(after) < 3:
        return False
    slope = statistics.median((b[1] - a[1]) / (b[0] - a[0]) for a, b in zip(before, before[1:]) if b[0] > a[0]) if before[-1][0] > before[0][0] else 0.0
    level = statistics.median(value - slope * at for at, value in before)
    noise = max(abs(value - level - slope * at) for at, value in before)
    above = [value - level - slope * at for at, value in after]
    usual = abs(statistics.median(value for _, value in before))
    return all(value > 3 * noise and value > 0 for value in above[1:]) and above[-1] >= 0.1 * usual


_OWN_USE = re.compile(r"(?i)(?:^|_)(?:process|container|pod|heap|rss|jvm)")
_SOURCE = re.compile(r"(?i)^(?:process|command|container|pod|writer|source|path|dir(?:ectory)?|file|folder|user)(?:_?name)?$")
_MOUNT = re.compile(r"(?i)^(?:mount(?:_?point)?|device|disk|volume)$")


@dataclass(frozen=True)
class Measured:
    """What a measurement shows about a change. ``proves`` is false where it moved, but not by whom."""

    statement: str
    evidence: list[str]
    proves: bool


def _sources(line: Series) -> list[tuple[str, str, list[Reading]]]:
    """The readings of each source on their own, with the disk they are about. One metric may report several of both."""

    found: dict[tuple[str, str], list[Reading]] = {}
    for item, value in zip(line.points, line.values):
        labels = {**item.data, **(item.data["labels"] if isinstance(item.data.get("labels"), dict) else {}),
                  **(item.data["metric"] if isinstance(item.data.get("metric"), dict) else {})}
        source, mount = (" ".join(str(value) for key, value in sorted(labels.items()) if wanted.match(str(key)) and value not in (None, "")) for wanted in (_SOURCE, _MOUNT))
        if item.ts:
            found.setdefault((source, mount), []).append((item, value))
    return [(*key, readings) for key, readings in found.items()]


_DISK = re.compile(r"(?i)(?:^|[_.])(?:disk|storage|volume)")


def _is_size(line: Series) -> bool:
    """The size of a disk: it is not the used part, and it does not change."""

    return bool(_DISK.search(line.name)) and bool(re.search(r"(?i)size|capacity|total", line.name)) and not re.search(
        r"(?i)used|written|log", line.name) and len(set(line.values)) == 1


def _disk_size(series: Sequence[Series]) -> float | None:
    """In bytes, if exactly one is recorded."""

    found = {in_bytes(line, line.values[0]) for line in series if _is_size(line)}
    return found.pop() if len(found) == 1 else None


def _filled_by(own: set[str], changed: Observation, component: str | None, onset: datetime, series: Sequence[Series]) -> Measured | None:
    """Did what the setting controls fill the disk? Its own growth is compared with that of the disk, see growth.py."""

    assert changed.ts is not None
    at = changed.ts
    ours = {str(name).lower() for name in (component, changed.component) if name}
    here = [line for line in series if same_component(line.component, component) or same_component(line.component, changed.component)]
    whole = _disk_size(here)
    logs: list[tuple[Series, str, Growth | None]] = []
    disks: list[tuple[Series, str, Growth | None]] = []
    others: list[Growth] = []
    paces: list[tuple[Series, Growth | None]] = []
    for line in here:
        if _SYMPTOM.search(line.name) or _SETTING.search(line.name) or _is_size(line):
            continue
        for source, mount, readings in _sources(line):
            controlled = any(re.search(rf"(?i)(?:^|[^a-z]){re.escape(word)}s?(?![a-z])", f"{line.name.replace('_', ' ')} {source}") for word in own)
            mine = any(name in source.lower() for name in ours)
            if not controlled and not _DISK.search(line.name):
                continue
            curve = growth(line, readings, at, whole)
            if source and not mine:
                others += [curve] if curve else []
            elif controlled:
                logs.append((line, mount, curve))
            elif not source:
                disks.append((line, mount, curve))
                paces.append((line, growth(line, readings, at, whole or 1.0)))  # a share can be compared with itself without knowing of what
    told: Measured | None = None
    for disk, mount, filled in disks:
        for log, place, grown in logs:
            if mount and place and mount != place:
                continue  # it is written to another disk
            if len({where for _, where, _ in disks}) > 1 and not place:
                told = told or Measured(f"{log.name} does not say which of the disks it is written to.", [], False)
                continue
            result = Measured(*explains(grown, filled, others, (log.name, disk.name), onset, at))
            if result.proves:
                return result
            told = told or result
    if told or (disks and logs):
        return told or Measured(f"{logs[0][0].name} is about another disk than {disks[0][0].name}.", [], False)
    if logs:
        return Measured(f"{logs[0][0].name} was measured, but the disk itself was not measured, so nothing shows that it filled it.", [], False)
    for disk, filled in paces:
        if filled and sum(1 for when, _ in filled.curve if when <= 0) >= 4 and sum(1 for when, _ in filled.curve if 0 < when <= (onset - at).total_seconds()) >= 3:
            end = min((onset - at).total_seconds(), filled.curve[-1][0])
            if not filled.beyond_its_pace(end)[1]:
                return Measured(f"{disk.name} did not grow faster after it than before.", filled.cited(end), False)
            return Measured(f"{disk.name} filled faster after it, but nothing shows what used it up.", filled.cited(end), False)
    return None


def _own_words(parameter: str) -> set[str]:
    """What the setting is about. ``log.level`` is about the log, ``client.requests_per_minute`` about requests and not the client."""

    last, *_ = re.split(r"[.\[\]/:]", parameter)[::-1]
    return next((words for part in (last, parameter) if (words := {
        word for name in _leaf(part) for word in name.split("_") if len(word) >= 3} - _PLAIN)), set())


def _whole_ms(moment: datetime) -> int:
    return round(moment.timestamp() * 1000)


def moved_with_it(mechanism: Mechanism, parameter: str, old: Any, new: Any, changed: Observation, component: str | None,
                  onset: datetime | None, series: Sequence[Series]) -> Measured | None:
    """A measurement that shows the change at work before the failure, which its own time cannot show.

    A disk, a machine or a quota is used by others as well. That it fills up says nothing about who fills it, so
    there only a reading counts that belongs to the component or to what the setting controls.
    """

    if changed.ts is None or onset is None:
        return None
    step, low, high = moved(old, new), number(old), number(new)
    own = _own_words(parameter)
    ours = {str(name).lower() for name in (component, changed.component) if name}
    # Less supply does not raise the demand. Whether it was still enough is a matter of arithmetic, see causal.py.
    supply = step == "less" and mechanism.resource is not None and bool(mechanism.resource.search(parameter))
    if mechanism.accumulates:
        return None if supply else _filled_by(own, changed, component, onset, series)
    risen: dict[str, Measured] = {}
    in_force: Measured | None = None
    measured: set[str] = set()
    for line in series:
        if not (same_component(line.component, component) or same_component(line.component, changed.component)) or _SETTING.search(line.name):
            continue
        # "requests_per_minute" measures requests. "cache_hit_rate" does not, although it ends in a word on the list.
        used = mechanism.relation == "capacity" and mechanism.resource is not None and any(
            found.group().lower() != "rate" and (not found.start() or not line.name[found.start() - 1].isalnum()) for found in mechanism.resource.finditer(line.name))
        controlled = any(re.search(rf"(?i)(?:^|[_.]){re.escape(word)}", line.name) for word in own)
        for source, _, points in _sources(line):
            belongs = any(name in source.lower() for name in ours)
            if source and not belongs:
                continue  # another process or folder
            before = [pair for pair in points if pair[0].ts <= changed.ts]  # type: ignore[operator]
            after = [pair for pair in points if pair[0].ts > changed.ts]  # type: ignore[operator]
            if low and high and len(before) >= 2 and after:
                first, second = statistics.median(value for _, value in before), statistics.median(value for _, value in after)
                # From about the old value, most of the way to the new one. Samples of a share scatter, so it need not match exactly.
                if abs(high - low) > 0.5 * abs(low) and abs(first - low) <= 0.25 * abs(high - low) and 0.5 <= (second - first) / (high - low) <= 1.5:
                    cited, said = [before[-1][0].id, after[0][0].id], f"{line.name} followed it, from about {first:.3g} to {second:.3g}"
                    # Only what the failure is about says more than that the setting is in force.
                    if (used or any(pattern.search(line.name) for pattern, *_ in mechanism.metrics)) and not supply and not repeats_setting(line, parameter, old, new):
                        return Measured(f"{said}.", cited, True)
                    in_force = in_force or Measured(f"{said}, which shows only that it took effect.", cited, False)
            if repeats_setting(line, parameter, old, new):
                continue
            # Some records keep microseconds and others only milliseconds. The same moment must not look later for that.
            until = [pair for pair in after if _whole_ms(pair[0].ts) <= _whole_ms(onset)]  # type: ignore[arg-type]
            if supply or not (controlled or used) or _SYMPTOM.search(line.name) or len(before) < 4 or len(until) < 3:
                continue
            kind = "controlled" if controlled or (used and belongs) else "used" if not mechanism.shared_resource or _OWN_USE.search(line.name) else "total"
            measured.add(kind)
            if _broke_from_its_pace(*([((item.ts - changed.ts).total_seconds(), value) for item, value in part] for part in (before[-20:], until))):  # type: ignore[operator]
                what = f"{line.name}{f' ({source})' if source else ''} of {line.component} then rose from {before[-1][1]:.4g} to {until[-1][1]:.4g} before the failure"
                risen.setdefault(kind, Measured(f"{what}, faster than before." if kind != "total" else f"{what}, but nothing shows what used it up.",
                                                [before[-1][0].id, until[0][0].id, until[-1][0].id], kind != "total"))
    if "total" in measured and "total" not in risen:
        return in_force  # whatever else rose, the resource went on as before
    # What the setting controls decides, where it is measured: a disk that fills while the log stays small has another reason.
    if "controlled" in measured:
        return risen.get("controlled") or in_force
    return risen.get("used") or risen.get("total") or in_force


def reached_new_limit(mechanism: Mechanism, parameter: str, old: Any, new: Any, hits: Sequence[Observation]) -> Observation | None:
    """A failure that reports being stopped by the limit that this change lowered."""

    if mechanism.relation == "duration":
        return next((item for item in hits if _waited(item.text, parameter, old, new)), None)
    if mechanism.relation != "capacity" or mechanism.resource is None or not mechanism.resource.search(parameter) or number(new) is None or moved(old, new) != "less":
        return None
    stated = re.compile(rf"(?i)(?:limit|max\w*|capacity|size)\W{{0,3}}(?:(?:of|is)\W)?{re.escape(str(new))}(?![\w.]*\d)")
    return next((item for item in hits if any(not _of_another_setting(item.text, found, mechanism, parameter) for found in stated.finditer(item.text))
                 or _states_setting(item.text, parameter, new)), None)


_TYPES: dict[str, set[str]] = {}
for _family, _words in {"text": "text string str char varchar varchar2 nvarchar nvarchar2 character", "whole": "int integer bigint smallint tinyint int32 int64 long number numeric",
                        "decimal": "decimal float double real float64 number numeric", "date": "date", "moment": "timestamp datetime timestamptz", "boolean": "bool boolean", "json": "json jsonb variant"}.items():
    for _word in _words.split():
        _TYPES.setdefault(_word, set()).add(_family)
_T = "|".join(sorted(_TYPES, key=len, reverse=True))
_FAILED_CAST = re.compile(rf"(?i)\b(?:cast|convert|coerce)\w*\b[^.;\n]{{0,80}}?\b(?:from\s+)?(?:type\s+)?({_T})\b(?:\([\d, ]+\))?\s+(?:to|into|as)\s+(?:type\s+)?({_T})\b")
_TURNED = [re.compile(pattern, re.I) for pattern in (
    rf"\bfrom\s+(?:an?\s+)?(?P<old>{_T})\b(?:\([\d, ]+\))?\s+(?:in)?to\s+(?:an?\s+)?(?P<new>{_T})\b", rf"\b(?P<old>{_T})\b(?:\([\d, ]+\))?\s*(?:->|=>|\u2192)\s*(?P<new>{_T})\b",
    rf"\b(?:in)?to\s+(?:an?\s+)?(?P<new>{_T})\b(?:\([\d, ]+\))?\s+from\s+(?:an?\s+)?(?P<old>{_T})\b",
    rf"\b(?P<new>{_T})\b(?:\([\d, ]+\))?,?\s+(?:instead\s+of|rather\s+than|and\s+not|not)\s+(?:an?\s+|as\s+)?(?P<old>{_T})\b")]
# A statement that a type was changed: the thing itself, or a word for doing it and then the thing. Any other opening, such as "reject changing", says something else.
_ALTERS = r"(?:(?:we|now)\s+)?(?:chang|alter|convert|switch|migrat|turn|modif|retyp|stor|sav|writ|emit|export|publish|send|return|seriali[sz]|encod|represent|mak|deliver|produc|declar|defin)(?:e|es|ed|ing|s|y|ies|ied|ting|ted)?|sent|wrote|made"
_OF_IT = r"(?:the|a|an|its|data|types?|of|for|column|field|columns|fields)"


def brought_type(said: str, old: Any, new: Any, failure: str, names: Sequence[str]) -> tuple[str, str, str] | None:
    """Did the change give the named thing the very type that the failure could not convert, in place of the type that it expected?

    Returns the name, the type it brought and the type it replaced. The name, both types and the direction have to be stated: "update the
    handling of x" or a change towards the expected type shows nothing of the kind. Neither does a sentence about such a change, as in "reject changing x".
    """

    failed = {(match.group(1).lower(), match.group(2).lower()) for match in _FAILED_CAST.finditer(failure)}
    if not failed or not names:
        return None
    turned: list[tuple[str, str, str]] = []
    for part in completed_parts(said, names):
        clause = main_clause(part, names)
        inside = [name for name in names if re.search(rf"(?i)(?<![\w-]){re.escape(name)}(?![\w-])", clause)]
        if len(inside) != 1:
            continue
        if not re.match(rf"(?i)[\s\-*]*(?:(?:{_ALTERS})\s+)?(?:{_OF_IT}\s+){{0,5}}[\"'`]?(?:\w+\.){{0,3}}{re.escape(inside[0])}(?![\w-])", clause):
            continue
        turned += [(inside[0], match["new"].lower(), match["old"].lower()) for pattern in _TURNED for match in [pattern.search(clause)] if match][:1]
    if len(names) == 1 and str(old).strip().lower() in _TYPES and str(new).strip().lower() in _TYPES:
        turned.append((names[0], str(new).strip().lower(), str(old).strip().lower()))
    return next(((name, got, was) for name, got, was in turned for source, target in failed
                 if _TYPES[got] & _TYPES[source] and _TYPES[was] & _TYPES[target] and not _TYPES[got] & _TYPES[was]), None)


_SECONDS = {"ms": 0.001, "millisecond": 0.001, "milli": 0.001, "millis": 0.001, "s": 1, "sec": 1, "second": 1, "m": 60, "min": 60, "minute": 60}
_GAVE_UP = re.compile(r"(?i)(?:\b([a-z]+)[ _-])?(?:timed[ -]?out|time[ -]?out|deadline)\b[^\d\n]{0,30}?(\d+(?:\.\d+)?)\s*(ms|milliseconds?|s|secs?|seconds?|m|mins?|minutes?)\b")
_PHASES = {"connect", "connection", "read", "write", "idle", "handshake", "lock", "statement", "query", "session", "socket", "request", "response", "pool", "acquire"}


def _waited(text: str, parameter: str, old: Any, new: Any) -> bool:
    """Does the failure say that it gave up after exactly the time that this change shortened the wait to?

    Both need a unit, or they cannot be compared. "connect timed out" is not about a read timeout.
    """

    if not re.search(r"(?i)time_?out|deadline", parameter) or moved(old, new) != "less":
        return False
    named = re.search(r"(?i)(?:^|[_.\-])(ms|millis|milliseconds?|s|secs?|seconds?|m|mins?|minutes?)$", parameter)
    value = re.fullmatch(r"(?i)\s*(\d+(?:\.\d+)?)\s*([a-z]*)\s*", str(new))
    if value is None or not (unit := value.group(2) or (named.group(1) if named else "")):
        return False
    scale = _SECONDS.get(unit.lower()) or _SECONDS.get(unit.lower().rstrip("s"))
    if scale is None:
        return False
    limit, own = float(value.group(1)) * scale, set(re.findall(r"[a-z]+", parameter.lower())) & _PHASES
    for word, amount, given in _GAVE_UP.findall(text):
        said = _SECONDS.get(given.lower()) or _SECONDS[given.lower().rstrip("s")]
        if abs(float(amount) * said - limit) < 1e-9 and not (own and word.lower() in _PHASES and word.lower() not in own):
            return True
    return False


_LIMIT_WORDS = {"limit", "max", "maximum", "size", "capacity"}
# Words before "limit" that do not say whose limit it is.
_NO_OWNER = {"the", "a", "an", "its", "this", "that", "new", "current", "configured", "allowed", "hard", "soft", "upper", "reached", "breached", "exceeded", "exceeds", "exceeding", "hit", "hits", "over", "above", "beyond",
             "at", "of", "is", "was", "to", "with", "than", "and", "or", "by", "from", "under", "within", "for"}


def _of_another_setting(text: str, found: re.Match[str], mechanism: Mechanism, parameter: str) -> bool:
    """Does the name that belongs to a stated limit say that it is not this setting's, as in "retry limit 1024"?

    The name is part of the same word ("max_retries") or stands directly before it. "limit 1024" names no owner.
    A failure class may list several names for what runs out: "pool_max" is also the limit of ``db.max_connections``.
    """

    def names(word: str) -> set[str]:
        parts = re.findall(r"[a-z]+", re.sub(r"(?<=[a-z])(?=[A-Z])", " ", word).lower())
        return {re.sub(r"^max|(?:limit|size|max|capacity)$", "", part).rstrip("s") for part in parts if part not in _LIMIT_WORDS} - {""}

    own = {word.rstrip("s") for word in _own_words(parameter)} | names(re.split(r"[.\[\]/:]", parameter)[-1])  # with its unit, as in "max_heap_mb"

    def ours(name: str) -> bool:
        return name in own or (mechanism.resource is not None and mechanism.resource.match(name) is not None)

    near = text[max(0, found.start() - 80):found.start()]  # the name stands next to the limit, so a long line is not read again for each number
    start = re.search(r"\w*$", near).group()  # type: ignore[union-attr]
    if joined := names(start + re.match(r"\w*", found.group()).group()):  # type: ignore[union-attr]
        return not all(ours(name) for name in joined)
    words = re.search(r"[\w\-\s]*$", near[:len(near) - len(start)]).group().split()  # type: ignore[union-attr]
    while words and not names(words[-1]):
        words.pop()
    if not words or words[-1].lower() in _NO_OWNER:
        return False
    return not all(ours(name) for name in names(words[-1])) or (len(words) > 1 and words[-2].lower() in ("off", "non"))


_STATED = re.compile(r"(?i)\bmax(?:imum)?[\s_:=]+((?:[a-z]+[\s_:=]+){1,4}?)(\d+(?:\.\d+)?)(?![\d.]*\d)(?:\s?([kmgt])(i?)b?\b|\s?(bytes)\b)?")
_BESIDE = {"size", "space", "of", "is", "to", "at"}  # words that may stand beside the name of the setting without changing what it is


def _states_setting(text: str, parameter: str, new: Any) -> bool:
    """Does the text state this value as the maximum of this very setting, as in "max heap 1024 MB"?

    Every word between has to be the name of the setting: "max retries 1024" and "max heap used 1024 MB" are something
    else. A size has to be the same size, so 1 GB is 1024 MB and 1024 KB is not.
    """

    own = {word.rstrip("s") for word in _own_words(parameter)}
    size = re.search(r"(?i)(?:^|[_.\-])([kmgt])i?b$", parameter)
    value = re.fullmatch(r"(?i)\s*(\d+(?:\.\d+)?)\s*(?:([kmgt])i?b?)?\s*", str(new))
    if value is None:
        return False
    unit = (value.group(2) or (size.group(1) if size else "")).lower()
    for between, amount, letter, _, plain in _STATED.findall(text):
        words = {word.rstrip("s") for word in re.findall(r"[a-z]+", between.lower()) if word not in _BESIDE}
        if not words or not words <= own:
            continue
        if not letter and not plain:
            if float(amount) == float(value.group(1)):
                return True
            continue
        if not unit:
            continue  # connections are not counted in megabytes
        powers = " kmgt"
        if any(float(amount) * base ** powers.index(letter.lower() or " ") == float(value.group(1)) * base ** powers.index(unit) for base in (1000, 1024)):
            return True
    return False


def describe(old: Any, new: Any) -> str:
    step = moved(old, new)
    verb = {"less": "cut down" if number(new) is None else "lowered", "more": "extended" if number(new) is None else "raised", "replaced": "changed"}.get(step)
    return f"{verb} from {str(old)[:60]} to {str(new)[:60]}" if verb else ""


__all__ = ["describe", "gone_elsewhere", "harmful", "moved", "moved_with_it", "names_the_difference", "reached_new_limit", "repeats_setting", "suffices"]
