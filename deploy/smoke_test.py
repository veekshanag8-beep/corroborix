"""Against a running stack: cause one real failure, then expect a case that names it."""

from __future__ import annotations

import json
import sys
import time
import urllib.request
from typing import Any

APP, CONTROL = "http://127.0.0.1:8000", "http://127.0.0.1:8200"


def call(url: str, body: dict[str, Any] | None = None) -> Any:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", "X-Requested-With": "platform-control"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read())


def wait(check: Any, seconds: int, what: str) -> Any:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if found := check():
            return found
        time.sleep(1)
    sys.exit(f"Timed out waiting for {what}.")


def main() -> None:
    assert b"<title>" in urllib.request.urlopen(APP, timeout=10).read(), "the dashboard is not served"
    wait(lambda: all(s["last_run"] == "SUCCESS" for s in call(CONTROL + "/state") if s["stage"] != "carrier-feed"),
         60, "a healthy platform")
    seen = {case["case_id"] for case in call(APP + "/review/cases")["cases"]}
    change = call(CONTROL + "/change", {"stage": "charge-pricing", "parameter": "db.max_connections", "value": "3"})
    case = wait(lambda: next((c for c in call(APP + "/review/cases")["cases"] if c["case_id"] not in seen), None), 60, "a case")
    package = call(f"{APP}/review/cases/{case['case_id']}")["package"]
    cause = package["findings"][0]["root_cause"]
    call(CONTROL + "/change", {"stage": "charge-pricing", "parameter": "db.max_connections", "value": "20"})
    print(cause)
    if change["change_id"] not in cause:
        sys.exit("The case does not name the change that caused the failure.")


if __name__ == "__main__":
    main()
