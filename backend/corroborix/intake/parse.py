"""Recognise records by shape, not by an exact schema, so unseen bundles still load.

Input is text that has not been sanitised yet; output observations always are.
"""

from __future__ import annotations

import csv
import io
import json
import re
from collections.abc import Iterable, Iterator
from datetime import datetime, timedelta, timezone
from pathlib import PurePosixPath
from typing import Any

import yaml

from corroborix.security import SanitizeReport, sanitize_text, sanitize_value, scan_injection

from .model import ALSO, COPY_OF, WHERE, Kind, Observation, norm

MAX_RECORDS = 50_000
# Stands for "the component this incident is about" in relative dependency lists.
ENTRY = "@incident"

# Ordered: the first name that matches wins, so "past_incidents" is context, not a signal.
_HINTS: tuple[tuple[str, Kind], ...] = (
    (r"past|histor(?:y|ical)[_\-]?incident|previous[_\-]?incident|similar|postmortem|runbook|ticket|jira"
     r"|knowledge|readme|notes?$|comment|slack|chat|playbook|known[_\-]?issue", "context"),
    (r"expect|quality|\bdq\b|dq[_\-]|validation|assertion|profil", "quality"),
    (r"schema|contract", "schema"),
    (r"topolog|dependenc|lineage|service[_\-]?map|graph|upstream|downstream|edges", "edge"),
    (r"trace|span", "trace"),
    (r"execution|\bruns?\b|runs|job[_\-]?|dag|pipeline[_\-]?(?:status|state)|task[_\-]?|schedule|batch", "run"),
    (r"change|deploy|commit|release|audit|rollout|migration", "change"),
    (r"config|setting|\benv\b|param|quota|limits|iam|polic|permission|grants|roles|bindings", "config"),
    (r"metric|telemetry|timeseries|time[_\-]series|gauge|usage", "metric"),
    (r"signal|alert|alarm|incident|page", "signal"),
    (r"log|event|stderr|stdout|error", "log"),
    (r"code|diff|patch|repo|sql|src|snippet", "code"),
)
_CODE_SUFFIX = {".sql", ".py", ".diff", ".patch", ".java", ".scala", ".sh", ".tf"}

_TS_KEYS = ("timestamp", "ts", "time", "@timestamp", "datetime", "occurred_at", "observed_at",
            "event_time", "started_at", "start_time", "start", "merged_at", "deployed_at",
            "applied_at", "changed_at", "created_at", "checked_at", "fired_at", "triggered_at",
            "detected_at", "date", "startsAt", "logged_at", "run_at", "recorded_at", "captured_at")
_END_KEYS = ("ended_at", "end_time", "finished_at", "completed_at", "end")
_COMP_KEYS = ("component", "service", "service_name", "servicename", "job_name", "job", "pipeline", "dag_id", "task",
              "application", "app", "system", "resource", "resource_name", "target", "table",
              "dataset", "asset", "node", "host", "source_system", "repository")
_LEVELS = "TRACE|DEBUG|INFO|NOTICE|WARNING|WARN|ERROR|SEVERE|CRITICAL|FATAL|ALERT|EMERGENCY|PANIC"
_ISO = re.compile(
    r"\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2}(?:[.,]\d+)?)?(?:\s?(?:Z|UTC|[+-]\d{2}:?\d{2}))?)?"
)
# A name starts where no other letter stands before it. Without this, a long run of letters is searched again from each of them.
_PAIR = re.compile(r"(?<![A-Za-z_])([A-Za-z_][\w.\-]*)=(\"[^\"]*\"|'[^']*'|[^\s,;\"']+)")
# Under one of these keys a change log says which period it covers.
_PERIOD = ("period", "window", "time_range", "timerange", "range", "covered_period", "time_window")
_WINDOW = {"from", "to", "since", "until", "start", "end", "window_start", "window_end", "start_time", "end_time", "from_time", "to_time"}
# Unbroken text is no evidence at this length, and searching it takes far too long. It is left out as a whole, so that no part of a
# cut secret can stay behind. The rest of the line is kept, up to a limit, and the source says what was left out.
MAX_RUN, MAX_LINE = 2_000, 100_000
_RUN = re.compile(r"[^\s,;\"'(){}\[\]<>|&]{%d,}" % MAX_RUN)
_LEVEL = re.compile(rf"\b({_LEVELS})\b", re.I)
_GENERIC_STEMS = {"log", "logs", "event", "events", "app", "application", "service", "services",
                  "all", "output", "stderr", "stdout", "error", "errors", "messages", "system", "main"}


