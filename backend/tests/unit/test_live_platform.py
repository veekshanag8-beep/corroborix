"""The demo platform really fails, and Corroborix finds out why by reading only."""

from __future__ import annotations

import json
import socket
import sys
import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
import uvicorn
from fastapi import Request
from fastapi.testclient import TestClient

from corroborix.casework import CaseService
from corroborix.intake.live import LiveSources, capture
from corroborix.live.monitor import LiveMonitor, NothingFailing

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from platform_demo import control, service, stages  # noqa: E402

NAMES = list(stages.SETTINGS)
PATHS = {kind: f"/evidence/{kind}" for kind in ("logs", "runs", "changes", "metrics", "config", "traces", "dependencies")}


@dataclass
class Platform:
    stage: dict[str, service.Stage] = field(default_factory=dict)
    url: dict[str, str] = field(default_factory=dict)
    servers: list[uvicorn.Server] = field(default_factory=list)
    requests: list[tuple[str, str]] = field(default_factory=list)

    def change(self, name: str, parameter: str, value: str) -> str:
        return str(self.stage[name].change(service.Change(parameter=parameter, value=value))["change_id"])


def _until(check: Callable[[], Any], seconds: float = 40) -> Any:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if found := check():
            return found
        time.sleep(0.1)
    raise AssertionError("it did not happen in time")


@pytest.fixture
def platform(tmp_path: Path) -> Iterator[Platform]:
    found = Platform()
    upstream = ""
    for name in NAMES:
        stage = service.Stage(name, upstream, tmp_path, interval=0.4)
        app = service.create_app(stage, "secret")

        @app.middleware("http")
        async def record(request: Request, call_next: Any) -> Any:
            found.requests.append((request.method, request.url.path))
            return await call_next(request)

        listener = socket.create_server(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
        threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True).start()
        upstream = f"http://127.0.0.1:{listener.getsockname()[1]}"
        found.stage[name], found.url[name] = stage, upstream
        found.servers.append(server)
    # A few good runs everywhere, so there is a "before".
    _until(lambda: all(len(s.runs) > 3 and s.runs[-1]["status"] == "SUCCESS" for n, s in found.stage.items() if n in stages.WORK))
    yield found
    for server in found.servers:
        server.should_exit = True


def _monitor(platform: Platform, tmp_path: Path, *, slowdowns: bool = False) -> LiveMonitor:
    """These services share a test machine that may be busy and so really slow. Only the slowdown tests listen for that."""

    return LiveMonitor(LiveSources("demo", platform.url, PATHS, slow_readings_to_open=3 if slowdowns else 10_000),
                       CaseService(tmp_path / "cases"))


def _slowdown_of(monitor: LiveMonitor, component: str) -> dict[str, Any]:
    others = []

    def found() -> dict[str, Any] | None:
        package = monitor.check()
        if package and package["findings"] and package["findings"][0]["component"] == component:
            return package
        if package:
            others.append(package["summary"])
        return None
    try:
        return dict(_until(found))
    except AssertionError as exc:
        raise AssertionError(f"{exc}: {others} {monitor.state}") from None


NOT_FAILING = ("Harmless change", "Slow it down, nothing fails", "Stop indexing: slower every run")
FAULTS = [item for item in control.IDEAS if item[0] not in NOT_FAILING]


@pytest.mark.parametrize(("title", "name", "parameter", "value"), FAULTS, ids=[item[0] for item in FAULTS])
def test_each_real_failure_is_traced_to_the_change_that_caused_it(
        platform: Platform, tmp_path: Path, title: str, name: str, parameter: str, value: str) -> None:
    monitor = _monitor(platform, tmp_path)
    assert monitor.check() is None  # healthy: no case
    decoy = platform.change("charge-pricing", "log.retention_days", "30")
    guilty = platform.change(name, parameter, value)
    package = _until(monitor.check)
    finding = package["findings"][0]
    assert package["input"]["mode"] == "LIVE" and package["verdict"] == "CONFIRMED_INCIDENT"
    steps = "\n".join(f"{s['source']}: {s['question']} {s['effect']}" for s in package["investigation"]["steps"])
    assert finding["root_cause_status"] == "IDENTIFIED", f"{finding['root_cause']}\n{steps}\n{finding['ruled_out']}"
    assert guilty in finding["root_cause"] and decoy not in finding["root_cause"]
    assert finding["recommendation"]["executed"] is False


