"""Start everything without Docker, on Windows, macOS or Linux:  python start.py

Uses backend/.venv, creating it on the first run. Press Ctrl+C to stop.

    python start.py --demo    also causes one real slowdown and shows how it is handled, up to the
                              approval gate. Add --exit to stop afterwards instead of staying open.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
import venv
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
BACKEND, FRONTEND = ROOT / "backend", ROOT / "frontend"
PYTHON = BACKEND / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
STAGES = ["carrier-feed", "shipment-ingest", "shipment-transform", "charge-pricing", "revenue-warehouse", "ops-dashboard"]
CONTROL, FIRST, APP = 8200, 8201, 8000


def prepare() -> None:
    if not PYTHON.exists():
        if sys.version_info < (3, 11):
            sys.exit("Python 3.11 or newer is needed.")
        print("Installing the backend (first run only)...")
        venv.create(BACKEND / ".venv", with_pip=True)
        subprocess.run([PYTHON, "-m", "pip", "install", "-q", "-e", str(BACKEND)], check=True)
    if not (FRONTEND / "dist" / "index.html").exists():
        npm = shutil.which("npm")
        if npm is None:
            print("Node.js was not found, so the dashboard is skipped. The API and command line still work.")
            return
        print("Building the dashboard (first run only)...")
        if not (FRONTEND / "node_modules").exists():
            subprocess.run([npm, "ci"], cwd=FRONTEND, check=True)
        subprocess.run([npm, "run", "build"], cwd=FRONTEND, check=True, env={**os.environ, "VITE_DATA_MODE": "api", "VITE_API_BASE_URL": ""})


def busy(port: int) -> bool:
    with socket.socket() as probe:
        probe.settimeout(0.3)
        return probe.connect_ex(("127.0.0.1", port)) == 0


def wait(url: str, seconds: float = 40) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        try:
            with urllib.request.urlopen(url, timeout=2):
                return True
        except OSError:
            time.sleep(0.3)
    return False


def call(url: str, body: dict[str, Any] | None = None) -> Any:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", "X-Requested-With": "platform-control"})
    with urllib.request.urlopen(request, timeout=20) as answer:
        return json.loads(answer.read())


def demo() -> bool:
    """One gradual fault, from the change to the approval gate. Everything printed comes from the running system."""

    app, control = f"http://127.0.0.1:{APP}", f"http://127.0.0.1:{CONTROL}"

    def say(text: str) -> None:
        print(f"[{datetime.now():%H:%M:%S}] {text}", flush=True)

    say("Learning what normal looks like (about 30 seconds)...")
    time.sleep(30)
    if any(state["last_run"] != "SUCCESS" for state in call(control + "/state") if state["stage"] != STAGES[0]):  # the first only answers
        say("A service is not healthy yet, so the demo was not started.")
        return False
    decoy = call(control + "/change", {"stage": "charge-pricing", "parameter": "log.retention_days", "value": "30"})
    say(f"Changed by us: {decoy['change_id']}, logs are kept longer. This is harmless, and there to mislead.")
    change = call(control + "/change", {"stage": "charge-pricing", "parameter": "rates-db.index_new_rows", "value": "false"})
    broken = time.time()
    say(f"Changed by us: {change['change_id']}, new rates are no longer indexed. "
        "Each lookup now gets a little slower (the delay is simulated). Corroborix is not told.")
    case = None
    while case is None and time.time() - broken < 120:
        time.sleep(1)
        case = next(iter(call(app + "/review/cases")["cases"]), None)
    if case is None:
        say("No case was opened within two minutes.")
        return False
    failed = [state["stage"] for state in call(control + "/state") if state["last_run"] != "SUCCESS" and state["stage"] != STAGES[0]]
    say(f"Corroborix opened a case {time.time() - broken:.0f} s after the change. "
        + (f"Failing by now: {', '.join(failed)}." if failed else "No run has failed: it is slow, not broken.") + "\n")
    package = call(f"{app}/review/cases/{case['case_id']}")["package"]
    for number, stage in enumerate(package["workflow"], 1):
        print(f"  {number}. {stage['stage']:<28} {stage['did']}")
    run = package["investigation"]
    print(f"\n  The investigation, one read at a time ({run['tool_calls']} tool calls, {run['requests_sent']} GET requests, no other access)")
    for step in run["steps"]:
        print(f"    {step['id']} {step['question']}\n        {step['tool']}  {step['source']}: {step['effect']}")
        if step["changed"]:
            print(f"        now: {step['after']}")
    print(f"    Stopped: {run['stopped_because']}\n")
    for item in [item for item in package["anomalies"] if item["harmful"] and item["incident"]][:3]:
        print(f"  Abnormal   {item['component']}: {item['signal']} is {item['observed']}, normally {item['baseline']}, limit {item['threshold']}")
    if path := package["traces"]["critical_path"]:
        print("  Trace      " + " > ".join(f"{step.get('calls') or step['service']} ({step['duration_ms']} ms)" for step in path))
    if not package["findings"]:
        print(f"\n  {package['summary']}")
        return False
    finding = package["findings"][0]
    print("\n  Explanations compared")
    for row in finding["hypotheses"][:5]:
        print(f"    {row['id']} {row['status']:<11} {row['statement']}\n       {row['reason']}")
    advice, sure = finding["recommendation"], package["detection_confidence"]
    print(f"\n  Sure that something is wrong: {sure['grade']} ({sure['score']}). Sure of the cause: {finding['confidence']['grade']} ({finding['confidence']['score']}).")
    print(f"  Evidence   {finding['verification']['result']}, {len(package['evidence'])} cited records")
    plan = finding["plan_validation"]
    print(f"  Plan check {plan['result']}, {sum(row['result'] == 'PASS' for row in plan['checks'])} of {len(plan['checks'])} checks by the validation agent")
    print(f"  Advice     {advice['action']['summary'] if advice['action'] else advice['reason']}")
    print(f"  Risk       {advice['risk']['level']}")
    if advice["validation"]:
        first = advice["validation"]["after"][0]
        print(f"  Check      {first['measure']}: now {first['now']}, passes if {first['pass_if']}")
        print(f"  Roll back  {advice['rollback']['steps'][0]}")
    print(f"\n  {package['package_id']}  SHA-256 {package['package_sha256']}")
    print(f"\n  STOPPED AT THE APPROVAL GATE. Nothing was changed. Decide here:\n  {app}/cases/{package['case_id']}")
    print(f"  The fault is still active. End it on the platform control page: {control}\n", flush=True)
    return change["change_id"] in finding["root_cause"] and decoy["change_id"] not in finding["root_cause"]


def main() -> int:
    parser = argparse.ArgumentParser(description="Start Corroborix and the sample platform.")
    parser.add_argument("--demo", action="store_true", help="cause one real slowdown and show how it is handled")
    parser.add_argument("--exit", action="store_true", help="with --demo: stop afterwards. Exit code 0 only if the cause was named.")
    args = parser.parse_args()
    prepare()
    ports = [APP, CONTROL, *range(FIRST, FIRST + len(STAGES))]
    if taken := [port for port in ports if busy(port)]:
        print(f"Already in use: port {', '.join(map(str, taken))}. Stop that program first.")
        return 1
    data = ROOT / ".run" / "platform"
    data.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "PYTHONPATH": str(ROOT), "CORROBORIX_LIVE_SOURCES": str(BACKEND / "examples" / "platform.yaml"),
           "CORROBORIX_STATIC_DIR": str(FRONTEND / "dist"), "PYTHONUTF8": "1"}
    if args.demo:  # its own case folder, so earlier cases stay as they are
        env["CORROBORIX_CASES_DIR"] = str(ROOT / ".run" / f"demo-{datetime.now():%Y%m%d-%H%M%S}")
    running: list[subprocess.Popen[bytes]] = []
    try:
        for index, name in enumerate(STAGES):
            command = [str(PYTHON), "-m", "platform_demo.service", name, "--port", str(FIRST + index), "--data", str(data)]
            if index:
                command += ["--upstream", f"http://127.0.0.1:{FIRST + index - 1}"]
            running.append(subprocess.Popen(command, cwd=ROOT, env=env))
        control = [str(PYTHON), "-m", "platform_demo.control", "--port", str(CONTROL)]
        for index, name in enumerate(STAGES):
            control += ["--stage", f"{name}=http://127.0.0.1:{FIRST + index}"]
        running.append(subprocess.Popen(control, cwd=ROOT, env=env))
        running.append(subprocess.Popen([str(PYTHON), "-m", "uvicorn", "corroborix.api.app:app", "--host", "127.0.0.1", "--port", str(APP),
                                         "--log-level", "warning"], cwd=BACKEND, env=env))
        if not wait(f"http://127.0.0.1:{APP}/health") or not wait(f"http://127.0.0.1:{CONTROL}/health"):
            print("A service did not start. See the messages above.")
            return 1
        print(f"\nCorroborix        http://127.0.0.1:{APP}\nPlatform control  http://127.0.0.1:{CONTROL}\n\nPress Ctrl+C to stop.\n", flush=True)
        if args.demo:
            worked = demo()
            if args.exit:
                return 0 if worked else 1
        while all(process.poll() is None for process in running):
            time.sleep(1)
        print("A service stopped unexpectedly.")
        return 1
    except KeyboardInterrupt:
        return 0
    finally:
        for process in running:
            process.terminate()


if __name__ == "__main__":
    raise SystemExit(main())
