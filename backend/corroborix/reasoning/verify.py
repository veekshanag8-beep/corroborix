"""Check the finished diagnosis against the records it cites, without trusting how it was made.

A FAIL means that a claim is not supported. The package then recommends no change.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta, timezone
from typing import Any

from corroborix.intake.model import Observation, Source
from corroborix.topology import same_component

from .assess import Assessment, Finding
from .causal import CLOCK_SKEW


def verify(finding: Finding, result: Assessment, observations: Sequence[Observation], sources: Sequence[Source],
           now: datetime | None = None) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []

    def check(name: str, verdict: str, detail: str, evidence: Sequence[str] = ()) -> None:
        rows.append({"check": name, "result": verdict, "detail": detail, "evidence": list(evidence)[:4]})

    index = {item.id: item for item in observations}
    hashes = {source.id: source.sha256 for source in sources}
    cited = list(dict.fromkeys([*finding.cited(), *(i for item in (finding.trigger.checks if finding.trigger else []) for i in item.evidence)]))
    lost = [item for item in cited if item not in index]
    check("every citation exists", "FAIL" if lost or not cited else "PASS",
          f"{len(lost)} cited record(s) were not retrieved." if lost else f"{len(cited)} cited record(s) were retrieved." if cited else "No record is cited.", lost)
    known = [index[item] for item in cited if item in index]
    barred = [item.id for item in known if item.flagged or item.kind == "context"]
    check("no claim rests on instructions or old notes", "FAIL" if barred else "PASS",
          "Text that gives instructions, or notes about other incidents, is cited." if barred else "None is cited.", barred)
    bare = [item.id for item in known if not hashes.get(item.source_id)]
    check("cited sources are fingerprinted", "FAIL" if bare else "PASS",
          f"{len(bare)} record(s) come from a source without a SHA-256." if bare else "Each cited source has a SHA-256 from when it was read.", bare)

    onset = finding.candidate.onset if finding.candidate else None
    trigger = finding.trigger.change if finding.trigger else None
    if trigger is not None:
        if trigger.ts is None or onset is None:
            check("the cause came first", "WARN", "A time is missing, so the order cannot be checked.", [trigger.id])
        else:
            late = trigger.ts > onset
            close = finding.trigger is not None and finding.trigger.two_clocks
            check("the cause came first", "FAIL" if late else "WARN" if close else "PASS", (
                f"The gap is under {CLOCK_SKEW.total_seconds() / 60:.0f} minutes and rests on two clocks. " if close else "") + f"Change at {trigger.ts:%H:%M:%S}, first sign at {onset:%H:%M:%S}.", [trigger.id])
        path = result.graph.path(trigger.component, finding.component)
        joined = same_component(trigger.component, finding.component) or bool(path)
        check("the cause is connected to the failure", "PASS" if joined else "WARN", f"{trigger.component} is {finding.component} itself." if not path and joined else
              f"{trigger.component} feeds {finding.component}." if joined else "Only their wording connects them. No dependency was retrieved.", path or [trigger.id])
    apart = [item for item in finding.explains if not result.graph.path(finding.component, item.component)
             and not any(result.graph.path(other.component, item.component) for other in finding.explains if other is not item)]
    check("each effect is downstream", "WARN" if apart else "PASS", "No dependency was retrieved for " + ", ".join(item.component for item in apart[:3]) + "." if apart else
          f"{len(finding.explains)} effect(s), each reachable from {finding.component}." if finding.explains else "No other component is blamed on it.")
    undated = [item.id for item in known if item.ts is None and item.kind not in ("edge", "config", "schema", "code")]
    check("records have a time", "WARN" if undated else "PASS", f"{len(undated)} cited record(s) have none." if undated else "Every cited event does.", undated)
    limit = (now or datetime.now(timezone.utc)) + timedelta(minutes=5)
    future = [item.id for item in known if item.ts and item.ts > limit]
    check("no record is from the future", "WARN" if future else "PASS", f"{len(future)} cited record(s) are. A clock may be wrong." if future else "None is.", future)
    against = [i for item in finding.conflicts for i in item["evidence"]]
    check("nothing contradicts it", "WARN" if finding.conflicts else "PASS", finding.conflicts[0]["statement"] if finding.conflicts else "No contradiction was found.", against)
    check("a broken trace is not relied on", "WARN" if result.traces.problems else "PASS", result.traces.problems[0]["statement"] if result.traces.problems else
          "All retrieved spans fit together." if result.traces.spans else "No trace was read.",
          result.traces.problems[0]["evidence"] if result.traces.problems else ())
    total = round(sum(row["earned"] for row in finding.rubric) - (0.2 if finding.conflicts else 0), 2)
    check("the confidence adds up", "PASS" if abs(max(0.0, total) - finding.score) < 0.011 else "FAIL", f"The criteria sum to {max(0.0, total):.2f}.")
    failed = [row for row in rows if row["result"] == "FAIL"]
    return {"result": "FAIL" if failed else "WARN" if any(row["result"] == "WARN" for row in rows) else "PASS", "checks": rows,
            "rule": "If any check fails, no change is recommended."}
