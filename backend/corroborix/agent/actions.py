"""What each part of the program did, in order, written down at the moment it did it.

The log only describes. Nothing reads it to decide anything, and no entry is made for work that was not done.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from corroborix.schemas.package import ActionName, AgentName


class ActionLog:
    def __init__(self) -> None:
        self._rows: list[dict[str, Any]] = []

    @classmethod
    def after(cls, other: ActionLog) -> ActionLog:
        """A copy that can be continued, so that the log of a run is never changed afterwards."""

        log = cls()
        log._rows = other.to_list()
        return log

    def add(self, agent: AgentName, action: ActionName, detail: str, *, step: int | None = None, refs: Sequence[str] = (), failed: bool = False,
            tool_call: bool = False, model_call: bool = False) -> None:
        self._rows.append({"id": f"A{len(self._rows) + 1:03d}", "agent": agent, "action": action, "step": f"S{step:02d}" if step else None,
                           "status": "FAILED" if failed else "DONE", "detail": detail, "refs": list(refs), "tool_call": tool_call, "model_call": model_call})

    def to_list(self) -> list[dict[str, Any]]:
        return [dict(row) for row in self._rows]
