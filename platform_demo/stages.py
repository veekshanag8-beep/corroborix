"""The work each stage does. Every error here is raised by the operation that failed."""

from __future__ import annotations

import json
import random
import re
import secrets
import sqlite3
import statistics
import threading
import time
from collections import defaultdict
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from contextvars import ContextVar, copy_context
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener

Rows = list[dict[str, Any]]
_opener = build_opener(ProxyHandler({}))
# One finished span: name, seconds, parent span, attributes. Set per run by the service.
_tracer: ContextVar["Tracer | None"] = ContextVar("tracer", default=None)


class Tracer:
    """Records the spans of one run and hands its place in the trace to the next service."""

    def __init__(self, service: str, sink: Callable[[dict[str, Any]], None], trace: str = "", parent: str = "") -> None:
        self.service, self.sink = service, sink
        self.trace, self.parent = trace or secrets.token_hex(16), parent

    @contextmanager
    def span(self, name: str, **facts: Any) -> Iterator[None]:
        key, began, clock = secrets.token_hex(8), datetime.now(timezone.utc), time.perf_counter()
        inner = Tracer(self.service, self.sink, self.trace, key)
        before = _tracer.set(inner)
        error = ""
        try:
            yield
        except Exception as exc:
            # OpenTelemetry: a server that refuses a bad request (4xx) has not failed. The caller has.
            refused = getattr(exc, "status", getattr(exc, "status_code", 500)) < 500
            error = "" if refused else str(exc)
            if refused:
                facts["refused"] = str(exc)[:300]
            raise
        finally:
            _tracer.reset(before)
            self.sink({"trace_id": self.trace, "span_id": key, **({"parent_span_id": self.parent} if self.parent else {}), "service": self.service,
                       "operation": name, "start_time": began.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
                       "duration_ms": round((time.perf_counter() - clock) * 1000, 1), "status": "ERROR" if error else "UNSET" if "refused" in facts else "OK",
                       **({"error_message": error[:300]} if error else {}), **facts})


@contextmanager
def traced(name: str, **facts: Any) -> Iterator[None]:
    tracer = _tracer.get()
    if tracer is None:
        yield
        return
    with tracer.span(name, **facts):
        yield


def trace_header() -> dict[str, str]:
    """W3C trace context, so the called service can continue the same trace."""

    tracer = _tracer.get()
    return {"traceparent": f"00-{tracer.trace}-{tracer.parent}-01"} if tracer and tracer.parent else {}


class StageError(RuntimeError):
    """A stage could not finish. The message is what a real log line would say."""


