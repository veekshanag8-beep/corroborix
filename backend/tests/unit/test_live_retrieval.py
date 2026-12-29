"""The investigation of a live system asks for one thing at a time, and what it asks next depends on what came back.

The witness is the server: it writes down every request itself, and nothing here trusts what the program says about its own calls.
"""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

from corroborix.casework import CASE_READS, CaseService
from corroborix.intake.live import LiveSources, prepare
from corroborix.live.monitor import LiveMonitor
from corroborix.schemas.package import check

KINDS = ("logs", "runs", "changes", "metrics", "config", "traces", "dependencies")
FLOW = ("feed", "pricing", "store", "board")  # each one feeds the next


def at(minute: int, second: int = 0) -> str:
    return f"2026-11-02T08:{minute:02d}:{second:02d}Z"


def world(guilty: str) -> dict[str, dict[str, Any]]:
    """The same alert on ``board`` every time. Only where the failure starts is different."""

    error = 'column "tariff" does not exist'
    broken = FLOW[FLOW.index(guilty):]
    answers: dict[str, dict[str, Any]] = {}
    for index, name in enumerate(FLOW):
        failing = name in broken
        text = error if name == guilty else f"upstream {FLOW[index - 1]} did not deliver"
        answers[name] = {
            "runs": {"runs": [{"run_id": f"{name}-{m}", "component": name, "started_at": at(m), "ended_at": at(m, 5), "status": "FAILED" if failing and m >= 30 else "SUCCESS",
                               **({"error": text} if failing and m >= 30 else {})} for m in range(10, 40, 2)]},
            "logs": {"logs": [{"timestamp": at(m, 4 + index), "level": "ERROR" if failing and m >= 30 else "INFO", "service": name, "message": text if failing and m >= 30 else "run finished"} for m in range(10, 40, 2)]},
            "changes": {"changes": [{"change_id": "CHG-7", "component": name, "timestamp": at(29), "summary": "Drop column tariff", "parameter": "schema.tariff", "old_value": "present", "new_value": "dropped"}] if name == guilty else []},
            "metrics": {"series": []}, "config": {"config": []}, "traces": {"spans": []},
            "dependencies": {"dependencies": [{"from": FLOW[index - 1], "to": name}] if index else []}}
    return answers


