"""Decide what to read next. The default planner is a set of plain, repeatable rules."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from corroborix.intake.model import Source, norm
from corroborix.reasoning.assess import Gap


@dataclass
class Choice:
    source: Source
    gap: Gap
    why: str
    planner: str = "rules"


class Planner(Protocol):
    name: str

    def choose(self, gaps: Sequence[Gap], unread: Sequence[Source], state: dict[str, Any]) -> Choice | None: ...

    def usage(self) -> dict[str, Any]: ...


class RulePlanner:
    """Answer the weakest open question with the most relevant source not read yet."""

    name = "rules"

    def choose(self, gaps: Sequence[Gap], unread: Sequence[Source], state: dict[str, Any]) -> Choice | None:
        seen = set(state.get("origins_read", []))
        for gap in gaps:
            ranked = sorted((self._distance(gap, source, seen), source.id, source) for source in unread
                            if set(source.kinds[:2]) & set(gap.kinds)
                            and (not gap.strict or norm(gap.component) in norm(source.id) or any(name in norm(source.id) for name in gap.witnesses)))
            if ranked:
                source = ranked[0][2]
                kind = next(k for k in gap.kinds if k in source.kinds[:2])
                return Choice(source, gap, f"{source.id} should hold {_PLURAL.get(kind, kind)}"
                              + (f" for {gap.component}" if gap.component and norm(gap.component) in norm(source.id) else "")
                              + (", from an origin not read yet" if gap.id in ("second_origin", "trigger_origin", "fragile")
                                 and norm(source.emitter) not in seen else "") + ".")
        return None

    def options(self, gaps: Sequence[Gap], unread: Sequence[Source], state: dict[str, Any], limit: int) -> list[Choice]:
        """The rules' answer to each open question in turn: a closed list for another planner to pick from."""

        found: dict[str, Choice] = {}
        for gap in gaps:
            choice = self.choose([gap], [item for item in unread if item.id not in found], state)
            if choice:
                found[choice.source.id] = choice
            if len(found) >= limit:
                break
        return list(found.values())

    @staticmethod
    def _distance(gap: Gap, source: Source, seen: set[str]) -> tuple[float, int]:
        position = min((gap.kinds.index(kind) + (0 if index == 0 else 0.6) for index, kind in enumerate(source.kinds[:2])
                        if kind in gap.kinds), default=99.0)
        if gap.component and norm(gap.component) and norm(gap.component) in norm(source.id):
            position -= 0.5
        elif any(name and name in norm(source.id) for name in gap.witnesses):
            position -= 0.4
        if gap.id in ("second_origin", "trigger_origin", "fragile") and source.emitter and norm(source.emitter) in seen:
            position += 2
        return position, source.size

    def usage(self) -> dict[str, Any]:
        return {"provider": None, "model": None, "calls": 0, "input_tokens": 0, "output_tokens": 0}


_PLURAL = {"log": "logs", "metric": "metrics", "change": "change records", "config": "configuration", "run": "run history",
           "schema": "schemas", "quality": "data-quality results", "edge": "dependencies", "trace": "traces", "code": "code changes",
           "signal": "the alert", "context": "past incidents or notes"}