def parse_time(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc) if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        seconds = value / 1e9 if value > 1e17 else value / 1e3 if value > 1e11 else value
        if not 9e8 < seconds < 5e9:
            return None
        return datetime.fromtimestamp(seconds, timezone.utc)
    if not isinstance(value, str):
        return None
    text = value.strip()
    if re.fullmatch(r"\d{10}(?:\.\d+)?|\d{13}|\d{19}", text):
        return parse_time(float(text))
    match = _ISO.match(text)
    if not match:
        return None
    raw = match.group().replace(",", ".").replace("UTC", "+00:00").replace("Z", "+00:00")
    raw = re.sub(r"\s(?=[+-]\d{2}:?\d{2}$)", "", raw)
    try:
        parsed = datetime.fromisoformat(raw)
    except ValueError:
        return None
    return parsed.astimezone(timezone.utc) if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def lacks_zone(value: Any) -> bool:
    """A time of day that names no time zone. It is read as UTC, which can be hours off."""

    match = _ISO.match(value.strip()) if isinstance(value, str) else None
    return bool(match and re.search(r"[T ]\d{2}:\d{2}", match.group()) and not re.search(r"(?:Z|UTC|[+-]\d{2}:?\d{2})$", match.group()))


def number(value: Any) -> float | None:
    """Parse plain numbers and sizes such as 512Mi, 2GB, 30s, 250ms or 85%."""

    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    match = re.fullmatch(r"\s*(-?\d+(?:\.\d+)?)\s*([A-Za-z%]*)\s*", str(value))
    if not match:
        return None
    unit = match.group(2)
    scale = {
        "": 1, "%": 0.01, "ms": 0.001, "s": 1, "sec": 1, "seconds": 1, "m": 60, "min": 60, "h": 3600,
        "k": 1e3, "kb": 1e3, "ki": 2**10, "kib": 2**10, "mb": 1e6, "mi": 2**20, "mib": 2**20,
        "gb": 1e9, "g": 1e9, "gi": 2**30, "gib": 2**30, "tb": 1e12, "ti": 2**40,
    }.get(unit.lower())
    return None if scale is None else float(match.group(1)) * scale


def kind_hints(name: str) -> tuple[Kind, ...]:
    """Kinds suggested by a file or section name. Used before a source is read."""

    lowered = name.lower()
    found = [kind for pattern, kind in _HINTS if re.search(pattern, lowered)]
    if PurePosixPath(lowered).suffix in _CODE_SUFFIX:
        found.insert(0, "code")
    return tuple(dict.fromkeys(found))


def _pick(record: dict[str, Any], keys: Iterable[str]) -> Any:
    lowered = {str(key).lower(): value for key, value in record.items()}
    for key in keys:
        value = lowered.get(key.lower())
        if value not in (None, "", [], {}):
            return value
    return None


def _time_of(record: dict[str, Any]) -> datetime | None:
    known = parse_time(_pick(record, _TS_KEYS))
    if known is not None:
        return known
    return next((found for key, value in record.items() if re.search(r"(?i)(?:_at|_on|time|date)$|At$", str(key))
                 and str(key).lower() not in _END_KEYS and (found := parse_time(value))), None)


def _component(record: dict[str, Any]) -> str | None:
    value = _pick(record, _COMP_KEYS)
    if isinstance(value, dict):
        value = _pick(value, ("name", "id", *_COMP_KEYS))
    if value is None and isinstance(record.get("labels"), dict):
        value = _pick(record["labels"], _COMP_KEYS)
    return str(value) if isinstance(value, (str, int)) and str(value).strip() else None


def _has(record: dict[str, Any], *names: str) -> bool:
    keys = {str(key).lower() for key in record}
    return any(name in keys for name in names)