def test_a_harmless_change_opens_no_case(platform: Platform, tmp_path: Path) -> None:
    monitor = _monitor(platform, tmp_path)
    platform.change("charge-pricing", "log.retention_days", "30")
    done = len(platform.stage["ops-dashboard"].runs) + 3
    _until(lambda: len(platform.stage["ops-dashboard"].runs) >= done)
    assert monitor.check() is None


def _enough_history(platform: Platform) -> None:
    _until(lambda: all(len(s.runs) >= 9 for n, s in platform.stage.items() if n in stages.WORK))


def test_a_slowdown_is_found_while_every_run_still_succeeds(platform: Platform, tmp_path: Path) -> None:
    monitor = _monitor(platform, tmp_path, slowdowns=True)
    _enough_history(platform)
    decoy = platform.change("charge-pricing", "log.retention_days", "30")
    guilty = platform.change("charge-pricing", "db.max_connections", "10")
    package = _slowdown_of(monitor, "charge-pricing")
    assert not any(run["status"] == "FAILED" for stage in platform.stage.values() for run in stage.runs)
    finding = package["findings"][0]
    assert finding["component"] == "charge-pricing" and finding["root_cause_status"] == "IDENTIFIED", finding["root_cause"]
    assert guilty in finding["root_cause"] and decoy not in finding["root_cause"]
    platform.change("charge-pricing", "db.max_connections", "20")
    _until(lambda: monitor.check() is None and monitor.state["open_case"] is None)


def test_a_database_that_slows_down_is_found_before_anything_fails(platform: Platform, tmp_path: Path) -> None:
    monitor = _monitor(platform, tmp_path, slowdowns=True)
    _enough_history(platform)
    decoy = platform.change("charge-pricing", "log.retention_days", "30")
    guilty = platform.change("charge-pricing", "rates-db.index_new_rows", "false")
    package = _slowdown_of(monitor, "rates-db")
    assert not any(run["status"] == "FAILED" for stage in platform.stage.values() for run in stage.runs)
    finding = package["findings"][0]
    steps = "\n".join(f"{s['source']}: {s['question']} {s['effect']}" for s in package["investigation"]["steps"])
    assert finding["component"] == "rates-db" and finding["root_cause_status"] == "IDENTIFIED", f"{finding['root_cause']}\n{steps}\n{finding['ruled_out']}"
    assert guilty in finding["root_cause"] and decoy not in finding["root_cause"]
    assert "charge-pricing" in {item["component"] for item in finding["recommendation"]["impact"]["failing_downstream"]}


def test_a_slowdown_no_pattern_covers_is_suspected_not_claimed(platform: Platform, tmp_path: Path) -> None:
    monitor = _monitor(platform, tmp_path, slowdowns=True)
    _enough_history(platform)
    guilty = platform.change("shipment-ingest", "client.parallel_requests", "1")
    finding = _slowdown_of(monitor, "shipment-ingest")["findings"][0]
    assert finding["component"] == "shipment-ingest" and finding["root_cause_status"] == "SUSPECTED", f"{finding['root_cause']}\n{finding['ruled_out']}"
    assert guilty in finding["root_cause"] and finding["recommendation"]["kind"] == "READ_ONLY_CHECKS"


def test_corroborix_only_ever_sends_get(platform: Platform, tmp_path: Path) -> None:
    monitor = _monitor(platform, tmp_path)
    with pytest.raises(NothingFailing):
        monitor.investigate_now()
    platform.requests.clear()
    platform.change("revenue-warehouse", "iam.role", "reader")
    assert _until(monitor.check)["verdict"] == "CONFIRMED_INCIDENT"
    assert {method for method, _ in platform.requests} == {"GET"}
    assert {path for _, path in platform.requests if path.startswith("/evidence")} == set(PATHS.values())


