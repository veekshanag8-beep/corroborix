"""Who may decide. Passwords, sessions and roles live on the server.

A request never states its own name or role. It carries a session, and the server looks up
whose session it is and what that account may do.
"""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from .store import CaseStore, DecisionError

ROLES = ("approver", "viewer")
SESSION_HOURS = 8
MAX_FAILURES, FAILURE_WINDOW = 5, timedelta(minutes=5)
_COST = {"n": 2**14, "r": 8, "p": 1}


def _hash(password: str, salt: str) -> str:
    return hashlib.scrypt(password.encode("utf-8"), salt=bytes.fromhex(salt), **_COST).hex()


def _stamp(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


class Accounts:
    def __init__(self, store: CaseStore) -> None:
        self.store = store

    def exists(self) -> bool:
        with self.store.open() as db:
            return db.execute("SELECT 1 FROM accounts LIMIT 1").fetchone() is not None

    def add(self, username: str, name: str, role: str, password: str) -> dict[str, Any]:
        username, name = username.strip().lower(), name.strip()
        if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{1,39}", username):
            raise DecisionError("invalid", "A user name has 2 to 40 letters, digits, dots, dashes or underscores.")
        if role not in ROLES:
            raise DecisionError("invalid", f"The role must be one of {', '.join(ROLES)}.")
        if not 2 <= len(name) <= 120:
            raise DecisionError("invalid", "Enter the person's name.")
        if not 12 <= len(password) <= 200:
            raise DecisionError("invalid", "The password must have at least 12 characters.")
        salt = secrets.token_hex(16)
        with self.store.open() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM accounts WHERE username = ?", (username,)).fetchone():
                raise DecisionError("exists", f"There is already an account called {username}.")
            db.execute("INSERT INTO accounts VALUES (?,?,?,?,?,1,?)", (username, name, role, salt, _hash(password, salt), _stamp(datetime.now(timezone.utc))))
            self.store.audit(db, "ACCOUNT_CREATED", username, detail=f"role {role}")
        return {"username": username, "name": name, "role": role}

    def disable(self, username: str) -> None:
        with self.store.open() as db:
            db.execute("BEGIN IMMEDIATE")
            if not db.execute("UPDATE accounts SET active = 0 WHERE username = ?", (username.strip().lower(),)).rowcount:
                raise DecisionError("not_found", "There is no such account.")
            db.execute("DELETE FROM sessions WHERE username = ?", (username.strip().lower(),))
            self.store.audit(db, "ACCOUNT_DISABLED", username.strip().lower())

    def first_approver(self) -> str | None:
        """On a new installation, create one approver with a random password. Returns it once."""

        if self.exists():
            return None
        password = secrets.token_urlsafe(15)
        try:
            self.add("approver", "First approver", "approver", password)
        except DecisionError:  # another process was faster
            return None
        return password

    def check(self, username: str, password: str) -> dict[str, Any]:
        """The account, if the password is right. Slows down guessing, and never says which part was wrong."""

        username = username.strip().lower()[:40]
        since = _stamp(datetime.now(timezone.utc) - FAILURE_WINDOW)
        with self.store.open() as db:
            row = db.execute("SELECT * FROM accounts WHERE username = ? AND active = 1", (username,)).fetchone()
            who = username if row else "(unknown)"
            failures = db.execute("SELECT COUNT(*) FROM audit WHERE event = 'SIGN_IN_FAILED' AND actor = ? AND at >= ?", (who, since)).fetchone()[0]
        if failures >= MAX_FAILURES:
            raise DecisionError("throttled", "Too many failed attempts. Try again in a few minutes.")
        found = _hash(password[:200], row["salt"] if row else "00" * 16)
        good = hmac.compare_digest(found, row["password_hash"] if row else "0" * len(found))
        if not row or not good:
            with self.store.open() as db:
                db.execute("BEGIN IMMEDIATE")
                self.store.audit(db, "SIGN_IN_FAILED", who)
            raise DecisionError("unauthenticated", "The user name or password is wrong.")
        return {"username": row["username"], "name": row["name"], "role": row["role"]}

    def sign_in(self, username: str, password: str) -> tuple[str, dict[str, Any]]:
        account = self.check(username, password)
        token, now = secrets.token_urlsafe(32), datetime.now(timezone.utc)
        with self.store.open() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM sessions WHERE expires_at < ?", (_stamp(now),))
            db.execute("INSERT INTO sessions VALUES (?,?,?)", (hashlib.sha256(token.encode()).hexdigest(), account["username"],
                                                              _stamp(now + timedelta(hours=SESSION_HOURS))))
            self.store.audit(db, "SIGNED_IN", account["username"])
        return token, account

    def who(self, token: str) -> dict[str, Any] | None:
        if not token:
            return None
        with self.store.open() as db:
            row = db.execute("SELECT a.username, a.name, a.role FROM sessions s JOIN accounts a ON a.username = s.username "
                             "WHERE s.token_hash = ? AND s.expires_at >= ? AND a.active = 1",
                             (hashlib.sha256(token.encode()).hexdigest(), _stamp(datetime.now(timezone.utc)))).fetchone()
        return dict(row) if row else None

    def sign_out(self, token: str) -> None:
        with self.store.open() as db:
            db.execute("BEGIN IMMEDIATE")
            key = hashlib.sha256(token.encode()).hexdigest()
            row = db.execute("SELECT username FROM sessions WHERE token_hash = ?", (key,)).fetchone()
            if row:
                db.execute("DELETE FROM sessions WHERE token_hash = ?", (key,))
                self.store.audit(db, "SIGNED_OUT", row["username"])
