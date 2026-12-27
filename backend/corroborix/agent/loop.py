"""Observe, ask the weakest open question, read one source, reassess, repeat.

The loop can only list sources and read them. It has no other capability.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from corroborix.intake.model import EvidenceStore, Observation, Source, norm
from corroborix.reasoning.assess import Assessment, Gap, assess
from corroborix.reasoning.causal import describe_change
from corroborix.reasoning.stability import stability

from .planner import Choice, Planner, RulePlanner

DEFAULT_BUDGET = 20
_KNOWN = ("signal", "log", "run", "metric", "change", "quality", "schema", "trace", "config", "code", "edge", "context")


@dataclass
class Step:
    n: int
    question: str
    why: str
    hypothesis: str
    source: str
    planner: str
    found: str
    effect: str
    before: str
    after: str
    records: int = 0
    flagged: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {"step": self.n, "action": "read", "source": self.source, "question": self.question, "why": self.why,
                "hypothesis": self.hypothesis, "found": self.found, "effect": self.effect, "before": self.before,
                "after": self.after, "records": self.records, "instruction_like_records": self.flagged, "planner": self.planner}


@dataclass
class Investigation:
    assessment: Assessment
    observations: list[Observation]
    steps: list[Step]
    stability: dict[str, Any]
    sources: list[Source]
    stopped: str
    budget: int
    usage: dict[str, Any] = field(default_factory=dict)
    question: str = ""

    @property
    def unread(self) -> list[Source]:
        return [item for item in self.sources if item.status == "unread"]


def _summary(result: Assessment) -> str:
    primary = result.primary
    if result.triage != "CONFIRMED_INCIDENT" or primary is None:
        return result.triage
    name = primary.mechanism.id if primary.mechanism else "unexplained failure"
    cause = f" caused by {describe_change(primary.trigger.change)}" if primary.trigger else ""
    return f"{primary.component}: {name}{cause} [{primary.grade} {primary.score:.2f}]"


def _found(items: Sequence[Observation], result: Assessment) -> str:
    if not items:
        return "Nothing readable."
    ids = {item.id for item in items}
    cited = [i for finding in result.findings for i in finding.cited() if i in ids]
    failing = sum(1 for item in result.failures if item.id in ids)
    text = f"{len(items)} record(s)"
    if failing:
        text += f", {failing} showing failure"
    return text + (f"; {len(set(cited))} now cited ({', '.join(dict.fromkeys(cited[:3]))})." if cited else "; none cited yet.")


def _effect(before: Assessment, after: Assessment) -> str:
    old, new = before.primary, after.primary
    if before.triage != after.triage:
        return f"Verdict moved from {before.triage} to {after.triage}."
    if (old is None) != (new is None):
        return "A first explanation was formed." if new else "The earlier explanation was withdrawn."
    if old is None or new is None:
        return "No change to the verdict."
    if old.key[:2] == new.key[:2] and new.key[2] and not old.key[2]:
        return "Found what set off the failure."
    if old.key != new.key:
        return "The leading explanation changed."
    if new.score > old.score:
        gained = [n["criterion"] for o, n in zip(old.rubric, new.rubric) if n["earned"] > o["earned"]]
        return f"Supports the explanation: {', '.join(gained) or 'higher score'}."
    if new.score < old.score:
        return "Weakens the explanation."
    if len(new.ruled_out) > len(old.ruled_out):
        return f"Ruled out {len(new.ruled_out) - len(old.ruled_out)} other change(s)."
    return "Consistent with the explanation; no change to its grade."


def _basis(result: Assessment) -> tuple[object, ...]:
    primary = result.primary
    return (result.triage, primary.key, primary.grade, tuple(sorted(primary.cited()))) if primary else (result.triage,)


def _next_gaps(result: Assessment, tested: dict[str, Any], names: Sequence[str]) -> list[Gap]:
    """Weakest link first, then whatever the stability test shows, then attempts to disprove."""

    gaps = list(result.gaps)
    primary = result.primary
    place = primary.component if primary else result.entry
    if primary and tested.get("load_bearing"):
        gaps.append(Gap("fragile", f"The diagnosis rests on {', '.join(tested['load_bearing'][:3])}. Does anything else agree?",
                        ("config", "code", "metric", "run", "log", "trace"), place, "stability of the leading explanation"))
    # Where sources are split by component, a question about one is answered by its own.
    candidate = primary.candidate if primary else None
    seen_by = {item.origin for item in [*candidate.hits, *(line.points[-1] for line in candidate.series)] if item.origin} if candidate else set()
    for gap in gaps:
        if not gap.component or gap.id in ("impact", "failure"):
            continue
        if any(norm(gap.component) in norm(name) for name in names):
            gap.strict = True
        elif gap.component == place and any(origin in norm(name) for origin in seen_by for name in names):
            gap.strict, gap.witnesses = True, tuple(sorted(seen_by))  # it has no sources of its own, so ask whoever calls it
    settled = primary is not None and primary.grade == "HIGH" and result.triage == "CONFIRMED_INCIDENT"
    doubtful = ("change", "log", "run", "quality") if settled or (primary and primary.trigger) else _KNOWN[:-1]
    gaps.append(Gap("refute", "Could an unread source hold a rival cause or contradict this?", doubtful, None, "every competing explanation"))
    gaps.append(Gap("precedent", "Has this happened before? (Context for the reviewer, never proof.)", ("context",), place, "none"))
    return gaps


def investigate(store: EvidenceStore, *, planner: Planner | None = None, budget: int = DEFAULT_BUDGET, question: str = "",
                focus: Gap | None = None, exclude: Sequence[str] = (), independent: bool = True) -> Investigation:
    """Run one bounded investigation. The same input and planner give the same result."""

    if budget < 1:
        raise ValueError("the read budget must be at least 1")
    planner = planner or RulePlanner()
    fallback = RulePlanner()
    observations: list[Observation] = []
    steps: list[Step] = []
    result = assess(observations, independent=independent)
    tested: dict[str, Any] = {"load_bearing": []}
    stopped = ""
    excluded = set(exclude)
    while True:
        unread = [item for item in store.sources() if item.status == "unread" and item.id not in excluded]
        if not unread:
            stopped = "Every readable source was read."
            break
        if len(steps) >= budget:
            stopped = f"The read budget of {budget} was used up."
            break
        gaps = _next_gaps(result, tested, [item.id for item in store.sources()])
        if focus and not any(step.hypothesis == "reviewer question" for step in steps):
            gaps.insert(0, focus)
        state = {"origins_read": sorted({item.origin for item in observations if item.origin}), "summary": _summary(result),
                 "observations": observations, "assessment": result}
        choice = planner.choose(gaps, unread, state) or fallback.choose(gaps, unread, state)
        if choice is None:
            unnamed = [item for item in unread if not item.kinds]
            settled = result.primary is not None and result.primary.grade == "HIGH"
            if unnamed and not settled:
                choice = Choice(unnamed[0], Gap("unknown", "What does this unnamed source contain?", (), None, "any"),
                                "Its name does not say what it holds, and questions are still open.")
            else:
                stopped = "No unread source is likely to change the answer."
                break
        items = store.read(choice.source.id)
        before = result
        observations.extend(items)
        result = assess(observations, independent=independent)
        if _basis(result) != _basis(before):  # otherwise the replay would remove the same evidence again
            tested = stability(observations, result, independent=independent)
        source = next(item for item in store.sources() if item.id == choice.source.id)
        steps.append(Step(len(steps) + 1, choice.gap.question, choice.why, choice.gap.hypothesis or "none yet", choice.source.id,
                          choice.planner, _found(items, result) if items else f"Not usable: {source.status}. {source.detail}".strip(),
                          _effect(before, result), _summary(before), _summary(result), len(items),
                          sum(1 for item in items if item.flagged)))
    tested = stability(observations, result, independent=independent)
    return Investigation(result, observations, steps, tested, store.sources(), stopped, budget, planner.usage(), question)
