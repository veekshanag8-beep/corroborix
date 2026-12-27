"""Why each signal counts as abnormal, and how sure it is that something is wrong.

Being sure that a system is broken and being sure why are different questions, so
detection has its own confidence. Neither number is a probability.
"""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any

from corroborix.intake.model import Observation
from corroborix.topology import same_component

from .assess import Assessment, origin_groups
from .facts import BAD_LEVEL, FLAKY_WINDOW, TRAFFIC, Series, failed_at, is_failure, is_health

_CLASSES = (
    ("retries", r"retr(?:y|ies)"),
    ("error rate", r"err|fail|5xx|4xx|reject|invalid|null|exception"),
    ("latency", r"duration|latenc|elapsed|response_?time|delay"),
    ("availability", r"availab|uptime|healthy|\bup\b|success"),
    ("backlog", r"lag|backlog|queue|pending|waiting|waiter|unacked|undeliver"),
    ("resource use", r"cpu|mem|heap|disk|storage|util|saturation|pool|connection|thread|slot"),
)
FRESH = timedelta(minutes=15)  # review policy


def signal_class(line: Series) -> str:
    if line.derived:
        return "latency"
    found = next((name for name, words in _CLASSES if re.search(words, line.name, re.I)), "")
    return found or ("traffic" if TRAFFIC.search(line.name) or re.search(r"(?i)row|record|throughput|volume", line.name) else "deviation")


def _stamp(value: datetime | None) -> str | None:
    return value.strftime("%Y-%m-%dT%H:%M:%SZ") if value else None


def _metric(line: Series) -> dict[str, Any]:
    tail, now = len(line.points) - 1, line.current
    lasting = now[-1] >= tail - 1 and len(now) >= 2
    base, edge = line.baseline or 0.0, line.threshold or 0.0
    side = "above" if line.direction == "up" else "below"
    origin = "stated in the evidence" if line.limit_given else "learned from its own earlier readings"
    earlier = len([index for index in line.hits if index < now[0]])
    why = f"{len(now)} reading(s) {side} the normal limit of {edge:.4g}, {origin}. Before, it was about {base:.4g}."
    if earlier:
        why += f" {earlier} earlier reading(s) out of range did not last and are not part of this."
    if not line.abnormal:
        why += " By itself this change is not known to be harmful."
    return {"component": line.component, "signal": line.name, "class": signal_class(line), "observed": round(line.peak or 0, 4),
            "baseline": round(base, 4), "threshold": round(edge, 4), "threshold_source": origin, "direction": line.direction,
            "first_deviation": _stamp(line.onset), "persistence": "PERSISTENT" if lasting else "RECOVERED" if len(now) >= 2 else "TRANSIENT",
            "harmful": line.abnormal, "why": why, "evidence": line.evidence[:5]}


def _failures(result: Assessment, observations: list[Observation]) -> list[dict[str, Any]]:
    """Failed runs count as a signal too: normally none fail."""

    runs: dict[str, list[Observation]] = defaultdict(list)
    for item in observations:
        if item.kind == "run" and item.comp and not item.flagged and (is_failure(item) or is_health(item)):
            runs[item.comp].append(item)
    current = {id(item) for item in result.failures}
    found = []
    for items in runs.values():
        items.sort(key=lambda item: (item.ts is not None, item.ts or 0))  # type: ignore[arg-type, return-value]
        recent = items[-FLAKY_WINDOW:]
        bad = [item for item in items if is_failure(item) and id(item) in current]
        if not bad:
            continue
        failed = sum(map(is_failure, recent))
        spells = sum(1 for i, item in enumerate(recent) if is_failure(item) and (i == 0 or not is_failure(recent[i - 1])))
        found.append({"component": bad[0].component, "signal": "failed runs", "class": "failed work", "observed": f"{failed} of the last {len(recent)}",
                      "baseline": "none", "threshold": "any", "threshold_source": "review policy", "direction": "up",
                      "first_deviation": _stamp(min((at for item in bad if (at := failed_at(item))), default=None)),
                      "persistence": "INTERMITTENT" if spells >= 3 else "PERSISTENT" if is_failure(recent[-1]) else "RECOVERED", "harmful": True,
                      "why": f"{failed} of the last {len(recent)} recorded run(s) failed.", "evidence": [item.id for item in bad[:4]]})
    return found


