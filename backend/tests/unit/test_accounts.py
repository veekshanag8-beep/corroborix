"""Accounts, the audit log, and databases from before there were accounts."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from corroborix.approval import CaseStore, DecisionError
from corroborix.approval.accounts import Accounts
from corroborix.approval.store import _record_hash

PASSWORD = "only-used-in-tests"


@pytest.fixture
def accounts(tmp_path: Path) -> Accounts:
    return Accounts(CaseStore(tmp_path / "x.sqlite3"))


def test_the_first_password_is_random_and_shown_once(accounts: Accounts) -> None:
    password = accounts.first_approver()
    assert password and len(password) >= 16 and accounts.first_approver() is None
    assert accounts.check("approver", password)["role"] == "approver"
    raw = accounts.store.path.read_bytes()
    assert password.encode() not in raw


def test_sessions_are_stored_hashed_and_end(accounts: Accounts) -> None:
    accounts.add("asha", "Asha", "approver", PASSWORD)
    token, _ = accounts.sign_in("asha", PASSWORD)
    assert token.encode() not in accounts.store.path.read_bytes()
    assert (accounts.who(token) or {})["username"] == "asha"
    with sqlite3.connect(accounts.store.path) as db:
        db.execute("UPDATE sessions SET expires_at = '2020-01-01T00:00:00Z'")
    assert accounts.who(token) is None
    token, _ = accounts.sign_in("asha", PASSWORD)
    accounts.disable("asha")
    assert accounts.who(token) is None
    with pytest.raises(DecisionError):
        accounts.sign_in("asha", PASSWORD)


@pytest.mark.parametrize("values", [("a b", "Name", "approver", PASSWORD), ("asha", "Name", "admin", PASSWORD), ("asha", "Name", "viewer", "short"),
                                    ("asha", "", "viewer", PASSWORD)])
def test_unsound_accounts_are_refused(accounts: Accounts, values: tuple[str, str, str, str]) -> None:
    with pytest.raises(DecisionError):
        accounts.add(*values)
    assert not accounts.exists()


def test_the_audit_log_cannot_be_edited_unnoticed(accounts: Accounts) -> None:
    accounts.add("asha", "Asha", "viewer", PASSWORD)
    accounts.add("ben", "Ben", "viewer", PASSWORD)
    assert accounts.store.verify_decisions()
    with sqlite3.connect(accounts.store.path) as db:
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("DELETE FROM audit")
        db.execute("DROP TRIGGER audit_no_update")
        db.execute("UPDATE audit SET detail = 'role approver' WHERE id = 1")
    assert not accounts.store.verify_decisions()


def test_decisions_from_before_accounts_still_verify(tmp_path: Path) -> None:
    path = tmp_path / "old.sqlite3"
    row = {"case_id": "c", "revision": 1, "package_sha256": "0" * 64, "decision": "APPROVED", "reviewer": "Asha Rao", "reason": "Fine by me",
           "decided_at": "2026-12-01T00:00:00Z", "previous_hash": ""}
    row["record_hash"] = _record_hash(row)
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE decisions (id INTEGER PRIMARY KEY AUTOINCREMENT, case_id TEXT, revision INTEGER, package_sha256 TEXT, decision TEXT, "
                   "reviewer TEXT, reason TEXT, decided_at TEXT, previous_hash TEXT, record_hash TEXT)")
        db.execute("INSERT INTO decisions (case_id, revision, package_sha256, decision, reviewer, reason, decided_at, previous_hash, record_hash) VALUES "
                   "(:case_id,:revision,:package_sha256,:decision,:reviewer,:reason,:decided_at,:previous_hash,:record_hash)", row)
    db.close()
    store = CaseStore(path)
    assert store.verify_decisions() and store.decisions("c")[0]["username"] is None


def test_the_same_evidence_read_later_is_still_the_same_package(tmp_path: Path) -> None:
    import time

    from corroborix.casework import CaseService
    service = CaseService(tmp_path / "work")
    fixture = Path(__file__).resolve().parents[2] / "fixtures" / "mvp_incident"
    first = service.investigate_path(fixture)
    time.sleep(1.1)
    assert service.investigate_path(fixture)["package_sha256"] == first["package_sha256"]