class Server:
    def __init__(self) -> None:
        self.answers: dict[str, dict[str, Any]] = {}
        self.seen: list[tuple[str, str]] = []
        self.down: set[str] = set()
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def _any(self) -> None:
                outer.seen.append((self.command, self.path))
                _, service, kind = self.path.split("/")
                body = json.dumps(outer.answers[service][kind]).encode() if service not in outer.down else b"{}"
                self.send_response(503 if service in outer.down else 200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = _any

            def log_message(self, *args: Any) -> None:
                return

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def sources(self) -> LiveSources:
        base = f"http://127.0.0.1:{self.http.server_address[1]}"
        return LiveSources("shop", {name: f"{base}/{name}" for name in FLOW}, {kind: f"/{kind}" for kind in KINDS})


@pytest.fixture
def server() -> Iterator[Server]:
    found = Server()
    yield found
    found.http.shutdown()
    found.http.server_close()


def investigate(server: Server, root: Path, guilty: str) -> tuple[CaseService, dict[str, Any]]:
    server.answers, server.seen = world(guilty), []
    cases = CaseService(root / "work")
    LiveMonitor(server.sources(), cases)
    folder = prepare(server.sources(), root / "capture", signal={"name": "consecutive_run_failures", "component": "board", "timestamp": at(39), "severity": "high", "message": "board: 5 consecutive failed runs"})
    assert not server.seen  # up to here nothing was asked
    package = cases.investigate_capture(folder)
    check(package)
    return cases, package


def asked(package: dict[str, Any]) -> list[tuple[str, str]]:
    """What the trace says was requested, in order."""

    return [("GET", "/" + step["source"].removesuffix(".json")) for step in package["investigation"]["steps"] for _ in range(step["provenance"]["requests"])]


def test_every_request_is_a_step_and_every_live_step_is_a_request(server: Server, tmp_path: Path) -> None:
    _, package = investigate(server, tmp_path, "pricing")
    run = package["investigation"]
    assert server.seen == asked(package) and len(server.seen) == run["requests_sent"]
    assert [step["source"] for step in run["steps"] if not step["provenance"]["requests"]] == ["alert.json"]  # what the monitor itself saw is a local file
    assert run["reads_used"] == run["tool_calls"] == len(run["steps"]) == sum(row["tool_call"] for row in run["actions"]) <= 20
    assert len(server.seen) < len(FLOW) * len(KINDS)  # it did not simply take everything
    never = {item["source_id"] for item in package["sources"] if item["status"] == "unread"}
    assert never and all(not item["sha256"] and not item["size_bytes"] for item in package["sources"] if item["source_id"] in never)
    assert not any((tmp_path / "capture" / name).exists() for name in never)


def test_the_loop_examines_an_answer_before_it_chooses_the_next_tool(server: Server, tmp_path: Path) -> None:
    _, package = investigate(server, tmp_path, "pricing")
    run = package["investigation"]
    live = [step for step in run["steps"] if step["provenance"]["requests"]]
    order = [(row["action"], row["step"]) for row in run["actions"]]
    for one, two in zip(live, live[1:], strict=False):
        assert order.index(("READ_SOURCE", one["id"])) < order.index(("UPDATE_HYPOTHESES", one["id"])) < order.index(("CHOOSE_SOURCE", two["id"])) < order.index(("READ_SOURCE", two["id"]))
    useful = [step for step in live if step["records"] and step["changed"]]
    assert len(useful) >= 2 and len({step["tool"] for step in useful}) >= 2  # two rounds, with different tools, that both changed what is believed
    assert any(step["hypothesis_changes"] for step in useful[1:])
    finding = package["findings"][0]
    assert finding["component"] == "pricing" and finding["root_cause_status"] == "IDENTIFIED" and "CHG-7" in finding["root_cause"] and finding["confidence"]["grade"] != "HIGH"
    cited = {item for link in finding["causal_chain"] for item in link["evidence"]}
    fetched = {step["source"] for step in run["steps"]}
    assert "pricing/changes.json" in {item.split("#")[0] for item in cited} <= fetched  # the diagnosis rests on what was asked for


def test_another_answer_leads_to_another_question(server: Server, tmp_path: Path) -> None:
    paths = {}
    for guilty in ("board", "store", "pricing", "feed"):
        _, package = investigate(server, tmp_path / guilty, guilty)
        paths[guilty] = [path for _, path in server.seen]
        assert package["findings"][0]["component"] == guilty and "CHG-7" in package["findings"][0]["root_cause"]
        assert f"/{guilty}/changes" in paths[guilty]
    firsts = {path[0] for path in paths.values()}
    assert len(firsts) == 1  # the alert is the same, so the first request is too
    assert paths["board"][1] != paths["pricing"][1]  # the first answer differs, and with it the second request
    assert len({tuple(path) for path in paths.values()}) == 4


def test_a_service_that_does_not_answer_is_said_and_not_asked_again(server: Server, tmp_path: Path) -> None:
    server.down = {"pricing"}
    _, package = investigate(server, tmp_path, "pricing")
    steps = [step for step in package["investigation"]["steps"] if step["source"].startswith("pricing/")]
    assert steps and all(step["outcome"] == "UNUSABLE" for step in steps)
    assert len([path for _, path in server.seen if path.startswith("/pricing/")]) == 2 == sum(step["provenance"]["requests"] for step in steps)  # one, and one more try
    assert server.seen == asked(package)
    assert not any(item["root_cause_status"] == "IDENTIFIED" for item in package["findings"])  # silence proves nothing


def test_a_sent_back_case_goes_on_from_what_it_knows(server: Server, tmp_path: Path) -> None:
    cases, first = investigate(server, tmp_path, "pricing")
    cases.accounts.add("asha", "Asha Rao", "approver", "Correct-Horse-9-battery")
    server.seen = []
    outcome = cases.decide(first["case_id"], 1, decision="SENT_BACK", username="asha", reason="Do the metrics of store agree?", package_sha256=first["package_sha256"])
    second = outcome["next_package"]
    check(second)
    run = second["investigation"]
    before = {step["source"] for step in first["investigation"]["steps"] if step["outcome"] == "READ"}
    assert set(run["evidence_kept"]) == before and server.seen == asked(second)
    assert not before & {step["source"] for step in run["steps"]}  # nothing is asked twice
    assert run["steps"][0]["question"] == "Do the metrics of store agree?" and run["steps"][0]["source"] == "store/metrics.json"
    assert run["reads_in_total"] == first["investigation"]["reads_used"] + run["reads_used"] <= CASE_READS
    assert second["findings"][0]["root_cause_status"] == "IDENTIFIED"  # what was known is still known


def test_evidence_that_the_reviewer_withdraws_is_not_kept(server: Server, tmp_path: Path) -> None:
    cases, first = investigate(server, tmp_path, "pricing")
    cases.accounts.add("asha", "Asha Rao", "approver", "Correct-Horse-9-battery")
    second = cases.decide(first["case_id"], 1, decision="SENT_BACK", username="asha", reason="Do not trust that log", package_sha256=first["package_sha256"], withdraw=["pricing/changes.json"])["next_package"]
    assert "pricing/changes.json" not in {*second["investigation"]["evidence_kept"], *(step["source"] for step in second["investigation"]["steps"])}
    assert second["findings"][0]["root_cause_status"] != "IDENTIFIED"


def test_the_endpoints_of_one_service_are_one_witness(server: Server, tmp_path: Path) -> None:
    _, package = investigate(server, tmp_path, "pricing")
    assert {item["emitter"] for item in package["sources"] if item["source_id"].startswith("pricing/")} == {"pricing"}
    own = [step["provenance"]["origins"] for step in package["investigation"]["steps"] if step["source"].startswith("pricing/") and step["provenance"]["origins"]]
    assert len(own) > 1 and all(origins == ["pricing"] for origins in own)


def test_only_get_is_ever_sent(server: Server, tmp_path: Path) -> None:
    for guilty in FLOW:
        investigate(server, tmp_path / guilty, guilty)
        assert {method for method, _ in server.seen} == {"GET"}
