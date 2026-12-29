"""Assess an incident from the evidence retrieved so far.

``assess`` is a pure function of its observations. The investigation loop calls it
after every read, and the stability check calls it again with evidence removed.
"""

from __future__ import annotations

import re
import statistics
from collections import Counter, defaultdict
from collections.abc import Callable, Collection, Sequence
from functools import lru_cache
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from types import SimpleNamespace
from typing import Any, Literal

from corroborix.independence import IndependenceConfig, classify_origins
from corroborix.intake.model import Observation, norm
from corroborix.intake.parse import number, parse_time
from corroborix.topology import DependencyGraph, naming, relation, same_component, spelled, unite

from .access import refused_resources
from .change_history import History, review
from .causal import CLOCK_SKEW, RANK, Trigger, change_label, change_values, describe_change, examine_change, same_change
from .facts import (BAD_LEVEL, FLAKY_SPELLS, FLAKY_WINDOW, SLOW, UP_IS_BAD, Series, alerted_lines, apply_alert_limits, error_text, failed_at, is_failure,
                    is_health, metric_series, schema_difference, status_of)
from .knowledge import UNEXPLAINED, Mechanism, load_mechanisms
from .traces import TraceStudy, study
from .undone import relevant
from .wording import plain_matches

Triage = Literal["CONFIRMED_INCIDENT", "FALSE_ALARM", "INSUFFICIENT_EVIDENCE"]
RootStatus = Literal["IDENTIFIED", "SUSPECTED", "AMBIGUOUS", "MECHANISM_ONLY", "UNDETERMINED"]
Grade = Literal["HIGH", "MEDIUM", "LOW", "NONE"]


@dataclass
class Link:
    role: Literal["trigger", "mechanism", "symptom", "impact"]
    statement: str
    evidence: list[str]
    component: str | None = None
    at: datetime | None = None


@dataclass
class Gap:
    """An open question, and the kinds of evidence that could answer it."""

    id: str
    question: str
    kinds: tuple[str, ...]
    component: str | None = None
    hypothesis: str = ""
    # Only sources that name the component can answer it.
    strict: bool = False
    # Who reported on the component. They may also hold its records when it keeps none itself.
    witnesses: tuple[str, ...] = ()


# Review policy: this much quiet between two failures makes them separate episodes.
EPISODE_GAP = timedelta(hours=1)


@dataclass
class Recovery:
    """An earlier incident of one component that was over before the current one."""

    component: str
    since: datetime
    at: datetime
    shown_by: list[str]
    failures: list[str]


@dataclass
class Candidate:
    component: str
    mechanism: Mechanism | None
    hits: list[Observation] = field(default_factory=list)
    series: list[Series] = field(default_factory=list)
    facts: list[str] = field(default_factory=list)
    onset: datetime | None = None
    strength: float = 0.0
    schema: dict[str, Any] | None = None

    @property
    def evidence(self) -> list[str]:
        cited = [item.id for item in self.hits] + [i for line in self.series for i in line.evidence]
        return list(dict.fromkeys(cited + (self.schema["evidence"][:4] if self.schema else [])))


@dataclass
class Finding:
    component: str
    mechanism: Mechanism | None
    root_status: RootStatus
    root_cause: str
    chain: list[Link]
    trigger: Trigger | None = None
    self_rooted: str = ""
    demand_growth: dict[str, Any] | None = None
    condition: Observation | None = None  # an upstream dependency already unhealthy
    rivals: list[Trigger] = field(default_factory=list)
    ruled_out: list[Trigger] = field(default_factory=list)
    undecided: list[Trigger] = field(default_factory=list)  # they fit, but the clocks do not show whether they came first
    alternatives: list[Candidate] = field(default_factory=list)
    origins: dict[str, list[str]] = field(default_factory=dict)
    conflicts: list[dict[str, Any]] = field(default_factory=list)
    explains: list[Candidate] = field(default_factory=list)
    candidate: Candidate | None = None
    rubric: list[dict[str, Any]] = field(default_factory=list)
    score: float = 0.0
    grade: Grade = "NONE"
    severity: str = "SEV4"
    severity_reasons: list[str] = field(default_factory=list)
    stable: bool | None = None
    past: History = field(default_factory=History)  # whose changes were examined
    absence: bool = False  # it rests on changes that were looked for and not found
    unverified: bool = False  # everything that HIGH asks for is met, except verified independence

    @property
    def domain(self) -> str:
        if self.mechanism:
            return self.mechanism.domain
        if self.trigger:  # a suspicion, from the kind of change
            kind = f"{self.trigger.change.data.get('change_type', '')} {self.trigger.change.text}".lower()
            if re.search(r"schema|contract", kind):
                return "schema_contract"
            if re.search(r"\bsql|query|dbt", kind):
                return "sql_transformation"
            if re.search(r"deploy|release|code|version|commit|rolled out", kind):
                return "application_defect"
            if re.search(r"config|infra|scal|param", kind):
                return "infrastructure_config"
        return "unknown"

    @property
    def key(self) -> tuple[str, str, str]:
        """What must stay the same for a diagnosis to count as unchanged."""

        cause = self.trigger.change.id if self.trigger else self.condition.id if self.condition else "self" if self.self_rooted or self.demand_growth else ""
        return norm(self.component), self.mechanism.id if self.mechanism else "", cause

    def cited(self) -> list[str]:
        return list(dict.fromkeys(item for link in self.chain for item in link.evidence))


@dataclass
class Assessment:
    triage: Triage
    reasons: list[str]
    findings: list[Finding]
    graph: DependencyGraph
    signals: list[Observation]
    entry: str
    gaps: list[Gap]
    missing: list[str]
    health: list[Observation]
    failures: list[Observation]
    series: list[Series]
    evidence: list[str] = field(default_factory=list)
    traces: TraceStudy = field(default_factory=TraceStudy)
    history: list[Recovery] = field(default_factory=list)  # earlier incidents: kept and shown, but they explain nothing now
    names: dict[str, str] = field(default_factory=dict)  # names that a record declares to stand for another

    @property
    def primary(self) -> Finding | None:
        return self.findings[0] if self.findings else None


# -- independence ----------------------------------------------------------------
def origin_groups(items: Sequence[Observation], *, independent: bool = True) -> list[str]:
    """Distinct recorded witnesses among records, using the Level 1 relation rules.

    With ``independent=False`` every record counts separately. That mode exists only
    for the ablation study.
    """

    if not independent:
        return [item.id for item in items]
    return [group[0].origin or group[0].source_id for group in _witnesses(items)]


def _witnesses(items: Sequence[Observation]) -> list[list[Observation]]:
    """Records grouped so that no two groups are known to depend on each other. That is not proof of independence."""

    groups: list[list[Observation]] = []
    config = IndependenceConfig()
    seen_text: dict[tuple[str, Any], Observation] = {}
    for item in items:
        copied = seen_text.setdefault((item.text, item.ts), item) if item.ts and item.text else item
        reference = _reference(item)
        home = next((group for group in groups if any(
            other is copied and other is not item
            or classify_origins(reference, _reference(other), config)[0] == "DEPENDENT" for other in group)), None)
        if home is None:
            groups.append([item])
        else:
            home.append(item)
    return groups


def _verified_pair(items: Sequence[Observation]) -> bool:
    """Do two witnesses exist whose independence is VERIFIED_INDEPENDENT for every pair of their records?

    UNKNOWN, DECLARED_INDEPENDENT and DEPENDENT are all not enough, as in Level 1.
    """

    config = IndependenceConfig()
    groups = [list({item.origin or item.source_id: _reference(item) for item in group}.values()) for group in _witnesses(items)]
    return any(all(classify_origins(a, b, config)[0] == "VERIFIED_INDEPENDENT" for a in left for b in right)
               for index, left in enumerate(groups) for right in groups[index + 1:])


def _reference(item: Observation) -> SimpleNamespace:
    origin = item.origin or item.source_id
    return SimpleNamespace(source_id=origin, emitter_id=origin, lineage_id=origin)


# -- candidates --------------------------------------------------------------------
def _series_hits(line: Series, mechanism: Mechanism) -> float:
    ratio = line.ratio()
    if mechanism.saturation and mechanism.saturation[0].search(line.name) and ratio is not None \
            and ratio >= mechanism.saturation[1]:
        return 3.0
    if not line.abnormal or not line.sustained:
        return 0.0
    if line.derived:  # the time of a call, whatever words its name contains
        return 2.0 if mechanism.slow_call and mechanism.slow_call.search(line.derived) else 0.0
    for pattern, change, factor in mechanism.metrics:
        if pattern.search(line.name) and line.peak is not None and line.baseline is not None \
                and (change == "either" or change == line.direction):
            low, high = sorted((abs(line.peak), abs(line.baseline)))
            if high >= factor * max(low, 1e-9):
                return 2.0
    return 0.0


