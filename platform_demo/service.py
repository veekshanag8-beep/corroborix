"""Run one stage as its own process:  python -m platform_demo.service shipment-ingest --port 8202

Every stage serves plain GET endpoints about itself: /health, /output, /metrics (for
Prometheus) and /evidence/*. Settings change only through POST /settings, which needs
the control token and always writes a change record.
"""

from __future__ import annotations

import argparse
import hmac
import os
import re
import secrets
import threading
import time
from collections import deque
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, nullcontext
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from .stages import CONTRACT, SETTINGS, UPSTREAM, WORK, Feed, HTTPStatus, StageError, Tracer, coerce, fetch


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class Change(BaseModel):
    parameter: str = Field(max_length=80)
    value: str = Field(max_length=500)
    summary: str = Field(default="", max_length=200)


class Stage:
    def __init__(self, name: str, upstream: str, data: Path, interval: float) -> None:
        self.name, self.upstream, self.data, self.interval = name, upstream.rstrip("/"), data, interval
        self.settings = dict(SETTINGS[name])
        self.feed = Feed()
        self.output: list[dict[str, Any]] | None = None
        self.logs: deque[dict[str, Any]] = deque(maxlen=400)
        self.runs: deque[dict[str, Any]] = deque(maxlen=60)
        self.changes: deque[dict[str, Any]] = deque(maxlen=60)
        self.spans: deque[dict[str, Any]] = deque(maxlen=1200)
        self.series: dict[str, deque[dict[str, Any]]] = {}
        self.stop = threading.Event()
        self.lock = threading.Lock()
        self.number = 0
        self.error = ""

    def log(self, level: str, message: str) -> None:
        self.logs.append({"timestamp": now(), "level": level, "service": self.name, "message": message})

    def metric(self, name: str, value: float) -> None:
        self.series.setdefault(name, deque(maxlen=120)).append({"timestamp": now(), "value": round(float(value), 4)})

    def run_once(self) -> None:
        self.number += 1
        started, clock = now(), time.perf_counter()
        error = ""
        try:
            with Tracer(self.name, self.spans.append).span(f"{self.name} run"):
                rows = WORK[self.name](dict(self.settings), self.upstream, self.metric, self.data)
            with self.lock:
                self.output = rows
            self.log("INFO", f"run {self.number} completed successfully rows={len(rows)}")
        except Exception as exc:  # whatever breaks, the run failed and the stage must say so
            error = str(exc) if isinstance(exc, StageError) else f"{type(exc).__name__}: {exc}"
            with self.lock:
                self.output = None  # never hand on stale data as if it were fresh
            self.log("ERROR", f"run {self.number} failed: {error}")
        self.error = error
        seconds = time.perf_counter() - clock
        self.metric("run_failed", 1 if error else 0)
        self.metric("run_duration_seconds", seconds)
        self.runs.append({"run_id": f"{self.name}-{self.number}", "job": self.name, "started_at": started, "ended_at": now(),
                          "status": "FAILED" if error else "SUCCESS", **({"error_message": error} if error else {})})

    def upstream_ready(self) -> bool:
        try:
            return bool(fetch(f"{self.upstream}/health", 2)["ready"])
        except StageError:
            return False

    def loop(self) -> None:
        # Starting up is not an incident: the first run waits until there is something to read.
        while not self.stop.is_set() and not self.upstream_ready():
            self.stop.wait(0.2)
        while not self.stop.is_set():
            self.run_once()
            self.stop.wait(self.interval)

    def change(self, body: Change) -> dict[str, Any]:
        if body.parameter not in self.settings:
            raise HTTPException(404, "This stage has no such setting.")
        old = self.settings[body.parameter]
        try:
            new = coerce(old, body.value)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None
        if new == old:
            raise HTTPException(422, "The setting already has this value.")
        kind = {"release": "deployment", "sql": "sql", "iam": "iam"}.get(body.parameter.split(".")[0], "config")
        owner = "rates-db" if body.parameter.startswith("rates-db.") else self.name
        record = {"change_id": f"CHG-{secrets.token_hex(4)}", "component": owner, "timestamp": now(), "change_type": kind,
                  "parameter": body.parameter, "old_value": old, "new_value": new,
                  "summary": body.summary.strip() or f"Set {body.parameter}"}
        self.changes.append(record)
        self.settings[body.parameter] = new
        self.log("INFO", f"configuration reloaded: {body.parameter}")
        return record


