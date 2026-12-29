"""Turn a supported finding into a specific, reviewable recommendation.

Values come from cited records or from arithmetic on them. When a value is not in the
evidence the recommendation says so and leaves the decision to the engineer.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

from corroborix.intake.model import Observation
from corroborix.intake.parse import number
from corroborix.reasoning.assess import Assessment, Finding
from corroborix.reasoning.causal import change_label, change_values, describe_change
from corroborix.reasoning.facts import Series
from corroborix.topology import same_component

LEVELS = ("LOW", "MEDIUM", "HIGH")
# Review policy, not evidence: how long to watch before calling a fix good.
WATCH_MINUTES = 15
WATCH_RUNS = 2


def recommend(finding: Finding, result: Assessment, observations: Sequence[Observation],
              tested: dict[str, Any], verified: dict[str, Any] | None = None) -> dict[str, Any]:
    """One recommendation, or read-only checks when the evidence does not justify a change."""

    impact = _impact(finding, result, observations)
    if verified and verified["result"] == "FAIL":
        failed = next(row for row in verified["checks"] if row["result"] == "FAIL")
        return _checks_only(finding, impact) | {"reason": f"The evidence check '{failed['check']}' failed: {failed['detail']}"}
    if finding.root_status != "IDENTIFIED" or finding.grade not in ("HIGH", "MEDIUM") or finding.mechanism is None:
        return _checks_only(finding, impact)
    action = _action(finding, observations)
    risk = _risk(finding, result, tested, action, observations)
    validation = _validation(finding, result, action, observations)
    return {
        "kind": "PROPOSED_CHANGE" if action["changes_system"] else "PROPOSED_OPERATION",
        "executed": False,
        "action": action,
        "risk": risk,
        "impact": impact | {"if_applied": action["effect"], "if_not_applied": finding.mechanism.if_unresolved,
                            "estimated": impact["estimated"] | {"expected_benefit": action.pop("effect")}},
        "validation": validation,
        "rollback": _rollback(finding, action, validation, result),
    }


def withdraw(finding: Finding, result: Assessment, observations: Sequence[Observation], failures: Sequence[str]) -> dict[str, Any]:
    """What is left of a recommendation whose plan did not hold: checks that only read."""

    return _checks_only(finding, _impact(finding, result, observations)) | {
        "reason": f"The proposed change was withdrawn, because its validation plan failed {len(failures)} check(s). {' '.join(failures[:2])}"}


def _checks_only(finding: Finding, impact: dict[str, Any]) -> dict[str, Any]:
    checks = list(finding.mechanism.checks) if finding.mechanism else [
        *([f"Compare the version before and after {change_label(finding.trigger.change)}, and test the failing input on both."]
          if finding.trigger else []),
        f"Read the full error output of {finding.component} for the failing run.",
        f"List every change to {finding.component} and what feeds it in the 72 hours before the first failure.",
        "Compare the failing input with the last input that worked."]
    if finding.rivals and finding.trigger:
        checks.insert(0, "Find which of these changes is responsible: " + "; ".join(
            describe_change(item.change) for item in [finding.trigger, *finding.rivals]) + ".")
    reason = {"SUSPECTED": "A change is suspected, but the evidence does not show how it caused the failure.", "AMBIGUOUS": "Several changes explain the failure equally well.",
              "MECHANISM_ONLY": "How it failed is known, but not what set it off.",
              "UNDETERMINED": "The cause is not established."}.get(
        finding.root_status, f"Confidence is {finding.grade}, which is too low to recommend a change.")
    return {"kind": "READ_ONLY_CHECKS", "executed": False, "action": None, "reason": reason, "checks": checks, "risk": {
        "level": "LOW", "factors": [{"factor": "scope", "level": "LOW", "reason": "These checks only read.", "evidence": []}], "areas": []},
        "impact": impact | {"if_applied": "No system changes.",
                            "if_not_applied": finding.mechanism.if_unresolved if finding.mechanism else "The failure may continue."},
        "validation": None, "rollback": None}


# -- action --------------------------------------------------------------------------
def _action(finding: Finding, observations: Sequence[Observation]) -> dict[str, Any]:
    mechanism, trigger, component = finding.mechanism, finding.trigger, finding.component
    assert mechanism is not None
    base: dict[str, Any] = {"component": component, "parameter": None, "current_value": None, "proposed_value": None,
                            "changes_system": True, "evidence": finding.chain[0].evidence[:4], "open_decisions": []}
    if trigger:
        change = trigger.change
        parameter, old, new = change_values(change)
        target = change.component or component
        cited = list(dict.fromkeys([change.id, *trigger.check("counterfactual").evidence, *finding.chain[0].evidence]))[:6]
        if parameter and old is not None and new is not None and not _is_version(parameter):
            live = next((item for item in observations if item.kind == "config" and not item.flagged
                         and same_component(item.component, target)
                         and str(item.data.get("parameter", "")).lower().endswith(re.split(r"[.\[\]]", parameter)[-1].lower())), None)
            current = live.data.get("value") if live else new
            decisions = []
            if live and str(current) != str(new):
                decisions.append(f"The live configuration shows {current}, not {new}. Confirm which one is in effect.")
            return base | {
                "summary": f"Set {parameter} on {target} back from {current} to {old}.",
                "component": target, "parameter": parameter, "current_value": current, "proposed_value": old,
                "value_source": f"{old} is the value recorded before {change_label(change)}.",
                "evidence": list(dict.fromkeys(cited + ([live.id] if live else []))), "open_decisions": decisions,
                "steps": [f"Confirm {parameter} is still {current} on {target}.",
                          f"Change {parameter} to {old} through the normal release process.",
                          f"Check that {target} has picked up the new value."],
                "effect": f"{component} should stop failing this way: {trigger.check('counterfactual').explanation}"}
        previous = old if old is not None else None
        label = change_label(change)
        special = {
            "restore_grant": f"Restore the access that {label} removed from {target}.",
            "restore_contract": f"Restore the data contract that {label} changed on {target}, or have {component} accept both versions.",
            "renew_credential": f"Point {component} at a valid credential. {label} left it with one that is rejected.",
        }.get(mechanism.remedy)
        return base | {
            "summary": special or f"Roll back {label} on {target}" + (f" to {previous}" if previous is not None else "") + ".",
            "component": target, "parameter": parameter or None, "current_value": new, "proposed_value": previous,
            "value_source": "Recorded in the change." if previous is not None else "The earlier version is not in the evidence.",
            "evidence": cited,
            "open_decisions": [] if previous is not None else [f"Find the last version of {target} that worked before {label}."],
            "steps": [f"Review what {label} changed: {change.text[:160]}",
                      special or "Prepare a rollback through the normal release process.",
                      f"Rerun {component} on the failed input only after the change is live."],
            "effect": f"{component} should work as it did before {label}."}
    if finding.demand_growth:
        growth = finding.demand_growth
        return base | {
            "summary": f"Reduce demand on {component}, or ask for a limit above the observed {growth['to']:g}.",
            "parameter": growth["metric"], "current_value": growth["to"], "evidence": growth["evidence"],
            "value_source": "Observed demand. The evidence does not contain an approved new limit.",
            "open_decisions": [f"Is the growth from {growth['from']:g} to {growth['to']:g} expected?", "What new limit is acceptable?"],
            "steps": ["Find which caller grew.", "Spread or batch its requests, or request a higher limit."],
            "effect": "Requests should fit the limit again."}
    if finding.condition:
        return base | {
            "summary": f"Contact the owner of {finding.condition.component}, and rerun {component} once it recovers.", "changes_system": False,
            "component": component, "evidence": finding.chain[0].evidence[:4], "value_source": "No value is proposed: nothing here needs changing.",
            "steps": [f"Confirm that {finding.condition.component} is still {finding.condition.data['dependency_status']}.",
                      "Keep the last good output in use.", f"Rerun {component} after recovery."],
            "effect": "Output stays at its last good version until then."}
    detail = finding.candidate.schema if finding.candidate else None
    templates: dict[str, tuple[str, list[str], str, bool]] = {
        "restore_contract": (
            f"Agree the changed fields with the producer, and have {component} reject or map them until then.",
            ["Send the producer the exact field differences.", "Hold affected batches outside the main table.",
             "Update the contract only after both sides agree."], "Affected batches wait instead of failing or loading wrongly.", True),
        "quarantine_data": (
            f"Hold the affected input of {component} aside, and ask its source for a corrected delivery.",
            ["Identify the affected load by its time and source.", "Move it out of the publishing path, keeping the original.",
             "Reload once a corrected delivery passes the same checks."], "Reports stop using the bad records but may be incomplete until reload.", True),
        "ride_out_provider_incident": (
            f"Pause retries for {component} until the provider recovers, then rerun the failed work.",
            ["Confirm the provider's status for this service and region.", "Pause or slow automatic retries.",
             "Rerun failed work in order after recovery."], "Work is delayed but not lost.", False),
        "wait_for_dependency": (
            f"Contact the owner of the failing dependency, and rerun {component} once it recovers.",
            ["Send the owner the failing calls and times.", "Keep the last good output available.", "Rerun after recovery."],
            "Output stays at its last good version until then.", False),
        "renew_credential": (
            f"Issue a new credential for {component} and retire the one that is rejected.",
            ["Confirm which credential the component uses.", "Issue a replacement through the secret manager.",
             "Restart or reload the component."], "The component can sign in again.", True),
        "rerun_after_input": (
            f"Rerun {component} once its input has arrived and been checked.",
            ["Confirm the input is complete.", "Rerun only the affected period.", "Check that consumers were refreshed."],
            "Consumers receive the delayed data.", False)}
    summary, steps, effect, changes = templates.get(mechanism.remedy, (
        f"Undo what caused {component} to fail, once its owner confirms it.", list(mechanism.checks), "The failure should stop.", True))
    if detail:
        fields = detail["removed"] + [c["column"] for c in detail["changed"]]
        summary = f"{summary} Fields: {', '.join(fields[:5])}."
    return base | {"summary": summary, "steps": steps, "effect": effect, "changes_system": changes,
                   "value_source": "No configuration value is proposed: none is in the evidence.", "evidence": finding.chain[0].evidence[:4]}


def _is_version(parameter: str) -> bool:
    return bool(re.search(r"(?i)version|commit|image|sha|sql|query|snippet|schema|code", parameter))


# -- impact ---------------------------------------------------------------------------
def _impact(finding: Finding, result: Assessment, observations: Sequence[Observation]) -> dict[str, Any]:
    reach = result.graph.impact(finding.component)
    failing = [item.component for item in finding.explains]
    names = [finding.component, *failing]
    seen: list[dict[str, Any]] = []
    for name in names:
        runs = [item for item in observations if item.kind == "run" and not item.flagged and same_component(item.component, name)]
        bad = [item for item in runs if item in result.failures]
        if bad:
            seen.append({"component": name, "statement": f"{len(bad)} of {len(runs)} recorded run(s) failed.", "evidence": [item.id for item in bad[:3]]})
        elif hits := [item for item in result.failures if same_component(item.component, name)]:
            seen.append({"component": name, "statement": f"{len(hits)} failure record(s).", "evidence": [item.id for item in hits[:3]]})
        for line in [line for line in result.series if line.abnormal and line.sustained and same_component(line.component, name)][:2]:
            seen.append({"component": name, "statement": f"{line.name} went from {line.baseline:g} to {line.peak:g}.", "evidence": line.evidence[:3]})
    reachable = [str(item["component"]) for item in reach if not any(same_component(str(item["component"]), name) for name in failing)]
    last = [str(item["component"]) for item in reach if not result.graph.impact(str(item["component"]))]
    stated = sorted({str(item.data[key])[:120] for item in result.signals for key in ("business_impact", "impact", "sla") if isinstance(item.data.get(key), str)})
    return {
        "observed": {"basis": "Measured: each statement cites its records.", "statements": seen[:8]},
        "estimated": {"basis": "Estimated from the dependency map. Not measured." if result.graph.edges() else "No dependency map was retrieved, so the reach is unknown.",
                      "components_at_risk": reachable,
                      "user_facing": " ".join(stated) if stated else f"Whoever uses {', '.join(last[:3])} may see old, slow or missing results." if last
                      else "The evidence does not say who uses this."},
        "affected_component": finding.component,
        "failing_downstream": [{"component": item.component, "evidence": item.evidence[:3]} for item in finding.explains],
        "at_risk_downstream": [item for item in reach if not any(same_component(str(item["component"]), name) for name in failing)],
        "blast_radius": len({str(item["component"]) for item in reach} | {
            name for name in failing if not any(same_component(name, str(item["component"])) for item in reach)}),
        "dependency_map": "available" if result.graph.edges() else "not in the evidence, so wider impact is unknown",
        "business_context": sorted({str(item.data[key])[:120] for item in result.signals for key in ("business_impact", "impact", "sla")
                                    if isinstance(item.data.get(key), str)}),
    }


# -- risk --------------------------------------------------------------------------------
def _risk(finding: Finding, result: Assessment, tested: dict[str, Any], action: dict[str, Any],
          observations: Sequence[Observation]) -> dict[str, Any]:
    factors: list[dict[str, Any]] = []

    def add(factor: str, level: str, reason: str, evidence: Sequence[str] = ()) -> None:
        factors.append({"factor": factor, "level": level, "reason": reason, "evidence": list(evidence)})

    add("diagnosis confidence", "LOW" if finding.grade == "HIGH" else "MEDIUM", f"The diagnosis is graded {finding.grade} ({finding.score:.2f}).")
    changing = [item["origin"] for item in tested.get("removals", []) if item["effect"] == "CHANGES"]
    bearing = tested.get("load_bearing", [])
    if changing:
        add("diagnosis stability", "HIGH", f"Without {', '.join(changing)}, a different cause would be named.")
    elif bearing:
        add("diagnosis stability", "MEDIUM", f"The cause cannot be established without {', '.join(bearing[:3])}. Check that source first.")
    else:
        add("diagnosis stability", "LOW", "No single origin decides the answer.")
    if action["proposed_value"] is not None and action["parameter"]:
        add("reversibility", "LOW", f"One recorded value changes, and {action['current_value']} can be put back.", action["evidence"][:1])
    elif finding.trigger:
        add("reversibility", "MEDIUM", "A rollback may carry other changes from the same release.", [finding.trigger.change.id])
    elif not action["changes_system"]:
        add("reversibility", "LOW", "No configuration or code changes.")
    else:
        add("reversibility", "MEDIUM", "The step affects data or access, so keep the original until it is validated.")
    if finding.domain == "auth_connectivity" and action["changes_system"]:
        add("security", "MEDIUM", "Access is being widened or replaced. Confirm that the removal was not deliberate.")
    reach = result.graph.impact(finding.component)
    if not result.graph.edges():
        add("blast radius", "MEDIUM", "No dependency map was retrieved, so the reach is unknown.")
    else:
        add("blast radius", "LOW" if len(reach) <= 1 else "MEDIUM" if len(reach) <= 4 else "HIGH",
            f"{len(reach)} component(s) depend on {finding.component}.", list(reach[0]["evidence"]) if reach else ())  # type: ignore[call-overload]
    shared = _shared_limit(finding, action, observations)
    if shared:
        add(*shared)
    areas = _areas(finding, result, action, observations, shared)
    level = LEVELS[max(LEVELS.index(item["level"]) for item in [*factors, *areas] if item["level"] in LEVELS)]
    return {"level": level, "rule": "The overall level is the highest single factor or area. An area counts as the lower of its likelihood and severity.",
            "factors": factors, "areas": areas,
            "disruption": "A restart or reload may be needed for the new value to take effect. The evidence does not say."
            if action["parameter"] and action["proposed_value"] is not None else "Depends on the release process. The evidence does not say."}


def _areas(finding: Finding, result: Assessment, action: dict[str, Any], observations: Sequence[Observation],
           shared: tuple[str, str, str, list[str]] | None) -> list[dict[str, Any]]:
    """What could go wrong if this is applied. Always the same seven questions, so none is skipped."""

    found: list[dict[str, Any]] = []

    def add(area: str, likelihood: str, severity: str, reason: str, evidence: Sequence[str] = (), basis: str = "evidence") -> None:
        level = "UNKNOWN" if "UNKNOWN" in (likelihood, severity) else LEVELS[min(LEVELS.index(likelihood), LEVELS.index(severity))]
        found.append({"area": area, "likelihood": likelihood, "severity": severity, "level": level, "reason": reason, "evidence": list(evidence)[:3], "basis": basis})

    setting = bool(action["parameter"]) and action["proposed_value"] is not None
    changes, place = action["changes_system"], action["component"]
    leaf = re.split(r"[.\[\]]", str(action["parameter"] or ""))[-1].lower()
    live = [item for item in observations if item.kind in ("log", "note") and leaf and leaf in item.text.lower() and not item.flagged
            and re.search(r"(?i)re-?load|hot|without restart", item.text) and same_component(item.component, place)]
    live = live or [item for item in observations if item.kind in ("log", "note") and leaf and leaf in item.text.lower() and not item.flagged
                    and re.search(r"(?i)configuration reloaded", item.text)]
    reach = len(result.graph.impact(finding.component))
    wide = "HIGH" if reach > 4 else "MEDIUM" if reach else "LOW"
    if not changes:
        add("service disruption", "LOW", "LOW", "No configuration or code changes.")
    elif live:
        add("service disruption", "LOW", wide, f"{place} took the last change to this setting without a restart.", [live[-1].id])
    else:
        add("service disruption", "UNKNOWN", wide, "A restart may be needed. The evidence does not say.", basis="not in the evidence")
    if finding.mechanism and finding.mechanism.remedy in ("restore_contract", "quarantine_data") or re.search(r"retention|ttl|cleanup|purge", leaf):
        add("data loss", "MEDIUM", "HIGH", "The step moves, reshapes or expires data. Keep the original until the result is checked.", basis="kind of change")
    else:
        add("data loss", "LOW", "HIGH", "The step writes and deletes no data itself.", basis="kind of change")
    if shared:
        add("performance", shared[1], "MEDIUM", shared[2], shared[3])
    elif setting and finding.trigger:
        add("performance", "LOW", "MEDIUM", f"The value was in use before {change_label(finding.trigger.change)}.", [finding.trigger.change.id])
    else:
        add("performance", "UNKNOWN" if changes else "LOW", "MEDIUM", "No earlier measurement of this step was retrieved." if changes else "Only work that failed is repeated.",
            basis="not in the evidence" if changes else "kind of change")
    if finding.domain == "auth_connectivity" and changes:
        add("security", "MEDIUM", "HIGH", "Access is widened or replaced. Confirm that removing it was not deliberate.", action["evidence"][:1])
    else:
        add("security", "LOW", "MEDIUM", "No access, credential or network rule changes.", basis="kind of change")
    if result.graph.edges():
        add("dependency failures", "LOW", wide, f"{reach} component(s) depend on {finding.component}.", [str(edge["evidence"]) for edge in result.graph.edges()[:1]])
    else:
        add("dependency failures", "UNKNOWN", "UNKNOWN", "No dependency map was retrieved.", basis="not in the evidence")
    moment = finding.trigger.change.ts if finding.trigger else None
    later = [item for item in observations if item.kind == "change" and not item.flagged and moment and item.ts and item.ts > moment
             and same_component(item.component, place)]
    if later:
        add("unintended side effects", "MEDIUM", "MEDIUM", f"{len(later)} later change(s) to {place} may rely on the present state.", [item.id for item in later])
    elif changes and finding.trigger and not setting:
        add("unintended side effects", "MEDIUM", "MEDIUM", "A rollback may carry other changes from the same release.", [finding.trigger.change.id])
    else:
        add("unintended side effects", "LOW", "MEDIUM", "No later change to it was retrieved." if finding.trigger else "Nothing else is touched.")
    add("irreversibility", "LOW" if setting or not changes else "MEDIUM", "MEDIUM", f"{action['current_value']} can be put back." if setting else
        "Nothing needs undoing." if not changes else "Record the present state first. The evidence does not show how to undo this step.", basis="kind of change")
    return found


def _shared_limit(finding: Finding, action: dict[str, Any], observations: Sequence[Observation]) -> tuple[str, str, str, list[str]] | None:
    """Would restoring a per-instance limit overload what every instance shares?"""

    proposed = number(action["proposed_value"])
    if finding.mechanism is None or finding.mechanism.id != "connection_pool_exhaustion" or proposed is None:
        return None
    replicas = next((item for item in observations if item.kind == "config" and re.search(
        r"(?i)replicas|instances", str(item.data.get("parameter", ""))) and same_component(item.component, action["component"])
        and number(item.data.get("value"))), None)
    server = next((item for item in observations if item.kind in ("log", "config", "metric") and item.component and not item.flagged
                   and not same_component(item.component, action["component"])
                   and any(re.search(r"(?i)max_?conn", key) and number(value) for key, value in item.data.items())), None)
    if server is None:
        return "shared limit", "MEDIUM", "The database's own connection limit is not in the evidence. Check it before raising the pool.", []
    count = number(replicas.data["value"]) if replicas else None
    limit = next(number(v) for k, v in server.data.items() if re.search(r"(?i)max_?conn", k) and number(v))
    total = proposed * (count or 1)
    cited = [server.id, *([replicas.id] if replicas else [])]
    assert limit is not None
    note = f"{count:g} instance(s) x {proposed:g} = {total:g}" if count else f"{proposed:g} per instance, instance count unknown"
    return ("shared limit", "LOW" if total <= 0.8 * limit and count else "MEDIUM" if total <= limit else "HIGH",
            f"{note}, against a limit of {limit:g} on {server.component}.", cited)


# -- validation and rollback -----------------------------------------------------------------
def _threshold(line: Series) -> tuple[str, float]:
    assert line.baseline is not None and line.peak is not None
    if line.direction == "up":
        middle = max(line.baseline * 1.5, line.baseline + 0.1 * (line.peak - line.baseline))
        if line.threshold is not None and line.threshold > line.baseline:  # never call good what detection calls abnormal
            middle = min(middle, line.threshold)
        return "at most", float(f"{middle:.3g}")
    return "at least", float(f"{max(line.baseline * 0.8, line.threshold or 0):.3g}")


def _validation(finding: Finding, result: Assessment, action: dict[str, Any], observations: Sequence[Observation]) -> dict[str, Any]:
    assert finding.mechanism is not None
    after: list[dict[str, Any]] = []
    counter = finding.trigger.check("counterfactual") if finding.trigger else None
    # How busy the workers of a queue were is not known, so no share of a limit is promised. The queue itself is checked below.
    if counter and counter.calculation and finding.mechanism.relation == "capacity" and {"share_of_old_limit", "old_demand"} & counter.calculation.keys():
        numbers = counter.calculation
        share = numbers["share_of_old_limit"] if "share_of_old_limit" in numbers else numbers["old_demand"] / numbers["limit"]
        now = numbers.get("share_of_new_limit") or numbers.get("new_demand", 0) / (numbers.get("limit") or 1)
        # A share that was normal before must pass. Where that is 85% or more, the limit itself is what may not be reached.
        passes, fails = ("below 85%", "85% or more") if share < 0.85 else ("below 100%", "100% or more") if share < 0.995 else ("at most 100%", "above 100%")
        after.append({"measure": finding.mechanism.metric_after, "now": f"{now:.0%} of the limit", "expect": f"about {share:.0%} at the same demand",
                      "pass_if": passes, "fail_if": fails, **({"assumption": "85% is a review policy limit, not taken from the evidence."} if share < 0.85 else {}), "source": "Calculated: observed demand divided by the proposed limit.", "evidence": counter.evidence})
    for line in result.series:
        if len(after) >= 5:
            break
        if after and "utili" in str(after[0]["measure"]) and "utili" in line.name:
            continue  # already covered by the calculated target
        if line.abnormal and line.sustained and line.baseline is not None and line.peak is not None and (
                same_component(line.component, finding.component)
                or any(same_component(line.component, item.component) for item in finding.explains)):
            word, value = _threshold(line)
            after.append({"measure": f"{line.name} on {line.component}", "now": f"{line.values[-1]:g}",
                          "expect": f"near {line.baseline:g}, its level before the incident",
                          "pass_if": f"{word} {value:g}", "fail_if": f"{'above' if word == 'at most' else 'below'} {value:g}", "source": "Derived from the retrieved samples.", "evidence": line.evidence[:3]})
    runs = [item for item in observations if item.kind == "run" and same_component(item.component, finding.component)]
    if runs:
        failed = sum(1 for item in runs if item in result.failures)
        after.append({"measure": f"runs of {finding.component}", "now": f"{failed} of {len(runs)} recorded runs failed", "expect": "success",
                      "pass_if": f"the next {WATCH_RUNS} runs succeed", "fail_if": "a run fails", "assumption": f"{WATCH_RUNS} runs is a review policy, not taken from the evidence.",
                      "source": "Run history was used in the diagnosis.", "evidence": [runs[-1].id]})
    if finding.candidate and finding.candidate.hits:
        after.append({"measure": "the original error", "now": f"{len(finding.candidate.hits)} record(s)", "expect": "none", "pass_if": "0 occurrences",
                      "fail_if": "it appears again",
                      "source": "The error cited in the diagnosis.", "evidence": [finding.candidate.hits[0].id]})
    before = [f"Confirm the failure is still happening: {finding.mechanism.metric_after}.", *finding.mechanism.checks[:2]]
    if action["parameter"] and action["current_value"] is not None:
        before.insert(0, f"Confirm {action['parameter']} is {action['current_value']} now.")
    return {"before": before, "after": after, "watch_for": f"{WATCH_MINUTES} minutes under normal load, or {WATCH_RUNS} scheduled runs, whichever is longer",
            "watch_source": "Review policy default, not taken from the evidence.",
            "signals": list(dict.fromkeys([str(item["measure"]) for item in after] + [f"failures of {item.component}" for item in finding.explains[:3]])),
            "pass_rule": "Every measure passes for the whole period.", "fail_rule": "Any measure fails, or a new error appears."}


def _rollback(finding: Finding, action: dict[str, Any], validation: dict[str, Any], result: Assessment) -> dict[str, Any]:
    conditions = [f"{item['measure']} is not {item['pass_if']}" if item["pass_if"].startswith(("at ", "below"))
                  else f"{item['measure']}: not met ({item['pass_if']})" for item in validation["after"][:3]]
    conditions.append("A downstream component starts to fail.")
    if action["parameter"] and action["current_value"] is not None and action["proposed_value"] is not None:
        original: Any = action["current_value"]
        steps = [f"Set {action['parameter']} on {action['component']} back to {original}.",
                 f"Confirm the running value is {original}.", "Reopen this case with the new evidence."]
    elif action["changes_system"]:
        original = action["current_value"] if action["current_value"] is not None else "the state recorded just before the change"
        steps = ["Record the current version or state before starting.", "Restore that version if a condition above is met.",
                 "Reopen this case with the new evidence."]
    else:
        original = "nothing to restore: no configuration or code changes"
        steps = ["Stop the rerun.", "Keep the last good output in use.", "Reopen this case with the new evidence."]
    limits = [f"It brings the present fault back: {finding.mechanism.if_unresolved}"] if finding.mechanism and action["changes_system"] else []
    if action["changes_system"]:
        limits.append("It does not repair anything written while the change was live.")
        if not result.graph.edges():
            limits.append("No dependency map was retrieved, so effects elsewhere may go unnoticed.")
    trigger = finding.trigger.change if finding.trigger else None
    good: dict[str, Any] = {"available": False, "note": "The last working configuration is not in the evidence. Find it before you start."}
    if trigger and action["proposed_value"] is not None:
        good = {"available": True, "setting": action["parameter"], "component": action["component"], "value": action["proposed_value"],
                "note": f"In force until {change_label(trigger)}.", "evidence": [trigger.id]}
    elif not action["changes_system"]:
        good = {"available": True, "note": "Nothing is changed, so nothing has to be restored."}
    return {"known_good": good, "limitations": limits, "when": conditions, "restore_to": original, "steps": steps,
            "verify": "The component returns to the behaviour recorded in this package, with no additional errors."}