def _candidates(usable: list[Observation], failures: list[Observation], series: list[Series], entry: str,
                signals: list[Observation], graph: DependencyGraph, independent: bool) -> list[Candidate]:
    mechanisms = load_mechanisms()
    found: dict[tuple[str, str], Candidate] = {}
    unmatched: dict[str, list[Observation]] = defaultdict(list)
    callers: dict[tuple[str, frozenset[str]], str] = {}

    def candidate(component: str, mechanism: Mechanism | None) -> Candidate:
        key = next((k for k in found if same_component(k[0], component) and k[1] == (mechanism.id if mechanism else "")),
                   (norm(component), mechanism.id if mechanism else ""))
        return found.setdefault(key, Candidate(component, mechanism))

    for item in failures:
        text = error_text(item)
        component = item.component or entry or "unknown"
        matches = [(m.specificity, m) for m in mechanisms if m.evidence.search(text)]
        if item.kind == "quality":
            check = " ".join(str(item.data.get(k, "")) for k in ("check", "check_name", "expectation", "rule", "name", "type"))
            matches += [(m.specificity + 1, m) for m in mechanisms if m.quality_check and m.quality_check.search(check)]
        matches = matches or list(plain_matches(text))
        if not matches:
            unmatched[component].append(item)
            continue
        best = max(score for score, _ in matches)
        if item.kind == "log" and _TURNED_AWAY.search(text) or item.kind == "trace" and _answered(item, failures, {m.id for s, m in matches if s == best}):
            wanted = frozenset(m.id for s, m in matches if s == best)
            if (component, wanted) not in callers:
                callers[component, wanted] = _caller(component, wanted, failures, graph) or component
            component = callers[component, wanted]
        for _, mechanism in {m.id: (s, m) for s, m in matches if s == best}.values():
            candidate(component, mechanism).hits.append(item)
    working = _working(usable) if failures else set()
    for line in series:
        if norm(line.component or entry) in working:
            continue  # its runs succeed while something else is failing outright
        for mechanism in mechanisms:
            weight = _series_hits(line, mechanism)
            if weight:
                item = candidate(line.component or entry or "unknown", mechanism)
                item.series.append(line)
    difference = schema_difference(usable)
    if difference:
        columns = [*difference["removed"], *[c["column"] for c in difference["changed"]]]
        place = next((item.component for item in failures if item.component and any(
            re.search(rf"(?i)\b{re.escape(c)}\b", error_text(item)) for c in columns)), None) \
            or (failures[0].component if failures else None) or difference["component"] or entry or "unknown"
        wanted = "column_missing_or_renamed" if difference["removed"] else "type_changed"
        mechanism = next(m for m in mechanisms if m.id == wanted)
        if failures or signals:
            item = candidate(place, mechanism)
            item.schema = difference
            for failure in failures:
                if same_component(failure.component or entry, place) and any(
                        re.search(rf"(?i)\b{re.escape(c)}\b", error_text(failure)) for c in columns) \
                        and failure not in item.hits:
                    item.hits.append(failure)
    # A provider's own status notice is a witness to the outage, not a second incident.
    outages = [(key, item) for key, item in found.items() if item.mechanism and item.mechanism.id == "cloud_service_degradation" and item.hits]
    for key, notice in outages:
        named = re.compile(rf"(?i)(?<![\w-]){re.escape(notice.component)}(?![\w-])")
        affected = [item for _, item in outages if item is not notice and any(named.search(error_text(hit)) for hit in item.hits)]
        if affected:
            for item in affected:
                item.hits.extend(hit for hit in notice.hits if hit not in item.hits)
            del found[key]
    # A signal alone may name the mechanism, but only as weak, derived evidence.
    for item in list(found.values()):
        stamps = [at for hit in item.hits if (at := failed_at(hit))] + [line.onset for line in item.series if line.onset]
        for line in item.series:
            if line.onset is None and line.points[-1].ts:
                stamps.append(line.points[-1].ts)
        item.onset = min(stamps) if stamps else None
        witnesses = origin_groups([*item.hits, *[line.points[-1] for line in item.series]], independent=independent)
        base = item.mechanism.specificity if item.mechanism else 0
        severe = any(str(hit.data.get("level", "")).upper() in BAD_LEVEL or hit.kind != "log" for hit in item.hits)
        item.strength = base + 0.5 * (min(len(witnesses), 3) - 1) + (0.5 if item.series else 0) \
            + (1.0 if item.schema else 0) + (0.5 if severe else 0) + min(len(item.hits), 5) * 0.02
    for component, items in unmatched.items():
        if any(same_component(c.component, component) for c in found.values()):
            continue
        stamps = [at for hit in items if (at := failed_at(hit))]
        found[(norm(component), "")] = Candidate(component, None, items, onset=min(stamps) if stamps else None, strength=0.5)
    return sorted(found.values(), key=lambda item: (-item.strength, item.onset or datetime.max.replace(
        tzinfo=stamps_zone(item.onset)), item.component))


# A service that turns a request away records its caller's failure, not its own.
_TURNED_AWAY = re.compile(r"(?i)\brequests? (?:was |were )?(?:refused|rejected|denied|throttled)|(?:refus|reject|throttl)(?:ed|ing) (?:a |the )?requests?\b")


def _answered(span: Observation, failures: list[Observation], mechanisms: set[str]) -> bool:
    """A failed span that called nothing that failed: this service gave the error, it did not receive it."""

    own = span.data.get("span_id")
    return mechanisms == {"dependency_outage"} and bool(own and span.data.get("parent_span_id")) and not any(
        other.kind == "trace" and other.data.get("parent_span_id") == own for other in failures)


def _caller(server: str, wanted: frozenset[str], failures: list[Observation], graph: DependencyGraph) -> str | None:
    """The one direct caller that reports the same failure from its own side."""

    direct = {str(hop["component"]) for hop in graph.impact(server) if hop["hops"] == 1}
    callers = {item.component for item in failures if item.component and any(same_component(item.component, name) for name in direct)
               and any(m.id in wanted and m.evidence.search(error_text(item)) for m in load_mechanisms())}
    return callers.pop() if len(callers) == 1 else None


def stamps_zone(value: datetime | None) -> Any:
    from datetime import timezone
    return value.tzinfo if value else timezone.utc


def _working(usable: list[Observation]) -> set[str]:
    """Components whose latest run succeeded."""

    latest: dict[str, Observation] = {}
    for item in usable:
        if item.kind == "run" and item.ts and (item.comp not in latest or item.ts >= latest[item.comp].ts):  # type: ignore[operator]
            latest[item.comp] = item
    return {name for name, item in latest.items() if is_health(item)}


_GENERIC = {"dependency_outage", "network_unreachable", "upstream_data_late", "timeout_misconfigured", "volume_anomaly",
            "compute_saturation", "transformation_logic_changed", "backlog_growth", "null_or_invalid_values", "duplicate_records"}


def _explains(cause: Candidate, effect: Candidate, graph: DependencyGraph) -> bool:
    """Is ``effect`` a downstream consequence of ``cause``?"""

    if same_component(cause.component, effect.component):
        return False
    began = _latest_episode(effect)
    if cause.onset and began and began + timedelta(minutes=2) < cause.onset:
        return False
    generic = effect.mechanism is None or effect.mechanism.id in _GENERIC
    if graph.path(cause.component, effect.component):
        return generic or (cause.mechanism is not None and effect.mechanism is not None
                           and cause.mechanism.id == effect.mechanism.id)
    names = any(re.search(rf"(?i)(?<![\w-]){re.escape(cause.component)}(?![\w-])", error_text(hit)) for hit in effect.hits)
    return generic and names and cause.mechanism is not None


def _latest_episode(item: Candidate) -> datetime | None:
    """When the current run of failures began. An hour of quiet separates it from an older one."""

    stamps = sorted(at for hit in item.hits if (at := failed_at(hit)))
    if item.series or len(stamps) < 2:
        return item.onset
    began = stamps[-1]
    for earlier in reversed(stamps[:-1]):
        if began - earlier > EPISODE_GAP:
            break
        began = earlier
    return began


def _group(candidates: list[Candidate], graph: DependencyGraph) -> list[tuple[Candidate, list[Candidate], list[Candidate]]]:
    """Independent roots, the effects each explains, and same-place alternatives."""

    by_place: list[list[Candidate]] = []
    for item in candidates:
        home = next((group for group in by_place if same_component(group[0].component, item.component)), None)
        home.append(item) if home else by_place.append([item])
    leaders = [group[0] for group in by_place]
    roots = [item for item in leaders if not any(_explains(other, item, graph) for other in leaders if other is not item)]
    roots = roots or leaders[:1]
    result = []
    for root in roots:
        explained = [item for item in leaders if item not in roots and _explains(root, item, graph)]
        # Effects two hops away are explained through an effect already accepted.
        for item in leaders:
            if item not in roots and item not in explained and any(_explains(e, item, graph) for e in explained):
                explained.append(item)
        place = next(group for group in by_place if group[0] is root)
        result.append((root, explained, place[1:]))
    return result


def _second_causes(first: Finding, options: list[Candidate], examine: Callable[[Candidate], Finding]) -> list[Finding]:
    """Other failures of the same component that a different change is shown to have caused.

    Without this, a change that did not cause the first failure would be listed as cleared
    although it caused the second one.
    """

    found: list[Finding] = []
    for item in options:
        known = [first, *found]
        own = {hit.id for hit in item.hits}
        if item.mechanism is None or not own or any(
                other.candidate is item or (other.candidate and own & {hit.id for hit in other.candidate.hits}) for other in known):
            continue
        second = examine(item)
        trigger = second.trigger
        if trigger is None or not (second.root_status == "IDENTIFIED" or (second.root_status == "SUSPECTED" and trigger.plausible)) or any(
                same.change.id == trigger.change.id or same_change(same.change, trigger.change)
                for other in known for same in [*([other.trigger] if other.trigger else []), *other.rivals]):
            continue
        if trigger.rank[0] < RANK["PASS"] and not trigger.shared:
            # The first failure may have set this one off too, so the change is neither blamed nor cleared.
            second.root_status, second.grade = "SUSPECTED", "LOW"
            second.root_cause = (f"{second.root_cause.rstrip('.')}. This is a suspicion: the first failure of {first.component} "
                                 "may have set this one off as well.")
        for other in known:
            other.ruled_out = [t for t in other.ruled_out if t.change.id != trigger.change.id]
            other.undecided = [t for t in other.undecided if t.change.id != trigger.change.id]
            second.ruled_out = [t for t in second.ruled_out if other.trigger is None or t.change.id != other.trigger.change.id]
            other.alternatives = [option for option in other.alternatives if option is not item]
            other.chain = [link for link in other.chain if link.role != "symptom" or not set(link.evidence) <= set(item.evidence)]
        found.append(second)
    return found


def _weigh_dependencies(alerted: Series, series: list[Series], graph: DependencyGraph) -> None:
    """A caller's time is its own work plus its calls, so arithmetic shows which call can be behind a delay.

    A call that added most of the caller's extra time counts even if it only just left its normal range.
    If a call takes k times as long, the caller takes at most k times as long, so one that slowed down
    much less than its caller is not what slowed the caller.
    """

    if alerted.derived or not SLOW.search(alerted.name) or not alerted.baseline or alerted.level is None or alerted.level <= alerted.baseline:
        return
    unit = 1000 if re.search(r"(?i)seconds|_s$|secs?$", alerted.name) and not re.search(r"(?i)milli", alerted.name) else \
        1 if re.search(r"(?i)_ms$|milli", alerted.name) else None
    for line in series:
        if not line.derived or not line.abnormal or not line.baseline or line.level is None or not graph.path(line.component, alerted.component) \
                or same_component(line.component, alerted.component):
            continue
        added = statistics.median(line.values[-3:]) - line.baseline
        if unit and added >= 0.7 * unit * (alerted.level - alerted.baseline):
            line.sustained = True
        elif line.level / line.baseline < 0.7 * alerted.level / alerted.baseline:
            line.abnormal = False


