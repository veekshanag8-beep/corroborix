"""Was the change history of a component really examined?

"No change explains it" may be said only if the history is COMPLETE: records show that the changes to the component and to
everything known to feed it would have been seen. That a log is the only one, or that it lists other services, shows nothing.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import PurePosixPath
from typing import Any, Literal

from corroborix.intake.model import Observation, norm
from corroborix.intake.parse import kind_hints, parse_time
from corroborix.topology import DependencyGraph, same_component

from .facts import is_health

# RETRIEVED: a log that was read records changes to it. EXAMINED: a log that states that it covers it, or is its own, was read and holds none.
# OUT_OF_PERIOD: only a log that states another period covers it. NOT_COVERED: nothing that was read says that it covers it.
State = Literal["RETRIEVED", "EXAMINED", "OUT_OF_PERIOD", "NOT_COVERED"]
Coverage = Literal["COMPLETE", "PARTIAL", "UNKNOWN"]


@dataclass
class History:
    component: str = ""
    states: dict[str, State] = field(default_factory=dict)  # the component, and everything that is known to feed it
    unrelated: int = 0  # changes on record to anything else
    sources: int = 0
    mapped: bool = False  # does a dependency record name the component? If not, what feeds it is not known
    unread: list[str] = field(default_factory=list)  # sources that may hold a relevant change or dependency and were not read, or could not be

    @property
    def coverage(self) -> Coverage:
        """UNKNOWN if nothing shows whether any relevant change would have been seen."""

        seen = [state in ("RETRIEVED", "EXAMINED") for state in self.states.values()]
        if not any(seen):
            return "UNKNOWN"
        return "COMPLETE" if all(seen) and self.mapped and not self.unread else "PARTIAL"

    @property
    def complete(self) -> bool:
        return self.coverage == "COMPLETE"

    def gaps(self) -> list[str]:
        """What keeps it from being complete, in words."""

        found = [f"no change log that was read covers {name}" if state == "NOT_COVERED" else f"the change log of {name} states a period that does not cover the failure, or that cannot be read"
                 for name, state in self.states.items() if state in ("NOT_COVERED", "OUT_OF_PERIOD")]
        if self.states and not self.mapped:
            found.append(f"no dependency record says what feeds {self.component}")
        if self.unread:
            found.append(f"{len(self.unread)} source(s) that may hold a relevant change or dependency were not read, or could not be: {', '.join(self.unread[:3])}")
        return found

    def to_dict(self) -> dict[str, Any]:
        return {"component": self.component, "coverage": self.coverage, "states": dict(self.states), "missing": self.gaps(), "unrelated_changes": self.unrelated,
                "change_sources_read": self.sources, "dependencies_known": self.mapped, "unread": list(self.unread)}


def _covers(source_id: str, items: Sequence[Observation], names: set[str], incidents: dict[str, set[str]]) -> set[str]:
    """The components whose changes this source would show, as far as records establish it."""

    changed = {item.comp for item in items if item.kind == "change" and item.comp}
    stated = {norm(str(name)) for item in items for name in item.data.get("change_scope") or ()} - {""}
    if stated:
        return changed | stated
    file, _, _ = source_id.rpartition("/")
    if file in incidents:
        return changed | incidents[file]  # the list that belongs to the record of the incident
    own = {item.origin for item in items if item.origin and not item.origin.startswith("file:")} & names
    if not own:
        own = {name for part in re.split(r"[/.#]", source_id) if (name := norm(part)) in names and not ("-" not in name and kind_hints(name))}
    # An owner speaks for a source only as long as its records do not name somebody else alone.
    return changed if changed and not own & changed else changed | own


def _reaches(items: Sequence[Observation], since: datetime | None, onset: datetime | None) -> bool:
    """A log that states its period has to reach from the last time that the component worked to the failure. A period that cannot be read shows nothing."""

    for item in items:
        if item.data.get("scope_unclear"):
            return False
        start, end = parse_time(item.data.get("scope_from")), parse_time(item.data.get("scope_to"))
        if end and onset and end < onset or start and (since or onset) and start > (since or onset):  # type: ignore[operator]
            return False
    return True


def review(component: str, observations: Sequence[Observation], graph: DependencyGraph, onset: datetime | None = None) -> History:
    sources: dict[str, list[Observation]] = defaultdict(list)
    for item in observations:
        if not item.flagged and (item.kind == "change" or item.data.get("empty_source") == "change" or "change_scope" in item.data):
            sources[item.source_id].append(item)
    names = {item.comp for item in observations if item.comp and item.kind != "note"} | set(graph.names)
    incidents: dict[str, set[str]] = defaultdict(set)
    for item in observations:
        file = item.source_id.rpartition("/")[0]
        if item.kind == "signal" and item.comp and PurePosixPath(file).suffix:
            incidents[file].add(item.comp)
    worked = max((item.ts for item in observations if item.kind == "run" and item.ts and (onset is None or item.ts < onset)
                  and same_component(item.component, component) and is_health(item)), default=None)
    covered, late = set[str](), set[str]()
    for source_id, items in sources.items():
        (covered if _reaches(items, worked, onset) else late).update(_covers(source_id, items, names, incidents))
    wanted = {norm(component), *(norm(name) for name in graph.ancestors(component))} - {""}
    changes = [item for items in sources.values() for item in items if item.kind == "change"]
    recorded = {item.comp for item in changes}
    states: dict[str, State] = {name: "NOT_COVERED" if name not in covered | late else "OUT_OF_PERIOD" if name not in covered else
                                "RETRIEVED" if name in recorded else "EXAMINED" for name in sorted(wanted)}
    return History(component, states, sum(item.comp not in wanted for item in changes), len(sources), graph.knows(component))


__all__ = ["Coverage", "History", "State", "review"]
