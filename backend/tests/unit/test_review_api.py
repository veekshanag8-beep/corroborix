"""The only routes that accept a POST: who may use them, and what they refuse."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from corroborix.api import review
from corroborix.api.app import create_app

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "mvp_incident"
OURS = {"X-Corroborix-Request": "1"}


@pytest.fixture
def site(tmp_path: Path) -> Path:
    (tmp_path / "secret.txt").write_text("outside", encoding="utf-8")
    folder = tmp_path / "site"
    (folder / "assets").mkdir(parents=True)
    (folder / "index.html").write_text("<title>dashboard</title>", encoding="utf-8")
    (folder / "assets" / "app.js").write_text("ok", encoding="utf-8")
    return folder


@pytest.fixture
def client(tmp_path: Path, site: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("CORROBORIX_CASES_DIR", str(tmp_path / "cases"))
    monkeypatch.setenv("CORROBORIX_STATIC_DIR", str(site))
    for name in ("CORROBORIX_LIVE_SOURCES", "CORROBORIX_REVIEW_TOKEN", "CORROBORIX_PLANNER"):
        monkeypatch.delenv(name, raising=False)
    return TestClient(create_app())


def _upload(client: TestClient) -> dict[str, Any]:
    import io
    import zipfile

    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        for path in sorted(FIXTURE.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(FIXTURE).as_posix())
    answer = client.post("/review/uploads?filename=textbook.zip", content=data.getvalue(), headers=OURS)
    assert answer.status_code == 200, answer.text
    return dict(answer.json())


def _decision(package: dict[str, Any], **changes: Any) -> tuple[str, dict[str, Any]]:
    body = {"decision": "APPROVED", "reviewer": "Reviewer One", "reason": "The evidence supports it.", "package_sha256": package["package_sha256"]}
    return f"/review/cases/{package['case_id']}/revisions/{package['revision']}/decision", {**body, **changes}


def test_upload_review_and_approve(client: TestClient) -> None:
    package = _upload(client)
    row = client.get("/review/cases").json()["cases"][0]
    assert (row["case_id"], row["state"]) == (package["case_id"], "PENDING")
    url, body = _decision(package)
    assert client.post(url, json=body, headers=OURS).json()["next_package"] is None
    view = client.get(f"/review/cases/{package['case_id']}").json()
    assert view["state"] == "APPROVED" and view["records_intact"] is True
    assert client.post(url, json=body, headers=OURS).status_code == 409  # decided once
    assert "Reviewer One" in client.get(url.replace("/decision", "/report.md")).text


def test_send_back_starts_a_new_revision_and_closes_the_old_one(client: TestClient) -> None:
    package = _upload(client)
    url, body = _decision(package, decision="SENT_BACK", reason="Did the configuration change really apply?")
    following = client.post(url, json=body, headers=OURS).json()["next_package"]
    assert following["revision"] == 2 and following["reviewer_question"]["answer"]
    view = client.get(f"/review/cases/{package['case_id']}/revisions/1").json()
    assert view["state"] == "SENT_BACK" and view["latest_revision"] == 2


def test_a_different_package_hash_is_refused(client: TestClient) -> None:
    package = _upload(client)
    url, body = _decision(package, package_sha256="0" * 64)
    assert client.post(url, json=body, headers=OURS).status_code == 409
    assert client.get(f"/review/cases/{package['case_id']}").json()["state"] == "PENDING"


@pytest.mark.parametrize("change", [{"decision": "EXECUTE"}, {"reviewer": ""}, {"reason": ""}, {"extra": 1}, {"withdraw": ["../x"]}])
def test_invalid_decisions_are_refused(client: TestClient, change: dict[str, Any]) -> None:
    url, body = _decision(_upload(client), **change)
    assert client.post(url, json=body, headers=OURS).status_code == 422


def test_writes_need_the_header_that_other_sites_cannot_send(client: TestClient) -> None:
    assert client.post("/review/uploads", content=b"{}").status_code == 403
    preflight = client.options("/review/uploads", headers={"Origin": "https://elsewhere.example", "Access-Control-Request-Method": "POST",
                                                           "Access-Control-Request-Headers": "x-corroborix-request"})
    assert "access-control-allow-origin" not in preflight.headers


def test_a_review_token_is_enforced_when_set(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("CORROBORIX_CASES_DIR", str(tmp_path / "cases"))
    monkeypatch.setenv("CORROBORIX_REVIEW_TOKEN", "test-token")
    guarded = TestClient(create_app())
    assert guarded.get("/review/cases").json()["token_required"] is True
    assert guarded.post("/review/uploads", content=b"{}", headers=OURS).status_code == 401
    assert guarded.post("/review/uploads", content=b"", headers={**OURS, "X-Review-Token": "test-token"}).status_code == 422


def test_uploads_are_limited_and_errors_reveal_no_paths(client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    broken = client.post("/review/uploads?filename=..%2F..%2Fx.zip", content=b"PK\x03\x04broken", headers=OURS)
    assert broken.status_code == 422 and str(tmp_path) not in broken.text and "Traceback" not in broken.text
    monkeypatch.setattr(review, "MAX_UPLOAD", 10)
    assert client.post("/review/uploads", content=b"x" * 11, headers=OURS).status_code == 413


@pytest.mark.parametrize("path", ["/..%2fsecret.txt", "/%2e%2e/secret.txt", "/assets/..%2f..%2fsecret.txt", "/..%5csecret.txt"])
def test_the_dashboard_serves_nothing_outside_its_folder(client: TestClient, path: str) -> None:
    assert "outside" not in client.get(path).text


def test_the_dashboard_and_api_share_one_origin(client: TestClient) -> None:
    assert client.get("/assets/app.js").text == "ok"
    assert "dashboard" in client.get("/cases/any").text  # client-side route
    assert client.get("/review/nothing").status_code == 404
    assert client.post("/api/incidents", headers=OURS).status_code == 405
    assert client.get("/review/live").json() == {"configured": False}
    assert client.post("/review/live/investigate", headers=OURS).status_code == 404