def _off_normal(series: list[Series], signals: list[Observation], entry: str) -> list[Candidate]:
    """One candidate per component whose metrics left their normal range and stayed out."""

    alerted = _alert_metric(signals, series)
    found: dict[str, Candidate] = {}
    lines = [line for line in series if line.abnormal and line.sustained]
    for line in sorted(lines, key=lambda line: (line not in alerted, not SLOW.search(line.name))):
        name = line.component or entry or "unknown"
        item = found.setdefault(norm(name), Candidate(name, None, strength=0.5))
        item.series.append(line)
        item.strength = 1.0 if same_component(name, entry) else item.strength
    for item in found.values():
        # Times worked out from spans say where a delay is. If the component reports metrics itself, those say since when.
        told = [line for line in item.series if not line.derived] or item.series
        item.onset = min((line.onset for line in told if line.onset), default=None)
    return sorted(found.values(), key=lambda item: -item.strength)


# -- triggers -------------------------------------------------------------------------
def _demand_growth(item: Candidate, series: list[Series]) -> dict[str, Any] | None:
    for line in series:
        if line.abnormal and line.sustained or (line.peak and line.baseline and line.peak >= 1.8 * line.baseline):
            if re.search(r"(?i)request|calls|volume|rows?_?in|messages?_?in|qps|rps|traffic|bytes_?(?:processed|scanned)|jobs", line.name) \
                    and not re.search(r"(?i)err|fail|limit|429|5xx|reject", line.name) and line.peak and line.baseline \
                    and line.peak >= 1.5 * line.baseline:
                return {"metric": line.name, "component": line.component, "from": line.baseline, "to": line.peak,
                        "evidence": [line.points[0].id, max(line.points, key=lambda p: p.data["value"]).id]}
    return None


def _shape(item: Candidate) -> str:
    if item.schema:
        parts = []
        if item.schema["removed"]:
            parts.append("missing " + ", ".join(item.schema["removed"][:4]))
        parts += [f"{c['column']} changed from {c['old']} to {c['new']}" for c in item.schema["changed"][:3]]
        if item.schema["added"]:
            parts.append("new " + ", ".join(item.schema["added"][:4]))
        return "received schema: " + "; ".join(parts)
    if item.hits:
        best = max(item.hits, key=lambda hit: (hit.kind in ("log", "trace"), bool(item.mechanism and item.mechanism.evidence.search(hit.text)),
                                               str(hit.data.get("level", "")).upper() in BAD_LEVEL))
        return _quote(best)
    line = item.series[0]
    ratio = line.ratio()
    return f"{line.name} reached {ratio:.0%}" if ratio is not None and item.mechanism and item.mechanism.saturation else \
        f"{line.name} moved from {line.baseline:g} to {line.peak:g}"


def _quote(item: Observation, limit: int = 180) -> str:
    text = str(item.data.get("message") or item.data.get("error_message") or item.data.get("error") or item.text)
    message = re.sub(r"^\S*\d{4}-\d\d-\d\d\S*\s+(?:[A-Z]+\s+)?", "", text.strip())
    message = re.sub(r"\s+", " ", message)
    return message[:limit] + ("..." if len(message) > limit else "")


def _finding(root: Candidate, effects: list[Candidate], alternatives: list[Candidate], usable: list[Observation],
             series: list[Series], graph: DependencyGraph, signals: list[Observation], have: set[str],
             independent: bool) -> Finding:
    changes = [item for item in usable if item.kind == "change"]
    options, undoings = [root, *alternatives], relevant(usable)
    chosen, triggers = root, []
    best_rank: tuple[int, int, int, float] | None = None
    for option in options:
        if option.strength < root.strength - 1.6:
            continue
        examined = [examine_change(change, option.mechanism or UNEXPLAINED, option.component, option.hits, option.onset, usable, series, graph, undoings)
                    for change in changes]
        accepted = [item for item in examined if item.accepted]
        rank = max(((*item.rank, option.strength) for item in accepted), default=(0, 0, 0, option.strength))
        # A better-supported mechanism wins unless another one is proved by its trigger.
        # Between equally good readings of one error, the one with a fitting trigger wins.
        if best_rank is None or (rank[0] == RANK["PASS"] and rank[:2] > best_rank[:2]) or (
                rank[0] > 0 and best_rank[0] == 0 and option.strength >= root.strength - 0.1):
            best_rank, chosen, triggers = rank, option, examined
    mechanism = chosen.mechanism
    accepted = sorted((item for item in triggers if item.accepted), key=lambda item: (*[-r for r in item.rank], item.gap_s))
    lead = accepted[0] if accepted else None
    rivals = [item for item in accepted[1:] if lead and item.rank == lead.rank and not same_change(lead.change, item.change)]
    if lead and rivals and lead.rank[0] == RANK["PASS"] and lead.check("counterfactual").calculation:
        rivals = [item for item in rivals if item.check("counterfactual").calculation]
    undecided = [item for item in triggers if item.undecided and not item.accepted and not (lead and same_change(lead.change, item.change))]
    ruled_out = [item for item in triggers if item not in undecided and (not item.accepted or (lead and item is not lead and item not in rivals
                                                                          and not same_change(lead.change, item.change)))]

    past = review(chosen.component, usable, graph, chosen.onset)
    # It fits in time and in kind, and whether it could reach the component is not known.
    suspects = undecided or [item for item in triggers if not item.accepted and all(item.check(name).result != "FAIL" for name in ("order", "counterfactual"))
                             and item.check("compatibility").result == "PASS" and item.check("place").result != "PASS" and not graph.knows(item.change.component)] \
        or [item for item in triggers if item.doubtful and all(item.check(name).result != "FAIL" for name in ("order", "place", "compatibility", "counterfactual"))]
    self_reason, growth = "", None
    evidence_text = " ".join(error_text(hit) for hit in chosen.hits)
    # A change that names what the error names explains more than a neighbour that also looks unwell.
    condition = None if (lead and (lead.rank[0] == RANK["PASS"] or lead.shared)) or chosen.schema else _condition(chosen, usable, graph)
    if mechanism and condition is None and (lead is None or not lead.linked or (lead.rank[0] < RANK["SUPPORTED"] and not lead.shared)):
        if mechanism.self_rooted and (
                (mechanism.self_when == "schema_diff" and chosen.schema)
                or (mechanism.self_when and mechanism.self_when != "schema_diff" and re.search(mechanism.self_when, evidence_text, re.I))
                # "No change explains it, so it is the data" cannot be said while a change is still a suspect, or before the
                # changes to the component and to what feeds it were examined.
                or (not mechanism.self_when and (lead is None or lead.rank[0] < RANK["SUPPORTED"]) and (
                    mechanism.id == "cloud_service_degradation" or "change" in have and past.complete and not suspects))):
            ruled_out = [*([lead, *rivals] if lead and not lead.linked else []), *ruled_out]
            self_reason, lead, rivals = mechanism.self_rooted, None, []
        elif lead is None and mechanism.demand_root:
            growth = _demand_growth(chosen, [line for line in series if same_component(line.component, chosen.component)])

    if condition:
        if lead:
            ruled_out = [lead, *rivals, *ruled_out]
        lead, rivals = None, []
        if mechanism is None:
            mechanism = next(m for m in load_mechanisms() if m.id == "dependency_outage")
        self_reason = (f"{condition.component} feeds {chosen.component} and was already recorded as "
                       f"{condition.data['dependency_status']} when the failure began.")
    if lead and (mechanism is None and not lead.shared or not lead.linked) and lead.check("counterfactual").result != "SUPPORTED":
        ruled_out = [*([lead, *rivals] if mechanism else []), *ruled_out]
        lead, rivals = None, []
    status: RootStatus = "AMBIGUOUS" if rivals else "SUSPECTED" if mechanism is None and lead else "UNDETERMINED" if mechanism is None else "AMBIGUOUS" if rivals else \
        "SUSPECTED" if lead and not lead.linked else "IDENTIFIED" if lead or self_reason or growth else "MECHANISM_ONLY"
    finding = Finding(chosen.component, mechanism, status, "", [], trigger=lead, self_rooted=self_reason, demand_growth=growth, condition=condition,
                      rivals=rivals, ruled_out=ruled_out, undecided=undecided, past=past, absence=bool(self_reason and mechanism and not mechanism.self_when and condition is None), alternatives=[o for o in options if o is not chosen],
                      explains=_after(lead, effects), candidate=chosen)
    _build_chain(finding, chosen, finding.explains, signals, series, graph)
    _grade(finding, chosen, usable, independent)
    if finding.root_status == "IDENTIFIED" and finding.grade == "LOW":
        # Weak support never becomes a claim, only something to check.
        finding.root_status = "SUSPECTED" if finding.trigger else "MECHANISM_ONLY"
        finding.root_cause = f"{finding.root_cause.rstrip('.')}. This is a suspicion: support is too weak to call it the cause."
    return finding


def _condition(item: Candidate, usable: list[Observation], graph: DependencyGraph) -> Observation | None:
    """An upstream dependency recorded as unhealthy at or before the first failure."""

    for record in usable:
        status = str(record.data.get("dependency_status", ""))
        if re.search(r"(?i)degrad|down|unhealthy|fail|unavailable|outage|critical|error", status) and graph.path(record.component, item.component) \
                and (record.ts is None or item.onset is None or timedelta(0) <= item.onset - record.ts + timedelta(minutes=5) < timedelta(hours=6)):
            return record
    return None


def _after(trigger: Trigger | None, effects: list[Candidate]) -> list[Candidate]:
    """What a change set off cannot have happened before it, so older failures are not its impact."""

    moment = trigger.change.ts if trigger else None
    if moment is None:
        return effects
    kept = []
    for item in effects:
        hits = [hit for hit in item.hits if (at := failed_at(hit)) is None or at >= moment]
        if hits or not item.hits:
            stamps = [at for hit in hits if (at := failed_at(hit))]
            kept.append(replace(item, hits=hits, onset=min(stamps) if stamps else item.onset))
    return kept


