"""Cases and human decisions, under /review.

These are the only routes that accept a POST, and all they can change is Corroborix's own
case records. The /api dashboard stays GET-only. Browsers on other sites are refused:
CORS allows no writes, and each POST needs a header that forces a preflight.
"""

from __future__ import annotations

import hmac
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, HTTPException, Path, Query, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from corroborix.approval import DecisionError, render_markdown
from corroborix.casework import MAX_UPLOAD, CaseService
from corroborix.intake import IntakeError
from corroborix.live.monitor import LiveMonitor, NothingFailing

CaseId = Annotated[str, Path(pattern=r"^[a-z0-9\-]{1,80}$")]
Revision = Annotated[int, Path(ge=1, le=1000)]


class DecisionBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: str = Field(max_length=20)
    reviewer: str = Field(max_length=120)
    reason: str = Field(max_length=2000)
    package_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    withdraw: list[Annotated[str, Field(max_length=300)]] = Field(default=[], max_length=50)


def build_review_router(cases: CaseService, monitor: LiveMonitor | None, token: str = "") -> APIRouter:
    router = APIRouter(prefix="/review", tags=["cases"])

    def writer(x_corroborix_request: str = Header(default=""), x_review_token: str = Header(default="")) -> None:
        if x_corroborix_request != "1":
            raise HTTPException(403, "This request must come from the Corroborix dashboard or an API client.")
        if token and not hmac.compare_digest(x_review_token.encode(), token.encode()):
            raise HTTPException(401, "The review token is missing or wrong.")

    def view(case_id: str, revision: int | None) -> dict[str, Any]:
        package = cases.store.package(case_id, revision)
        if package is None:
            raise HTTPException(404, "There is no such case.")
        decisions = cases.store.decisions(case_id)
        latest = cases.store.next_revision(case_id) - 1
        return {"package": package, "decisions": decisions, "latest_revision": latest,
                "state": next((d["decision"] for d in decisions if d["revision"] == package["revision"]), "PENDING"),
                "records_intact": cases.store.verify_decisions()}

    @router.get("/cases")
    def list_cases() -> dict[str, Any]:
        return {"cases": cases.store.list_cases(), "token_required": bool(token)}

    @router.get("/cases/{case_id}")
    def latest(case_id: CaseId) -> dict[str, Any]:
        return view(case_id, None)

    @router.get("/cases/{case_id}/revisions/{revision}")
    def one(case_id: CaseId, revision: Revision) -> dict[str, Any]:
        return view(case_id, revision)

    @router.get("/cases/{case_id}/revisions/{revision}/report.md", response_class=PlainTextResponse)
    def report(case_id: CaseId, revision: Revision) -> str:
        found = view(case_id, revision)
        return render_markdown(found["package"], next((d for d in found["decisions"] if d["revision"] == revision), None))

    @router.post("/cases/{case_id}/revisions/{revision}/decision", dependencies=[Depends(writer)])
    def decide(case_id: CaseId, revision: Revision, body: DecisionBody) -> dict[str, Any]:
        try:
            return cases.decide(case_id, revision, decision=body.decision, reviewer=body.reviewer, reason=body.reason,
                                package_sha256=body.package_sha256, withdraw=body.withdraw)
        except DecisionError as exc:
            raise HTTPException({"invalid": 422, "not_found": 404}.get(exc.code, 409), str(exc)) from None

    @router.post("/uploads", dependencies=[Depends(writer)])
    async def upload(request: Request, filename: str = Query(default="incident", max_length=200)) -> dict[str, Any]:
        """The raw bytes of a ZIP or JSON incident file."""

        data = bytearray()
        async for chunk in request.stream():
            data.extend(chunk)
            if len(data) > MAX_UPLOAD:
                raise HTTPException(413, f"The file is larger than {MAX_UPLOAD // (1024 * 1024)} MB.")
        try:
            return await run_in_threadpool(cases.investigate_upload, bytes(data), filename)
        except IntakeError as exc:
            raise HTTPException(422, f"This file cannot be investigated: {exc}.") from None

    @router.get("/live")
    def live() -> dict[str, Any]:
        return {"configured": monitor is not None, **(monitor.state if monitor else {})}

    @router.post("/live/investigate", dependencies=[Depends(writer)])
    def investigate_live() -> dict[str, Any]:
        if monitor is None:
            raise HTTPException(404, "No live sources are configured.")
        try:
            return monitor.investigate_now()
        except NothingFailing as exc:
            raise HTTPException(409, str(exc)) from None
        except IntakeError as exc:
            raise HTTPException(502, f"The live sources could not be read: {exc}.") from None

    return router
