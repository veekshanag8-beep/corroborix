"""The explanations that were compared, each with what speaks for it and against it.

Nothing is listed that was not tested against retrieved records. When a test could not be
made, the hypothesis stays UNRESOLVED and says what is missing.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from corroborix.intake.model import Observation
from corroborix.topology import same_component

from .assess import Assessment, Finding
from .causal import CLOCK_SKEW, Trigger, describe_change
from .facts import TRAFFIC, is_failure, is_health


def _row(statement: str, status: str, reason: str, *, component: str | None = None, supports: Sequence[str] = (), contradicts: Sequence[str] = (),
         missing: Sequence[str] = ()) -> dict[str, Any]:
    return {"statement": statement, "component": component, "status": status, "reason": reason, "supporting_evidence": list(dict.fromkeys(supports))[:6],
            "contradicting_evidence": list(dict.fromkeys(contradicts))[:6], "missing": list(missing)}


def _change(trigger: Trigger, status: str, reason: str) -> dict[str, Any]:
    good = [i for check in trigger.checks if check.result in ("PASS", "SUPPORTED") for i in check.evidence]
    bad = [i for check in trigger.checks if check.result == "FAIL" for i in check.evidence]
    return _row(f"{describe_change(trigger.change)}, and this caused it.", status, reason, component=trigger.change.component,
                supports=good, contradicts=[i for i in bad if i not in good] or bad,
                missing=[check.explanation for check in trigger.checks if check.result == "UNKNOWN"])


def _upstream(finding: Finding, result: Assessment, observations: Sequence[Observation]) -> list[dict[str, Any]]:
    """Could the failure have been passed down by something this component depends on?"""

    rows = []
    onset = finding.candidate.onset if finding.candidate else None
    for name in result.graph.parents(finding.component)[:4]:
        if finding.trigger and same_component(finding.trigger.change.component, name):
            continue  # that is the selected explanation
        statement = f"{name} failed first and passed the problem on to {finding.component}."
        own = [item for item in observations if not item.flagged and same_component(item.component, name)]
        failed = [item for item in own if is_failure(item) and item.kind in ("run", "log", "trace") and (onset is None or item.ts is None or item.ts <= onset)]
        slow = [line for line in result.series if same_component(line.component, name) and line.abnormal and line.sustained]
        fine = [item for item in own if is_health(item) and item.kind in ("run", "trace") and item.ts and (onset is None or item.ts >= onset)]
        calm = [line for line in result.series if line.derived and same_component(line.component, name) and not line.moved]
        if failed or slow:
            rows.append(_row(statement, "UNRESOLVED", f"{name} also shows problems.", component=name,
                             supports=[item.id for item in failed[:3]] + [i for line in slow for i in line.evidence[:2]]))
        elif fine or calm:
            rows.append(_row(statement, "REJECTED", f"{name} kept working normally after it began.", component=name,
                             contradicts=[item.id for item in fine[-2:]] + [line.points[-1].id for line in calm[:2]]))
        else:
            rows.append(_row(statement, "UNRESOLVED", f"Nothing retrieved shows how {name} was doing at the time.", component=name,
                             missing=[f"Runs, logs or traces of {name} from when it began"]))
    return rows


def _demand(finding: Finding, result: Assessment) -> list[dict[str, Any]]:
    if finding.demand_growth or not (finding.mechanism is None or finding.mechanism.relation == "capacity" or
                                     (finding.candidate and not finding.candidate.hits)):
        return []
    statement = f"{finding.component} received more work than usual."
    lines = [line for line in result.series if same_component(line.component, finding.component) and TRAFFIC.search(line.name) and not line.derived]
    if not lines:
        return [_row(statement, "UNRESOLVED", "No measure of incoming work was retrieved.", component=finding.component,
                     missing=[f"Request or input volume of {finding.component}"])]
    line = lines[0]
    if line.moved and line.direction == "up":
        return [_row(statement, "UNRESOLVED", f"{line.name} rose from {line.baseline:g} to {line.peak:g}.", component=finding.component, supports=line.evidence)]
    return [_row(statement, "REJECTED", f"{line.name} did not rise.", component=finding.component, contradicts=[line.points[0].id, line.points[-1].id])]


def hypotheses(finding: Finding, result: Assessment, observations: Sequence[Observation]) -> list[dict[str, Any]]:
    """The selected explanation first, then what was compared with it."""

    rows: list[dict[str, Any]] = []
    sure = finding.root_status == "IDENTIFIED"
    status = "SELECTED" if sure else "LEADING"
    if finding.trigger:
        counter = finding.trigger.check("counterfactual")
        tied = finding.root_status == "AMBIGUOUS"
        rows.append(_change(finding.trigger, "UNRESOLVED" if tied else status, "It fits as well as at least one other change." if tied else counter.explanation))
    elif finding.demand_growth:
        rows.append(_row(f"{finding.component} received more work than its limit allows.", status, finding.chain[0].statement, component=finding.component,
                         supports=finding.demand_growth["evidence"]))
    elif finding.self_rooted:
        origin = finding.condition.component if finding.condition else finding.component
        rows.append(_row(finding.self_rooted, status, "The evidence states it directly." if not finding.condition else "It was unhealthy first.",
                         component=origin, supports=finding.chain[0].evidence))
    rows += [_change(item, "UNRESOLVED", "It explains the failure equally well.") for item in finding.rivals]
    rows += [_change(item, "LESS_LIKELY" if sure else "UNRESOLVED", item.undecided) for item in finding.undecided[:4]]
    for item in finding.ruled_out[:6]:
        failed = [check.explanation for check in item.checks if check.result == "FAIL"]
        rows.append(_change(item, "REJECTED" if failed else "LESS_LIKELY",
                            " ".join(failed) or f"It is less strongly supported: {item.check('counterfactual').explanation}"))
    rows += _upstream(finding, result, observations) + _demand(finding, result)
    for option in finding.alternatives[:3]:
        if option.mechanism:
            rows.append(_row(f"{option.component} {option.mechanism.title}.", "LESS_LIKELY", "The evidence matches the selected explanation better.",
                             component=option.component, supports=option.evidence[:4]))
    if not any(row["status"] in ("SELECTED", "LEADING", "UNRESOLVED") for row in rows):
        rows.insert(0, _row(f"Something not in the evidence set off the failure of {finding.component}.", "UNRESOLVED",
                            "Every explanation that could be tested was rejected.", component=finding.component, missing=result.missing[:4]))
    for number, row in enumerate(rows, 1):
        row["id"] = f"H{number}"
    return rows


def knowledge(finding: Finding, result: Assessment, tested: Sequence[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """What was seen, what was concluded from it, what was taken for granted, and what is not known."""

    reasoned = finding.trigger.check("counterfactual").explanation if finding.trigger else ""
    facts = [{"statement": link.statement, "evidence": link.evidence} for link in finding.chain
             if link.evidence and link.statement != reasoned and (link.role != "impact" or "was affected" in link.statement)]
    inferences = [{"statement": finding.root_cause, "evidence": finding.cited()[:6]}]
    if finding.trigger:
        inferences += [{"statement": check.explanation, "evidence": check.evidence} for check in finding.trigger.checks
                       if check.name in ("compatibility", "counterfactual") and check.result in ("PASS", "SUPPORTED")]
    inferences += [{"statement": link.statement, "evidence": link.evidence} for link in finding.chain
                   if link.role == "impact" and "was affected" not in link.statement]
    assumed = [f"Clocks of different sources agree to within {CLOCK_SKEW.total_seconds() / 60:.0f} minutes. A smaller gap between two sources does not prove an order."]
    if finding.candidate and finding.candidate.series:
        assumed.append("The earlier readings show normal behaviour. No longer history was retrieved.")
    if result.graph.edges():
        assumed.append("The retrieved dependencies are complete.")
    if len(finding.origins.get("mechanism", [])) > 1:
        assumed.append("Origins that record no relation to each other are independent.")
    facts += [{"statement": f"{len(item.failures)} earlier failure record(s) of {item.component} are history: it worked again from {item.at:%H:%M:%S}. "
               "They explain nothing here.", "evidence": [*item.failures[:2], *item.shown_by[:2]]} for item in result.history]
    unknown = list(dict.fromkeys([*(text for row in tested if row["status"] in ("UNRESOLVED", "SELECTED", "LEADING") for text in row["missing"]), *result.missing]))
    return {"observed_facts": facts, "inferences": inferences, "assumptions": [{"statement": text, "evidence": []} for text in assumed],
            "unknowns": [{"statement": text, "evidence": []} for text in unknown[:8]]}
