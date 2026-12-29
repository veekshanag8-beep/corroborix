"""What the investigation believes after each read: every hypothesis, and how its status changed.

The ledger decides nothing. The explanations, their status and their evidence come from
``reasoning.hypotheses``, which is asked again after every read. The ledger gives each one a
name that stays the same, and keeps those that were dropped.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from corroborix.intake.model import Observation, norm
from corroborix.reasoning.assess import Assessment, Finding
from corroborix.reasoning.hypotheses import hypotheses

WITHDRAWN = "WITHDRAWN"  # the evidence no longer suggests it, so it is not compared any more
ACTIVE = ("SELECTED", "LEADING", "UNRESOLVED")


@dataclass
class Entry:
    id: str
    statement: str
    component: str | None
    status: str
    reason: str
    supports: list[str] = field(default_factory=list)
    contradicts: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    history: list[dict[str, Any]] = field(default_factory=list)
    finding: str = ""  # the failure it is about. Two findings may judge one change differently

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "finding": self.finding, "statement": self.statement, "component": self.component, "status": self.status, "reason": self.reason,
                "supporting_evidence": list(self.supports), "contradicting_evidence": list(self.contradicts), "missing": list(self.missing),
                "history": [dict(item) for item in self.history]}


class Ledger:
    def __init__(self) -> None:
        self._entries: dict[tuple[int, str, str], Entry] = {}
        self._findings: list[tuple[str, str]] = []  # component and mechanism of every finding so far. Its place in the list is its name
        self.leaders: list[dict[str, Any]] = []

    def update(self, step: int, result: Assessment, observations: Sequence[Observation]) -> list[dict[str, Any]]:
        """Take over the current comparison. Returns what changed."""

        findings = result.findings if result.triage == "CONFIRMED_INCIDENT" else []
        rows = [(number, finding.component, row) for number, finding in zip(self._number(findings), findings) for row in hypotheses(finding, result, observations)]
        changes: list[dict[str, Any]] = []
        seen: set[tuple[int, str, str]] = set()
        for number, about, row in rows:
            key = (number, norm(row["component"]), row["statement"])
            seen.add(key)
            entry = self._entries.get(key)
            if entry is None:
                entry = self._entries[key] = Entry(f"E{len(self._entries) + 1}", row["statement"], row["component"], "", "", finding=about)
            self._move(entry, step, row["status"], row["reason"], changes)
            entry.supports, entry.contradicts, entry.missing = row["supporting_evidence"], row["contradicting_evidence"], row["missing"]
        for key, entry in self._entries.items():
            if key not in seen:
                self._move(entry, step, WITHDRAWN, "The evidence read since then no longer suggests it.", changes)
        self._lead(step, result)
        return changes

    def _number(self, findings: Sequence[Finding]) -> list[int]:
        """The same number for the same failure at every step, also when its mechanism becomes known later."""

        now = [(norm(finding.component), finding.mechanism.id if finding.mechanism else "") for finding in findings]
        numbers: list[int] = []
        for key in now:
            number = next((i for i, known in enumerate(self._findings) if known == key and i not in numbers), None)
            if number is None:  # the same component with a mechanism that no other current finding has
                number = next((i for i, known in enumerate(self._findings) if known[0] == key[0] and known not in now and i not in numbers), None)
            if number is None:
                number = len(self._findings)
                self._findings.append(key)
            self._findings[number] = key
            numbers.append(number)
        return numbers

    @staticmethod
    def _move(entry: Entry, step: int, status: str, reason: str, changes: list[dict[str, Any]]) -> None:
        if entry.status != status:
            changes.append({"id": entry.id, "from": entry.status or None, "to": status})
            entry.history.append({"step": step, "status": status, "reason": reason})
        entry.status, entry.reason = status, reason

    def _lead(self, step: int, result: Assessment) -> None:
        primary = result.primary if result.triage == "CONFIRMED_INCIDENT" else None
        if primary is None:
            return
        now = {"component": primary.component, "mechanism": primary.mechanism.id if primary.mechanism else None, "cause_status": primary.root_status,
               "trigger": primary.trigger.describe() if primary.trigger else None, "grade": primary.grade}
        if not self.leaders or {key: value for key, value in self.leaders[-1].items() if key != "step"} != now:
            self.leaders.append({"step": step, **now})

    def states(self) -> dict[str, str]:
        return {entry.id: entry.status for entry in self._entries.values()}

    def open(self) -> list[Entry]:
        """Explanations that could still be right or wrong, and say what would settle them."""

        return [entry for entry in self._entries.values() if entry.status == "UNRESOLVED" and entry.missing]

    def to_list(self) -> list[dict[str, Any]]:
        return [entry.to_dict() for entry in self._entries.values()]