def _build_chain(finding: Finding, chosen: Candidate, effects: list[Candidate], signals: list[Observation],
                 series: list[Series], graph: DependencyGraph) -> None:
    mechanism, component = finding.mechanism, finding.component
    chain = finding.chain
    if finding.trigger:
        chain.append(Link("trigger", finding.trigger.describe() + ".", [finding.trigger.change.id],
                          finding.trigger.change.component or component, finding.trigger.change.ts))
        counter = finding.trigger.check("counterfactual")
        if counter.calculation:
            chain.append(Link("mechanism", counter.explanation, counter.evidence, component, finding.trigger.change.ts))
    elif finding.demand_growth:
        growth = finding.demand_growth
        chain.append(Link("trigger", f"{growth['metric']} grew from {growth['from']:g} to {growth['to']:g} with no change recorded.",
                          growth["evidence"], growth["component"], chosen.onset))
    elif finding.self_rooted:
        source = finding.condition
        chain.append(Link("trigger", finding.self_rooted, [source.id, *graph.path(source.component, component)] if source else chosen.evidence[:3],
                          source.component if source else component, source.ts if source else chosen.onset))
    what = mechanism.title if mechanism else "failed for a reason no known pattern covers" if chosen.hits else \
        "left its normal range for a reason no known pattern covers"
    chain.append(Link("mechanism", f"{component} {what}: {_shape(chosen)}", chosen.evidence[:6], component, chosen.onset))
    shown = set(chosen.evidence)
    for item in [*finding.alternatives[:3]]:
        fresh = [i for i in item.evidence if i not in shown]
        if fresh:
            chain.append(Link("symptom", f"{item.component} also showed: {_shape(item)}", fresh[:3], item.component, item.onset))
            shown.update(fresh)
    for line in series:
        if line.abnormal and line.sustained and same_component(line.component, component) and not shown & set(line.evidence) \
                and line.baseline is not None and line.peak is not None:
            chain.append(Link("symptom", f"{line.component}: {line.name} moved from {line.baseline:g} to {line.peak:g}",
                              line.evidence[:3], line.component, line.onset))
            shown.update(line.evidence)
    for effect in effects:
        chain.append(Link("impact", f"{effect.component} was affected downstream: {_shape(effect)}",
                          [*effect.evidence[:3], *graph.path(component, effect.component)], effect.component, effect.onset))
    for signal in signals[:2]:
        if not any(link.component and same_component(link.component, signal.component) and link.role == "impact" for link in chain):
            name = signal.data.get("name") or signal.data.get("alert_name") or signal.data.get("title") or signal.text
            chain.append(Link("symptom", f"The alert {str(name)[:120]} was raised.", [signal.id], signal.component, signal.ts))
    reach = [item for item in graph.impact(component) if not any(same_component(str(item["component"]), e.component) for e in effects)]
    if reach:
        names = ", ".join(str(item["component"]) for item in reach[:6])
        chain.append(Link("impact", f"At risk downstream, with no failure observed yet: {names}.",
                          list(dict.fromkeys(i for item in reach for i in item["evidence"]))[:6], component))  # type: ignore[union-attr]
    change = finding.trigger.describe() if finding.trigger else ""
    if finding.root_status == "AMBIGUOUS":
        finding.root_cause = f"{component} {what}. Several changes explain this equally well: " + "; ".join(
            describe_change(item.change) for item in [finding.trigger, *finding.rivals] if item) + "."
    elif finding.root_status == "SUSPECTED" and finding.trigger:
        finding.root_cause = (f"{component} is failing: {_shape(chosen)}. {change} is the likeliest cause, because "
                              f"{component} worked before it and failed after it. The error does not say how, so this is not proved."
                              if chosen.hits else
                              f"{component} is outside its normal range: {_shape(chosen)}. {change} is the likeliest cause, because "
                              f"{component} was normal before it and not after it. Nothing shows how, so this is not proved.")
    elif finding.trigger:
        counter = finding.trigger.check("counterfactual")
        finding.root_cause = f"{change}. As a result, {component} {what}." + (
            f" {counter.explanation}" if counter.result in ("PASS", "SUPPORTED") else "")
    elif finding.demand_growth:
        finding.root_cause = f"{component} {what} because {chain[0].statement[0].lower()}{chain[0].statement[1:]}"
    elif finding.self_rooted:
        finding.root_cause = f"{component} {what}: {_shape(chosen)}. {finding.self_rooted}"
    elif mechanism:
        finding.root_cause = f"{component} {what}, but what set this off is not established."
    else:
        state = "failing" if chosen.hits else "outside its normal range"
        finding.root_cause = f"{component} is {state}. The cause is not established: {_shape(chosen)}"


# -- grading ----------------------------------------------------------------------------
def trigger_witnesses(finding: Finding, usable: list[Observation], independent: bool) -> list[Observation]:
    """Records that show the change itself: the change feed, live config, diffs, deploy logs."""

    if finding.trigger is None:
        return []
    from .causal import change_values, related_code
    change = finding.trigger.change
    parameter, _, new = change_values(change)
    leaf = re.split(r"[.\[\]]", parameter)[-1].lower() if parameter else ""
    found = [change, *related_code(change, usable), *[i for i in usable if i.kind == "change" and same_change(change, i)]]
    for item in usable:
        if item.id == change.id or item.kind not in ("config", "log", "note", "schema", "run"):
            continue
        if item.kind == "config" and leaf and new is not None and str(item.data.get("parameter", "")).lower().endswith(leaf) \
                and str(item.data.get("value")) == str(new):
            found.append(item)
        elif item.kind in ("log", "note") and not is_failure(item) and leaf and leaf in item.text.lower() \
                and re.search(r"(?i)appl|deploy|updat|chang|reload|set\b", item.text):
            found.append(item)
        elif item.kind in ("log", "note", "run") and leaf and new is not None and leaf in {k.lower() for k in item.data} \
                and str(next(v for k, v in item.data.items() if k.lower() == leaf)) == str(new):
            found.append(item)
    return found


def _grade(finding: Finding, chosen: Candidate, usable: list[Observation], independent: bool) -> None:
    points: list[dict[str, Any]] = []

    def award(name: str, earned: float, possible: float, why: str) -> None:
        points.append({"criterion": name, "earned": round(earned, 2), "possible": possible, "reason": why})

    mechanism = finding.mechanism
    specific = mechanism is not None and (mechanism.specificity >= 2 or bool(chosen.series) or finding.trigger is not None or finding.condition is not None)
    severe = [hit for hit in chosen.hits if hit.kind != "log" or str(hit.data.get("level", "")).upper() in BAD_LEVEL]
    award("failure observed", 0.15 if severe or chosen.series else 0.08 if chosen.hits else 0, 0.15,
          f"{len(chosen.hits)} failure record(s) and {len(chosen.series)} abnormal metric(s)")
    award("mechanism identified", 0.2 if specific else 0.1 if mechanism else 0, 0.2,
          mechanism.title if mechanism else "no known mechanism matched")
    witnesses = [*chosen.hits, *[line.points[-1] for line in chosen.series]]
    if chosen.schema:
        witnesses += [item for item in usable if item.id in chosen.schema["evidence"][:1]]
    own_runs = [item for item in usable if item.kind == "run" and is_failure(item) and same_component(item.component, finding.component)]
    mechanism_origins = origin_groups([*witnesses, *own_runs], independent=independent)
    finding.origins["mechanism"] = mechanism_origins
    count = len(mechanism_origins)
    award("mechanism seen by a second origin", 0.15 if count >= 2 else 0, 0.15,
          f"{count} distinct recorded origin(s) for {len(witnesses) + len(own_runs)} record(s)")
    trigger = finding.trigger
    counter = trigger.check("counterfactual") if trigger else None
    if trigger:
        origins = origin_groups(trigger_witnesses(finding, usable, independent), independent=independent)
        finding.origins["trigger"] = origins
        award("trigger fits in time, place and kind", 0.15, 0.15, trigger.describe())
        earned = {"PASS": 0.2, "SUPPORTED": 0.1}.get(counter.result, 0) if counter else 0
        award("failure would not have happened otherwise", earned, 0.2, counter.explanation if counter else "")
        award("trigger seen by a second origin", 0.1 if len(origins) >= 2 else 0, 0.1, f"{len(origins)} distinct recorded origin(s)")
    elif finding.self_rooted or finding.demand_growth:
        award("trigger fits in time, place and kind", 0.15, 0.15, finding.self_rooted or "demand grew")
        direct = not finding.condition and (count >= 2 or chosen.schema)
        award("failure would not have happened otherwise", 0.15 if direct else 0.1 if not finding.condition else 0.05, 0.2,
              "stated directly by the evidence" if not finding.condition else "it was unhealthy first, but its effect was not measured")
        award("trigger seen by a second origin", 0.05 if count >= 2 else 0, 0.1, "the trigger and mechanism share their evidence")
        finding.origins["trigger"] = mechanism_origins
    else:
        award("trigger fits in time, place and kind", 0, 0.15, "no trigger established")
        award("failure would not have happened otherwise", 0, 0.2, "no trigger to test")
        award("trigger seen by a second origin", 0, 0.1, "no trigger established")
    # Cite the corroborating records too, so a reviewer can open both witnesses.
    for link in finding.chain:
        if link.role == "trigger" and trigger:
            extra = [item.id for item in trigger_witnesses(finding, usable, independent)[:4]]
        elif link.role == "mechanism" and link.evidence[:1] == chosen.evidence[:1]:
            extra = [item.id for item in own_runs[:2]]
        else:
            continue
        link.evidence = list(dict.fromkeys([*link.evidence, *extra]))
    healthy = [item for item in usable if is_health(item) and item.kind == "run" and same_component(item.component, finding.component)
               and chosen.onset and item.ts and _covers(item, chosen.onset)]
    if healthy and not own_runs and chosen.hits:  # a slow run still succeeds, so success does not contradict a metric
        finding.conflicts.append({"statement": f"{len(healthy)} run(s) of {finding.component} are recorded as successful at the same time.",
                                  "evidence": [item.id for item in healthy[:3]]})
    if trigger and (stale := _still_old(trigger.change, usable)):
        finding.conflicts.append({"statement": f"The configuration of {trigger.change.component} still shows {stale.text}, the value from before "
                                  f"{change_label(trigger.change)}. The change may not be in force, or this copy is old.", "evidence": [stale.id]})
    clear = not finding.rivals and not finding.conflicts
    award("no rival or conflicting evidence", 0.05 if clear else 0, 0.05,
          "none found" if clear else f"{len(finding.rivals)} rival change(s), {len(finding.conflicts)} conflict(s)")
    finding.rubric = points
    finding.score = round(sum(item["earned"] for item in points), 2)
    if finding.conflicts:
        finding.score = round(max(0.0, finding.score - 0.2), 2)
    proved = (counter is not None and counter.result == "PASS") or (
        bool(finding.self_rooted) and not finding.condition and (count >= 2 or chosen.schema is not None))
    beyond_doubt = finding.root_status == "IDENTIFIED" and finding.score >= 0.85 and proved and count >= 2 and not finding.conflicts \
        and not (trigger and trigger.two_clocks)  # an order that rests on two clocks is never beyond doubt
    if beyond_doubt:
        # Points for a second origin of the change count towards HIGH only if that origin is verified too.
        seconded = 0.1 if trigger and len(finding.origins["trigger"]) >= 2 and not _verified_pair(trigger_witnesses(finding, usable, True)) else 0
        finding.unverified = not _verified_pair([*witnesses, *own_runs]) or round(finding.score - seconded, 2) < 0.85
    if beyond_doubt and not finding.unverified:
        finding.grade = "HIGH"
    elif finding.root_status == "IDENTIFIED" and finding.score >= 0.6:
        finding.grade = "MEDIUM"
    elif finding.score > 0:
        finding.grade = "LOW"