def _classify(record: dict[str, Any], hint: Kind | None) -> Kind:
    if hint in ("context", "edge", "schema", "quality", "trace"):
        return hint
    if _has(record, "from", "source", "upstream", "parent") and _has(record, "to", "target", "downstream", "child") \
            and not _has(record, "message", "old_value", "status", "from_value"):
        return "edge"
    if _has(record, "depends_on", "dependencies", "downstreams", "upstreams"):
        return "edge"
    if _has(record, "span_id", "trace_id") and _has(record, "duration_ms", "start", "start_time", "name", "operation"):
        return "trace"
    if (_has(record, "old_value", "new_value", "previous_version", "change_id", "change_type", "previous_value",
            "commit", "commit_id", "sha", "deployment_id") or (
            _has(record, "old", "before") and _has(record, "new", "after") and hint != "schema")) and not _has(record, "snippet", "content"):
        return "change"
    if _has(record, "samples", "datapoints", "points") or (
        _has(record, "value") and _has(record, "name", "metric", "metric_name") and hint != "signal"
        and hint != "config"
    ):
        return "metric"
    if _has(record, "expected") and _has(record, "actual", "observed"):
        return "quality"
    if _has(record, "check", "check_name", "expectation", "rule") and _has(record, "status", "passed", "success", "result"):
        return "quality"
    if _has(record, "snippet", "diff", "patch"):
        return "code"
    if hint == "signal" or _has(record, "alertname") and _has(record, "startsat", "status", "fingerprint", "generatorurl"):
        return "signal"  # an alert as Alertmanager writes it, whatever the file is called
    if _has(record, "message", "msg", "log") and (_has(record, "level", "severity", "lvl") or hint not in ("change", "run")) \
            and not _has(record, "alertname"):
        return "log"
    if _has(record, "status", "state") and _has(record, "run_id", "started_at", "job", "job_id", "dag_id",
                                                 "duration_s", "execution_id", "rows_in", "rows_written", "attempt"):
        return "run"
    return hint or "note"


def _describe(record: dict[str, Any], limit: int = 600) -> str:
    preferred = _pick(record, ("message", "msg", "log", "summary", "description", "title", "error",
                               "error_message", "note", "reason", "detail", "text"))
    extra = "" if preferred is not None else ", ".join(
        f"{key}={value}" for key, value in record.items() if isinstance(value, (str, int, float, bool)))
    return str(preferred if preferred is not None else extra)[:limit]


def bounded(text: str) -> str:
    """The text without unbroken runs that are too long, and without the end of a line that is too long."""

    if len(text) < MAX_RUN:
        return text
    text = _RUN.sub(lambda run: f"[{len(run.group())} characters left out]", text)
    if len(text) <= MAX_LINE:
        return text
    return "\n".join(line if len(line) <= MAX_LINE else f"{line[:MAX_LINE].rpartition(' ')[0]} [the rest of the line left out]" for line in text.split("\n"))


