"""Data flows along ``upstream -> downstream`` edges, and so do failures."""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable
from dataclasses import dataclass, field
from functools import lru_cache

from corroborix.intake.model import Observation, norm


@lru_cache(maxsize=16_384)
def same_component(left: str | None, right: str | None) -> bool:
    """Equal names, or one extended by an instance or environment suffix."""

    a, b = norm(left), norm(right)
    if not a or not b:
        return False
    if a == b:
        return True
    short, long = sorted((a, b), key=len)
    return len(short) >= 5 and (long.startswith(short + "-") or long.endswith("-" + short))


@dataclass
class DependencyGraph:
    downstream: dict[str, dict[str, str]] = field(default_factory=dict)  # up -> {down: citation}
    names: dict[str, str] = field(default_factory=dict)

    @classmethod
    def build(cls, observations: Iterable[Observation], entry: str = "",
              calls: dict[tuple[str, str], str] | None = None) -> "DependencyGraph":
        graph = cls()
        for item in observations:
            if item.kind == "edge" and not item.flagged and item.data.get("from") and item.data.get("to"):
                ends = [entry if str(item.data[side]) == "@incident" else str(item.data[side]) for side in ("from", "to")]
                graph.add(ends[0], ends[1], item.id)
            elif item.kind == "trace" and not item.flagged:
                caller = item.data.get("caller") or item.data.get("parent_service")
                if isinstance(caller, str) and item.component and not same_component(caller, item.component):
                    graph.add(item.component, caller, item.id)
        for (called, by), citation in (calls or {}).items():  # proved by parent and child spans
            if not same_component(called, by):
                graph.add(called, by, citation)
        return graph

    def add(self, upstream: str, downstream: str, citation: str) -> None:
        a, b = norm(upstream), norm(downstream)
        if a and b and a != b:
            self.names.setdefault(a, upstream)
            self.names.setdefault(b, downstream)
            self.downstream.setdefault(a, {}).setdefault(b, citation)

    def _resolve(self, component: str | None) -> str | None:
        key = norm(component)
        if key in self.names:
            return key
        return next((name for name in sorted(self.names) if same_component(name, key)), None)

    def knows(self, component: str | None) -> bool:
        return self._resolve(component) is not None

    def impact(self, component: str | None) -> list[dict[str, object]]:
        """Every downstream component with its distance, path and citations."""

        start = self._resolve(component)
        if start is None:
            return []
        paths: dict[str, list[str]] = {start: [start]}
        cited: dict[str, list[str]] = {start: []}
        queue = deque([start])
        while queue:
            node = queue.popleft()
            for child, citation in sorted(self.downstream.get(node, {}).items()):
                if child not in paths:
                    paths[child] = [*paths[node], child]
                    cited[child] = [*cited[node], citation]
                    queue.append(child)
        return [{"component": self.names[node], "hops": len(path) - 1,
                 "path": [self.names[step] for step in path], "evidence": cited[node]}
                for node, path in paths.items() if node != start]

    def parents(self, component: str | None) -> list[str]:
        """Direct upstream components."""

        target = self._resolve(component)
        return [self.names[a] for a, children in sorted(self.downstream.items()) if target in children]

    def ancestors(self, component: str | None) -> list[str]:
        """Every upstream component, nearest first."""

        found: list[str] = []
        queue = deque(self.parents(component))
        while queue:
            name = queue.popleft()
            if name not in found:
                found.append(name)
                queue.extend(self.parents(name))
        return found

    def path(self, upstream: str | None, downstream: str | None) -> list[str]:
        """Citations along the path between two components; empty when unrelated."""

        target = self._resolve(downstream)
        for item in self.impact(upstream):
            if norm(str(item["component"])) == target:
                return list(item["evidence"])  # type: ignore[call-overload]
        return []

    def edges(self) -> list[dict[str, str]]:
        return [{"from": self.names[a], "to": self.names[b], "evidence": citation}
                for a, children in sorted(self.downstream.items()) for b, citation in sorted(children.items())]