def _still_old(change: Observation, usable: Sequence[Observation]) -> Observation | None:
    """A configuration record that disagrees with the change: it shows the old value and nothing shows the new one."""

    parameter, old, new = change_values(change)
    leaf = re.split(r"[.\[\]]", parameter)[-1].lower()
    if not leaf or old is None or new is None or str(old).lower() == str(new).lower():
        return None
    seen = [item for item in usable if item.kind == "config"
            and same_component(item.component or str(item.data.get("parameter", "")).split(".")[0], change.component)
            and re.split(r"[.\[\]]", str(item.data.get("parameter", "")))[-1].lower() == leaf and "value" in item.data
            and not (item.ts and change.ts and item.ts < change.ts)
            and not re.search(r"(?i)before|previous|prior|baseline|default|\bold\b", f"{item.source_id} {item.data.get('parameter')}")]
    if any(str(item.data["value"]).lower() == str(new).lower() for item in seen):
        return None
    return next((item for item in seen if str(item.data["value"]).lower() == str(old).lower()), None)


def _covers(run: Observation, moment: datetime) -> bool:
    """A successful run that was in progress at, or finished just after, this moment."""

    ended = parse_time(next((run.data[k] for k in ("ended_at", "end_time", "finished_at", "completed_at", "end") if run.data.get(k)), None))
    if ended:
        return run.ts is not None and run.ts <= moment <= ended
    return run.ts is not None and 0 <= (run.ts - moment).total_seconds() < 300


def _severity(finding: Finding, graph: DependencyGraph, signals: list[Observation], usable: list[Observation]) -> None:
    points, reasons = 0, []
    stated = next((str(item.data.get("severity") or item.data.get("priority")) for item in signals
                   if item.data.get("severity") or item.data.get("priority")), "")
    if re.search(r"(?i)crit|sev-?1|p1|p0|high|page", stated):
        points += 1
        reasons.append(f"the alert is marked {stated}")
    reach = graph.impact(finding.component)
    if any(line for line in (finding.candidate.series if finding.candidate else [])) or any(
            re.search(r"(?i)status=5\d\d|\b50[0234]\b|unavailable", item.text) for item in (finding.candidate.hits if finding.candidate else [])):
        points += 1
        reasons.append("requests or capacity are affected")
    if finding.explains:
        points += 2
        reasons.append(f"{len(finding.explains)} downstream component(s) already failing")
    elif reach:
        points += 1
        reasons.append(f"{len(reach)} component(s) depend on it")
    text = " ".join(item.text for item in (finding.candidate.hits if finding.candidate else []))
    if finding.domain in ("data_quality", "schema_contract") or re.search(r"(?i)corrupt|wrong|incorrect|duplicat", text):
        points += 1
        reasons.append("reported data may be wrong or missing")
    if any(is_failure(item) and item.kind == "run" and same_component(item.component, finding.component) for item in usable):
        points += 1
        reasons.append("runs are failing outright")
    environment = " ".join(str(item.data.get("environment") or item.data.get("env") or "") for item in signals)
    if re.search(r"(?i)prod", environment):
        points += 1
        reasons.append("it is a production system")
    elif re.search(r"(?i)stag|dev|test", environment):
        points -= 1
        reasons.append("it is not a production system")
    finding.severity = "SEV1" if points >= 5 else "SEV2" if points >= 3 else "SEV3" if points >= 1 else "SEV4"
    finding.severity_reasons = reasons or ["no wider effect was observed"]


# -- triage ---------------------------------------------------------------------------------
def _alert_metric(signals: list[Observation], series: list[Series]) -> list[Series]:
    wanted = {id(line) for item in signals for line in alerted_lines(item, series)}
    return [line for line in series if id(line) in wanted]


def _lone_error(severe: list[Observation], usable: list[Observation], signals: list[Observation], series: list[Series], primary: Finding | None) -> bool:
    """Is one log record all there is? A repeat, a failed run, a metric or an alert from elsewhere would back it up."""

    if any(item.kind != "log" for item in severe) or len({(item.comp, item.ts or item.text) for item in severe}) > 1 \
            or any(line.abnormal and line.sustained for line in series) \
            or (primary and primary.candidate and primary.candidate.series):  # a full disk, for example, however slowly it filled
        return False
    error = severe[0]
    for signal in [*signals, *(item for item in usable if item.kind == "signal" and "alertname" in item.data and item not in signals)]:
        lines = alerted_lines(signal, series)
        if (signal.component is None or error.component is None or same_component(signal.component, error.component)) and signal.origin != error.origin \
                and not (lines and all(not line.hits and not line.doubt for line in lines)):  # its own metric shows no problem
            return False
    return True


def _triage(usable: list[Observation], findings: list[Finding], failures: list[Observation], health: list[Observation],
            series: list[Series], signals: list[Observation], entry: str, doubts: Sequence[str] = ()) -> tuple[Triage, list[str], list[str]]:
    abnormal = [line for line in series if line.abnormal and line.sustained]
    alerted = _alert_metric(signals, series)
    severe = [item for item in failures if item.kind != "log" or str(item.data.get("level", "")).upper() in BAD_LEVEL
              or not item.data.get("level")]
    primary = findings[0] if findings else None
    expected = [item for item in usable if re.search(
        r"(?i)\b(?:planned|scheduled|announced)\b.{0,40}\b(?:maintenance|backfill|load test|downtime|drill|window|replay|migration)", item.text)
        and not is_failure(item)]
    if severe:
        kinds = Counter(item.kind for item in severe)
        described = ", ".join(f"{count} {kind} record(s)" for kind, count in kinds.items())
        if primary and primary.conflicts and len(origin_groups(severe)) < 2:
            return "INSUFFICIENT_EVIDENCE", [f"Failure is reported ({described}), but other records say the same work succeeded.",
                                             *[c["statement"] for c in primary.conflicts]], \
                [i.id for i in severe[:3]] + [i for c in primary.conflicts for i in c["evidence"]]
        if _lone_error(severe, usable, signals, series, primary):
            return "INSUFFICIENT_EVIDENCE", [f"One error was logged, and nothing else read shows that it lasted or did harm: {_quote(severe[0])}"], [severe[0].id]
        return "CONFIRMED_INCIDENT", [f"Failure is recorded directly: {described}."], [item.id for item in severe[:5]]
    if abnormal and not expected:
        if not alerted or any(line in abnormal for line in alerted) or len(abnormal) > 1:
            line = min(abnormal, key=lambda line: (line not in alerted, not same_component(line.component, entry)))
            if line.limit_given and line.baseline == line.peak:  # it was there from the first reading
                return "CONFIRMED_INCIDENT", [f"{line.component}: {line.name} is at {line.peak:g}, beyond the stated limit of {line.threshold:g}."], line.evidence
            return "CONFIRMED_INCIDENT", [f"{line.component}: {line.name} left its normal range and stayed out "
                                          f"({line.baseline:g} to {line.peak:g})."], line.evidence
    near = [item for item in health if not entry or same_component(item.component, entry) or item.component is None]
    if signals and expected and near:
        return "FALSE_ALARM", [f"The signal coincides with announced work: {_quote(expected[0], 160)}.", "The affected work completed successfully."], \
            [expected[0].id, *[item.id for item in near[:3]]]
    unsure = next((line for line in [*alerted, *series] if line.doubt and (line in alerted or not line.derived and (
        not entry or same_component(line.component, entry)))), None)
    if unsure or doubts:
        return "INSUFFICIENT_EVIDENCE", [unsure.doubt if unsure else doubts[0]], \
            (unsure.evidence or [p.id for p in unsure.points[-3:]]) if unsure else [item.id for item in signals[:1]]
    calm = [line for line in alerted if not line.moved or not line.sustained]
    moved = [line for line in series if line.moved and line.sustained and (not entry or same_component(line.component, entry))]
    if moved and not expected:
        return "INSUFFICIENT_EVIDENCE", [f"{moved[0].name} changed and stayed changed, but nothing shows whether that is a problem."], moved[0].evidence
    if signals and calm and not near and not calm[0].vouched and len(calm[0].points) >= 3:
        line = calm[0]
        return "INSUFFICIENT_EVIDENCE", [f"{line.name} stayed at about {line.baseline:g}, but nothing shows whether that level is normal."], \
            [p.id for p in line.points[-3:]]
    if signals and calm and (near or len(calm[0].points) >= 3):
        line = calm[0]
        reason = f"{line.name} rose briefly and returned to normal." if line.abnormal else f"{line.name} stayed in its normal range."
        extra = [f"{len(near)} record(s) show {entry or 'the component'} working normally."] if near else []
        return "FALSE_ALARM", [reason, *extra, "No failure was found in the evidence read."], \
            [*(line.evidence or [p.id for p in line.points[-3:]]), *[item.id for item in near[:3]]]
    if signals and len(origin_groups(near)) >= 2 or (signals and near and any(i.kind in ("run", "quality") for i in near)):
        return "FALSE_ALARM", [f"{len(near)} record(s) show {entry or 'the component'} working normally around the alert.",
                               "No failure was found in the evidence read."], [item.id for item in near[:4]]
    return "INSUFFICIENT_EVIDENCE", ["The evidence shows neither a failure nor normal operation."
                                     if not failures else "Only warnings were found, with no confirmed failure."], \
        [item.id for item in (failures or signals)[:3]]


