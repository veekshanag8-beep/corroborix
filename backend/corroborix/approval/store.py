"""Persistent cases, packages and append-only decisions in SQLite.

This is the only component that writes, and it writes only Corroborix's own database.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .package import package_hash

DECISIONS = ("APPROVED", "REJECTED", "SENT_BACK")
_SCHEMA = """
CREATE TABLE IF NOT EXISTS cases (
  case_id TEXT PRIMARY KEY, name TEXT NOT NULL, mode TEXT NOT NULL, input_path TEXT, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS packages (
  case_id TEXT NOT NULL REFERENCES cases(case_id), revision INTEGER NOT NULL, sha256 TEXT NOT NULL,
  body TEXT NOT NULL, created_at TEXT NOT NULL, PRIMARY KEY (case_id, revision));
CREATE TABLE IF NOT EXISTS decisions (
  id INTEGER PRIMARY KEY AUTOINCREMENT, case_id TEXT NOT NULL, revision INTEGER NOT NULL,
  package_sha256 TEXT NOT NULL, decision TEXT NOT NULL CHECK (decision IN ('APPROVED','REJECTED','SENT_BACK')),
  reviewer TEXT NOT NULL, reason TEXT NOT NULL, decided_at TEXT NOT NULL, previous_hash TEXT NOT NULL, record_hash TEXT NOT NULL,
  UNIQUE (case_id, revision), FOREIGN KEY (case_id, revision) REFERENCES packages(case_id, revision));
CREATE TRIGGER IF NOT EXISTS decisions_no_update BEFORE UPDATE ON decisions BEGIN SELECT RAISE(ABORT, 'decisions are append-only'); END;
CREATE TRIGGER IF NOT EXISTS decisions_no_delete BEFORE DELETE ON decisions BEGIN SELECT RAISE(ABORT, 'decisions are append-only'); END;
CREATE TRIGGER IF NOT EXISTS packages_no_update BEFORE UPDATE ON packages BEGIN SELECT RAISE(ABORT, 'packages are immutable'); END;
CREATE TRIGGER IF NOT EXISTS packages_no_delete BEFORE DELETE ON packages BEGIN SELECT RAISE(ABORT, 'packages are immutable'); END;
"""


class DecisionError(ValueError):
    """The decision was refused. ``code`` tells callers why."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _record_hash(row: dict[str, Any]) -> str:
    names = ("case_id", "revision", "package_sha256", "decision", "reviewer", "reason", "decided_at", "previous_hash")
    return hashlib.sha256(json.dumps([row[name] for name in names], ensure_ascii=False).encode("utf-8")).hexdigest()


class CaseStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._open() as db:
            db.executescript(_SCHEMA)

    @contextmanager
    def _open(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    # -- cases and packages ----------------------------------------------------------
    def add_case(self, case_id: str, name: str, mode: str, input_path: str | None) -> None:
        with self._open() as db:
            db.execute("INSERT OR IGNORE INTO cases VALUES (?,?,?,?,?)", (case_id, name, mode, input_path, _now()))

    def case(self, case_id: str) -> dict[str, Any] | None:
        with self._open() as db:
            row = db.execute("SELECT * FROM cases WHERE case_id = ?", (case_id,)).fetchone()
        return dict(row) if row else None

    def next_revision(self, case_id: str) -> int:
        with self._open() as db:
            return int(db.execute("SELECT COALESCE(MAX(revision), 0) + 1 FROM packages WHERE case_id = ?", (case_id,)).fetchone()[0])

    def add_package(self, package: dict[str, Any]) -> None:
        body = json.dumps(package, ensure_ascii=False, default=str)
        with self._open() as db:
            db.execute("INSERT INTO packages VALUES (?,?,?,?,?)", (
                package["case_id"], package["revision"], package["package_sha256"], body, package["created_at"]))

    def package(self, case_id: str, revision: int | None = None) -> dict[str, Any] | None:
        with self._open() as db:
            row = db.execute("SELECT body FROM packages WHERE case_id = ? AND (? IS NULL OR revision = ?) "
                             "ORDER BY revision DESC LIMIT 1", (case_id, revision, revision)).fetchone()
        return json.loads(row["body"]) if row else None

    def list_cases(self) -> list[dict[str, Any]]:
        with self._open() as db:
            rows = db.execute(
                "SELECT c.case_id, c.name, c.mode, p.revision, p.body, p.created_at, d.decision, d.reviewer, d.decided_at "
                "FROM cases c JOIN packages p ON p.case_id = c.case_id AND p.revision = "
                "(SELECT MAX(revision) FROM packages WHERE case_id = c.case_id) "
                "LEFT JOIN decisions d ON d.case_id = p.case_id AND d.revision = p.revision ORDER BY p.created_at DESC, c.case_id").fetchall()
        found = []
        for row in rows:
            body = json.loads(row["body"])
            first = body["findings"][0] if body["findings"] else {}
            found.append({"case_id": row["case_id"], "name": row["name"], "mode": row["mode"], "revision": row["revision"],
                          "created_at": row["created_at"], "verdict": body["verdict"], "summary": body["summary"],
                          "component": first.get("component"), "failure_domain": first.get("failure_domain"),
                          "severity": first.get("severity"), "confidence": first.get("confidence", {}).get("grade"),
                          "score": first.get("confidence", {}).get("score"), "incidents": len(body["findings"]),
                          "state": row["decision"] or "PENDING", "reviewer": row["reviewer"], "decided_at": row["decided_at"]})
        return found

    # -- decisions ---------------------------------------------------------------------
    def decisions(self, case_id: str) -> list[dict[str, Any]]:
        with self._open() as db:
            return [dict(row) for row in db.execute("SELECT * FROM decisions WHERE case_id = ? ORDER BY id", (case_id,))]

    def decide(self, case_id: str, revision: int, *, decision: str, reviewer: str, reason: str, package_sha256: str) -> dict[str, Any]:
        """Record one human decision. Refuses stale, altered or already decided packages."""

        reviewer, reason = reviewer.strip(), reason.strip()
        if decision not in DECISIONS:
            raise DecisionError("invalid", f"The decision must be one of {', '.join(DECISIONS)}.")
        if len(reviewer) < 2 or reviewer.lower() in {"anonymous", "unknown", "none", "n/a", "reviewer", "test"}:
            raise DecisionError("invalid", "Enter the reviewer's name.")
        if len(reason) < 5:
            raise DecisionError("invalid", "Enter a reason for the decision.")
        if len(reviewer) > 120 or len(reason) > 2000:
            raise DecisionError("invalid", "The name or reason is too long.")
        with self._open() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT sha256, body FROM packages WHERE case_id = ? AND revision = ?", (case_id, revision)).fetchone()
            if row is None:
                raise DecisionError("not_found", "There is no such package.")
            if package_hash(json.loads(row["body"])) != row["sha256"]:
                raise DecisionError("altered", "The stored package no longer matches its hash. Investigate again.")
            if package_sha256 != row["sha256"]:
                raise DecisionError("altered", "The hash does not match this package. Reload it and review it again.")
            latest = db.execute("SELECT MAX(revision) FROM packages WHERE case_id = ?", (case_id,)).fetchone()[0]
            if db.execute("SELECT 1 FROM decisions WHERE case_id = ? AND revision = ?", (case_id, revision)).fetchone():
                raise DecisionError("decided", "This package already has a decision.")
            if latest != revision:
                raise DecisionError("superseded", f"Revision {latest} has replaced this package.")
            last = db.execute("SELECT record_hash FROM decisions ORDER BY id DESC LIMIT 1").fetchone()
            record: dict[str, Any] = {"case_id": case_id, "revision": revision, "package_sha256": package_sha256, "decision": decision,
                                      "reviewer": reviewer, "reason": reason, "decided_at": _now(),
                                      "previous_hash": last["record_hash"] if last else ""}
            record["record_hash"] = _record_hash(record)
            db.execute("INSERT INTO decisions (case_id, revision, package_sha256, decision, reviewer, reason, decided_at, previous_hash, "
                       "record_hash) VALUES (:case_id,:revision,:package_sha256,:decision,:reviewer,:reason,:decided_at,:previous_hash,"
                       ":record_hash)", record)
        return record

    def verify_decisions(self) -> bool:
        """True when no recorded decision was altered or removed from the middle."""

        previous = ""
        with self._open() as db:
            for row in db.execute("SELECT * FROM decisions ORDER BY id"):
                if row["previous_hash"] != previous or _record_hash(dict(row)) != row["record_hash"]:
                    return False
                previous = row["record_hash"]
        return True
