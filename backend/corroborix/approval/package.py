"""Assemble the evidence-backed package an engineer decides on."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Sequence
from datetime import datetime, timezone
from typing import Any

from corroborix import __version__
from corroborix.agent.loop import Investigation
from corroborix.intake.model import Observation, norm
from corroborix.reasoning.assess import Finding, Link
from corroborix.reasoning.causal import Trigger
from corroborix.remediation import recommend

SCHEMA = "corroborix-package-v2"
ENGINE_SEED = 0  # The default engine draws no random numbers.


def package_hash(package: dict[str, Any]) -> str:
    """SHA-256 of the canonical package without its own hash field."""

    body = {key: value for key, value in package.items() if key != "package_sha256"}
    text = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _stamp(value: datetime | None) -> str | None:
    return value.strftime("%Y-%m-%dT%H:%M:%SZ") if value else None


def _link(link: Link) -> dict[str, Any]:
    return {"role": link.role, "component": link.component, "at": _stamp(link.at), "statement": link.statement, "evidence": link.evidence}


def _trigger(item: Trigger, reason: str = "") -> dict[str, Any]:
    failed = [check for check in item.checks if check.result == "FAIL"]
    why = reason or ("; ".join(check.explanation for check in failed) if failed else
                     "Less strongly supported: " + item.check("counterfactual").explanation)
    return {"change": item.describe(), "component": item.change.component, "at": _stamp(item.change.ts), "evidence": [item.change.id],
            "checks": [check.to_dict() for check in item.checks], "reason": why}


def _finding(finding: Finding, run: Investigation, tested: dict[str, Any]) -> dict[str, Any]:
    return {
        "component": finding.component, "failure_domain": finding.domain,
        "failure_domain_title": finding.mechanism.domain_title if finding.mechanism else "Unknown",
        "mechanism": finding.mechanism.id if finding.mechanism else None,
        "root_cause_status": finding.root_status, "root_cause": finding.root_cause,
        "confidence": {"grade": finding.grade, "score": finding.score, "rubric": finding.rubric,
                       "note": "The score adds up fixed criteria. It is not a probability."},
        "severity": finding.severity, "severity_reasons": finding.severity_reasons,
        "causal_chain": [_link(link) for link in finding.chain],
        "cause_checks": [check.to_dict() for check in finding.trigger.checks] if finding.trigger else [],
        "origins": finding.origins,
        "competing_causes": [_trigger(item, "Explains the failure equally well.") for item in finding.rivals],
        "ruled_out": [_trigger(item) for item in finding.ruled_out[:20]],
        "contradicting_evidence": finding.conflicts,
        "recommendation": recommend(finding, run.assessment, run.observations, tested),
    }


def _timeline(run: Investigation, cited: set[str]) -> list[dict[str, Any]]:
    failing = {item.id for item in run.assessment.failures[:200]}
    rows = [item for item in run.observations if item.ts and not item.flagged and item.kind != "context"
            and (item.id in cited or item.id in failing or item.kind in ("change", "signal"))]
    rows.sort(key=lambda item: (item.ts, item.id))  # type: ignore[arg-type, return-value]
    return [{"at": _stamp(item.ts), "kind": item.kind, "component": item.component, "text": item.text[:220], "evidence": item.id}
            for item in rows[:60]]


def _record(item: Observation, hashes: dict[str, str]) -> dict[str, Any]:
    return {"id": item.id, "kind": item.kind, "source": item.source_id, "origin": item.origin, "at": _stamp(item.ts),
            "component": item.component, "text": item.text[:600], "source_sha256": hashes.get(item.source_id, "")}


def build_package(run: Investigation, *, case_id: str, revision: int = 1, input_name: str = "", mode: str = "BUNDLE",
                  now: datetime | None = None, reviewer_note: dict[str, Any] | None = None) -> dict[str, Any]:
    """Everything the reviewer needs, with every claim pointing at a retrieved record."""

    result = run.assessment
    findings = [_finding(item, run, run.stability if index == 0 else {}) for index, item in enumerate(result.findings)]
    cited: set[str] = set(result.evidence)

    def collect(value: Any) -> None:
        if isinstance(value, dict):
            for key, child in value.items():
                if key == "evidence" and isinstance(child, list):
                    cited.update(str(item) for item in child)
                else:
                    collect(child)
        elif isinstance(value, list):
            for child in value:
                collect(child)
    collect(findings)
    collect(reviewer_note)
    hashes = {source.id: source.sha256 for source in run.sources}
    index = {item.id: item for item in run.observations}
    place = norm(result.primary.component if result.primary else result.entry)
    precedent = [item for item in run.observations if item.kind == "context" and not item.flagged and (
        not item.component or norm(item.component) == place)][:3]
    primary = findings[0] if findings else None
    summary = {
        "CONFIRMED_INCIDENT": primary["root_cause"] if primary else "An incident is confirmed.",
        "FALSE_ALARM": f"False alarm. {' '.join(result.reasons)}",
        "INSUFFICIENT_EVIDENCE": f"Not enough evidence to decide. {' '.join(result.reasons)}"}[result.triage]
    if len(findings) > 1:
        more = ", ".join(f"{item['component']} ({item['failure_domain_title'].lower()})" for item in findings[1:4])
        summary = f"{summary.rstrip()} Separate problems were also found: {more}."
    package: dict[str, Any] = {
        "schema_version": SCHEMA, "case_id": case_id, "revision": revision, "created_at": _stamp(now or datetime.now(timezone.utc)),
        "engine": {"name": "corroborix", "version": __version__, "seed": ENGINE_SEED, "read_budget": run.budget},
        "input": {"name": input_name, "mode": mode},
        "verdict": result.triage, "verdict_reasons": result.reasons, "verdict_evidence": result.evidence,
        "summary": summary, "signal": [{"component": item.component, "text": item.text[:300], "at": _stamp(item.ts), "evidence": [item.id]}
                                       for item in result.signals[:5]],
        "findings": findings, "stability": run.stability,
        "missing_evidence": result.missing,
        "timeline": _timeline(run, cited),
        "dependency_graph": result.graph.edges(),
        "precedents": [{"text": item.text[:400], "evidence": [item.id], "use": "context only"} for item in precedent],
        "evidence": [_record(index[item], hashes) for item in sorted(cited) if item in index],
        "sources": [source.to_dict() for source in run.sources],
        "untrusted_instructions": [{"evidence": [item.id], "text": item.text[:300], "handling": "Kept as data. Not followed, and not used as support."}
                                   for item in run.observations if item.flagged][:20],
        "masking": {"by_class": _totals(run), "note": "Values are replaced before analysis. Pattern matching can miss unusual secrets."},
        "investigation": {"steps": [step.to_dict() for step in run.steps], "stopped_because": run.stopped,
                          "reads_used": len(run.steps), "sources_available": len(run.sources), "tool_calls": len(run.steps),
                          "model_usage": run.usage},
        "reviewer_question": reviewer_note,
        "approval": {"required": True, "options": ["APPROVED", "REJECTED", "SENT_BACK"],
                     "note": "Approval records a decision. Corroborix cannot apply it."},
    }
    package["package_sha256"] = package_hash(package)
    return package


def _totals(run: Investigation) -> dict[str, int]:
    totals: dict[str, int] = {}
    for source in run.sources:
        for name, count in source.masked.items():
            totals[name] = totals.get(name, 0) + count
    return totals


def answer_question(question: str, observations: Sequence[Observation], package_findings: Sequence[Finding]) -> dict[str, Any]:
    """What the evidence says about a reviewer's question, including when it says nothing."""

    words = {word.lower() for word in re.findall(r"[A-Za-z0-9_][\w.\-]{3,}", question)} - {
        "what", "when", "where", "which", "about", "does", "this", "that", "with", "could", "would", "please", "check", "look",
        "have", "there", "from", "cause", "caused", "because", "explain", "sure", "whether", "consider", "instead", "really"}
    words = {word.rstrip(".") for word in words}
    scored = []
    for item in observations:
        if item.kind == "context" or item.flagged:
            continue
        text = f"{item.component} {item.text} {json.dumps(item.data, default=str)}".lower()
        hits = [word for word in words if word in text]
        if hits:
            scored.append((-len(hits), -max(len(word) for word in hits), item.id, item))
    scored.sort(key=lambda row: row[:3])
    relevant = [row[3] for row in scored[:8]]
    examined = []
    for finding in package_findings:
        for trigger in [*([finding.trigger] if finding.trigger else []), *finding.rivals, *finding.ruled_out]:
            text = f"{trigger.change.component} {trigger.describe()} {trigger.change.text}".lower()
            if any(word in text for word in words):
                accepted = trigger is finding.trigger
                failed = [check for check in trigger.checks if check.result == "FAIL"]
                examined.append({"change": trigger.describe(), "evidence": [trigger.change.id],
                                 "result": "accepted as the cause" if accepted else "not the cause",
                                 "why": trigger.check("counterfactual").explanation if accepted else
                                 "; ".join(check.explanation for check in failed) or "Less strongly supported than the accepted change."})
    if examined:
        answer = " ".join(f"{item['change']}: {item['result']}. {item['why']}" for item in examined[:3])
    elif relevant:
        answer = f"{len(scored)} retrieved record(s) mention this. None of them is a change that could be tested as a cause."
    else:
        answer = "Nothing retrieved addresses this. More evidence is needed."
    return {"question": question, "answer": answer, "changes_examined": examined[:5],
            "records": [{"text": item.text[:220], "evidence": [item.id]} for item in relevant]}