class Parser:
    """Parses one source into observations with stable, readable citation ids."""

    def __init__(self, source_id: str, *, emitter: str | None = None) -> None:
        self.source_id = source_id
        self.emitter = emitter
        self.report = SanitizeReport()
        self.items: list[Observation] = []
        self.warnings: list[str] = []
        self.repeated = 0
        self.unzoned = 0
        self._seen: set[tuple[str, str, str]] = set()

    # -- output ----------------------------------------------------------------
    def add(self, kind: Kind, record: dict[str, Any], *, ts: datetime | None = None,
            component: str | None = None, text: str | None = None, stamp: Any = None) -> None:
        if len(self.items) >= MAX_RECORDS:
            if not any(item.startswith("only the first") for item in self.warnings):
                self.warnings.append(f"only the first {MAX_RECORDS} records were read")
            return
        record, text = self._bounded(record), self._bounded(text)
        if kind == "log" and isinstance(record.get("message"), str):
            pairs = re.findall(r"(?<![A-Za-z_])([A-Za-z_][\w.\-]*)=([^\s,;\"']+)", record["message"])
            record = {**{key: value for key, value in pairs if key not in record}, **record}
        moment = ts if ts is not None else _time_of(record)
        if kind in ("metric", "run", "change") and moment is not None:
            # Delivered twice, happened once. Log lines may honestly repeat, and repeated spans are reported with the trace.
            key = (kind, moment.isoformat(), json.dumps([component, record], sort_keys=True, default=str))
            if key in self._seen:
                self.repeated += 1
                return
            self._seen.add(key)
        self.unzoned += lacks_zone(stamp if stamp is not None else _pick(record, _TS_KEYS))
        clean = sanitize_value(record, self.report)
        body = sanitize_text(text, SanitizeReport()) if text is not None else _describe(clean)
        flagged = scan_injection(body) or any(
            scan_injection(value) for value in _strings(clean))
        self.report.injections += int(flagged)
        name = sanitize_text(component, SanitizeReport()) if component else _component(clean)
        self.items.append(Observation(
            id=f"{self.source_id}#{len(self.items) + 1}", kind=kind, source_id=self.source_id,
            ts=moment, component=name,
            text=body, data=clean, flagged=flagged,
            origin=self._origin(kind, clean, name)))

    def _bounded(self, value: Any) -> Any:
        if isinstance(value, dict):
            return {self._bounded(key): self._bounded(item) for key, item in value.items()}
        if isinstance(value, list):
            return [self._bounded(item) for item in value]
        if not isinstance(value, str) or (short := bounded(value)) == value:
            return value
        if "text that was too long was left out" not in self.warnings:
            self.warnings.append("text that was too long was left out")
        return short

    def _origin(self, kind: Kind, record: dict[str, Any], component: str | None) -> str:
        """Who observed this. A log line's witness is the process that wrote it."""

        if self.emitter:
            return norm(self.emitter)
        recorded = _pick(record, ("emitter", "emitted_by", "reporter", "collector", "logger_service"))
        if isinstance(recorded, str):
            return norm(recorded)
        if kind in ("log", "note", "trace") and component:
            return norm(component)
        if kind == "signal" and isinstance(record.get("source"), str):
            return norm(record["source"])
        return f"file:{self.source_id}"

    # -- structured data -------------------------------------------------------
    def structured(self, payload: Any, hint: Kind | None, name: str = "",
                   component: str | None = None) -> None:
        if isinstance(payload, list):
            if not payload and hint:
                # An explicitly empty list says "looked, found none", which silence does not.
                self.add("note", {"empty_source": hint}, component=component, text=f"{name or hint}: no records")
                return
            if payload and all(isinstance(item, (str, int, float)) for item in payload):
                for item in payload:
                    self.text(str(item), hint, name) if isinstance(item, str) else None
                return
            for item in payload:
                if isinstance(item, dict):
                    self.record(item, hint, name, component)
                elif isinstance(item, list):
                    self.structured(item, hint, name, component)
            return
        if isinstance(payload, dict):
            self.record(payload, hint, name, component)

    def record(self, record: dict[str, Any], hint: Kind | None, name: str = "",
               component: str | None = None) -> None:
        if set(record) <= {"start", "end", "from_time", "to_time"} or set(record) <= _WINDOW and all(parse_time(value) for value in record.values()):
            return  # an observation window, not evidence
        shared = record.get("context") if isinstance(record.get("context"), dict) else {}
        own = _component(record) or _component(shared) or component
        if own is None and _has(record, *ALSO) and isinstance(name_ := _pick(record, ("name", "id")), str):
            own = name_  # an entry of a service map
        if hint == "edge" and self._adjacency(record):
            self._declares(record, own or _pick(record, ("id", "name")))
            return
        if isinstance(resources := _pick(record, ("resourceSpans", "resource_spans")), list):
            for resource in resources:
                self._otlp(resource)
            return
        if isinstance(record.get("result"), list) and "resultType" in record:  # Prometheus API
            for series in record["result"]:
                labels = series.get("metric", {}) if isinstance(series, dict) else {}
                points = series.get("values") or ([series["value"]] if series.get("value") else [])
                self._series({"name": labels.get("__name__", "metric"), "labels": labels,
                              "samples": [{"timestamp": p[0], "value": p[1]} for p in points]}, own)
            return
        if _has(record, "samples", "datapoints", "points", "values") and isinstance(
                _pick(record, ("samples", "datapoints", "points", "values")), list):
            self._series(record, own)
            return
        nested = {key: value for key, value in record.items()
                  if (isinstance(value, list) and any(isinstance(item, (dict, list)) for item in value))
                  or (isinstance(value, dict) and value) or (value == [] and kind_hints(key) and hint != "context")}
        kind = _classify(record, hint)
        # A container: every interesting field is a nested section, not this record's own.
        scalars = {k: v for k, v in record.items() if k not in nested}
        identified = _has(scalars, "message", "msg", "status", "value", "old_value", "new_value",
                          "change_id", "summary", "snippet", "check", "check_name", "run_id",
                          "content", "column", "from", "service", "component", "description", "name")
        lists_changes = any(isinstance(value, list) and "change" in kind_hints(key) for key, value in nested.items())
        if kind in ("config", "schema") and not lists_changes and not _has(record, "parameter", "old_value", "check", "path"):
            self._flatten(record, kind, own or component)
            return
        # {"service": "orders", "changes": []} is a list that belongs to orders, and not a change to orders.
        holds = lists_changes and kind == "change" and not _has(scalars, "change_id", "id", "summary", "description", "title", "message", "parameter", "old_value",
                                                                "new_value", "deployment_id", "release_id", "commit", "version", "change_type")
        if nested and not (not holds and identified and kind not in ("note",)
                           and (kind in ("change", "run", "quality", "trace", "code", "log", "signal", "context")
                                and _is_record(record, kind))):
            self._declares(record, own)
            if lists_changes:
                self._scope(record)
            for key, value in nested.items():
                if lists_changes and key in _PERIOD:
                    continue
                if isinstance(value, dict) and all(isinstance(v, str) and re.search(r"\.\w{2,5}$", v)
                                                   for v in value.values()):
                    continue  # a list of file names
                hints = ("context",) if hint == "context" else kind_hints(key)
                child = own
                if isinstance(value, dict) and not hints and not own:
                    child = key  # {"orders-api": {...}}
                self.structured(value, hints[0] if hints else hint, key, child)
            if scalars and _has(scalars, "status", "message", "summary", "value", "description") \
                    and hint not in (None, "metric"):
                self.add(kind, scalars, component=own)
            return
        if kind == "metric" and not _has(record, "value"):
            self._wide(record, own)
            return
        self.add(kind, record, component=own, text=(
            f"{_pick(record, ('name', 'metric', 'metric_name'))}={record.get('value')}" if kind == "metric" else None))
        for key in ("changes", "logs", "events", "metrics", "labels", "parameters"):
            if isinstance(record.get(key), list) and kind in ("change", "run"):
                self.structured(record[key], kind_hints(key)[0] if kind_hints(key) else hint, key, own)

    def _declares(self, record: dict[str, Any], component: Any) -> None:
        """Other names of a component stand beside its sections, and would be lost when only these are read."""

        told = {key: value for key, value in record.items() if str(key).lower() in (*ALSO, *COPY_OF, *WHERE)
                and (isinstance(value, str) or isinstance(value, list) and value and all(isinstance(item, str) for item in value))}
        if told and isinstance(component, str) and component:
            self.add("note", told, component=component, text=f"{component}: " + ", ".join(f"{key} {value}" for key, value in told.items()))

    def _scope(self, record: dict[str, Any]) -> None:
        """A change log may state which services it covers, and which period."""

        stated = record.get("coverage") if isinstance(record.get("coverage"), dict) else record
        names = next((value for key in ("services", "components", "covers", "scope") if isinstance(value := stated.get(key), list)
                      and value and all(isinstance(item, str) for item in value)), None)
        given = next((holder[key] for holder in (stated, record) for key in _PERIOD if holder.get(key)), None)
        window = given if isinstance(given, dict) else stated
        start = _pick(window, ("from", "since", "start", "window_start", "from_time", "start_time"))
        end = _pick(window, ("to", "until", "end", "window_end", "to_time", "end_time"))
        if isinstance(given, str) and len(parts := re.split(r"\s*/\s*|\s+(?:to|until|-)\s+", given.strip())) == 2:
            start, end = parts
        elif isinstance(given, list) and len(given) == 2:
            start, end = given
        unclear = any(value not in (None, "") and parse_time(value) is None for value in (start, end)) if window is not record or given else False
        unclear = unclear or bool(given) and parse_time(start) is None and parse_time(end) is None
        if names or unclear or parse_time(start) or parse_time(end):
            self.add("note", {"change_scope": names or [], "scope_from": start, "scope_to": end, **({"scope_unclear": True} if unclear else {})},
                     text=f"change log of {', '.join(names or ['unnamed services'])}")

    def _series(self, record: dict[str, Any], component: str | None) -> None:
        name = str(_pick(record, ("name", "metric", "metric_name", "id")) or "metric")
        if isinstance(record.get("metric"), dict):
            name = str(record["metric"].get("__name__") or record["metric"].get("type") or name)
        shared = {key: value for key, value in record.items()
                  if key not in ("samples", "datapoints", "points", "values", "timestamps")}
        points = _pick(record, ("samples", "datapoints", "points", "values")) or []
        stamps = record.get("timestamps")
        for index, point in enumerate(points):
            if isinstance(point, dict):
                stamp = _pick(point, _TS_KEYS + ("t",))
                value = _pick(point, ("value", "v", "y", "avg", "mean"))
                value = point.get("value", value)
            elif isinstance(point, (list, tuple)) and len(point) == 2:
                stamp, value = (point if parse_time(point[0]) else (point[1], point[0]))
            else:
                stamp, value = (stamps[index] if isinstance(stamps, list) and index < len(stamps) else None), point
            if number(value) is None:
                continue
            self.add("metric", {**shared, "name": name, "value": number(value)},
                     ts=parse_time(stamp), component=component or _component(record), text=f"{name}={value}", stamp=stamp)

    def _otlp(self, resource: Any) -> None:
        """OpenTelemetry JSON: one group of spans per service."""

        if not isinstance(resource, dict):
            return
        service = str(_attributes(resource.get("resource")).get("service.name") or "") or None
        for scope in _pick(resource, ("scopeSpans", "scope_spans", "instrumentationLibrarySpans")) or []:
            for span in (scope.get("spans") or []) if isinstance(scope, dict) else []:
                if not isinstance(span, dict):
                    continue
                facts = _attributes(span)
                status = span.get("status") if isinstance(span.get("status"), dict) else {}
                code = str(status.get("code", "")).upper()
                start, end = parse_time(_pick(span, ("startTimeUnixNano", "start_time_unix_nano"))), parse_time(_pick(span, ("endTimeUnixNano", "end_time_unix_nano")))
                events = [_attributes(event) for event in span.get("events") or [] if isinstance(event, dict)]
                error = next((str(event["exception.message"]) for event in events if event.get("exception.message")), "") or str(status.get("message") or "")
                record = {
                    "trace_id": _pick(span, ("traceId", "trace_id")), "span_id": _pick(span, ("spanId", "span_id")),
                    "parent_span_id": _pick(span, ("parentSpanId", "parent_span_id")), "service": service, "operation": span.get("name"), "kind": span.get("kind"),
                    "duration_ms": round((end - start).total_seconds() * 1e3, 3) if start and end else None,
                    "status": "ERROR" if code in ("2", "ERROR", "STATUS_CODE_ERROR") else "OK" if code in ("1", "OK", "STATUS_CODE_OK") else "UNSET",
                    "http_status": facts.get("http.response.status_code") or facts.get("http.status_code"),
                    "peer_service": facts.get("peer.service") or facts.get("db.namespace") or facts.get("db.name"), "message": error or None}
                record = {key: value for key, value in record.items() if value not in (None, "")}
                self.add("trace", record, ts=start, component=service, text=" ".join(filter(None, (
                    str(span.get("name") or "span"), f"took {record['duration_ms']:g} ms" if "duration_ms" in record else "", error))))

    def _wide(self, record: dict[str, Any], component: str | None) -> None:
        stamp = parse_time(_pick(record, _TS_KEYS))
        added = False
        for key, value in record.items():
            if key.lower() in _TS_KEYS or number(value) is None:
                continue
            added = True
            self.add("metric", {"name": key, "value": number(value)}, ts=stamp, component=component,
                     text=f"{key}={value}", stamp=_pick(record, _TS_KEYS))
        if not added:
            self.add("note", record, component=component)

    def _adjacency(self, record: dict[str, Any]) -> bool:
        """Accept {a: [b]}, {service, depends_on} and {from, to} graphs."""

        direction = str(record.get("direction") or record.get("role") or "").lower()
        name = _pick(record, ("name", "id", *_COMP_KEYS))
        status = _pick(record, ("status", "state", "health"))
        if isinstance(name, str) and (direction in ("upstream", "downstream") or isinstance(status, str)):
            if direction in ("upstream", "downstream"):
                self._edge(*((name, ENTRY) if direction == "upstream" else (ENTRY, name)), "")
            if isinstance(status, str):
                self.add("note", {**record, "dependency_status": status}, component=name,
                         text=f"{name} is recorded as {status}. {record.get('detail') or record.get('message') or ''}".strip())
            if direction:
                return True
        source = _pick(record, ("from", "source", "upstream", "parent", "producer"))
        target = _pick(record, ("to", "target", "downstream", "child", "consumer"))
        if isinstance(source, str) and isinstance(target, str):
            self._edge(source, target, str(record.get("type") or record.get("relation") or ""))
            return True
        owner = _pick(record, ("name", "id", *_COMP_KEYS))
        found = False
        for keys, reverse in ((("depends_on", "dependencies", "upstreams", "upstream", "inputs", "reads_from"), True),
                              (("downstreams", "downstream", "consumers", "dependents", "outputs", "feeds"), False)):
            linked = _pick(record, keys)
            linked = [linked] if isinstance(linked, str) else linked
            if isinstance(owner, str) and isinstance(linked, list):
                for other in linked:
                    other = _pick(other, ("name", "id", *_COMP_KEYS)) if isinstance(other, dict) else other
                    if isinstance(other, str):
                        found = True
                        self._edge(*((other, owner) if reverse else (owner, other)), "")
        if found:
            return True
        lists = {k: v for k, v in record.items() if isinstance(v, list) and v and all(isinstance(i, str) for i in v)}
        if lists and len(lists) == len([v for v in record.values() if v not in ([], None)]):
            for owner_name, others in lists.items():
                for other in others:
                    # A bare mapping follows the section's name; "depends" reads owner -> needs.
                    self._edge(other, owner_name, "") if "depend" in self.source_id.lower() \
                        or "upstream" in self.source_id.lower() else self._edge(owner_name, other, "")
            return True
        return False

    def _edge(self, upstream: str, downstream: str, relation: str) -> None:
        self.add("edge", {"from": upstream, "to": downstream, "relation": relation}, component=upstream,
                 text=f"{upstream} feeds {downstream}")

    def _flatten(self, value: Any, kind: Kind, component: str | None, path: str = "") -> None:
        """Configuration and schema trees become one record per leaf, keeping the path."""

        if isinstance(value, dict):
            service = value.get("service") if isinstance(value.get("service"), dict) else None
            if component is None and service and isinstance(service.get("name"), str):
                component = service["name"]
            if kind == "schema" and _has(value, "column", "field", "name") and _has(value, "type", "data_type", "dtype"):
                self.add("schema", {**value, "path": path}, component=component,
                         text=f"{path} {_pick(value, ('column', 'field', 'name'))}:"
                              f"{_pick(value, ('type', 'data_type', 'dtype'))}")
                return
            for key, child in value.items():
                if key in ("schema_version",):
                    continue
                self._flatten(child, kind, component, f"{path}.{key}" if path else str(key))
        elif isinstance(value, list) and any(isinstance(item, (dict, list)) for item in value):
            for index, child in enumerate(value):
                label = _pick(child, ("name", "id", "key", "role", "table", "dataset")) if isinstance(child, dict) else None
                self._flatten(child, kind, (_component(child) if isinstance(child, dict) else None) or component,
                              f"{path}[{label or index}]")
        else:
            leaf = path.rsplit(".", 1)[-1]
            self.add(kind, {"parameter": path, leaf: value, "value": value} if leaf != "value"
                     else {"parameter": path, "value": value},
                     component=component, text=f"{path}={value}")

    # -- text ------------------------------------------------------------------
    def text(self, content: str, hint: Kind | None, name: str = "") -> None:
        stem = PurePosixPath(name).stem.split(".")[0]
        default = None if norm(stem) in _GENERIC_STEMS or kind_hints(stem) else stem
        current: list[str] = []
        for line in content.splitlines():
            if not line.strip():
                continue
            continuation = current and not _ISO.search(line[:60]) and (
                line[0] in " \t" or re.match(r"(?:Traceback|Caused by|\w+(?:\.\w+)*(?:Error|Exception)\b)", line))
            if continuation:
                current.append(line)
                continue
            self._line(current, hint, default)
            current = [line]
        self._line(current, hint, default)

    def _line(self, lines: list[str], hint: Kind | None, default: str | None) -> None:
        if not lines:
            return
        line = "\n".join(lines)
        stripped = line.strip()
        if stripped.startswith("{") and stripped.endswith("}"):
            try:
                payload = json.loads(stripped)
            except ValueError:
                payload = None
            if isinstance(payload, dict):
                self.record(payload, hint, "", default)
                return
        line = self._bounded(line)
        stamp = _ISO.search(line[:80])
        head = line[stamp.end():] if stamp else line
        level = _LEVEL.search(head[:60])
        pairs = {k: v.strip("\"'") for k, v in _PAIR.findall(line)}
        component = pairs.get("component") or pairs.get("service") if re.search(r"\b(?:level|lvl|severity)=", line) else None
        if level and component is None:
            after = re.match(r"[\]\s:|\-]*\[([A-Za-z][\w.\-/]*)\]", head[level.end():]) or re.match(
                r"[\]\s:|\-]*([A-Za-z][\w.\-/]*)(?=\s*(?::|\||\[|\")|\s+(?:-\s|\w+=))", head[level.end():])
            component = after.group(1) if after and "=" not in after.group(1) else None
            if component is None:
                before = re.search(r"([A-Za-z][\w.\-/]+)[\]\s:|\-]*$", head[:level.start()])
                component = before.group(1) if before else None
        component = component or pairs.get("component") or pairs.get("service")
        record: dict[str, Any] = {"message": line, **({"file_stem": default} if default and not component else {}), **{k: v for k, v in pairs.items() if k not in ("message",)}}
        record["level"] = level.group(1).upper() if level else ""
        self.add("log" if hint != "context" else "context", record, component=component,
                 ts=parse_time(stamp.group()) if stamp else None, text=line, stamp=stamp.group() if stamp else None)