def create_app(stage: Stage, token: str) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        worker = threading.Thread(target=stage.loop, daemon=True) if stage.name in WORK else None
        if worker:
            worker.start()
        yield
        stage.stop.set()

    app = FastAPI(title=stage.name, lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/health")
    def health() -> dict[str, Any]:
        """The process is up. Whether its work succeeds is a separate question."""
        return {"service": stage.name, "status": "up", "ready": stage.name not in WORK or stage.output is not None, "last_run": stage.runs[-1]["status"] if stage.runs else None, "error": stage.error}

    def serving(name: str, traceparent: str) -> Any:
        """Continue the caller's trace. A request without one is not part of the pipeline."""
        found = re.fullmatch(r"00-([0-9a-f]{32})-([0-9a-f]{16})-[0-9a-f]{2}", traceparent)
        return Tracer(stage.name, stage.spans.append, *found.groups()).span(name) if found else nullcontext()

    @app.get("/data")
    def data(role: str = "", page: int = 0, traceparent: str = Header(default="")) -> dict[str, Any]:
        if stage.name != "carrier-feed":
            raise HTTPException(404, "not found")
        try:
            with serving("GET /data", traceparent):
                return stage.feed.page(stage.settings, role, page)
        except HTTPStatus as exc:
            stage.log("WARN", f"request refused with HTTP {exc.status}: {exc.detail}")
            raise HTTPException(exc.status, exc.detail) from None

    @app.get("/output")
    def output(traceparent: str = Header(default="")) -> dict[str, Any]:
        with serving("GET /output", traceparent), stage.lock:
            if stage.output is None:
                raise HTTPException(503, f"{stage.name} has no current output, its last run did not finish")
            return {"rows": stage.output}

    @app.get("/metrics", response_class=PlainTextResponse)
    def metrics() -> str:
        return "".join(f"# TYPE platform_{name} gauge\nplatform_{name}{{component=\"{stage.name}\"}} {list(points)[-1]['value']}\n"
                       for name, points in sorted(stage.series.items()))

    @app.get("/evidence/logs")
    def logs() -> dict[str, Any]:
        return {"logs": list(stage.logs)}

    @app.get("/evidence/traces")
    def traces() -> dict[str, Any]:
        return {"spans": list(stage.spans)}

    @app.get("/evidence/runs")
    def runs() -> dict[str, Any]:
        return {"runs": list(stage.runs)}

    @app.get("/evidence/changes")
    def changes() -> dict[str, Any]:
        return {"changes": list(stage.changes)}

    @app.get("/evidence/metrics")
    def history() -> dict[str, Any]:
        return {"series": [{"name": name, "component": stage.name, "samples": list(points)} for name, points in sorted(stage.series.items())]}

    @app.get("/evidence/config")
    def config() -> dict[str, Any]:
        return {"component": stage.name, "timestamp": now(), "settings": dict(stage.settings)}

    @app.get("/evidence/dependencies")
    def dependencies() -> dict[str, Any]:
        source = UPSTREAM.get(stage.name)
        return {"edges": [{"from": source, "to": stage.name}] if source else []}

    if stage.name == "shipment-transform":
        @app.get("/evidence/schema")
        def schema() -> dict[str, Any]:
            return {"component": stage.name, "expected": CONTRACT}

    @app.post("/settings")
    def settings(body: Change, x_control_token: str = Header(default="")) -> dict[str, Any]:
        if not hmac.compare_digest(x_control_token.encode(), token.encode()):
            raise HTTPException(403, "The control token is wrong.")
        return stage.change(body)

    return app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", choices=sorted(SETTINGS))
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--upstream", default="", help="base URL of the stage before this one")
    parser.add_argument("--data", type=Path, default=Path(".run/platform"))
    parser.add_argument("--interval", type=float, default=2.0)
    args = parser.parse_args()
    args.data.mkdir(parents=True, exist_ok=True)
    stage = Stage(args.name, args.upstream, args.data, args.interval)
    uvicorn.run(create_app(stage, os.environ.get("PLATFORM_CONTROL_TOKEN", "local-demo")), host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
