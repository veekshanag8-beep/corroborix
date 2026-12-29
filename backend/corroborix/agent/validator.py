"""The validation agent: may the proposed plan be put before a person as it stands?

It gets a finished recommendation, and goes back to the retrieved records and to what detection measured. It shares no code with
``remediation/build.py``, which wrote the plan, and takes nothing in it on trust. ``reasoning/verify.py`` is something else: it
checks the diagnosis, before any plan exists.

Everything is refused that is not understood. A condition counts only if it is one of the forms below, is about something that
was really measured, was not met during the incident, and would be met by what the evidence calls normal. It reads what it is
given, has no access to any system, and cannot apply or undo anything. Whether a plan that passes is a good idea is for a person to say.
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from typing import Any

from corroborix.intake.model import Observation, Source
from corroborix.reasoning.assess import Assessment, Finding
from corroborix.reasoning.causal import change_label, change_values
from corroborix.topology import same_component

from .actions import ActionLog

RULE = "If any check fails, the proposed change is withdrawn, and the package cannot be approved. This is separate from the evidence check, which is about the diagnosis."
_NUMBER = r"(-?\d+(?:\.\d+)?(?:e[+-]?\d+)?)"
# What a pass condition may say, and the only fail condition that is its opposite.
_FORMS = ((re.compile(rf"at most {_NUMBER}(%?)"), "above {}"), (re.compile(rf"at least {_NUMBER}(%?)"), "below {}"), (re.compile(rf"below {_NUMBER}(%?)"), "{} or more"))
_RUNS = re.compile(r"the next (\d+) runs succeed")
_ERROR = "the original error"
_UNKNOWN_STATE = "the state recorded just before the change"
_NO_STATE = "nothing to restore: no configuration or code changes"
_ELSEWHERE = "A downstream component starts to fail."
_ASSUMED = "not taken from the evidence"  # how a value that comes from policy has to be declared
_BASIS = {"reading": "Derived from the retrieved samples.", "share": "Calculated: observed demand divided by the proposed limit.",
          "runs": "Run history was used in the diagnosis.", "error": "The error cited in the diagnosis."}


@dataclass
class _Report:
    rows: list[dict[str, Any]] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)

    def add(self, check: str, problems: Sequence[str], fine: str, evidence: Sequence[str] = ()) -> None:
        self.rows.append({"check": check, "result": "FAIL" if problems else "PASS", "detail": " ".join(dict.fromkeys(problems)) or fine, "evidence": list(evidence)[:4]})


def _close(a: float, b: float) -> bool:
    return math.isclose(a, b, rel_tol=0.01, abs_tol=1e-9)


def _same(a: Any, b: Any) -> bool:
    if a is None or b is None:
        return a is b
    try:
        return float(a) == float(b)
    except (TypeError, ValueError):
        return str(a).strip().lower() == str(b).strip().lower()


def _cited(value: Any) -> Iterator[Any]:
    """Every reference to a record, anywhere in the recommendation."""

    if isinstance(value, dict):
        for key, child in value.items():
            if key == "evidence":
                yield from child if isinstance(child, list) else [child]
            else:
                yield from _cited(child)
    elif isinstance(value, list):
        for child in value:
            yield from _cited(child)


def _meets(text: str, value: float) -> bool | None:
    """Would this value pass? None if the condition is not one that can be tested."""

    for form, _ in _FORMS:
        if match := form.fullmatch(text):
            limit = float(match.group(1))
            return value <= limit * (1 + 1e-9) if text.startswith("at most") else value >= limit * (1 - 1e-9) if text.startswith("at least") else value < limit
    return None


class ValidationAgent:
    """Checks one plan at a time, and writes down in the action log that it did."""

    name = "VALIDATION_AGENT"

    def __init__(self, actions: ActionLog) -> None:
        self._actions = actions

    def validate(self, advice: Any, finding: Finding, result: Assessment, observations: Sequence[Observation], sources: Sequence[Source]) -> dict[str, Any]:
        report = _Report()
        planned = not (isinstance(advice, dict) and advice.get("kind") == "READ_ONLY_CHECKS")
        try:
            if planned:
                self._plan(advice, finding, result, {item.id: item for item in observations}, {item.id: item.sha256 for item in sources}, report)
            elif advice.get("action") or advice.get("validation") or advice.get("rollback") or not advice.get("checks") or advice.get("executed") is not False:
                report.add("the plan is complete", ["Checks that only read must come without a change, and there must be some."], "")
        except (AttributeError, IndexError, KeyError, TypeError, ValueError, ArithmeticError, AssertionError) as exc:
            report.add("the plan can be read", [f"It is malformed ({type(exc).__name__})."], "")
        failures = [f"{row['check']}: {row['detail']}" for row in report.rows if row["result"] == "FAIL"]
        outcome = "FAIL" if failures or planned and not report.rows else "PASS" if planned else "NOT_APPLICABLE"
        said = f"{len(report.rows) - len(failures)} of {len(report.rows)} checks of the plan passed." if planned else "No change is proposed, so there is no plan to check."
        self._actions.add("VALIDATION_AGENT", "VALIDATE_PLAN", f"{outcome}: {' '.join(failures[:2]) or said}", refs=[finding.component], failed=outcome == "FAIL")
        return {"agent": self.name, "question": "Can this plan be checked, and does the evidence support it?", "result": outcome, "checks": report.rows, "failures": failures,
                "assumptions": report.assumptions, "rule": RULE, "withdrawn": None}

    def _plan(self, advice: dict[str, Any], finding: Finding, result: Assessment, index: dict[str, Observation], hashes: dict[str, str | None], report: _Report) -> None:
        action, validation, back = advice.get("action"), advice.get("validation"), advice.get("rollback")
        lacking = [name for name, part in (("action", action), ("validation criteria", validation and validation.get("after")), ("rollback", back)) if not part]
        wrong = [f"It has no {' and no '.join(lacking)}."] if lacking else []
        if advice.get("kind") not in ("PROPOSED_CHANGE", "PROPOSED_OPERATION"):
            wrong.append("It is not a kind of recommendation that is known.")
        if advice.get("executed") is not False:
            wrong.append("It does not say that nothing was executed.")
        report.add("the plan is complete", wrong, "It has an action, validation criteria and a rollback, and nothing was executed.")
        if lacking:
            return
        cited = list(dict.fromkeys(str(item) for item in _cited(advice)))
        absent = [item for item in cited if item not in index]
        barred = [item for item in cited if item in index and (index[item].flagged or index[item].kind == "context" or not hashes.get(index[item].source_id))]
        report.add("every cited record was retrieved", [
            *([f"{len(absent)} cited record(s) do not exist: {', '.join(absent[:3])}."] if absent else []),
            *([f"{len(barred)} cited record(s) may not be used as support: {', '.join(barred[:3])}."] if barred else []),
            *([] if cited else ["No record is cited."])], f"{len(cited)} cited record(s) exist.")
        if not isinstance(action["changes_system"], bool) or action["changes_system"] != (advice["kind"] == "PROPOSED_CHANGE"):
            report.add("it says whether the system would change", ["The kind of recommendation and the action disagree."], "")
        self._values(action, finding, index, report)
        self._criteria(validation, finding, result, index, report)
        self._procedure(action, validation, finding, report)
        self._rollback(action, validation, back, finding, report)

    # -- the change ------------------------------------------------------------------
    def _values(self, action: dict[str, Any], finding: Finding, index: dict[str, Observation], report: _Report) -> None:
        """The proposed value stood in the record of the change that caused it, and the present value is in the evidence."""

        now, then, wrong = action["current_value"], action["proposed_value"], []
        records = [index[item] for item in action["evidence"] if item in index]
        cause = finding.trigger.change if finding.trigger else None
        name, place = action["parameter"], action["component"]
        if not str(action["summary"] or "").strip() or not action["steps"] or not all(str(item or "").strip() for item in action["steps"]):
            wrong.append("It does not say what to do.")
        elif cause is not None and not self._says(action, change_label(cause)):
            wrong.append(f"What it says to do is not to take back {change_label(cause)} on {place}" + (f", from {now} to {then}." if then is not None else "."))
        if not any(same_component(place, item) for item in (finding.component, cause.component if cause else None) if item):
            wrong.append(f"{place} is neither what failed nor what was changed.")
        if then is not None:
            setting, old, _ = change_values(cause) if cause else ("", None, None)
            if cause is None or cause.id not in action["evidence"] or not _same(then, old):
                wrong.append(f"No cited change records {then} as the earlier value.")
            elif name and not _same(name, setting):
                wrong.append(f"The change was made to {setting}, not to {name}.")
            if cause is not None and not same_component(action["component"], cause.component or finding.component):
                wrong.append(f"The change was made to {cause.component}, not to {action['component']}.")
            if now is None or _same(now, then):
                wrong.append("The present value is not given, or is the proposed one, so it is not clear what would change.")
        elif name and not _same(name, change_values(cause)[0] if cause else (finding.demand_growth or {}).get("metric")):
            wrong.append(f"{name} is not what the evidence is about.")
        if now is not None and not any(_same(now, item) for record in records for item in (change_values(record)[2] if record.kind == "change" else None, record.data.get("value"))):
            wrong.append(f"No cited record shows {now} as the present value.")
        report.add("the proposed values come from the evidence", wrong, f"{then} is recorded as the value before the change." if then is not None else "No value is proposed.",
                   [cause.id] if cause and then is not None else [])

    @staticmethod
    def _says(action: dict[str, Any], label: str) -> bool:
        """Do the words agree with the values? Either one setting is put back, or the named change is rolled back or repaired."""

        name, place, now, then = action["parameter"], action["component"], action["current_value"], action["proposed_value"]
        text, steps = str(action["summary"]), [str(item) for item in action["steps"]]
        if name and then is not None and text == f"Set {name} on {place} back from {now} to {then}.":
            return steps[:2] == [f"Confirm {name} is still {now} on {place}.", f"Change {name} to {then} through the normal release process."]
        if text.startswith("Roll back "):
            return text == f"Roll back {label} on {place}" + (f" to {then}" if then is not None else "") + "." and label in steps[0]
        return not text.startswith("Set ") and label in text and label in steps[0]

    # -- how to tell whether it worked -------------------------------------------------
    def _criteria(self, validation: dict[str, Any], finding: Finding, result: Assessment, index: dict[str, Observation], report: _Report) -> None:
        seen: list[str] = []
        tells = False
        for row in validation["after"]:
            measure, passes = str(row["measure"]), str(row["pass_if"])
            wrong = ["It is listed twice."] if measure in seen else []
            seen.append(measure)
            if not row["evidence"] or not isinstance(row["evidence"], list):
                wrong.append("It cites no record.")
            records = [index[item] for item in row["evidence"] if item in index]
            series = next((line for line in result.series if f"{line.name} on {line.component}" == measure), None)
            if passes == "0 occurrences" or measure == _ERROR:
                wrong += self._error(row, finding, result, records)
                found = True
            elif measure.startswith("runs of "):
                bad, more = self._runs(row, finding, result, records, index)
                wrong, found = wrong + more, bad
            elif series is not None:
                wrong += self._reading(row, series, finding, records)
                found = True
            elif finding.mechanism and measure == finding.mechanism.metric_after:
                wrong += self._share(row, finding)
                found = True
            else:
                wrong.append("Nothing of this name was measured in this incident.")
                found = False
            tells = tells or found and not wrong
            kind = "error" if measure == _ERROR else "runs" if measure.startswith("runs of ") else "reading" if series is not None else "share"
            if row["source"] != _BASIS[kind]:
                wrong.append("It does not say truly what it is based on.")
            if (assumed := row.get("assumption")) is not None:
                if _ASSUMED in str(assumed) and any(part in str(assumed) for part in re.findall(r"\d+", passes)):
                    report.assumptions.append(f"{measure}: {assumed}")
                else:
                    wrong.append("What it assumes is not declared in a way that can be understood.")
            report.add(f"criterion '{measure[:80]}'", wrong, f"Passes if {passes}. This was not so in the incident, and is so in normal operation." if found else f"Passes if {passes}. This can be tested.", row["evidence"] if not wrong else ())
        report.add("the criteria can tell success from failure", [] if tells else ["No valid criterion was violated during the incident, so all of them could pass without the fault being gone."],
                   "At least one was violated during the incident.")

    @staticmethod
    def _opposite(row: dict[str, Any]) -> list[str]:
        """Pass and fail must be the two halves of one test, so that every outcome is one of them and none is both."""

        for form, against in _FORMS:
            if match := form.fullmatch(str(row["pass_if"])):
                wanted = against.format("".join(match.groups()))
                return [] if row["fail_if"] == wanted else [f"It passes if {row['pass_if']}, but fails if {row['fail_if']}. The opposite is {wanted}."]
        return [f"'{str(row['pass_if'])[:60]}' is not a condition that can be tested."]

    def _reading(self, row: dict[str, Any], line: Any, finding: Finding, records: Sequence[Observation]) -> list[str]:
        if wrong := self._opposite(row):
            return wrong
        if "%" in row["pass_if"]:
            return ["The limit is a percentage, but the readings are not given as one."]
        if line.baseline is None or line.peak is None or not (line.abnormal and line.sustained) or not line.values:
            return ["Detection did not find it abnormal, so there is no normal level to return to."]
        if not any(same_component(line.component, name) for name in (finding.component, *(item.component for item in finding.explains))):
            wrong.append("It belongs to a component that this finding is not about.")
        points = {item.id for item in line.points} | set(line.evidence)
        if any(item.id not in points for item in records):
            wrong.append("A cited record is not a reading of it.")
        expected = re.fullmatch(rf"near {_NUMBER}, its level before the incident", str(row["expect"]))
        if not expected or not _close(float(expected.group(1)), line.baseline):
            wrong.append(f"The expected value is not the {line.baseline:g} that was measured before the incident.")
        if not _close(float(row["now"]), line.values[-1]):
            wrong.append(f"The present value is not the {line.values[-1]:g} that was read last.")
        limit = float(re.search(_NUMBER, row["pass_if"]).group(1))  # type: ignore[union-attr]
        if not _meets(row["pass_if"], line.baseline):
            wrong.append(f"The normal level of {line.baseline:g} would not pass.")
        if _meets(row["pass_if"], line.peak):
            wrong.append(f"The level during the incident, {line.peak:g}, would pass.")
        if line.threshold is not None and (limit > line.threshold and not _close(limit, line.threshold) if line.direction == "up" else limit < line.threshold and not _close(limit, line.threshold)):
            wrong.append(f"The limit of {limit:g} would accept what detection calls abnormal. Its limit is {line.threshold:.4g}.")
        return wrong

    def _share(self, row: dict[str, Any], finding: Finding) -> list[str]:
        """A share of a limit, worked out again from the demand and the limits."""

        if wrong := self._opposite(row):
            return wrong
        counter = finding.trigger.check("counterfactual") if finding.trigger else None
        sums = counter.calculation if counter and counter.result == "PASS" and counter.calculation else {}
        if {"demand", "old_limit", "new_limit"} <= sums.keys():
            normal, now = sums["demand"] / sums["old_limit"], sums["demand"] / sums["new_limit"]
        elif {"old_demand", "new_demand", "limit"} <= sums.keys():
            normal, now = sums["old_demand"] / sums["limit"], sums["new_demand"] / sums["limit"]
        else:
            return ["No demand and limit were retrieved from which this could be calculated."]
        if counter is None or not set(row["evidence"]) <= set(counter.evidence):
            wrong.append("A cited record was not used in the calculation.")
        for text, value, form in ((row["now"], now, r"(\d+)% of the limit"), (row["expect"], normal, r"about (\d+)% at the same demand")):
            match = re.fullmatch(form, str(text))
            if not match or abs(int(match.group(1)) - value * 100) > 1:
                wrong.append(f"'{str(text)[:60]}' does not agree with the calculated {value:.0%}.")
        limit = float(re.search(_NUMBER, row["pass_if"]).group(1))  # type: ignore[union-attr]
        if "%" not in row["pass_if"] or limit > 100:
            wrong.append("The limit is not a share of the whole.")
        elif limit != 100 and not row.get("assumption"):
            wrong.append(f"Nothing in the evidence gives {limit:g}%, and it is not declared as an assumption.")
        if not _meets(row["pass_if"], normal * 100):
            wrong.append(f"The expected {normal:.0%} would not pass.")
        if _meets(row["pass_if"], now * 100):
            wrong.append(f"The {now:.0%} during the incident would pass.")
        return wrong

    @staticmethod
    def _runs(row: dict[str, Any], finding: Finding, result: Assessment, records: Sequence[Observation], index: dict[str, Observation]) -> tuple[bool, list[str]]:
        wrong: list[str] = []
        count = _RUNS.fullmatch(str(row["pass_if"]))
        if not count or int(count.group(1)) < 1:
            wrong.append(f"'{str(row['pass_if'])[:60]}' is not a condition that can be tested.")
        elif not row.get("assumption"):
            wrong.append("The number of runs to wait for is not declared as an assumption.")
        if row["fail_if"] != "a run fails" or row["expect"] != "success":
            wrong.append("What fails it is not the opposite of what passes it.")
        if row["measure"] != f"runs of {finding.component}" or any(item.kind != "run" or not same_component(item.component, finding.component) for item in records):
            wrong.append(f"It is not about the recorded runs of {finding.component}.")
        runs = [item for item in index.values() if item.kind == "run" and same_component(item.component, finding.component)]
        failed = {item.id for item in result.failures} & {item.id for item in runs}
        if not runs or row["now"] != f"{len(failed)} of {len(runs)} recorded runs failed":
            wrong.append(f"{len(failed)} of {len(runs)} recorded runs failed, which is not what it says.")
        return bool(failed), wrong

    @staticmethod
    def _error(row: dict[str, Any], finding: Finding, result: Assessment, records: Sequence[Observation]) -> list[str]:
        wrong: list[str] = []
        hits = {item.id for item in finding.candidate.hits} if finding.candidate else set()
        if row["measure"] != _ERROR or not hits:
            wrong.append("No error of this name was retrieved.")
        if row["pass_if"] != "0 occurrences" or row["fail_if"] != "it appears again" or row["expect"] != "none":
            wrong.append(f"'{str(row['pass_if'])[:60]}' and '{str(row['fail_if'])[:60]}' are not opposite conditions on how often the error appears.")
        if any(item.id not in hits for item in records):
            wrong.append("A cited record does not show the error.")
        if row["now"] != f"{len(hits)} record(s)":
            wrong.append(f"{len(hits)} record(s) show it, which is not what it says.")
        return wrong

    @staticmethod
    def _procedure(action: dict[str, Any], validation: dict[str, Any], finding: Finding, report: _Report) -> None:
        """What to look at first, for how long to watch, and what decides."""

        wrong: list[str] = []
        before = [str(item) for item in validation["before"] or []]
        named = f"Confirm {action['parameter']} is {action['current_value']} now." if action["parameter"] and action["current_value"] is not None else ""
        known = {named, f"Confirm the failure is still happening: {finding.mechanism.metric_after}.", *finding.mechanism.checks} if finding.mechanism else set()
        if not before or any(item not in known for item in before):
            wrong.append("Before the change, it checks nothing, or something that does not belong to this kind of failure.")
        elif named and before[0] != named:
            wrong.append("The present value is not confirmed first.")
        watch = re.fullmatch(r"(\d+) minutes under normal load, or (\d+) scheduled runs, whichever is longer", str(validation["watch_for"]))
        if not watch or not int(watch.group(1)) or not int(watch.group(2)):
            wrong.append("It does not say for how long to watch.")
        elif not str(validation["watch_source"]).startswith(f"Review policy default, {_ASSUMED}"):
            wrong.append("The time to watch is not declared as an assumption.")
        else:
            report.assumptions.append(f"Watch for {validation['watch_for']}: {validation['watch_source']}")
        if validation["pass_rule"] != "Every measure passes for the whole period." or not str(validation["fail_rule"]).startswith("Any measure fails"):
            wrong.append("It does not require every measure to pass.")
        if any(str(row["measure"]) not in validation["signals"] for row in validation["after"]):
            wrong.append("A measure is not among the signals to watch.")
        report.add("the procedure is complete", wrong, "It says what to confirm first, for how long to watch, and that every measure must pass.")

    @staticmethod
    def _rollback(action: dict[str, Any], validation: dict[str, Any], back: dict[str, Any], finding: Finding, report: _Report) -> None:
        now, then, changes = action["current_value"], action["proposed_value"], action["changes_system"]
        named = bool(action["parameter"]) and now is not None and then is not None
        wanted = now if named or changes and now is not None else _UNKNOWN_STATE if changes else _NO_STATE
        steps, good = [str(item) for item in back["steps"] or []], back["known_good"]
        wrong = [] if _same(back["restore_to"], wanted) else [f"It restores {back['restore_to']}, but the state before this plan is {wanted}."]
        if len(steps) < 2 or not all(item and item != "None" for item in steps) or not str(back["verify"]).startswith("The component returns to the behaviour recorded"):
            wrong.append("It does not say how to roll back, or how to check it.")
        elif named and steps[:2] != [f"Set {action['parameter']} on {action['component']} back to {now}.", f"Confirm the running value is {now}."]:
            wrong.append(f"Its steps do not set {action['parameter']} on {action['component']} back to {now} and confirm it.")
        if then is not None and "setting" in good and (not _same(good["setting"], action["parameter"]) or not _same(good.get("component"), action["component"])):
            wrong.append("The last known-good value belongs to another setting.")
        if then is not None and (good["available"] is not True or not _same(good.get("value"), then) or finding.trigger is None or finding.trigger.change.id not in good.get("evidence", [])):
            wrong.append(f"The last known-good value is not the {then} that the evidence records.")
        if then is None and (good.get("value") is not None or bool(good["available"]) == changes):
            wrong.append("It names a known-good state that the plan does not have.")
        report.add("the rollback restores the right state", wrong, f"It goes back to {wanted}.", good.get("evidence", []) if not wrong else ())

        conditions, wrong, covered = [str(item) for item in back["when"] or []], [], 0
        for text in conditions:
            row = next((row for row in sorted(validation["after"], key=lambda row: -len(str(row["measure"]))) if text.startswith(f"{row['measure']} is") or text.startswith(f"{row['measure']}:")), None)
            if row is not None and text in (f"{row['measure']} is not {row['pass_if']}", f"{row['measure']}: not met ({row['pass_if']})"):
                covered += 1
            elif row is not None:
                wrong.append(f"'{text[:100]}' contradicts the pass condition '{row['pass_if']}'.")
            elif text != _ELSEWHERE:
                wrong.append(f"'{text[:100]}' is not about any criterion.")
        if covered < min(3, len(validation["after"])):
            wrong.append("Not every main criterion leads to a rollback when it is missed.")
        report.add("the rollback conditions agree with the criteria", wrong, "Each is a criterion that was not met, or a new failure downstream.")
