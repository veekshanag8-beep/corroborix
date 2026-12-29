"""Decide what to read next. The default planner is a set of plain, repeatable rules.

First the question, then the source:

1. Questions are asked in order of what their answer could change: the verdict, the cause, the
   support for it, rival changes, the context, and last whatever else might contradict it. Inside one group the order is the one that
   the reasoning gives, weakest link first.
2. For a question, a source that belongs to an unrelated component comes last. When the question is
   who else is affected, it is what lies upstream that comes last. Then count: a new
   origin if the question is about agreement, how well the kind of evidence fits, whether the
   source names the component, how many other open questions it could answer, whether its origin
   is declared, its size, its name.

This is an order, not a measure of information. It rests on the names of sources, because their
contents are not known before they are read, so a misleading name can mislead it.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import PurePosixPath
from typing import Any, Literal, Protocol

from corroborix.intake.model import MENTIONED, OTHER, UNKNOWN, Source, norm
from corroborix.intake.parse import kind_hints
from corroborix.reasoning.assess import Gap

Tier = Literal["VERDICT", "CAUSE", "SUPPORT", "DISPROOF", "CONTEXT"]
_TIERS: dict[str, Tier] = {
    "reviewer": "VERDICT", "signal": "VERDICT", "failure": "VERDICT", "second_origin": "SUPPORT", "trigger_origin": "SUPPORT", "fragile": "SUPPORT",
    "feeds": "DISPROOF", "refute": "DISPROOF", "contradict": "DISPROOF", "strangers": "DISPROOF", "unknown": "DISPROOF", "impact": "CONTEXT", "callers": "CONTEXT", "precedent": "CONTEXT"}
_MENTION = OTHER
_FAR = _MENTION + 2
_AGREEMENT = ("second_origin", "trigger_origin", "fragile")


@dataclass
class Question(Gap):
    """An open question, and whose sources may answer it."""

    # near: only sources that may belong to the incident. any: strangers too, but last.
    reach: Literal["near", "any"] = "any"

    @classmethod
    def of(cls, gap: Gap, reach: Literal["near", "any"] = "any") -> "Question":
        return cls(gap.id, gap.question, gap.kinds, gap.component, gap.hypothesis, gap.strict, gap.witnesses, reach)

    @property
    def tier(self) -> Tier:
        return _TIERS.get(self.id, "CAUSE")

    @property
    def key(self) -> tuple[str, str, str]:
        return self.id, norm(self.component), self.hypothesis if self.id == "hypothesis" else ""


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


# Words in a path that say what a file is, or who collected it, but not whose evidence it holds.
_SHARED = {"log", "logs", "event", "events", "app", "application", "service", "services", "all", "output", "system", "main", "data", "evidence", "raw", "pipeline",
           "platform", "cluster", "export", "exports", "prometheus", "grafana", "datadog", "monitor", "monitoring", "collector", "manifest", "bundle", "case", "infra"}


def owners(sources: Sequence[Source]) -> dict[str, str]:
    """The component that a source's path names, where it names one."""

    found: dict[str, list[str]] = {}
    for source in sources:
        if source.id != source.locator:
            continue  # a section of one file that holds the whole incident
        path = PurePosixPath(source.locator)
        found[source.id] = [norm(part) for part in (*path.parts[:-1], path.name.split(".")[0])]
    # A folder around everything says nothing about any one source.
    common = set.intersection(*(set(parts) for parts in found.values())) if len(found) > 1 else set()
    owned = {key: next((part for part in parts if part and part not in common and part not in _SHARED and not kind_hints(part)
                        and not re.fullmatch(r"[\d-]+", part)), "") for key, parts in found.items()}
    return {key: owner for key, owner in owned.items() if owner}


def _names(owner: str, component: str) -> bool:
    return bool(owner and component) and (component in owner or owner in component)


