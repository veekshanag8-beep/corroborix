"""Evidence model shared by recorded bundles and live read-only sources."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from functools import cached_property, lru_cache
from typing import Any, Literal, Protocol

from corroborix.security import SanitizeReport

Kind = Literal[
    "signal", "log", "metric", "change", "config", "run", "schema", "quality",
    "edge", "trace", "code", "context", "note",
]


# Fields by which a record declares other names of its component: a copy of it, where it runs, or an alias.
COPY_OF = ("pod", "pod_name", "podname", "instance", "instance_name", "instance_id", "container", "container_name", "deployment_name")
WHERE = ("environment", "env", "stage", "deployment_environment", "deployment.environment")
ALSO = ("alias", "aliases", "also_known_as", "aka")

# How close a source is to a component, by its index: its own records, a text that names it, another's records that
# name it, no sign of whose it is, or the records of others that do not name it.
OWN, UNSIGNED, MENTIONED, UNKNOWN, OTHER = range(5)


@lru_cache(maxsize=16_384)
def norm(name: str | None) -> str:
    """Comparable component name: case and separators do not matter."""

    return re.sub(r"[\s_.\-/]+", "-", (name or "").strip().lower()).strip("-")


@dataclass(frozen=True)
class Observation:
    """One sanitised record. ``id`` is the citation used by every claim."""

    id: str
    kind: Kind
    source_id: str
    ts: datetime | None = None
    component: str | None = None
    text: str = ""
    data: dict[str, Any] = field(default_factory=dict)
    # Instruction-like text. Kept for the reviewer, never allowed to support a claim.
    flagged: bool = False
    # Who produced the record. Records with one origin are one witness.
    origin: str = ""

    @cached_property
    def comp(self) -> str:
        return norm(self.component)


@dataclass
class Source:
    """One readable piece of evidence, known by name before it is read."""

    id: str
    locator: str
    kinds: tuple[str, ...] = ()
    sha256: str = ""
    size: int = 0
    emitter: str | None = None
    lineage: str | None = None
    status: Literal["unread", "read", "empty", "unreadable", "unsupported", "missing"] = "unread"
    detail: str = ""
    retrieved_at: str | None = None
    records: int = 0
    masked: dict[str, int] = field(default_factory=dict)
    injections: int = 0
    via: str = "file"  # how it was read: a file of the case, or "GET <address>"
    requests: int = 0  # how many requests were sent for it in this round

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_id": self.id, "locator": self.locator, "kinds": list(self.kinds),
            "sha256": self.sha256, "size_bytes": self.size, "emitter": self.emitter,
            "lineage": self.lineage, "status": self.status, "detail": self.detail,
            "retrieved_at": self.retrieved_at, "records": self.records,
            "masked": self.masked, "instruction_like_records": self.injections, "via": self.via,
        }


class EvidenceStore(Protocol):
    """What the investigation loop may do: list sources and read one. Nothing else."""

    name: str
    mode: str

    def sources(self) -> list[Source]: ...

    def read(self, source_id: str) -> list[Observation]: ...

    def sanitize_report(self) -> SanitizeReport: ...