# -- entry point --------------------------------------------------------------------------------
def assess(observations: Sequence[Observation], *, independent: bool = True, incomplete: Collection[str] = ()) -> Assessment:
    """Diagnose from these observations alone. Flagged and context records never support a claim.

    ``incomplete`` names the kinds of evidence of which relevant records are known to exist but were not read.
    What they do not show cannot be concluded from: "no change explains it" needs all changes.
    """

    observations, names = unite(_place(observations))
    usable = [item for item in observations if not item.flagged and item.kind != "context"]
    signals = [item for item in usable if item.kind == "signal"
               and any(item.data.get(k) for k in ("name", "value", "severity", "alert_name", "title", "message", "description", "summary",
                                                  "alert", "signal", "type", "status"))]
    signals.sort(key=lambda item: (item.ts is None, not item.data.get("name"), item.id))
    failures = [item for item in usable if is_failure(item)]
    entry = next((item.component for item in [*signals, *(i for i in usable if i.kind == "signal")] if item.component), None) or (
        Counter(item.component for item in failures if item.component).most_common(1) or [("", 0)])[0][0] or ""
    # The latest moment before the alert matters: old, recovered failures are history.
    flaky = _comes_and_goes(usable)
    alert_at = max((item.ts for item in signals if item.ts), default=None)
    if alert_at:
        recent = [item for item in failures if item.ts is None or item.ts >= alert_at - timedelta(hours=24)]
        healthy: dict[str, datetime] = {}  # last success well before the alert, per component
        for item in usable:
            if item.kind == "run" and item.component and item.ts and item.ts <= alert_at - timedelta(minutes=1) and is_health(item) \
                    and item.comp not in flaky:
                healthy[item.component] = max(healthy.get(item.component, item.ts), item.ts)
        resolved = {id(item) for item in recent if item.kind == "run" and item.ts and any(
            item.ts < at and same_component(name, item.component) for name, at in healthy.items())}
        failures = [item for item in recent if id(item) not in resolved]
    health = [item for item in usable if is_health(item)]
    traces = study(usable)
    series = [*metric_series(usable, entry), *traces.series]
    doubts = apply_alert_limits(signals, series)
    history = _earlier_incidents(failures, health, series, flaky, alert_at, [item for item in usable if item.kind == "change"])
    over = {key for item in history for key in item.failures}
    failures = [item for item in failures if item.id not in over]
    failures, began = _current_episode(failures, usable, flaky)
    graph = DependencyGraph.build(observations, entry, traces.edges)
    alerted = {id(line) for line in _alert_metric(signals, series)}
    for line in series:
        ended = next((item.at for item in history if norm(item.component) == norm(line.component)), None)
        if since := began or (None if id(line) in alerted else _ended_with(line, history, failures)) or ended:
            _forget_older(line, since)
    for line in _alert_metric(signals, series):  # what someone chose to alert on matters, whatever its name
        line.abnormal = line.abnormal or line.moved
        _weigh_dependencies(line, series, graph)
    have = {item.kind for item in usable} | {str(item.data["empty_source"]) for item in usable if item.data.get("empty_source")}
    have -= set(incomplete)
    candidates = _candidates(usable, failures, series, entry, signals, graph, independent)

    if candidates and not failures:
        # Nothing failed. A caller that became slow as well shows how far the slowdown reached.
        # Own time leaves out waiting, so a rise in it is never the effect of something slow upstream.
        candidates += [item for item in _off_normal([line for line in series if not line.derived], signals, entry)
                       if not any(same_component(item.component, known.component) for known in candidates)
                       and any(graph.path(known.component, item.component) for known in candidates)]

    def examine(found: list[Candidate]) -> list[Finding]:
        results: list[Finding] = []
        for root, effects, others in _group(found, graph):
            first = _finding(root, effects, others, usable, series, graph, signals, have, independent)
            results += [first, *_second_causes(first, [root, *others], lambda item, effects=effects: _finding(
                item, effects, [], usable, series, graph, signals, have, independent))]
        for finding in results:
            _severity(finding, graph, signals, usable)
        return results
    findings = examine(candidates)

    def order(finding: Finding) -> tuple[Any, ...]:
        covers = same_component(finding.component, entry) or any(same_component(e.component, entry) for e in finding.explains)
        return (not covers, -finding.score, finding.component)
    findings.sort(key=order)
    # Weak extra findings are symptoms without a cause; keep only those with real failure evidence.
    findings = [item for index, item in enumerate(findings) if index == 0 or (
        item.mechanism is not None and item.score >= 0.35)]
    triage, reasons, cited = _triage(usable, findings, failures, health, series, signals, entry, doubts)
    if history and triage != "CONFIRMED_INCIDENT":
        reasons = [item for item in reasons if not item.startswith("No failure was found")]
        reasons += [f"{item.component} failed earlier and worked again from {item.at:%H:%M:%S}." for item in history[:3]]
        cited = [*cited, *[key for item in history[:3] for key in (item.failures[-1], item.shown_by[0])]]
    if triage == "CONFIRMED_INCIDENT" and not findings:
        # Only metrics show it. Say where, even when no known pattern explains it.
        findings = sorted(examine(_off_normal(series, signals, entry)), key=order)[:1]
    if triage != "CONFIRMED_INCIDENT":
        findings = [] if triage == "FALSE_ALARM" else findings[:1]
        for finding in findings:
            finding.grade, finding.root_status = "NONE", "UNDETERMINED" if finding.mechanism is None else "MECHANISM_ONLY"
    gaps = _gaps(findings, triage, entry, have, graph, usable)
    if triage == "CONFIRMED_INCIDENT" and any("parent that was not retrieved" in item["statement"] for item in traces.problems):
        gaps.append(Gap("callers", "Some calls name a caller that was not retrieved. Who made them?", ("trace",), None, "blast radius"))
    missing = _missing(findings, triage, have, usable, entry)
    return Assessment(triage, reasons, findings, graph, signals, entry, gaps, missing, health, failures, series, cited, traces, history, names)


_FINISHED = re.compile(r"(?i)\b(?:complet|succe|finish)\w*")
_RECOVERED = re.compile(r"(?i)\brecovered\b|\bresolved\b|operating normally|back to normal|health ?check (?:ok|passed)|all checks passed")


def _earlier_incidents(failures: list[Observation], health: list[Observation], series: list[Series], flaky: dict[str, datetime],
                       alert_at: datetime | None, changes: list[Observation]) -> list[Recovery]:
    """Failures that were over before the incident under investigation began.

    A component has recovered when it works again, for longer than one lucky success, and no other source
    still shows it in trouble. Only what came before the alert counts: an incident that was repaired after
    its alert is still the incident to explain.
    """

    active = [line for line in series if line.abnormal and line.sustained and line.onset and line.current and line.current[-1] >= len(line.points) - 2]
    moment = alert_at or max((line.onset for line in active if line.onset), default=None)
    found: list[Recovery] = []
    for name in sorted({item.comp for item in failures if item.comp and item.ts} - set(flaky)):
        own = [item for item in failures if item.comp == name]
        if any(item.ts is None for item in own):
            continue  # it may be happening now
        checks, others = [item for item in own if item.kind == "quality"], [item for item in own if item.kind != "quality"]
        # A failed check is over when a check passes. Other failures are over when the work succeeds.
        closed = [_recovery(group, _signs_of_recovery(name, health, quality), moment, active)
                  for group, quality in ((others, False), (checks, True)) if group] if moment else []
        if closed and all(closed):  # one source that still reports trouble keeps the incident open
            last = max((item for item in closed if item), key=lambda item: item[0])
            found.append(Recovery(own[0].component or name, min(at for item in own if (at := failed_at(item))), last[0], [key for item in closed if item for key in item[1]], [item.id for item in own]))
        elif others and not checks and (split := _worked_in_between(others, _signs_of_recovery(name, health, False), active)
                                        or _stopped_when_undone(others, health, changes, active)):
            before = [item for item in others if (at := failed_at(item)) and at < split[0]]
            found.append(Recovery(own[0].component or name, min(at for item in before if (at := failed_at(item))), *split, [item.id for item in before]))
    return found


def _worked_in_between(failed: list[Observation], signs: list[Observation], active: list[Series]) -> tuple[datetime, list[str]] | None:
    """For a component that keeps no run records and is failing again: where the last long healthy stretch between two failures began.

    Runs are split in ``_current_episode``. Errors that turn up now and then are one fault, so the stretch
    must be far longer than the usual one between two errors.
    """

    if not signs or signs[0].kind == "run":
        return None
    stamps = sorted({at for item in failed if (at := failed_at(item))})
    recorders = {item.origin for item in failed}
    gaps = [sorted((item for item in signs if item.ts and (
        a < item.ts < b if item.origin in recorders else a + CLOCK_SKEW < item.ts < b - CLOCK_SKEW)), key=lambda item: item.ts)  # type: ignore[arg-type, return-value]
        for a, b in zip(stamps, stamps[1:])]
    usual = statistics.median(len(item) for item in gaps) if gaps else 0
    for gap in reversed(gaps):
        if len(gap) > max(FLAKY_WINDOW, FLAKY_WINDOW * usual):
            back = gap[0].ts
            return None if back is None or _still_wrong(failed, back, active) else (back, [item.id for item in gap[:2]])
    return None


