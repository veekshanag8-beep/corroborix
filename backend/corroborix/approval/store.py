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
CREATE TABLE IF NOT EXISTS accounts (
  username TEXT PRIMARY KEY, name TEXT NOT NULL, role TEXT NOT NULL CHECK (role IN ('approver','viewer')),
  salt TEXT NOT NULL, password_hash TEXT NOT NULL, active INTEGER NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (token_hash TEXT PRIMARY KEY, username TEXT NOT NULL REFERENCES accounts(username), expires_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS audit (
  id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, event TEXT NOT NULL, actor TEXT NOT NULL, case_id TEXT NOT NULL,
  revision INTEGER NOT NULL, package_sha256 TEXT NOT NULL, detail TEXT NOT NULL, previous_hash TEXT NOT NULL, record_hash TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit BEGIN SELECT RAISE(ABORT, 'the audit log is append-only'); END;
CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit BEGIN SELECT RAISE(ABORT, 'the audit log is append-only'); END;
"""


class DecisionError(ValueError):
    """The decision was refused. ``code`` tells callers why."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


_AUDITED = ("at", "event", "actor", "case_id", "revision", "package_sha256", "detail", "previous_hash")


def _record_hash(row: dict[str, Any], names: tuple[str, ...] = ()) -> str:
    if not names:
        names = ("case_id", "revision", "package_sha256", "decision", "reviewer", "reason", "decided_at", "previous_hash")
        if row.get("username"):  # decisions from before there were accounts have none
            names += ("username",)
    return hashlib.sha256(json.dumps([row[name] for name in names], ensure_ascii=False).encode("utf-8")).hexdigest()


class CaseStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.open() as db:
            db.executescript(_SCHEMA)
            if "username" not in {row["name"] for row in db.execute("PRAGMA table_info(decisions)")}:
                db.execute("ALTER TABLE decisions ADD COLUMN username TEXT")

    @contextmanager
    def open(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    # -- audit -----------------------------------------------------------------------
    @staticmethod
    def audit(db: sqlite3.Connection, event: str, actor: str, case_id: str = "", revision: int = 0, package_sha256: str = "", detail: str = "") -> None:
        """Add one event. Call it inside a write transaction, so the chain has no gaps."""

        last = db.execute("SELECT record_hash FROM audit ORDER BY id DESC LIMIT 1").fetchone()
        row: dict[str, Any] = {"at": _now(), "event": event, "actor": actor, "case_id": case_id, "revision": revision, "package_sha256": package_sha256,
                               "detail": detail[:500], "previous_hash": last["record_hash"] if last else ""}
        row["record_hash"] = _record_hash(row, _AUDITED)
        db.execute(f"INSERT INTO audit ({', '.join(row)}) VALUES ({', '.join(':' + name for name in row)})", row)

    def audit_trail(self, case_id: str | None = None, limit: int = 200) -> list[dict[str, Any]]:
        with self.open() as db:
            return [dict(row) for row in db.execute(
                "SELECT * FROM audit WHERE ? IS NULL OR case_id = ? ORDER BY id DESC LIMIT ?", (case_id, case_id, limit))]

    # -- cases and packages ----------------------------------------------------------
    def add_case(self, case_id: str, name: str, mode: str, input_path: str | None) -> None:
        with self.open() as db:
            db.execute("INSERT OR IGNORE INTO cases VALUES (?,?,?,?,?)", (case_id, name, mode, input_path, _now()))

    def case(self, case_id: str) -> dict[str, Any] | None:
        with self.open() as db:
            row = db.execute("SELECT * FROM cases WHERE case_id = ?", (case_id,)).fetchone()
        return dict(row) if row else None

    def next_revision(self, case_id: str) -> int:
        with self.open() as db:
            return int(db.execute("SELECT COALESCE(MAX(revision), 0) + 1 FROM packages WHERE case_id = ?", (case_id,)).fetchone()[0])

    def add_package(self, package: dict[str, Any]) -> None:
        body = json.dumps(package, ensure_ascii=False, default=str)
        with self.open() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT INTO packages VALUES (?,?,?,?,?)", (
                package["case_id"], package["revision"], package["package_sha256"], body, package["created_at"]))
            self.audit(db, "PACKAGE_SEALED", "corroborix", package["case_id"], package["revision"], package["package_sha256"],
                       f"{package['package_id']}: {package['verdict']}")

    def package(self, case_id: str, revision: int | None = None) -> dict[str, Any] | None:
        with self.open() as db:
            row = db.execute("SELECT body FROM packages WHERE case_id = ? AND (? IS NULL OR revision = ?) "
                             "ORDER BY revision DESC LIMIT 1", (case_id, revision, revision)).fetchone()
        return json.loads(row["body"]) if row else None

    def list_cases(self) -> list[dict[str, Any]]:
        with self.open() as db:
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
        with self.open() as db:
            return [dict(row) for row in db.execute("SELECT * FROM decisions WHERE case_id = ? ORDER BY id", (case_id,))]

    def decide(self, case_id: str, revision: int, *, decision: str, username: str, reason: str, package_sha256: str) -> dict[str, Any]:
        """Record one human decision. Refuses anyone who may not decide, and stale, altered or decided packages.

        ``username`` must come from a checked session or password. The role is read here, from the
        account record, in the same transaction as the decision.
        """

        try:
            return self._decide(case_id, revision, decision, username, reason, package_sha256)
        except DecisionError as exc:
            if exc.code != "invalid":
                with self.open() as db:
                    db.execute("BEGIN IMMEDIATE")
                    self.audit(db, "DECISION_REFUSED", username or "(unknown)", case_id, revision, package_sha256, f"{decision}: {exc}")
            raise

    def _decide(self, case_id: str, revision: int, decision: str, username: str, reason: str, package_sha256: str) -> dict[str, Any]:
        reason = reason.strip()
        if decision not in DECISIONS:
            raise DecisionError("invalid", f"The decision must be one of {', '.join(DECISIONS)}.")
        if len(reason) < 5:
            raise DecisionError("invalid", "Enter a reason for the decision.")
        if len(reason) > 2000:
            raise DecisionError("invalid", "The reason is too long.")
        with self.open() as db:
            db.execute("BEGIN IMMEDIATE")
            account = db.execute("SELECT name, role FROM accounts WHERE username = ? AND active = 1", (username,)).fetchone()
            if account is None:
                raise DecisionError("unauthenticated", "Sign in to decide.")
            if account["role"] != "approver":
                raise DecisionError("forbidden", "This account may read cases but not decide them.")
            row = db.execute("SELECT sha256, body FROM packages WHERE case_id = ? AND revision = ?", (case_id, revision)).fetchone()
            if row is None:
                raise DecisionError("not_found", "There is no such package.")
            if package_hash(json.loads(row["body"])) != row["sha256"]:
                raise DecisionError("altered", "The stored package no longer matches its hash. Investigate again.")
            if package_sha256 != row["sha256"]:
                raise DecisionError("altered", "The hash does not match this package. Reload it and review it again.")
            if decision == "APPROVED" and any((finding.get("plan_validation") or {}).get("result") == "FAIL" for finding in json.loads(row["body"])["findings"]):
                raise DecisionError("unvalidated", "The validation plan of this package failed, so it cannot be approved. Reject it or send it back.")
            latest = db.execute("SELECT MAX(revision) FROM packages WHERE case_id = ?", (case_id,)).fetchone()[0]
            if db.execute("SELECT 1 FROM decisions WHERE case_id = ? AND revision = ?", (case_id, revision)).fetchone():
                raise DecisionError("decided", "This package already has a decision.")
            if latest != revision:
                raise DecisionError("superseded", f"Revision {latest} has replaced this package.")
            last = db.execute("SELECT record_hash FROM decisions ORDER BY id DESC LIMIT 1").fetchone()
            record: dict[str, Any] = {"case_id": case_id, "revision": revision, "package_sha256": package_sha256, "decision": decision,
                                      "reviewer": account["name"], "username": username, "reason": reason, "decided_at": _now(),
                                      "previous_hash": last["record_hash"] if last else ""}
            record["record_hash"] = _record_hash(record)
            db.execute("INSERT INTO decisions (case_id, revision, package_sha256, decision, reviewer, reason, decided_at, previous_hash, "
                       "record_hash, username) VALUES (:case_id,:revision,:package_sha256,:decision,:reviewer,:reason,:decided_at,"
                       ":previous_hash,:record_hash,:username)", record)
            self.audit(db, decision, username, case_id, revision, package_sha256, reason)
        return record

    def verify_decisions(self) -> bool:
        """True when no recorded decision or audit event was altered or removed from the middle."""

        previous = ""
        with self.open() as db:
            for row in db.execute("SELECT * FROM audit ORDER BY id"):
                if row["previous_hash"] != previous or _record_hash(dict(row), _AUDITED) != row["record_hash"]:
                    return False
                previous = row["record_hash"]
            previous = ""
            for row in db.execute("SELECT * FROM decisions ORDER BY id"):
                if row["previous_hash"] != previous or _record_hash(dict(row)) != row["record_hash"]:
                    return False
                previous = row["record_hash"]
        return True

    def approval(self, case_id: str, revision: int, package_sha256: str | None = None) -> dict[str, Any]:
        """Does an approval hold right now for exactly this package? Any change to it, or a newer round, ends it."""

        with self.open() as db:
            row = db.execute("SELECT sha256, body FROM packages WHERE case_id = ? AND revision = ?", (case_id, revision)).fetchone()
            made = db.execute("SELECT * FROM decisions WHERE case_id = ? AND revision = ?", (case_id, revision)).fetchone()
            latest = db.execute("SELECT MAX(revision) FROM packages WHERE case_id = ?", (case_id,)).fetchone()[0]
        reason = ""
        if row is None:
            reason = "There is no such package."
        elif package_hash(json.loads(row["body"])) != row["sha256"] or (package_sha256 or row["sha256"]) != row["sha256"]:
            reason = "The package is not the one that was sealed."
        elif made is None:
            reason = "No one has decided yet."
        elif made["decision"] != "APPROVED":
            reason = f"The decision was {made['decision']}."
        elif made["package_sha256"] != row["sha256"]:
            reason = "The approval belongs to a different version of this package."
        elif latest != revision:
            reason = f"Revision {latest} has replaced this package."
        elif not self.verify_decisions():
            reason = "The decision log was altered."
        return {"valid": not reason, "reason": reason or f"Approved by {made['reviewer']} at {made['decided_at']}."}