class RulePlanner:
    """Answer the weakest open question with the most relevant source not read yet."""

    name = "rules"

    def choose(self, gaps: Sequence[Gap], unread: Sequence[Source], state: dict[str, Any]) -> Choice | None:
        seen = set(state.get("origins_read", []))
        owned: dict[str, str] = state.get("owners") or {}
        related, upstream = set(state.get("related") or ()), set(state.get("upstream") or ())
        rivals = set(state.get("rivals") or related)
        named = set(state.get("holding") or ())  # unread changes that name what the failure names
        about, kin = state.get("about"), set(state.get("kin") or ())
        for gap in gaps:
            place = {norm(gap.component)} - {""}

            def distance(source: Source, gap: Gap = gap, place: set[str] = place) -> int:
                """The component asked about first, then others involved, then what does not say, and what is only about others last."""

                if about is None:
                    return 0 if self._near(gap, source, owned, rivals if gap.id == "refute" else related) else _FAR
                first = about(source.id, place) if place else UNKNOWN
                if first < MENTIONED:
                    return first
                known = rivals if gap.id == "refute" else related | place
                close = about(source.id, known) if known else UNKNOWN
                # A record that belongs to a component involved comes before any record that only mentions one.
                return MENTIONED + close if close < MENTIONED else _MENTION if MENTIONED in (first, close) or kin and about(source.id, kin) < MENTIONED else _MENTION + 1 if close == UNKNOWN else _FAR
            # Who else is affected is told by what lies downstream, known or not. What feeds the incident cannot tell.
            near = {source.id: not any(_names(owned.get(source.id, ""), name) for name in upstream) if gap.id in ("impact", "callers")
                    else distance(source) < _FAR for source in unread}
            fitting = [source for source in unread if (self._fits(gap, source) or about and gap.strict and self._fits(replace(gap, strict=False), source)
                                                       and about(source.id, place) < MENTIONED) and (near[source.id] or getattr(gap, "reach", "any") != "near")]
            if not fitting:
                continue
            others = [other for other in gaps if other is not gap and other.id not in ("refute", "contradict", "strangers", "precedent")]
            source = min(fitting, key=lambda item: (
                not near[item.id], item.id not in named if "change" in gap.kinds[:2] else False, distance(item) if about else 0, *self._distance(gap, item, seen), -sum(self._fits(other, item) and self._near(other, item, owned, related) for other in others),
                not item.emitter, item.size, item.id))
            kind = next((k for k in gap.kinds if k in source.kinds[:2]), "")
            fresh = gap.id in _AGREEMENT and norm(source.emitter) not in seen
            return Choice(source, gap, (f"{source.id} should hold {_PLURAL.get(kind, kind)}" if kind else f"The name of {source.id} does not say what it holds")
                          + (f" for {gap.component}" if gap.component and norm(gap.component) in norm(source.id) else "")
                          + (", from an origin not read yet" if kind and fresh else "") + ".")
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
    def _fits(gap: Gap, source: Source) -> bool:
        if gap.id == "unknown":
            return not source.kinds
        if not set(source.kinds[:2]) & set(gap.kinds):
            return False
        return not gap.strict or norm(gap.component) in norm(source.id) or any(name in norm(source.id) for name in gap.witnesses)

    @staticmethod
    def _near(gap: Gap, source: Source, owned: dict[str, str], related: set[str]) -> bool:
        """Could this source be about the incident, as far as its name and the known dependencies tell?"""

        owner = owned.get(source.id, "")
        if not owner:
            return True
        known = {name for name in (*related, norm(gap.component), *gap.witnesses) if name}
        return not known or any(_names(owner, name) for name in known)

    @staticmethod
    def _distance(gap: Gap, source: Source, seen: set[str]) -> tuple[float]:
        position = min((gap.kinds.index(kind) + (0 if index == 0 else 0.6) for index, kind in enumerate(source.kinds[:2])
                        if kind in gap.kinds), default=99.0)
        if gap.component and norm(gap.component) and norm(gap.component) in norm(source.id):
            position -= 0.5
        elif any(name and name in norm(source.id) for name in gap.witnesses):
            position -= 0.4
        if gap.id in _AGREEMENT and source.emitter and norm(source.emitter) in seen:
            position += 2
        return (position,)

    def usage(self) -> dict[str, Any]:
        return {"provider": None, "model": None, "calls": 0, "input_tokens": 0, "output_tokens": 0}


_PLURAL = {"log": "logs", "metric": "metrics", "change": "change records", "config": "configuration", "run": "run history",
           "schema": "schemas", "quality": "data-quality results", "edge": "dependencies", "trace": "traces", "code": "code changes",
           "signal": "the alert", "context": "past incidents or notes"}