def _stopped_when_undone(failed: list[Observation], health: list[Observation], changes: list[Observation], active: list[Series]) -> tuple[datetime, list[str]] | None:
    """Errors that stopped when a change to the component was undone, and came back much later, are two incidents.

    Silence alone proves nothing, so this needs the undoing itself, and a pause far longer than the usual
    one between two errors. It is asked only when no record shows whether the component worked.
    """

    name = failed[0].comp
    if any(item.comp == name for item in health):
        return None
    stamps = sorted({at for item in failed if (at := failed_at(item))})
    steps = [(b - a).total_seconds() for a, b in zip(stamps, stamps[1:])]
    for index in range(len(steps) - 1, 3, -1):  # a usual pause needs a few errors
        start, end = stamps[index], stamps[index + 1]
        if steps[index] <= max(FLAKY_WINDOW * statistics.median(steps[:index]), 60):
            continue
        for item in changes:
            _, old, new = change_values(item)
            undone = [other for other in changes if other.comp == item.comp == name and other.ts and item.ts and other.ts < item.ts
                      and change_values(other)[0] == change_values(item)[0] and change_values(other)[1:] == (new, old)]
            # The undoing lies within one tenth of the pause from the last error, by the same clock.
            if undone and item.ts and item.origin == failed[0].origin and item.ts < end and abs((item.ts - start).total_seconds()) <= steps[index] / FLAKY_WINDOW:
                back = max(item.ts, start + timedelta(microseconds=1))
                return None if _still_wrong(failed, back, active) else (back, [item.id])
    return None


def _still_wrong(failed: list[Observation], back: datetime, active: list[Series]) -> bool:
    """Is a metric of the component still off that went wrong during these failures?

    A level that was measured while the component failed is not its normal level: a run that fails at once is
    also quick. A metric that moved only when the failures ended shows the recovery, not the fault.
    """

    stamps = [at for item in failed if (at := failed_at(item)) and at <= back]
    for line in active:
        if not line.component or norm(line.component) != failed[0].comp or not line.onset or line.onset > back:
            continue
        head = [item.ts for item in line.points if item.ts and item.ts < line.onset]
        during = len(head) >= 3 and head[-3] >= min(stamps)
        if not (during and line.onset >= max(stamps) - (head[-1] - head[-2])):
            return True
    return False


def _ended_with(line: Series, history: list[Recovery], failures: list[Observation]) -> datetime | None:
    """A metric that went wrong during an earlier incident, and has been normal since, belongs to that incident."""

    stamps = [item.ts for item in line.points]
    if not line.hits or not line.onset or len(stamps) - 1 - line.hits[-1] <= FLAKY_WINDOW or any(same_component(item.component, line.component) for item in failures):
        return None
    last = stamps[line.hits[-1]]
    return next((stamps[line.hits[-1] + 1] for item in history if last and item.since <= line.onset and last <= item.at + CLOCK_SKEW), None)


def _signs_of_recovery(name: str, health: list[Observation], quality: bool) -> list[Observation]:
    """The best record of whether this component works: its checks, its runs, what its log says, or its spans."""

    own = [item for item in health if item.comp == name and item.ts]
    if quality:
        return [item for item in own if item.kind == "quality"]
    return [item for item in own if item.kind == "run"] or [
        item for item in own if item.kind == "log" and (_FINISHED.search(item.text) or _RECOVERED.search(item.text))] or [item for item in own if item.kind == "trace"]


def _recovery(failed: list[Observation], signs: list[Observation], moment: datetime, active: list[Series]) -> tuple[datetime, list[str]] | None:
    """When these failures were over, or nothing if that is not established."""

    stamps = sorted(at for item in failed if (at := failed_at(item)))
    recorders = {item.origin for item in failed if failed_at(item) == stamps[-1]}
    after = sorted((item for item in signs if item.ts and stamps[-1] < item.ts <= moment
                    and (item.origin in recorders or item.ts - stamps[-1] > CLOCK_SKEW)), key=lambda item: item.ts)  # type: ignore[arg-type, return-value]
    needed = 3 if after and after[0].kind == "trace" else 1  # single calls keep succeeding while others fail
    if len(after) < needed or (len(after) < 2 and moment - after[0].ts < timedelta(minutes=1)):  # type: ignore[operator]
        return None
    back = after[0].ts
    assert back is not None
    if _still_wrong(failed, back, active):
        return None
    pauses = sum(1 for a, b in zip(stamps, stamps[1:]) if any(item.ts and a < item.ts < b for item in signs))
    if pauses + 1 >= FLAKY_SPELLS and len(after) <= FLAKY_WINDOW:
        return None  # it keeps coming back, so a short pause is not the end
    return back, [item.id for item in after[:2]]


def _comes_and_goes(usable: list[Observation]) -> dict[str, datetime]:
    """Components that fail and recover again and again, with the last success before it began."""

    runs: dict[str, list[Observation]] = defaultdict(list)
    for item in usable:
        if item.kind == "run" and item.ts and item.comp and (is_failure(item) or is_health(item)):
            runs[item.comp].append(item)
    found: dict[str, datetime] = {}
    for name, items in runs.items():
        items.sort(key=lambda item: item.ts)  # type: ignore[arg-type, return-value]
        bad = [is_failure(item) for item in items]
        starts = [i for i, failed in enumerate(bad) if failed and (i == 0 or not bad[i - 1])]
        recent = [i for i in starts if i >= len(items) - FLAKY_WINDOW]
        if len(recent) < FLAKY_SPELLS or not any(bad[-4:]):
            continue
        first = recent[0]
        for start in reversed(starts):  # follow it back while the pauses stay short
            if start < first and first - start <= FLAKY_WINDOW // 2:
                first = start
        if first:
            found[name] = items[first - 1].ts  # type: ignore[assignment]
    return found


def _current_episode(failures: list[Observation], usable: list[Observation],
                     flaky: dict[str, datetime]) -> tuple[list[Observation], datetime | None]:
    """Drop failures a component recovered from before it failed again.

    A successful run separates two episodes. Without this, an old blip would set the start
    of the incident and hide the change that caused the current one. Also returns the
    last success of whatever is failing now: the incident began after it.
    """

    recovered: dict[str, datetime] = {}
    for item in usable:
        if item.kind == "run" and item.ts and is_health(item):
            recovered[item.comp] = max(recovered.get(item.comp, item.ts), item.ts)
    recovered.update(flaky)  # a success between two failures of a flaky step is not a recovery
    ran = set(recovered) | {item.comp for item in usable if item.kind == "run"}
    for item in usable:  # without run records, a log line saying the work finished is the next best thing
        if item.kind == "log" and item.ts and item.comp and item.comp not in ran and is_health(item) \
                and (_FINISHED.search(item.text) or _RECOVERED.search(item.text)):
            recovered[item.comp] = max(recovered.get(item.comp, item.ts), item.ts)
    current = [item for item in failures if item.ts and item.comp in recovered and item.ts >= recovered[item.comp]]
    failing_again = {item.comp for item in current}
    kept = [item for item in failures if item.comp not in failing_again or item.ts is None or item.ts >= recovered[item.comp]]
    if not current:
        return kept, None
    # A fault that comes and goes may already have cleared upstream while its effect is still
    # arriving here. So a recovered component stays in when it failed after that last success.
    began = min(recovered[name] for name in failing_again)
    quiet = {name for name in {item.comp for item in kept} - set(recovered) if _paused(name, kept, began)}
    return [item for item in kept if item.comp in failing_again or item.ts is None or item.ts >= began
            or (item.comp not in recovered and item.comp not in quiet)], began


def _paused(component: str, failures: list[Observation], began: datetime) -> bool:
    """Did this component's errors stop, clearly longer than their usual spacing, before the incident?"""

    stamps = sorted({item.ts for item in failures if item.comp == component and item.ts})
    before, after = [at for at in stamps if at < began], [at for at in stamps if at >= began]
    if len(before) < 4:
        return False
    usual = statistics.median((b - a).total_seconds() for a, b in zip(before, before[1:]))
    return ((after[0] if after else began) - before[-1]).total_seconds() > max(5 * usual, 5)


def _forget_older(line: Series, began: datetime) -> None:
    """A metric that returned to normal before the incident describes an earlier one."""

    stamps = [point.ts for point in line.points]
    if not line.hits or any(at is None for at in stamps):
        return
    now = [index for index in line.hits if stamps[index] >= began]  # type: ignore[operator]
    if len(now) == len(line.hits):
        return
    if not now:
        if line.hits[-1] < len(stamps) - 1:
            line.abnormal = line.sustained = line.moved = False
            line.peak = line.values[-1]  # or a level that is long over would still count as a full pool
    elif now[0] - 1 not in line.hits:  # back to normal in between
        now = [index for index in line.current if index in now] or now
        line.onset, line.current, line.evidence = stamps[now[0]], now, [line.points[index].id for index in (now[0] - 1, *now[:4])]


def _whole_names(observations: Sequence[Observation]) -> list[Observation]:
    """A line like ``service=hub builder msg=...`` ends the name at the space. The other sources know the whole name."""

    spaced = sorted({item.component for item in observations if item.component and " " in item.component and not item.flagged}, key=len, reverse=True)
    if not spaced:
        return list(observations)
    found = []
    for item in observations:
        if item.kind == "log" and item.component and " " not in item.component:
            cut = re.escape(item.component)
            name = next((k for k in spaced if k.startswith(f"{item.component} ") and re.search(
                rf"\b(?:component|service)=(?={cut} ){re.escape(k)}(?=\s+[\w.\-]+=|\s*$)", item.text)), None)
            if name:
                item = replace(item, component=name, origin=norm(name) if item.origin == norm(item.component) else item.origin)
        found.append(item)
    return found


@lru_cache(maxsize=1)
def _subjects() -> re.Pattern[str]:
    """What failures and settings are called. Such a word beside a name is not a part of it."""

    return re.compile("|".join(f"(?:{item.triggers.pattern})" for item in load_mechanisms() if not item.any_trigger), re.I)


