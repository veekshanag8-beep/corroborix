"""Start everything without Docker, on Windows, macOS or Linux:  python start.py

Uses backend/.venv, creating it on the first run. Press Ctrl+C to stop.
"""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
import venv
from pathlib import Path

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


def main() -> int:
    prepare()
    ports = [APP, CONTROL, *range(FIRST, FIRST + len(STAGES))]
    if taken := [port for port in ports if busy(port)]:
        print(f"Already in use: port {', '.join(map(str, taken))}. Stop that program first.")
        return 1
    data = ROOT / ".run" / "platform"
    data.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "PYTHONPATH": str(ROOT), "CORROBORIX_LIVE_SOURCES": str(BACKEND / "examples" / "platform.yaml"),
           "CORROBORIX_STATIC_DIR": str(FRONTEND / "dist")}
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
        print(f"\nCorroborix        http://127.0.0.1:{APP}\nPlatform control  http://127.0.0.1:{CONTROL}\n\nPress Ctrl+C to stop.", flush=True)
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