def test_one_incident_opens_one_case_until_it_recovers(platform: Platform, tmp_path: Path) -> None:
    monitor = _monitor(platform, tmp_path)
    platform.change("revenue-warehouse", "iam.role", "reader")
    first = _until(monitor.check)
    assert monitor.check() is None
    assert monitor.state["open_case"] == first["case_id"]
    platform.change("revenue-warehouse", "iam.role", "writer")
    _until(lambda: monitor.check() is None and monitor.state["open_case"] is None)


def test_a_service_that_does_not_answer_is_recorded(platform: Platform, tmp_path: Path) -> None:
    sources = LiveSources("demo", {**platform.url, "ops-dashboard": "http://127.0.0.1:1"}, PATHS)
    folder = capture(sources, tmp_path / "capture", silent=["ops-dashboard"])
    log = json.loads((folder / ".provenance.json").read_text(encoding="utf-8"))
    assert {item["status"] for item in log if item["service"] == "ops-dashboard"} == {"unavailable"}
    assert all(len(item["raw_sha256"]) == 64 for item in log if item["status"] == "read")
    down = json.loads((folder / "monitor" / "dependencies.json").read_text(encoding="utf-8"))["dependencies"]
    assert [item["name"] for item in down] == ["ops-dashboard"]


def test_secrets_are_masked_before_a_capture_is_saved(platform: Platform, tmp_path: Path) -> None:
    platform.stage["charge-pricing"].log("ERROR", "login failed for ops@example.com password=hunter2secret")
    folder = capture(LiveSources("demo", platform.url, PATHS), tmp_path / "capture")
    text = (folder / "charge-pricing" / "logs.json").read_text(encoding="utf-8")
    assert "login failed" in text and "hunter2secret" not in text and "ops@example.com" not in text


def test_settings_need_the_control_token(platform: Platform) -> None:
    client = TestClient(service.create_app(platform.stage["charge-pricing"], "secret"))
    body = {"parameter": "db.max_connections", "value": "3"}
    assert client.post("/settings", json=body).status_code == 403
    assert client.post("/settings", json={**body, "parameter": "nope"}, headers={"X-Control-Token": "secret"}).status_code == 404
    assert platform.stage["charge-pricing"].settings["db.max_connections"] == 20


def test_the_control_page_refuses_requests_from_other_sites(platform: Platform) -> None:
    client = TestClient(control.create_app(platform.url, "secret"))
    body = {"stage": "charge-pricing", "parameter": "log.retention_days", "value": "9"}
    assert client.post("/change", json=body).status_code == 403
    changed = client.post("/change", json=body, headers={"X-Requested-With": "platform-control"})
    assert changed.json()["new_value"] == 9
    assert [item["stage"] for item in client.get("/state").json()] == NAMES


def test_reach_covers_every_service_downstream(platform: Platform, tmp_path: Path) -> None:
    monitor = _monitor(platform, tmp_path)
    platform.change("carrier-feed", "feed.enabled", "false")
    finding = _until(monitor.check)["findings"][0]
    impact = finding["recommendation"]["impact"]
    reached = {item["component"] for key in ("failing_downstream", "at_risk_downstream") for item in impact[key]}
    assert reached == set(NAMES[NAMES.index(finding["component"]) + 1:])


def test_a_fault_that_was_repaired_is_not_blamed_for_the_next_one(platform: Platform, tmp_path: Path) -> None:
    monitor = _monitor(platform, tmp_path)
    first = platform.change("carrier-feed", "feed.enabled", "false")
    assert first in _until(monitor.check)["findings"][0]["root_cause"]
    platform.change("carrier-feed", "feed.enabled", "true")
    _until(lambda: monitor.check() is None and monitor.state["open_case"] is None)
    second = platform.change("revenue-warehouse", "iam.role", "reader")
    cause = _until(monitor.check)["findings"][0]["root_cause"]
    assert second in cause and first not in cause
