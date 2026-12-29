"""Read-only evidence from running services, asked for one address at a time.

``LiveEvidence`` lists the allowed addresses and sends a GET only when the investigation decides to read one. Each answer is
sanitised and frozen in the case folder before it is parsed, so a case that is sent back can be read again as it was.
``capture`` freezes everything at once. It is for keeping a record, not for the investigation.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from collections.abc import Collection
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import yaml

from corroborix.gateway import HttpReadOnlyGateway
from corroborix.gateway.gateway import GatewayError
from corroborix.reasoning.facts import FLAKY_WINDOW, Series, metric_series
from corroborix.security import sanitize_text, sanitize_value

from .bundle import BundleEvidence, IntakeError
from .model import OTHER, OWN, Observation, Source, norm
from .parse import parse_time

MAX_RESPONSE = 5_000_000
PROVENANCE, PROMETHEUS = ".provenance.json", "prometheus/metrics.json"
MAX_READINGS = 500  # per metric, for the check at every poll


@dataclass
class LiveSources:
    """The closed list of addresses Corroborix may read."""

    name: str
    services: dict[str, str]
    paths: dict[str, str]
    poll_interval_s: float = 2.0
    failures_to_open: int = 2
    slow_readings_to_open: int = 3
    flaky_failures_to_open: int = 3  # separate failures, with successes between them
    silent_polls_to_open: int = 2
    prometheus: str = ""
    _gateways: dict[str, HttpReadOnlyGateway] = field(default_factory=dict)

    @classmethod
    def load(cls, path: str | Path) -> "LiveSources":
        def fill(match: re.Match[str]) -> str:
            return os.environ.get(match.group(1)) or match.group(2) or ""
        try:
            text = re.sub(r"\$\{(\w+)(?::-([^}]*))?\}", fill, Path(path).read_text(encoding="utf-8"))
            raw = yaml.safe_load(text)
            found = cls(str(raw["name"]), {str(k): str(v) for k, v in raw["services"].items()}, {str(k): str(v) for k, v in raw["paths"].items()},
                        max(0.5, float(raw.get("poll_interval_s", 2))), max(1, int(raw.get("failures_to_open", 2))), max(2, int(raw.get("slow_readings_to_open", 3))),
                        max(2, int(raw.get("flaky_failures_to_open", 3))), max(1, int(raw.get("silent_polls_to_open", 2))),
                        str(raw.get("prometheus") or ""))
            if "runs" not in found.paths or any(not re.fullmatch(r"[\w\-]{1,60}", name) for name in [*found.services, *found.paths]):
                raise ValueError("names")
            for name in found.services:
                found.gateway(name)
        except (OSError, KeyError, TypeError, ValueError, AttributeError, yaml.YAMLError) as exc:
            raise IntakeError("the live source configuration is missing or invalid") from exc
        return found

    def gateway(self, service: str) -> HttpReadOnlyGateway:
        if service not in self._gateways:
            self._gateways[service] = HttpReadOnlyGateway(self.services[service], allowed_paths=list(self.paths.values()), timeout_s=3,
                                                          max_response_bytes=MAX_RESPONSE)
        return self._gateways[service]

    def get(self, service: str, kind: str) -> tuple[Any, dict[str, Any]]:
        """One GET. Returns the parsed body and a provenance record."""

        record: dict[str, Any] = {"service": service, "kind": kind, "method": "GET", "locator": self.paths[kind]}
        for attempt in (1, 2):  # one lost answer is not an outage, so ask once more
            try:
                result = self.gateway(service).call("read_text", self.paths[kind], purpose="DISCOVER")
                body = json.loads(result.content or "")
                break
            except (GatewayError, ValueError) as exc:
                if attempt == 2:
                    return None, {**record, "requests": attempt, "status": "unavailable", "reason": type(exc).__name__}
        return body, {**record, "requests": attempt, "status": "read", "raw_sha256": result.provenance.raw_sha256, "retrieved_at": result.provenance.retrieved_at}


def _failed(run: Any) -> bool:
    return isinstance(run, dict) and str(run.get("status", "")).upper() in ("FAILED", "ERROR", "TIMEOUT")


def failing_services(sources: LiveSources, flaky: dict[str, int] | None = None) -> tuple[dict[str, int], list[str]]:
    """Consecutive failed runs per service, and services that did not answer.

    ``flaky`` receives the services that fail and recover again and again, with the number of
    failures among their last runs. One unbroken row of failures is not flaky.
    """

    failing: dict[str, int] = {}
    silent: list[str] = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        answers = list(pool.map(lambda name: (name, sources.get(name, "runs")[0]), sources.services))
    for name, body in answers:
        if body is None:
            silent.append(name)
            continue
        runs = body.get("runs", []) if isinstance(body, dict) else []
        count = 0
        for run in reversed(runs):
            if not _failed(run):
                break
            count += 1
        recent = [_failed(run) for run in runs[-FLAKY_WINDOW:]]
        spells = sum(1 for index, bad in enumerate(recent) if bad and (index == 0 or not recent[index - 1]))
        if flaky is not None and spells >= sources.flaky_failures_to_open and any(recent[-4:]):
            flaky[name] = sum(recent)
        if count:
            failing[name] = count
    return failing, silent


def service_metrics(sources: LiveSources) -> list[Series]:
    """Every metric the services report about themselves, compared with its own earlier values."""

    if "metrics" not in sources.paths:
        return []
    with ThreadPoolExecutor(max_workers=8) as pool:
        answers = list(pool.map(lambda name: (name, sources.get(name, "metrics")[0]), sources.services))
    found: list[Series] = []
    for name, body in answers:
        if body is not None:
            found += metric_series(_readings(name, body), name)
    return found


def _readings(service: str, body: Any) -> list[Observation]:
    """The numbers alone. This runs at every poll, and the full parser would load the very machine being watched."""

    found: list[Observation] = []
    for line in body.get("series", []) if isinstance(body, dict) else []:
        if not isinstance(line, dict) or not isinstance(line.get("samples"), list):
            continue
        name, component = sanitize_text(str(line.get("name", "")))[:120], sanitize_text(str(line.get("component") or service))[:120]
        for sample in line["samples"][-MAX_READINGS:]:
            value = sample.get("value") if isinstance(sample, dict) else None
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                found.append(Observation(f"{service}#{len(found)}", "metric", service, parse_time(sample.get("timestamp")), component, "",
                                         {"name": name, "value": float(value)}))
    return found


def prepare(sources: LiveSources, target: Path, *, signal: dict[str, Any] | None = None, silent: list[str] | None = None) -> Path:
    """Write down what the monitor saw and which addresses may be asked. Nothing is requested."""

    target.mkdir(parents=True, exist_ok=False)
    # A process describing itself is one witness, however many endpoints it has.
    entries = [{"locator": f"{service}/{kind}.json", "kind": kind, "emitter": service} for service in sources.services for kind in sources.paths]
    if sources.prometheus:
        entries.append({"locator": PROMETHEUS, "kind": "metrics"})
    if silent:
        # What the monitor itself saw: these services did not answer.
        stamp = datetime.now(timezone.utc).isoformat()
        _write(target / "monitor/dependencies.json", {"dependencies": [{"name": name, "status": "DOWN", "timestamp": stamp,
                                                                         "detail": "It did not answer a health request."} for name in silent]})
    if signal:
        _write(target / "alert.json", {"alert": signal})
    _write(target / "manifest.json", {"sources": entries})
    _write(target / PROVENANCE, [])
    return target


def capture(sources: LiveSources, target: Path, *, signal: dict[str, Any] | None = None, silent: list[str] | None = None) -> Path:
    """GET every allowed endpoint once and freeze the sanitised answers in ``target``."""

    prepare(sources, target, signal=signal, silent=silent)
    jobs = [(service, kind) for service in sources.services for kind in sources.paths] + ([("prometheus", "metrics")] if sources.prometheus else [])
    with ThreadPoolExecutor(max_workers=12) as pool:
        answers = list(pool.map(lambda job: (job, sources.get(*job) if job[0] in sources.services else _prometheus(sources)), jobs))
    provenance = []
    for (service, kind), (body, record) in answers:
        if body is not None:
            _write(target / f"{service}/{kind}.json", body)
        provenance.append({**record, "file": f"{service}/{kind}.json"})
    _write(target / PROVENANCE, provenance)
    if not any(item["status"] == "read" for item in provenance):
        raise IntakeError("none of the live sources answered")
    return target


class LiveEvidence(BundleEvidence):
    """The addresses of a live platform. A GET is sent when, and only when, the investigation reads one that it has not read before.

    What was read in an earlier round is read from the frozen answer. Nothing is known about an address before it was asked, except whose it is and what
    kind of evidence it serves. An address that was never asked stays ``unread``, with no hash and no size.
    """

    mode = "LIVE"

    def __init__(self, folder: Path, sources: LiveSources) -> None:
        self._live = sources
        self._folder = folder
        self._silent: dict[str, str] = {}  # services that did not answer in this round
        self.requested: list[dict[str, Any]] = []  # what was asked for in this round, in order
        self._open: set[str] = set()  # addresses that were never asked
        super().__init__(folder, folder.name)
        self._index.declare(sources.services)
        for locator in [f"{service}/{kind}.json" for service in sources.services for kind in sources.paths] + ([PROMETHEUS] if sources.prometheus else []):
            source = self._sources.get(locator)
            if source and source.status == "missing":
                source.status, source.detail = "unread", ""
                service = locator.partition("/")[0]
                source.emitter = service if service in sources.services else None  # one process is one witness, however many endpoints it has
                self._open.add(source.id)

    def _address(self, locator: str) -> str:
        service, _, file = locator.partition("/")
        return f"{self._live.services[service].rstrip('/')}{self._live.paths[file.removesuffix('.json')]}" if service in self._live.services else f"{self._live.prometheus}/api/v1/query_range"

    def closeness(self, source_id: str, components: Collection[str]) -> int:
        """Before it is asked, an address belongs to the service it is configured for. What it would answer is not known, so nothing more is claimed."""

        service = source_id.partition("/")[0]
        if self._sources[source_id].sha256 or service not in self._live.services:
            return super().closeness(source_id, components)
        return OWN if norm(service) in components else OTHER

    def holds(self, source_id: str, words: Collection[str]) -> bool:
        return bool(self._sources[source_id].sha256) and super().holds(source_id, words)  # nothing is known about what was not asked for

    def read(self, source_id: str) -> list[Observation]:
        source = self._sources[source_id]
        if source_id in self._open and not source.sha256 and source.status == "unread" and not self._ask(source):
            return []
        return super().read(source_id)

    def _ask(self, source: Source) -> bool:
        """Send the request, and freeze what came back."""

        service, _, file = source.locator.partition("/")
        if service in self._silent:
            source.status, source.detail = "missing", f"{service} had not answered when its {self._silent[service]} were asked for, so it was not asked again"
            return False
        kind = file.removesuffix(".json")
        body, record = self._live.get(service, kind) if service in self._live.services else _prometheus(self._live)
        record = {**record, "address": self._address(source.locator), "file": source.locator}
        self.requested.append(record)
        source.via, source.requests = f"GET {record['address']}", record.get("requests", 1)
        _write(self._folder / PROVENANCE, [*json.loads((self._folder / PROVENANCE).read_text(encoding="utf-8")), record])
        if body is None:
            self._silent[service] = kind
            source.status, source.detail = "missing", f"it did not answer ({record['reason']})"
            return False
        _write(self._folder / source.locator, body)
        content = (self._folder / source.locator).read_bytes()
        source.sha256, source.size = hashlib.sha256(content).hexdigest(), len(content)
        self._index.learn(source.id, content.decode("utf-8"), source.kinds)
        self._index.find(source.id, content.decode("utf-8"))
        return True


def _write(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(sanitize_value(value), indent=1) + "\n", encoding="utf-8", newline="\n")


def _prometheus(sources: LiveSources) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    record: dict[str, Any] = {"service": "prometheus", "kind": "metrics", "method": "GET", "locator": "/api/v1/query_range"}
    end = datetime.now(timezone.utc)
    query = urlencode({"query": '{__name__=~"platform_.+"}', "start": (end - timedelta(minutes=15)).timestamp(), "end": end.timestamp(), "step": 5})
    try:
        gateway = HttpReadOnlyGateway(sources.prometheus, allowed_paths=["/api/v1/query_range"], timeout_s=5, max_response_bytes=MAX_RESPONSE)
        result = gateway.call("read_text", f"/api/v1/query_range?{query}", purpose="DISCOVER")
        series = json.loads(result.content or "")["data"]["result"]
    except (GatewayError, ValueError, KeyError, TypeError) as exc:
        return None, {**record, "status": "unavailable", "reason": sanitize_text(type(exc).__name__)}
    # Prometheus relays what each process says about itself, so that process stays the witness.
    body = {"series": [{"emitter": item["metric"].get("component"), "name": str(item["metric"].get("__name__", "")).removeprefix("platform_"), "component": item["metric"].get("component"),
                        "samples": [{"timestamp": datetime.fromtimestamp(float(at), timezone.utc).isoformat(), "value": float(value)}
                                    for at, value in item["values"]]} for item in series]}
    return body, {**record, "status": "read", "raw_sha256": result.provenance.raw_sha256, "retrieved_at": result.provenance.retrieved_at}
