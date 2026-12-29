"""Observe, ask the weakest open question, read one source, reassess, repeat.

The loop can only list sources and read them. It has no other capability.

A bundle is frozen before the loop starts. Of a live system only the addresses are known, and a read
sends one GET request (``intake/live.py``), so what is fetched is what the loop decided to read.

``collector`` reads, ``ledger`` remembers the hypotheses, ``planner`` orders the questions and
sources, ``quality`` decides whether to go on. What the evidence means is decided in ``reasoning``.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass, field
from typing import Any

from corroborix.intake.model import OTHER, UNKNOWN, EvidenceStore, Observation, Source, norm
from corroborix.intake.parse import kind_hints
from corroborix.reasoning.assess import Assessment, Gap, assess
from corroborix.reasoning.causal import describe_change, identifiers
from corroborix.reasoning.facts import error_text
from corroborix.reasoning.stability import stability
from corroborix.topology import declared, unite

from .actions import ActionLog
from .collector import Collector, Fetched, utc_now
from .ledger import Ledger
from .planner import Planner, Question, RulePlanner, owners
from .quality import Quality, fingerprint, stop

DEFAULT_BUDGET = 20
# One operation, reading, named after what is asked for.
TOOLS = {"signal": "read_alert", "log": "read_logs", "run": "read_runs", "metric": "read_metrics", "change": "read_changes", "config": "read_config", "trace": "read_traces",
         "edge": "read_dependencies", "quality": "read_quality_results", "schema": "read_schema", "code": "read_code_changes", "context": "read_past_incidents"}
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
    gap: str = ""
    outcome: str = "READ"
    evidence: list[str] = field(default_factory=list)
    provenance: dict[str, Any] = field(default_factory=dict)
    hypotheses_before: dict[str, str] = field(default_factory=dict)
    hypotheses_after: dict[str, str] = field(default_factory=dict)
    changes: list[dict[str, Any]] = field(default_factory=list)
    changed: bool = False
    then: str = ""
    # Measured, so different on every run. Kept apart from what the step says.
    at: str = ""
    duration_ms: float = 0.0
    tool: str = "read_file"  # which kind of evidence it asked for

    @property
    def id(self) -> str:
        return f"S{self.n:02d}"

    def to_dict(self) -> dict[str, Any]:
        """The step without its measured times, so that the same evidence gives the same record."""

        return {"step": self.n, "id": self.id, "action": "read", "tool": self.tool, "source": self.source, "reason_code": self.gap, "question": self.question, "why": self.why,
                "hypothesis": self.hypothesis, "outcome": self.outcome, "found": self.found, "evidence": self.evidence, "provenance": self.provenance,
                "effect": self.effect, "before": self.before, "after": self.after, "hypotheses_before": self.hypotheses_before,
                "hypotheses_after": self.hypotheses_after, "hypothesis_changes": self.changes, "changed": self.changed, "then": self.then,
                "records": self.records, "instruction_like_records": self.flagged, "planner": self.planner}

    def timing(self) -> dict[str, Any]:
        return {"step": self.id, "at": self.at, "duration_ms": self.duration_ms}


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
    spent: int = 0  # reads in earlier rounds of the same case
    stop: dict[str, Any] = field(default_factory=dict)
    ledger: list[dict[str, Any]] = field(default_factory=list)
    leaders: list[dict[str, Any]] = field(default_factory=list)
    duplicates: list[dict[str, str]] = field(default_factory=list)
    kept: list[str] = field(default_factory=list)  # sources whose evidence an earlier round of the case already paid for
    limit: int | None = None  # for all rounds together
    actions: ActionLog = field(default_factory=ActionLog)

    @property
    def unread(self) -> list[Source]:
        copies = {item["source"] for item in self.duplicates}
        return [item for item in self.sources if item.status == "unread" and item.id not in copies]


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


def _around(result: Assessment, place: str) -> set[str]:
    """The components this incident may be about: where it failed, where it was noticed, and all that feeds either."""

    names = {place, result.entry, *(item.component for item in result.findings)}
    for name in list(names):
        names.update(result.graph.ancestors(name) if name else ())
    return {norm(name) for name in names if name}


def _upstream(result: Assessment, place: str) -> set[str]:
    """What feeds the incident without being reached by it. Its records cannot show who else is affected."""

    reached = {norm(place), *(norm(str(item["component"])) for item in result.graph.impact(place))} if place else set()
    names = {*result.graph.ancestors(place), *result.graph.ancestors(result.entry)} if place else set()
    return {norm(name) for name in names} - reached


def _rivals(result: Assessment, place: str) -> set[str]:
    """Where a rival cause may lie: in what failed, in what raised the alert, or in anything that feeds either.

    What the failure reaches on its way to the alert is left out: a change there cannot have set it off.
    """

    return ({norm(place)} | _around(result, place)) - ({norm(str(item["component"])) for item in result.graph.impact(place)} - {norm(result.entry)} if place else set())


def _questions(result: Assessment, tested: dict[str, Any], names: Sequence[str], ledger: Ledger) -> list[Question]:
    """What could change the verdict or the cause, then what could support or disprove it, then the context."""

    gaps = list(result.gaps)
    primary = result.primary
    place = primary.component if primary else result.entry
    for entry in ledger.open():
        # The reasoning says in words what would settle it. Those words name the kinds of evidence.
        kinds = tuple(dict.fromkeys([*kind_hints(" ".join(entry.missing)), "metric", "log", "run", "trace"]))
        asked = Gap("hypothesis", f"What would settle this? {entry.statement}", kinds, entry.component or place, entry.statement)
        if place and any(norm(place) in norm(name) for name in names):
            asked.strict, asked.witnesses = True, (norm(place),)  # sources are split by component, so only its own or those of the one it failed can tell
        gaps.append(asked)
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
    certain = primary is not None and (primary.grade == "HIGH" or primary.unverified) and result.triage == "CONFIRMED_INCIDENT"
    doubtful = ("change", "log", "run", "quality") if certain or (primary and primary.trigger) else _KNOWN[:-1]
    rival = "Could an unread source hold a rival cause or contradict this?"
    questions = [Question.of(gap) for gap in gaps]
    established = result.triage == "CONFIRMED_INCIDENT"  # before that there is nothing that a rival could have caused
    if established and place:
        questions.append(Question("feeds", f"What feeds {place}? A rival change may lie there.", ("edge",), place, "every competing explanation", strict=True))
        # Each dependency record names the next service up. A cause or a rival change may lie in any of them.
        questions.extend(Question("feeds", f"What feeds {name}, which feeds {place}? A rival change may lie there.", ("edge",), name, "every competing explanation", strict=True)
                         for name in sorted(result.graph.ancestors(place)))
    # The changes made to the component and to what feeds it come before its effects, and other records of them after.
    if established:
        questions.append(Question("refute", rival, ("change",), None, "every competing explanation"))
        # Of the components involved, everything counts, whatever kind a file's name suggests. The likeliest kinds come first.
        questions.append(Question("contradict", "Does anything else about the components involved contradict this?",
                                  tuple(kind for kind in dict.fromkeys((*doubtful, *_KNOWN[:-1])) if kind != "change"), None, "every competing explanation"))
    questions.append(Question("strangers", "Does a component with no known connection hold a rival cause?", doubtful, None, "every competing explanation"))
    if not certain:
        questions.append(Question("unknown", "What does this unnamed source contain?", (), None, "any"))
    questions.append(Question("precedent", "Has this happened before? (Context for the reviewer, never proof.)", ("context",), place, "none"))
    return sorted(questions, key=lambda item: _RANK.get(item.id, _RANK[item.tier]))


# Strangers come last: without a known connection, a disproof there is the least likely.
_RANK = {"VERDICT": 0, "CAUSE": 1, "SUPPORT": 2, "DISPROOF": 3, "CONTEXT": 4, "contradict": 5, "strangers": 6, "unknown": 7, "precedent": 8}


def _assess(observations: Sequence[Observation], collector: Collector, independent: bool) -> tuple[Assessment, tuple[str, ...]]:
    """Diagnose, and do not let the reasoning conclude that no change explains the failure while that is not known.

    It is not known while a source that may hold a relevant change is unread, nor while a change was read of a component
    whose connection to the failure an unread dependency record may hold.
    """

    result = assess(observations, independent=independent)
    known = declared(observations)
    collector.names = {service: {name for name, owner in known.items() if owner == service} for service in set(known.values())}
    if not any(finding.absence for finding in result.findings):
        return result, ()
    involved = _around(result, result.primary.component if result.primary else result.entry)
    unread = _relevant(collector, involved)
    if not unread:
        return result, ()
    result = assess(observations, independent=independent, incomplete=("change",))
    for finding in result.findings:
        finding.past.unread = unread
    return result, ("change",)


def _holding(result: Assessment, collector: Collector, unread: Sequence[Source]) -> set[str]:
    """Unread changes that name what the failure names, such as the missing column. They are read before other changes."""

    if result.triage != "CONFIRMED_INCIDENT" or not result.primary or not result.primary.candidate:
        return set()
    names = {*result.graph.names, result.entry, result.primary.component}
    words = sorted(identifiers(" ".join(error_text(item) for item in result.primary.candidate.hits[:20]), [name for name in names if name]))[:8]
    return {item.id for item in unread if {"change", "code"} & set(item.kinds) and collector.holds(item.id, words)}


def _hold(result: Assessment, left: Sequence[str]) -> bool:
    """A cause is not established while a source that may hold another one, or show that this one was taken back, gave no answer."""

    held = [finding for finding in result.findings if finding.root_status == "IDENTIFIED" and (finding.trigger or finding.absence)]
    for finding in held:
        finding.root_status, finding.grade, finding.unverified = "SUSPECTED" if finding.trigger else "MECHANISM_ONLY", "LOW", False
        finding.root_cause = (f"{finding.root_cause.rstrip('.')}. This is a suspicion: {len(left)} source(s) that may hold a relevant change or dependency were not read, "
                              f"or could not be: {', '.join(left[:3])}.")
    return bool(held)


def _relevant(collector: Collector, involved: Collection[str], *, alike: bool = True) -> list[str]:
    """Unread sources that may hold a change to a component involved, or a dependency that shows which components these are."""

    maybe = {*involved, *(collector.alike(involved) if alike else ())}  # a similar name may stand for the same service, which nothing declares or denies
    unread = collector.unread()
    links = [item.id for item in unread if "edge" in item.kinds and collector.about(item.id, involved) < UNKNOWN]
    # Whose change is unrelated is known only once the dependencies of the components involved were read.
    return [*links, *(item.id for item in unread if {"change", "code"} & set(item.kinds) and (links or collector.about(item.id, maybe) != OTHER))]


def investigate(store: EvidenceStore, *, planner: Planner | None = None, budget: int = DEFAULT_BUDGET, question: str = "",
                focus: Gap | None = None, exclude: Sequence[str] = (), independent: bool = True, spent: int = 0, kept: Sequence[str] = (), time_limit_s: float | None = None,
                clock: Callable[[], str] = utc_now, timer: Callable[[], float] = time.perf_counter) -> Investigation:
    """Run one bounded investigation. The same input and planner give the same result.

    ``budget`` is for this round. ``spent`` says how many reads earlier rounds of the case took, and is only reported.
    ``kept`` names sources that those rounds read: their frozen evidence is there from the start, and is not a new read.
    ``time_limit_s`` is off by default, because with it the result depends on the speed of the machine.
    """

    if budget < 1:
        raise ValueError("the read budget must be at least 1")
    planner = planner or RulePlanner()
    fallback = RulePlanner()
    collector = Collector(store, exclude=exclude, clock=clock, timer=timer)
    ledger, quality, actions = Ledger(), Quality(), ActionLog()
    observations: list[Observation] = []
    steps: list[Step] = []
    held = [name for name in kept if any(item.id == name for item in collector.available())]
    for name in held:
        got = collector.fetch(name)
        observations.extend(got.items)
        actions.add("EVIDENCE_COLLECTOR", "KEEP_SOURCE", f"{len(got.items)} record(s) of an earlier round, from the frozen answer.", refs=[name], failed=not got.items and got.outcome != "EMPTY")
    result, incomplete = _assess(observations, collector, independent)
    ledger.update(0, result, observations)
    tested: dict[str, Any] = stability(observations, result, independent=independent, incomplete=incomplete) if held else {"load_bearing": []}
    names = [item.id for item in store.sources()]
    owned = owners(store.sources())
    began = timer() if time_limit_s is not None else 0.0
    while True:
        unread = collector.available()
        questions = _questions(result, tested, names, ledger)
        code: Any = None
        limit = ""
        choice = None
        if unread and len(steps) >= budget:
            code, limit = "READ_BUDGET", str(budget)
        elif unread and time_limit_s is not None and timer() - began >= time_limit_s:
            code, limit = "TIME_BUDGET", f"{time_limit_s:g}"
        elif unread:
            ordered = quality.order(questions, result)
            if focus and not any(step.hypothesis == "reviewer question" for step in steps):
                ordered.insert(0, Question.of(focus))
            place = result.primary.component if result.primary else result.entry
            state = {"about": collector.about if hasattr(store, "closeness") else None, "origins_read": sorted({item.origin for item in observations if item.origin}), "summary": _summary(result),
                     "observations": observations, "assessment": result, "owners": owned,
                     "holding": _holding(result, collector, unread), "kin": collector.alike(_around(result, place)), "related": _around(result, place), "rivals": _rivals(result, place), "upstream": _upstream(result, place)}
            choice = planner.choose(ordered, unread, state) or fallback.choose(ordered, unread, state)
        if choice is None:
            ending = stop(code, result, questions, quality, collector.sources(), unread, collector.duplicates, limit)
            actions.add("ORCHESTRATOR", "STOP", str(ending["reason"]), refs=[str(ending["code"])])
            if steps:
                steps[-1].then = f"Stopped: {ending['reason']}"
            break
        if steps:
            steps[-1].then = f"Continued: {choice.gap.question}"
        number = len(steps) + 1
        actions.add("ORCHESTRATOR", "CHOOSE_SOURCE", f"{choice.gap.question} {choice.why}", step=number, refs=[choice.source.id], model_call=choice.planner != RulePlanner.name)
        got = collector.fetch(choice.source.id)
        actions.add("EVIDENCE_COLLECTOR", "READ_SOURCE", f"{got.outcome}: {len(got.items)} record(s)." + (f" {got.detail}" if got.detail else ""), step=number,
                    refs=[choice.source.id], failed=got.outcome in ("UNUSABLE", "FAILED", "REJECTED"), tool_call=True)
        before, known, reach = result, ledger.states(), len(result.graph.edges())
        observations.extend(got.items)
        if got.items:
            result, incomplete = _assess(observations, collector, independent)
            if _basis(result) != _basis(before):  # otherwise the replay would remove the same evidence again
                tested = stability(observations, result, independent=independent, incomplete=incomplete)
            actions.add("DIAGNOSIS_GENERATOR", "DIAGNOSE", _summary(result), step=number, refs=sorted(result.primary.cited())[:10] if result.primary else [])
        changes = ledger.update(len(steps) + 1, result, unite(observations)[0])
        actions.add("HYPOTHESIS_EVALUATOR", "UPDATE_HYPOTHESES", f"{len(changes)} status change(s), {len(ledger.states())} explanation(s) in all.", step=number,
                    refs=[str(item["id"]) for item in changes])
        changed = fingerprint(result, ledger.states()) != fingerprint(before, known)
        asked = choice.gap if isinstance(choice.gap, Question) else Question.of(choice.gap)
        quality.note(asked, changed or (asked.tier == "CONTEXT" and len(result.graph.edges()) > reach))
        steps.append(_step(len(steps) + 1, asked, choice.why, choice.planner, got, before, result, known, ledger.states(), changes, changed))
    left = _relevant(collector, _around(result, result.primary.component if result.primary else result.entry))
    # A file of an unknown kind that gave nothing may have been a change log. That is told, and is no reason to doubt a cause.
    blank = [item.id for item in collector.unread() if not item.kinds and item.status != "unread" and item.id not in left]
    for finding in result.findings:
        finding.past.unread = [*left, *blank]  # the report of the history must not call it complete because the answer did not rest on it
    tested = stability(observations, result, independent=independent, incomplete=incomplete)
    place = result.primary.component if result.primary else ""
    # What the failure reaches cannot have set it off, so an unread change there raises no doubt. Nor does one to a service with a similar name:
    # as long as nothing declares the two the same, it would not be accepted as a cause. The history still lists both.
    open_ = _relevant(collector, {norm(name) for name in (place, *result.graph.ancestors(place)) if name}, alike=False) if place else []
    if open_ and _hold(result, open_):
        actions.add("DIAGNOSIS_GENERATOR", "DIAGNOSE", "Held back as a suspicion, because relevant changes were not read.", refs=open_[:10])
        ledger.update(len(steps), result, unite(observations)[0])
    if ending["code"] == "READ_BUDGET" and spent:
        ending["reason"] = f"The read budget of {spent + budget} was used up: {spent} read(s) in earlier rounds and {budget} in this one."
    return Investigation(result, observations, steps, tested, collector.sources(), ending["reason"], budget, planner.usage(), question, spent,
                         ending, ledger.to_list(), ledger.leaders, collector.duplicates, kept=held, actions=actions)


def _step(number: int, asked: Question, why: str, by: str, got: Fetched, before: Assessment, after: Assessment, known: dict[str, str],
          now: dict[str, str], changes: list[dict[str, Any]], changed: bool) -> Step:
    found = _found(got.items, after) if got.items else f"Not usable: {got.source.status}. {got.detail}".strip()
    return Step(number, asked.question, why, asked.hypothesis or "none yet", got.source.id, by, found, _effect(before, after), _summary(before), _summary(after),
                len(got.items), sum(1 for item in got.items if item.flagged), asked.id, got.outcome, _references(got.items, after), got.provenance, known, now,
                changes, changed, "", got.at, got.duration_ms, tool=TOOLS.get(got.source.kinds[0] if got.source.kinds else "", "read_file"))


def _references(items: Sequence[Observation], result: Assessment) -> list[str]:
    """The records of this read that the answer cites. If it cites none, the first one, so that a reviewer can open what was read."""

    cited = {i for finding in result.findings for i in finding.cited()} | set(result.evidence)
    return [item.id for item in items if item.id in cited][:5] or [item.id for item in items[:1]]
