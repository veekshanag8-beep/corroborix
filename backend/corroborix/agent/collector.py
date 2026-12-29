"""Read one source safely, once, and say where its records came from.

This is the only part of the loop that touches a store, and all it can do is list and read.
A source that fails is a result to report, never a reason to stop and never a reason to guess.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from pathlib import PurePosixPath
from typing import Any, Literal

from corroborix.intake.model import UNKNOWN, EvidenceStore, Observation, Source

Outcome = Literal["READ", "EMPTY", "UNUSABLE", "FAILED", "REJECTED"]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


@dataclass
class Fetched:
    source: Source
    outcome: Outcome
    items: list[Observation]
    detail: str
    at: str
    duration_ms: float
    provenance: dict[str, Any] = field(default_factory=dict)


class Collector:
    """Remembers what was asked for, so nothing is read twice, and finds copies before they cost a read."""

    def __init__(self, store: EvidenceStore, *, exclude: Sequence[str] = (), clock: Callable[[], str] = utc_now,
                 timer: Callable[[], float] = time.perf_counter) -> None:
        self._store, self._excluded = store, set(exclude)
        self._clock, self._timer = clock, timer
        self._tried: dict[str, str] = {}  # source ID -> why it failed, or nothing
        self._read: list[tuple[Source, bool]] = []  # with whether every record names its own component
        self.names: dict[str, set[str]] = {}  # other names that a record declares for a component
        self.duplicates: list[dict[str, str]] = []
        self._held: dict[tuple[str, str], bool] = {}

    def sources(self) -> list[Source]:
        """Every source with its true state, including failures that the store itself did not record."""

        return [replace(item, status="unreadable", detail=reason) if (reason := self._tried.get(item.id, "")) else item
                for item in self._store.sources()]

    def unread(self) -> list[Source]:
        """What exists but was not read, for whatever reason, copies aside."""

        known = {item["source"] for item in self.duplicates}
        return [self._with_kinds(item) for item in self.sources() if item.id not in known and (item.status in ("unread", "unreadable", "missing", "unsupported") or item.status == "empty" and not item.retrieved_at)]

    def available(self) -> list[Source]:
        """What may still be read: permitted, not tried before, and not a copy of something already read."""

        known = {item["source"] for item in self.duplicates}
        found = []
        for item in self._store.sources():
            if item.status != "unread" or item.id in self._excluded or item.id in self._tried or item.id in known:
                continue
            original = next((source for source, named in self._read if _copy(source, item, named)), None)
            if original:
                self.duplicates.append({"source": item.id, "same_as": original.id, "sha256": item.sha256})
            else:
                found.append(self._with_kinds(item))
        return found

    def _with_kinds(self, source: Source) -> Source:
        """A file whose name says nothing is known by what its sections are called."""

        look = getattr(self._store, "kinds_inside", None)
        return source if source.kinds or not look else replace(source, kinds=look(source.id))

    def about(self, source_id: str, components: Collection[str]) -> int:
        """How close the source is to these components. A store without an index does not know."""

        look = getattr(self._store, "closeness", None)
        asked = {*components, *(other for name in components for other in self.names.get(name, ()))}
        return look(source_id, asked) if look else UNKNOWN

    def holds(self, source_id: str, words: Collection[str]) -> bool:
        """Does an unread source name what the failure names? Asked once for each name."""

        look = getattr(self._store, "holds", None)
        if look is None:
            return False
        for word in words:
            if (source_id, word) not in self._held:
                self._held[source_id, word] = look(source_id, (word,))
        return any(self._held[source_id, word] for word in words)

    def alike(self, components: Collection[str]) -> set[str]:
        """Names that may stand for one of these components, although nothing declares it."""

        look = getattr(self._store, "alike", None)
        return look(components) if look else set()

    def fetch(self, source_id: str) -> Fetched:
        if source_id in self._tried or source_id in self._excluded:
            raise ValueError("this source was already asked for or is excluded")
        at, began = self._clock(), self._timer()
        items: list[Observation] = []
        error = ""
        try:
            items = list(self._store.read(source_id))
        except Exception as exc:  # any store may fail in its own way. Its message may hold private data, so only the type is kept
            error = f"The read failed ({type(exc).__name__})."
        spent = round(max(0.0, self._timer() - began) * 1000, 1)
        source = next(item for item in self._store.sources() if item.id == source_id)
        outcome: Outcome = "READ"
        if error:
            outcome = "FAILED"
        elif any(item.source_id != source_id for item in items):
            items, outcome, error = [], "REJECTED", "Its records name another source, so none was used."
        elif not items:
            outcome = "EMPTY" if source.status in ("empty", "read") else "UNUSABLE"
            error = "It returned nothing and gave no reason." if source.status == "unread" else ""
        self._tried[source_id] = error
        if error:
            source = replace(source, status="unreadable", detail=error)
        if items:
            self._read.append((source, all(item.component and item.kind != "code" and "file_stem" not in item.data for item in items)))
        origins = sorted({item.origin for item in items if item.origin})
        provenance = {"locator": source.locator, "sha256": source.sha256, "emitter": source.emitter, "lineage": source.lineage, "origins": origins, "via": source.via, "requests": source.requests,
                      "verified": bool(source.sha256 and items)}
        return Fetched(source, outcome, items, source.detail, at, spent, provenance)


def _copy(read: Source, other: Source, named: bool) -> bool:
    """Is ``other`` the same evidence as a source already read?

    An equal hash is not enough. Sections of one file share its hash, and equal files of two services
    are two facts when only the path says whose they are.
    """

    if not other.sha256 or read.sha256 != other.sha256 or read.id != read.locator or other.id != other.locator:
        return False
    # A copy without a declared origin adds nothing to one that has it. The other way round, it does.
    if read.kinds != other.kinds or other.emitter not in (None, read.emitter) or other.lineage not in (None, read.lineage):
        return False
    return named or PurePosixPath(read.locator) == PurePosixPath(other.locator)
