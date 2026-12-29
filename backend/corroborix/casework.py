"""One path from evidence to a decided case, shared by the CLI, the API and live runs."""

from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from corroborix import __version__
from corroborix.agent import Investigation, Planner, investigate
from corroborix.agent.loop import DEFAULT_BUDGET
from corroborix.agent.model_planner import planner_from_env
from corroborix.agent.planner import owners
from corroborix.approval import Accounts, CaseStore, DecisionError, build_package, render_markdown
from corroborix.approval.package import answer_question
from corroborix.intake import EvidenceStore, IntakeError, open_bundle
from corroborix.intake.bundle import MAX_TOTAL_BYTES
from corroborix.intake.live import PROVENANCE, LiveEvidence, LiveSources
from corroborix.intake.parse import kind_hints
from corroborix.reasoning.assess import Gap
from corroborix.security import sanitize_text

log = logging.getLogger("corroborix.cases")
# All reads of one case, over the first investigation and every round after it. Sending a case back never starts the count again.
CASE_READS = 25
MAX_UPLOAD = min(50 * 1024 * 1024, MAX_TOTAL_BYTES)


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", sanitize_text(name).lower()).strip("-")[:40] or "incident"


def _content(package: dict[str, Any]) -> str:
    """Everything a package says, without what only identifies it or says when it was made."""

    said = {key: value for key, value in package.items() if key not in ("revision", "created_at", "package_id", "package_sha256")}
    said["sources"] = [{key: value for key, value in source.items() if key != "retrieved_at"} for source in package["sources"]]
    said["investigation"] = {key: value for key, value in package["investigation"].items() if key != "timing"}
    return json.dumps(said, sort_keys=True, default=str)