def _place(observations: Sequence[Observation]) -> list[Observation]:
    """Give lines that name no component one that other sources know, or their file's name."""

    observations = _whole_names(observations)
    if not any(item.kind == "log" and item.component is None for item in observations):
        return list(observations)
    known = sorted({item.component for item in observations if item.component and item.kind in ("signal", "run", "change", "metric", "edge")
                    and not item.flagged}, key=len, reverse=True)
    patterns = [(k, re.compile(spelled(k))) for k in known]
    placed = []
    for item in observations:
        if item.kind == "log" and item.component is None:
            inside = [k for k, pattern in patterns if pattern.search(item.text)]
            name = next((k for k in inside if " " not in k or naming(item.text, k, about=_subjects(), known=known) == "NAMED"), None)
            # A line about "hub builder archive" is not given to hub builder, and not to the service that raised the alert. Whose it is, is not known.
            name = name or (f"{inside[0]} (unclear)" if inside else item.data.get("file_stem"))
            if name:
                item = replace(item, component=name, origin=norm(name) if item.origin.startswith("file:") else item.origin)
        placed.append(item)
    return placed


def _gaps(findings: list[Finding], triage: Triage, entry: str, have: set[str], graph: DependencyGraph,
          usable: list[Observation]) -> list[Gap]:
    """Open questions, weakest link first."""

    gaps: list[Gap] = []
    primary = findings[0] if findings else None
    if "signal" not in have:
        gaps.append(Gap("signal", "What was reported as abnormal?", ("signal",)))
    if primary is None or triage == "INSUFFICIENT_EVIDENCE":
        measured = any(item.kind == "signal" and number(item.data.get("value")) is not None and item.data.get("name") for item in usable)
        gaps.append(Gap("failure", f"Did {entry or 'anything'} actually fail?",
                        ("metric", "trace", "log", "run", "quality") if measured else ("log", "run", "quality", "metric", "trace"), entry,
                        "real incident against false alarm"))
    else:
        name = primary.mechanism.id if primary.mechanism else "unknown mechanism"
        place = primary.component
        if primary.mechanism is None:
            gaps.append(Gap("mechanism", f"How did {place} fail?", ("log", "trace", "run", "quality", "schema", "metric"), place, name))
        if (primary.mechanism is None or primary.mechanism.id in _GENERIC) and primary.trigger is None:
            # The error may only repeat a problem that began earlier in the flow.
            late = len(gaps)
            if "edge" not in have or not graph.parents(place):
                gaps.append(Gap("upstream_map", f"What does {place} depend on?", ("edge", "trace"), place, "failure passed down from upstream"))
            looked = {norm(item.component) for item in usable if item.kind in ("run", "log", "metric") and item.component}
            for parent in graph.parents(place):
                if norm(parent) in looked:
                    continue  # answered: one look shows whether it is failing
                gaps.append(Gap("upstream", f"Is {parent}, which feeds {place}, failing too?", ("run", "log", "metric"), parent,
                                "failure passed down from upstream", strict=True))
            if primary.candidate and primary.candidate.hits:  # its own error is known, so look upstream first
                gaps[:] = gaps[late:] + gaps[:late]
        if primary.trigger is None and not primary.self_rooted and not primary.demand_growth:
            told = primary.candidate.series[:1] if primary.candidate else []
            gaps.append(Gap("trigger", f"What set off the failure in {place}?", ("change", "code", "config", "schema"), place, name,
                            witnesses=tuple({line.points[-1].origin for line in told if line.points[-1].origin})))
            if not graph.parents(place):
                gaps.append(Gap("upstream_map", f"What does {place} depend on?", ("edge",), place, name))
            for name_ in graph.ancestors(place):
                gaps.append(Gap("upstream_change", f"Did a change to {name_}, upstream of {place}, set it off?", ("change", "code"), name_, name, strict=True))
                if not graph.parents(name_):
                    gaps.append(Gap("upstream_map", f"What does {name_} depend on?", ("edge",), name_, name, strict=True))
        if primary.self_rooted and primary.mechanism and not primary.mechanism.self_when and not primary.condition:
            # "The source did it" only holds once the changes made to the source have been read.
            for name_ in graph.ancestors(place):
                gaps.append(Gap("upstream_change", f"Did a change to {name_}, upstream of {place}, set it off?", ("change", "code"), name_, name, strict=True))
                if not graph.parents(name_):
                    gaps.append(Gap("upstream_map", f"What does {name_} depend on?", ("edge",), name_, name, strict=True))
        if primary.rivals:
            gaps.append(Gap("rivals", "Which of the competing changes is responsible?", ("metric", "code", "config", "log"), place, name))
        counter = primary.trigger.check("counterfactual").result if primary.trigger else ""
        if counter in ("UNKNOWN", "SUPPORTED"):
            gaps.append(Gap("counterfactual", "Would it have failed without this change?", ("metric", "run", "code", "config", "log"), place, name))
        if len(primary.origins.get("mechanism", [])) < 2:
            gaps.append(Gap("second_origin", f"Everything about the failure comes from one origin "
                            f"({', '.join(primary.origins.get('mechanism', [])) or 'none'}). Does another agree?",
                            ("metric", "run", "log", "trace", "quality", "schema"), place, name))
        if primary.trigger and len(primary.origins.get("trigger", [])) < 2:
            gaps.append(Gap("trigger_origin", "Only one origin records the change. Did it really take effect?", ("config", "code", "log"), place, name))
    if primary is not None and triage == "CONFIRMED_INCIDENT" and "trace" not in have and primary.candidate and not primary.candidate.hits:
        # Everything that waits looks slow. Only the call path shows where the time goes.
        gaps.insert(0, Gap("call_path", f"Is {primary.component} slow itself, or waiting for something it calls?", ("trace",), primary.component,
                           "the delay is passed on by a dependency"))
    if triage != "FALSE_ALARM" and "edge" not in have:
        gaps.append(Gap("impact", "What depends on the failing component?", ("edge", "trace"), entry, "blast radius"))
    elif triage == "CONFIRMED_INCIDENT":
        # Dependency maps may be split over several sources, and reach is only known once all are read.
        gaps.append(Gap("impact", "What else depends on it, directly or further down?", ("edge",), None, "blast radius"))
    return gaps


def _missing(findings: list[Finding], triage: Triage, have: set[str], usable: list[Observation], entry: str) -> list[str]:
    wanted: list[str] = []
    label = {"log": "error logs", "metric": "metrics around the alert", "run": "run history", "change": "change or deployment history",
             "edge": "a dependency map"}
    if triage == "INSUFFICIENT_EVIDENCE":
        wanted += [f"{label[k]} for {entry or 'the component'}" for k in ("log", "run", "metric") if k not in have]
        if not wanted:
            wanted.append(f"a record from an independent origin showing whether {entry or 'the component'} failed")
    primary = findings[0] if findings else None
    if primary and triage == "CONFIRMED_INCIDENT":
        if "change" not in have:
            wanted.append(label["change"])
        unsure = primary.trigger if primary.trigger and primary.trigger.two_clocks else \
            primary.undecided[0] if primary.undecided and primary.root_status != "IDENTIFIED" else None
        alike = [item.change.component for item in primary.undecided if relation(item.change.component, primary.component) == "UNKNOWN"]
        if alike:
            wanted.append(f"a record that says whether {alike[0]} is {primary.component}")
        if unsure and unsure.change.component not in alike:
            wanted.append(f"proof of the order: whether the clocks behind {change_label(unsure.change)} and the failure agree")
        if entry and relation(primary.component, entry) == "UNKNOWN":
            wanted.append(f"a record that says whether {primary.component} is {entry}, which raised the alert")
        if not primary.trigger and not primary.past.complete and primary.root_status != "IDENTIFIED" and primary.mechanism and primary.mechanism.self_rooted \
                and not primary.mechanism.self_when:
            wanted.append(f"a complete change history of {primary.component}: {'; '.join(primary.past.gaps()) or 'a relevant source was not read'}")
        if primary.mechanism is None:
            wanted.append(f"a detailed error message from {primary.component}")
        if primary.root_status == "MECHANISM_ONLY":
            wanted.append(f"what changed for {primary.component} before the first failure")
        open_ones = [item for item in (primary.trigger, *primary.rivals, *primary.undecided, *primary.ruled_out) if item and item.doubtful and item.check("place").result != "FAIL" and item.check("order").result != "FAIL"]
        if open_ones and primary.root_status != "IDENTIFIED":
            wanted.append(f"whether {change_label(open_ones[0].change)} was carried out in production: its deployment status, the old and the new value, or its diff")
        if primary.trigger and primary.mechanism and primary.mechanism.access and not primary.trigger.linked and primary.candidate \
                and not refused_resources(primary.candidate.hits, primary.component):
            wanted.append("which resource was refused, and which access covers it")
        if primary.trigger and not primary.trigger.linked:
            wanted.append(f"what {change_label(primary.trigger.change)} did: a measurement from before and after it, or an error that names what it changed")
        if primary.trigger and primary.trigger.check("counterfactual").result in ("UNKNOWN", "SUPPORTED"):
            wanted += _missing_before(primary, usable)
        if len(primary.origins.get("mechanism", [])) < 2:
            wanted.append("a second origin that confirms the failure")
        if "edge" not in have:
            wanted.append(label["edge"])
    if any(number(item.data.get("value")) is None for item in usable if item.kind == "metric"):
        wanted.append("readable values for some metrics")
    return list(dict.fromkeys(wanted))


def _missing_before(finding: Finding, usable: Sequence[Observation]) -> list[str]:
    """What is not known about the time before the change. An earlier success that is on record and cited is not asked for again."""

    trigger = finding.trigger
    assert trigger is not None
    change, counter = trigger.change, trigger.check("counterfactual")
    before = [item for item in usable if item.id in counter.evidence and item.id != change.id and item.ts and change.ts and item.ts <= change.ts
              and same_component(item.component, finding.component)]
    if not any(is_health(item) or item.kind == "metric" for item in before):
        return ["behaviour before the change: earlier runs, demand or limits"]
    _, old, new = change_values(change)
    # It worked before, which says nothing about how much it needed.
    amount = finding.mechanism is not None and finding.mechanism.relation in ("capacity", "duration") and number(old) is not None and number(new) is not None
    return ["how much was needed or allowed: demand and limits before and after the change"] if amount and not counter.calculation else []


__all__ = ["Assessment", "Candidate", "Finding", "Gap", "Link", "UP_IS_BAD", "assess", "origin_groups", "status_of", "trigger_witnesses"]