def fetch(url: str, timeout: float, **query: Any) -> dict[str, Any]:
    """GET JSON from the stage before this one."""

    target = f"{url}?{urlencode(query)}" if query else url
    try:
        with _opener.open(Request(target, headers=trace_header()), timeout=timeout) as response:
            return dict(json.loads(response.read()))
    except HTTPError as exc:
        try:
            detail = json.loads(exc.read()).get("detail", exc.reason)
        except ValueError:
            detail = exc.reason
        raise StageError(f"HTTP {exc.code} from {url.split('/')[2]}: {detail}") from exc
    except (URLError, TimeoutError, ConnectionError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        raise StageError(f"could not connect to {url.split('/')[2]}: {reason}") from exc


# -- carrier feed: the outside source ---------------------------------------------------
class Feed:
    """A partner API with a rate limit, access roles and a published record layout."""

    def __init__(self) -> None:
        self._active = 0
        self._lock = threading.Lock()
        self._random = random.Random(11)

    def page(self, settings: dict[str, Any], role: str, number: int) -> dict[str, Any]:
        if not settings["feed.enabled"]:
            raise HTTPStatus(503, "service unavailable: the carrier feed is not accepting requests")
        if role not in str(settings["feed.allowed_roles"]).split(","):
            raise HTTPStatus(403, f"permission denied: role {role} may not read shipments")
        with self._lock:
            self._active += 1
            busy = self._active
        try:
            if busy > int(settings["feed.max_parallel_requests"]):
                raise HTTPStatus(429, f"too many requests: {busy} in parallel, limit {settings['feed.max_parallel_requests']}")
            time.sleep(0.05)
            weight = str(settings["feed.weight_field"])
            rows = []
            for index in range(10):
                value: float | None = round(self._random.uniform(1, 40), 2)
                if self._random.random() < float(settings["feed.missing_weight_share"]):
                    value = None
                rows.append({"shipment_id": f"S{number:03d}{index:02d}", "zone": self._random.choice(["north", "south", "east", "west"]),
                             weight: value})
            return {"rows": rows}
        finally:
            with self._lock:
                self._active -= 1


class HTTPStatus(Exception):
    def __init__(self, status: int, detail: str) -> None:
        super().__init__(detail)
        self.status, self.detail = status, detail


# -- ingest: many parallel requests against the partner's limit ---------------------------
def ingest(settings: dict[str, Any], upstream: str, metric: Callable[[str, float], None], _: Path) -> Rows:
    pages = 12
    with ThreadPoolExecutor(max_workers=max(1, int(settings["client.parallel_requests"]))) as pool:
        jobs = [pool.submit(copy_context().run, fetch, f"{upstream}/data", float(settings["client.timeout_s"]), role=settings["client.role"], page=n)
                for n in range(pages)]
        return [row for job in jobs for row in job.result()["rows"]]


# -- transform: real SQL and a real contract check ------------------------------------------
CONTRACT = {"shipment_id": "TEXT", "zone": "TEXT", "weight_kg": "REAL"}


def transform(settings: dict[str, Any], upstream: str, metric: Callable[[str, float], None], _: Path) -> Rows:
    rows = fetch(f"{upstream}/output", 5)["rows"]
    if not rows:
        raise StageError("the input is empty")
    for row in rows:
        if missing := [name for name in CONTRACT if name not in row]:
            raise StageError(f"schema mismatch: required column '{missing[0]}' not found in input; received {', '.join(row)}")
    absent = sum(1 for row in rows if row["weight_kg"] is None) / len(rows)
    metric("weight_kg_null_rate", absent)
    if absent > float(settings["quality.max_missing_share"]):
        raise StageError(f"data quality check failed: null rate of weight_kg is {absent:.2f}, limit {settings['quality.max_missing_share']}")
    with sqlite3.connect(":memory:") as db:
        db.row_factory = sqlite3.Row
        db.execute("CREATE TABLE shipments (shipment_id TEXT, zone TEXT, weight_kg REAL)")
        db.executemany("INSERT INTO shipments VALUES (:shipment_id, :zone, :weight_kg)", rows)
        try:
            return [dict(row) for row in db.execute(str(settings["sql.query"])).fetchall()]
        except sqlite3.Error as exc:
            raise StageError(f"SQL compilation error: {exc}") from exc


# -- pricing: a bounded connection pool, a memory limit and versioned code --------------------
RATES = {"north": 41.0, "south": 38.5, "east": 44.0, "west": 40.2}


def price_v1(row: dict[str, Any]) -> float:
    return round(RATES[row["zone"]] * (row["billable_kg"] or 0), 2)


def price_v2(row: dict[str, Any]) -> float:
    """Release 2.0: zone codes were shortened here, but not in the data it reads."""

    return round({name[0].upper(): rate for name, rate in RATES.items()}[row["zone"]] * (row["billable_kg"] or 0), 2)


class RatesDatabase:
    """The table of past rates that pricing looks up, and that grows with every run.

    SIMULATED: a lookup is a delay, not real work, so the demo does not load the computer.
    Indexed rows cost nothing extra. Rows left out of the index are read one by one, so once
    new rows are no longer indexed, every run is a little slower than the one before.
    """

    def __init__(self) -> None:
        self.unindexed = 0

    def grow(self, indexed: bool) -> float:
        """Add this run's rows, and return how long one lookup now takes."""

        self.unindexed = 0 if indexed else self.unindexed + 40_000
        return 0.25 + self.unindexed * 1e-6


RATES_DB: dict[Path, RatesDatabase] = defaultdict(RatesDatabase)  # one per running platform
RELEASES = {"1.4.0": price_v1, "2.0.0": price_v2}


def pricing(settings: dict[str, Any], upstream: str, metric: Callable[[str, float], None], data: Path) -> Rows:
    rows = fetch(f"{upstream}/output", 5)["rows"]
    limit = max(1, int(settings["db.max_connections"]))
    wait = float(settings["db.connection_wait_s"])
    tasks = 16
    pool = threading.BoundedSemaphore(limit)
    waiting: list[int] = []
    using = peak = 0
    lock = threading.Lock()
    database = RATES_DB[data]
    cost, allowed = database.grow(settings["rates-db.index_new_rows"]), float(settings["db.statement_timeout_s"])

    def lookup(_: int) -> None:
        nonlocal using, peak
        if not pool.acquire(blocking=False):
            with lock:
                waiting.append(1)
            if not pool.acquire(timeout=wait):
                raise StageError(f"timed out acquiring connection from pool after {wait * 1000:.0f}ms (pool_max={limit}, waiters={len(waiting)})")
        try:
            with lock:
                using += 1
                peak = max(peak, using)
            with traced("SELECT rate_history", peer_service="rates-db"):
                time.sleep(min(cost, allowed))
                if cost > allowed:
                    raise StageError(f"canceling statement due to statement timeout: SELECT rate_history read {database.unindexed} rows in a sequential scan, "
                                     f"limit {allowed:g} s")
        finally:
            with lock:
                using -= 1
            pool.release()

    try:
        with ThreadPoolExecutor(max_workers=tasks) as workers:
            for job in [workers.submit(copy_context().run, lookup, n) for n in range(tasks)]:
                job.result()
    finally:
        metric("db_connection_pool_utilization", peak / limit)
        metric("db_connections_waiting", len(waiting))
    size = len(json.dumps(rows)) / 1024
    metric("worker_memory_used_kb", size)
    if size > float(settings["worker.memory_limit_kb"]):
        raise StageError(f"out of memory: batch needs {size:.0f} KB of memory, limit {settings['worker.memory_limit_kb']} KB")
    price = RELEASES.get(str(settings["release.version"]))
    if price is None:
        raise StageError(f"no such release: {settings['release.version']}")
    try:
        return [{**row, "charge": price(row)} for row in rows]
    except (KeyError, TypeError) as exc:
        raise StageError(f"{type(exc).__name__}: {exc} in {price.__name__}, release {settings['release.version']}") from exc


# -- warehouse: a real database file, opened with the configured access -------------------------
def warehouse(settings: dict[str, Any], upstream: str, metric: Callable[[str, float], None], data: Path) -> Rows:
    rows = fetch(f"{upstream}/output", 5)["rows"]
    path = data / "warehouse.sqlite"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE IF NOT EXISTS charges (shipment_id TEXT PRIMARY KEY, zone TEXT, charge REAL)")
    db.close()
    mode = "rw" if settings["iam.role"] == "writer" else "ro"
    db = sqlite3.connect(f"{path.resolve().as_uri()}?mode={mode}", uri=True)
    try:
        with db:
            db.executemany("INSERT OR REPLACE INTO charges VALUES (:shipment_id, :zone, :charge)", rows)
        found = db.execute("SELECT zone, COUNT(*), SUM(charge) FROM charges GROUP BY zone").fetchall()
    except sqlite3.OperationalError as exc:
        if "readonly" in str(exc):
            raise StageError(f"permission denied: role {settings['iam.role']} may not write to table charges ({exc})") from exc
        raise StageError(f"load failed: {exc}") from exc
    finally:
        db.close()
    metric("rows_loaded", len(rows))
    return [{"zone": zone, "shipments": count, "revenue": round(total, 2)} for zone, count, total in found]


# -- dashboard: refuses to show a report it cannot refresh ----------------------------------------
def dashboard(settings: dict[str, Any], upstream: str, metric: Callable[[str, float], None], _: Path) -> Rows:
    answer = fetch(f"{upstream}/output", 5)
    metric("revenue_total", sum(row["revenue"] for row in answer["rows"]))
    return list(answer["rows"])


QUERY = "SELECT shipment_id, zone, ROUND(weight_kg * 1.05, 2) AS billable_kg FROM shipments"
SETTINGS: dict[str, dict[str, Any]] = {
    "carrier-feed": {"feed.enabled": True, "feed.allowed_roles": "shipment-reader,auditor", "feed.max_parallel_requests": 6,
                     "feed.weight_field": "weight_kg", "feed.missing_weight_share": 0.01, "labels.contact": "carrier team"},
    "shipment-ingest": {"client.parallel_requests": 4, "client.timeout_s": 5, "client.role": "shipment-reader", "log.retention_days": 14},
    "shipment-transform": {"sql.query": QUERY, "quality.max_missing_share": 0.1, "log.retention_days": 14},
    "charge-pricing": {"db.max_connections": 20, "db.connection_wait_s": 0.4, "db.statement_timeout_s": 2, "rates-db.index_new_rows": True, "worker.memory_limit_kb": 512, "release.version": "1.4.0",
                       "log.retention_days": 14},
    "revenue-warehouse": {"iam.role": "writer", "backup.window": "02:00", "labels.cost_center": "ops"},
    "ops-dashboard": {"refresh.theme": "dark", "labels.owner": "analytics"},
}
UPSTREAM = {"shipment-ingest": "carrier-feed", "shipment-transform": "shipment-ingest", "charge-pricing": "shipment-transform",
            "revenue-warehouse": "charge-pricing", "ops-dashboard": "revenue-warehouse"}
WORK: dict[str, Callable[..., Rows]] = {"shipment-ingest": ingest, "shipment-transform": transform, "charge-pricing": pricing,
                                        "revenue-warehouse": warehouse, "ops-dashboard": dashboard}


def coerce(old: Any, value: Any) -> Any:
    """Read a setting typed on the control page as the type the stage expects."""

    text = str(value).strip()
    if isinstance(old, bool):
        if text.lower() not in ("true", "false"):
            raise ValueError("enter true or false")
        return text.lower() == "true"
    if isinstance(old, (int, float)):
        found = float(text)
        if not 0 <= found <= 1e6 or statistics.fmean([found]) != found:
            raise ValueError("enter a number from 0 to 1000000")
        return int(found) if found.is_integer() else found
    if not text or len(text) > 500 or re.search(r"[\x00-\x08]", text):
        raise ValueError("enter 1 to 500 characters")
    return text