class CaseService:
    """Investigates evidence, stores packages and records human decisions."""

    def __init__(self, root: str | Path, *, planner: Callable[[], Planner] = planner_from_env, budget: int = DEFAULT_BUDGET) -> None:
        self.root = Path(root)
        self.store = CaseStore(self.root / "corroborix.sqlite3")
        self.accounts = Accounts(self.store)
        self.planner = planner  # a new one per investigation, so token counts never mix
        self.budget = budget
        self.live: LiveSources | None = None  # set by the monitor: where the evidence of a live case is asked for

    # -- investigate ------------------------------------------------------------------
    def investigate_path(self, path: str | Path, *, budget: int | None = None) -> dict[str, Any]:
        resolved = Path(path).expanduser().resolve()
        with open_bundle(resolved) as evidence:
            return self._run(evidence, name=resolved.name, input_path=str(resolved), budget=budget)

    def investigate_upload(self, data: bytes, filename: str) -> dict[str, Any]:
        """Keep the original locally so a sent-back case can be read again."""

        if not data:
            raise IntakeError("the upload is empty")
        if len(data) > MAX_UPLOAD:
            raise IntakeError(f"the upload is larger than {MAX_UPLOAD // (1024 * 1024)} MB")
        suffix = ".zip" if data[:4] == b"PK\x03\x04" else ".json"
        folder = self.root / "uploads" / hashlib.sha256(data).hexdigest()[:16]
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / f"{_slug(Path(filename or 'incident').stem)}{suffix}"
        if not target.exists():
            target.write_bytes(data)
        return self.investigate_path(target)

    def investigate_capture(self, folder: Path) -> dict[str, Any]:
        """Investigate live services from what the monitor saw. Each address is asked when the investigation decides to read it."""

        with self._open(folder, "LIVE") as evidence:
            return self._run(evidence, name=folder.name, input_path=str(folder.resolve()))

    @contextmanager
    def _open(self, path: str | Path, mode: str) -> Iterator[EvidenceStore]:
        if mode == "LIVE" and self.live and (Path(path) / PROVENANCE).is_file():
            yield LiveEvidence(Path(path).resolve(), self.live)
            return
        with open_bundle(path) as evidence:  # without the live services, a sent-back case can only read what was frozen
            evidence.mode = mode
            yield evidence

    def _run(self, evidence: EvidenceStore, *, name: str, input_path: str | None, budget: int | None = None, case_id: str | None = None,
             question: str = "", exclude: Sequence[str] = ()) -> dict[str, Any]:
        focus = None
        if question:
            kinds = kind_hints(question) or ("log", "metric", "change", "config", "run")
            # A question that names one component is about its records. If it names several or none, it is left open.
            named = {owner for owner in owners(evidence.sources()).values() if re.search(rf"(?<![\w-]){re.escape(owner)}(?![\w-])", question.lower().replace("_", "-"))}
            focus = Gap("reviewer", question, tuple(kinds), next(iter(named)) if len(named) == 1 else None, "reviewer question", strict=len(named) == 1)
        began = time.monotonic()
        digest = hashlib.sha256("|".join(sorted(f"{s.id}:{s.sha256}" for s in evidence.sources())).encode()).hexdigest()[:10]
        case_id = case_id or f"{_slug(name.rsplit('.', 1)[0])}-{digest}"
        wanted = budget or self.budget
        known, spent = self.store.package(case_id), self.reads(case_id)
        if known and not question and known["engine"]["version"] == __version__ and (budget is None or known["engine"]["read_budget"] == wanted):
            return known  # the same evidence was already investigated, so nothing is read again
        if spent >= CASE_READS:
            raise IntakeError(f"all {CASE_READS} reads that a case may use were used in its earlier rounds")
        run = investigate(evidence, planner=self.planner(), budget=min(wanted, CASE_READS - spent), focus=focus, exclude=exclude, question=question, spent=spent, kept=self._kept(case_id, exclude) if isinstance(evidence, LiveEvidence) else ())
        if isinstance(evidence, LiveEvidence) and evidence.requested and not any(item["status"] == "read" for item in evidence.requested):
            raise IntakeError("none of the live sources answered")
        run.limit = CASE_READS
        note = self._note(question, run, exclude, self.store.package(case_id, self.store.next_revision(case_id) - 1)) if question else None
        self.store.add_case(case_id, sanitize_text(name), evidence.mode, input_path)
        package = build_package(run, case_id=case_id, revision=self.store.next_revision(case_id), input_name=sanitize_text(name),
                                mode=evidence.mode, reviewer_note=note)
        if not question and (before := self.store.package(case_id)) and _content(before) == _content(package):
            return before  # the same evidence led to the same result, so the package and any decision on it stand
        self.store.add_package(package)
        self._write(package)
        log.info("package sealed", extra={"event": "package_sealed", "case_id": case_id, "revision": package["revision"], "package_id": package["package_id"],
                                          "verdict": package["verdict"], "sources": len(run.steps), "seconds": round(time.monotonic() - began, 2)})
        return package

    @staticmethod
    def _note(question: str, run: Investigation, exclude: Sequence[str], before: dict[str, Any] | None) -> dict[str, Any]:
        note = answer_question(sanitize_text(question), run.observations, run.assessment.findings)
        note["sources_withdrawn"] = list(exclude)
        if exclude and before:
            old = before["findings"][0] if before["findings"] else None
            now = run.assessment.primary
            was = f"{old['root_cause_status']}, {old['confidence']['grade']}" if old else before["verdict"]
            became = f"{now.root_status}, {now.grade}" if now else run.assessment.triage
            same = bool(old) == bool(now) and was == became and (not old or old["root_cause"] == now.root_cause)  # type: ignore[union-attr]
            changed = "the cause and its grade stay the same" if same else f"the result changes from {was} to {became}"
            note["answer"] = f"Without {', '.join(exclude)}, {changed}. {note['answer']}"
        return note

    def _kept(self, case_id: str, exclude: Sequence[str]) -> list[str]:
        """What earlier rounds of a live case read. The answers are frozen, so they are not asked for again."""

        rounds = (self.store.package(case_id, revision) for revision in range(1, self.store.next_revision(case_id)))
        return [name for name in dict.fromkeys(step["source"] for package in rounds if package for step in package["investigation"]["steps"] if step["outcome"] == "READ") if name not in exclude]

    def reads(self, case_id: str) -> int:
        """How many reads all rounds of a case took so far."""

        rounds = (self.store.package(case_id, revision) for revision in range(1, self.store.next_revision(case_id)))
        return sum(package["investigation"]["reads_used"] for package in rounds if package)

    # -- decide ----------------------------------------------------------------------
    def decide(self, case_id: str, revision: int, *, decision: str, username: str, reason: str, package_sha256: str,
               withdraw: Sequence[str] = ()) -> dict[str, Any]:
        """Record a decision. Sending a package back starts another investigation round."""

        case = self.store.case(case_id)
        package = self.store.package(case_id, revision)
        if case is None or package is None:
            raise DecisionError("not_found", "There is no such package.")
        known = {source["source_id"] for source in package["sources"]}
        if unknown := [item for item in withdraw if item not in known]:
            raise DecisionError("invalid", f"Unknown source: {unknown[0]}")
        record = self.store.decide(case_id, revision, decision=decision, username=username, reason=sanitize_text(reason),
                                   package_sha256=package_sha256)
        self._write(package, record)
        log.info("decision recorded", extra={"event": "decision", "case_id": case_id, "revision": revision, "package_id": package.get("package_id"),
                                             "decision": decision, "actor": username})
        outcome: dict[str, Any] = {"decision": record, "next_package": None, "next_error": None}
        if decision == "SENT_BACK":
            path = case["input_path"]
            try:
                if not path or not Path(path).exists():
                    raise IntakeError("the original evidence is no longer available")
                with self._open(path, case["mode"]) as evidence:
                    outcome["next_package"] = self._run(evidence, name=case["name"], input_path=path, case_id=case_id,
                                                        question=reason, exclude=withdraw)
            except IntakeError as exc:
                outcome["next_error"] = f"The decision is recorded, but a new round could not start: {exc}."
        return outcome

    # -- files ---------------------------------------------------------------------------
    def folder(self, case_id: str, revision: int) -> Path:
        return self.root / "cases" / case_id / f"rev-{revision}"

    def _write(self, package: dict[str, Any], decision: dict[str, Any] | None = None) -> None:
        folder = self.folder(package["case_id"], package["revision"])
        folder.mkdir(parents=True, exist_ok=True)
        files = {"approval_package.md": render_markdown(package, decision)}
        if decision is None:
            files["approval_package.json"] = json.dumps(package, indent=2, ensure_ascii=False) + "\n"
            files["reasoning_trace.json"] = json.dumps(
                {"case_id": package["case_id"], "revision": package["revision"], "engine": package["engine"],
                 "verdict": package["verdict"], **package["investigation"], "stability": package["stability"]},
                indent=2, ensure_ascii=False) + "\n"
        else:
            files["decision.json"] = json.dumps(decision, indent=2, ensure_ascii=False) + "\n"
        for name, text in files.items():
            (folder / name).write_text(text, encoding="utf-8", newline="\n")