def _attributes(holder: Any) -> dict[str, Any]:
    """OpenTelemetry attributes, a list of typed values, as a plain mapping."""

    listed = holder.get("attributes") if isinstance(holder, dict) else None
    if isinstance(listed, dict):
        return listed
    found: dict[str, Any] = {}
    for item in listed if isinstance(listed, list) else []:
        if isinstance(item, dict) and isinstance(item.get("value"), dict) and item["value"]:
            found[str(item.get("key"))] = next(iter(item["value"].values()))
    return found


def _is_record(record: dict[str, Any], kind: Kind) -> bool:
    """A record with nested detail, as opposed to a container of records."""

    if kind == "signal":
        return _has(record, "name", "value", "severity", "alert_name", "signal_id", "description", "summary") \
            and not _has(record, "sources", "logs", "metrics", "changes", "signals", "alerts", "events")
    return not any(isinstance(value, list) and len(value) > 0 and isinstance(value[0], dict)
                   and kind_hints(key) and kind != kind_hints(key)[0]
                   for key, value in record.items()) or _has(record, "message", "change_id", "run_id")


def _strings(value: Any) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)


def load_structured(text: str, suffix: str) -> tuple[bool, Any]:
    """Return (structured, payload) for JSON, JSONL, YAML and CSV content."""

    if suffix in (".json", ".jsonl", ".ndjson"):
        try:
            return True, json.loads(text)
        except ValueError:
            pass
        rows, bad = [], 0
        for line in text.splitlines():
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    bad += 1
        if rows and bad <= len(rows):
            return True, rows
        raise ValueError("not valid JSON or JSON Lines")
    if suffix in (".yaml", ".yml"):
        try:
            documents = [item for item in yaml.safe_load_all(text) if item is not None]
        except yaml.YAMLError as exc:
            raise ValueError("not valid YAML") from exc
        return True, documents[0] if len(documents) == 1 else documents
    if suffix in (".csv", ".tsv"):
        rows = list(csv.DictReader(io.StringIO(text), delimiter="\t" if suffix == ".tsv" else ","))
        return True, [{str(k): v for k, v in row.items() if k is not None} for row in rows]
    return False, None


def parse_source(source_id: str, name: str, text: str, *, emitter: str | None = None,
                 hint: Kind | None = None, component: str | None = None) -> Parser:
    """Parse one text source. Raises ValueError when the content is not readable."""

    parser = Parser(source_id, emitter=emitter)
    suffix = PurePosixPath(name.lower()).suffix
    hints = kind_hints(PurePosixPath(name).name) or kind_hints(name)
    hint = hint or (hints[0] if hints else None)
    structured, payload = load_structured(text, suffix)
    if structured:
        parser.structured(payload, hint, name, component)
    elif suffix in _CODE_SUFFIX:
        parser.add("code", {"path": name, "snippet": text[:20_000]}, text=text[:4_000],
                   component=component or PurePosixPath(name).stem)
    elif suffix in (".md", ".rst") or hint == "context":
        parser.add("context", {"path": name, "content": text[:20_000]}, text=text[:4_000], component=component)
    else:
        parser.text(text, hint, name)
    return parser


def shift(value: datetime, seconds: float) -> datetime:
    return value + timedelta(seconds=seconds)