def anomalies(result: Assessment, observations: list[Observation]) -> list[dict[str, Any]]:
    """Every abnormal signal, earliest first, and the incident each belongs to."""

    found = [_metric(line) for line in result.series if line.moved and line.current] + _failures(result, observations)
    found.sort(key=lambda item: (item["first_deviation"] is None, item["first_deviation"] or "", item["component"] or ""))
    for item in found:
        item["incident"] = next((index + 1 for index, finding in enumerate(result.findings) if any(
            same_component(item["component"], name) for name in (finding.component, *(e.component for e in finding.explains)))), None)
    lasting = [item for item in found if item["harmful"] and item["persistence"] in ("PERSISTENT", "INTERMITTENT")]
    first = next((item for item in lasting if item["incident"]), lasting[0] if lasting else None)
    for item in found:
        item["earliest"] = item is first
    return found[:40]


def detection_confidence(result: Assessment, observations: list[Observation]) -> dict[str, Any]:
    """How sure is it that something is wrong, whatever the cause?"""

    factors: list[dict[str, Any]] = []

    def award(name: str, earned: float, possible: float, why: str) -> None:
        factors.append({"criterion": name, "earned": round(earned, 2), "possible": possible, "reason": why})

    involved = [name for finding in result.findings for name in (finding.component, *(item.component for item in finding.explains))]

    def belongs(name: str | None) -> bool:  # a brief spike elsewhere does not make this incident more certain
        return not involved or name is None or any(same_component(name, other) for other in involved)

    severe = [item for item in result.failures if belongs(item.component)
              and (item.kind != "log" or str(item.data.get("level", "")).upper() in BAD_LEVEL)]
    lines = [line for line in result.series if line.abnormal and line.sustained and belongs(line.component)]
    award("a fault was observed", 0.35 if severe else 0.25 if lines else 0.1 if result.failures else 0, 0.35,
          f"{len(severe)} failure record(s), {len(lines)} metric(s) out of range")
    longest = max((len(line.current) for line in lines), default=0)
    award("it lasts", 0.2 if len(severe) >= 2 or longest >= 3 else 0, 0.2, f"{len(severe)} failure(s), at most {longest} abnormal reading(s) in a row")
    witnesses = origin_groups([*severe, *(line.points[-1] for line in lines)])
    award("more than one origin saw it", 0.25 if len(witnesses) >= 2 else 0, 0.25, f"{len(witnesses)} distinct recorded origin(s)")
    clear = any(line.margin and abs((line.peak or 0) - (line.baseline or 0)) >= 1.5 * line.margin for line in lines)
    award("it is far outside normal", 0.1 if severe or clear else 0, 0.1, "failures are never normal" if severe else
          "at least 1.5 times the allowed margin" if clear else "close to the limit")
    stamps = [item.ts for item in observations if item.ts and item.kind not in ("signal", "context") and not item.flagged]
    alert = max((item.ts for item in result.signals if item.ts), default=None)
    newest = max(stamps, default=None)
    age = alert - newest if alert and newest else None
    award("the evidence is fresh", 0.1 if age is not None and age <= FRESH else 0, 0.1,
          "no time to compare" if age is None else f"the newest record is {max(0, age.total_seconds()) / 60:.0f} min older than the alert")
    score = round(sum(item["earned"] for item in factors), 2)
    confirmed = result.triage == "CONFIRMED_INCIDENT"
    grade = "NONE" if not confirmed else "HIGH" if score >= 0.8 else "MEDIUM" if score >= 0.55 else "LOW"
    return {"question": "Is something wrong?", "grade": grade, "score": score if confirmed else 0.0, "rubric": factors, "newest_record": _stamp(newest),
            "note": "The score adds up fixed criteria. It is not a probability."}
