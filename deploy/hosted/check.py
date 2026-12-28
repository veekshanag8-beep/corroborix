"""Check a running hosted demo:  python deploy/hosted/check.py https://corroborix.onrender.com"""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")


def get(path: str) -> bytes:
    with urllib.request.urlopen(BASE + path, timeout=60) as response:
        return response.read()


def main() -> None:
    began = time.monotonic()
    while True:
        try:
            get("/health")
            break
        except OSError:
            if time.monotonic() - began > 180:
                sys.exit("The demo did not start within three minutes.")
            time.sleep(1)
    print(f"answered after {time.monotonic() - began:.0f} s")
    assert b"<title>" in get("/"), "the dashboard is not served"
    listed = json.loads(get("/review/cases"))
    assert len(listed["cases"]) >= 6, "the prepared cases are missing"
    assert listed["token_required"], "anyone could upload"
    slow = next(c for c in listed["cases"] if c["case_id"].startswith("live-slowdown"))
    package = json.loads(get(f"/review/cases/{slow['case_id']}"))["package"]
    assert "index_new_rows" in package["findings"][0]["root_cause"], "the slowdown was not explained"
    request = urllib.request.Request(BASE + "/review/uploads", data=b"{}", headers={"X-Corroborix-Request": "1"})
    try:
        urllib.request.urlopen(request, timeout=60)
        sys.exit("An upload without the token was accepted.")
    except urllib.error.HTTPError as refused:
        assert refused.code == 401, refused.code
    print(f"{len(listed['cases'])} cases shown, upload without a token refused")


if __name__ == "__main__":
    main()
