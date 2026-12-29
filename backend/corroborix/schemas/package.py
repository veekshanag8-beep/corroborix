"""The shared contract of Phase 4: the sections of a sealed package that agents, remediation, approval and the dashboard exchange.

These types describe what the code already writes. They create nothing and decide nothing. A package may hold more keys than are named
here, and a reader ignores what it does not know. ``check`` is for tests and for reading a package of unknown origin.
See docs/PHASE_4_CONTRACT.md.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import TypeAdapter
from typing_extensions import NotRequired, TypedDict

Verdict = Literal["CONFIRMED_INCIDENT", "FALSE_ALARM", "INSUFFICIENT_EVIDENCE"]
RootStatus = Literal["IDENTIFIED", "SUSPECTED", "AMBIGUOUS", "MECHANISM_ONLY", "UNDETERMINED"]
Grade = Literal["HIGH", "MEDIUM", "LOW", "NONE"]
Level = Literal["LOW", "MEDIUM", "HIGH", "UNKNOWN"]
SourceStatus = Literal["unread", "read", "empty", "unreadable", "unsupported", "missing"]
Outcome = Literal["READ", "EMPTY", "UNUSABLE", "FAILED", "REJECTED"]
StopCode = Literal["SUFFICIENT", "NO_USEFUL_ACTION", "NO_NEW_INFORMATION", "SOURCES_UNAVAILABLE", "ALL_READ", "READ_BUDGET", "TIME_BUDGET"]
LedgerStatus = Literal["SELECTED", "LEADING", "UNRESOLVED", "LESS_LIKELY", "REJECTED", "WITHDRAWN"]
AgentName = Literal["ORCHESTRATOR", "EVIDENCE_COLLECTOR", "HYPOTHESIS_EVALUATOR", "DIAGNOSIS_GENERATOR", "TIMELINE_ANALYZER", "REMEDIATION_PLANNER", "VALIDATION_AGENT"]
ActionName = Literal["CHOOSE_SOURCE", "READ_SOURCE", "DIAGNOSE", "UPDATE_HYPOTHESES", "STOP", "ORDER_EVENTS", "RECOMMEND", "KEEP_SOURCE", "VALIDATE_PLAN"]


# 1. Incident input and detection
class Input(TypedDict):
    name: str
    mode: Literal["BUNDLE", "LIVE"]


class Signal(TypedDict):
    component: str | None
    text: str
    at: str | None
    evidence: list[str]


class Anomaly(TypedDict):
    component: str
    signal: str
    observed: float | str
    baseline: float | str | None
    threshold: float | str | None
    first_deviation: str | None
    persistence: Literal["PERSISTENT", "INTERMITTENT", "RECOVERED", "TRANSIENT"]
    harmful: bool
    why: str
    evidence: list[str]


class Rating(TypedDict):
    question: str
    grade: Grade
    score: float
    rubric: list[dict[str, Any]]
    note: str


# 2. Investigation run, 3. agent actions and tool calls
class Stop(TypedDict):
    code: StopCode
    reason: str
    open_questions: list[str]
    set_aside: list[str]
    not_read: list[str]
    unavailable: list[str]
    copies_skipped: list[str]


class ToolCall(TypedDict):
    """One real read of one source. There is no other operation. ``provenance`` says where, and how many requests were sent."""

    step: int
    id: str
    action: Literal["read"]
    tool: str  # which kind of evidence it asked for, such as read_changes
    source: str
    question: str
    why: str
    outcome: Outcome
    found: str
    evidence: list[str]
    provenance: dict[str, Any]
    effect: str
    records: int
    planner: str


class Action(TypedDict):
    """Something that a part of the program did, written down while it did it."""

    id: str
    agent: AgentName
    action: ActionName
    step: str | None  # the read it belongs to, as in "S03"
    status: Literal["DONE", "FAILED"]
    detail: str
    refs: list[str]  # sources, records, hypotheses or findings that it was about
    tool_call: bool
    model_call: bool


# 5. Hypotheses
class LedgerEntry(TypedDict):
    id: str
    finding: str
    statement: str
    component: str | None
    status: LedgerStatus
    reason: str
    supporting_evidence: list[str]
    contradicting_evidence: list[str]
    missing: list[str]
    history: list[dict[str, Any]]


class InvestigationRun(TypedDict):
    steps: list[ToolCall]
    actions: list[Action]
    stop: Stop
    stopped_because: str
    hypotheses: list[LedgerEntry]
    change_history: list[dict[str, Any]]
    known_limitations: list[str]
    timeline_review: dict[str, Any]
    reads_used: int
    reads_in_earlier_rounds: int
    reads_in_total: int
    read_limit_in_total: int | None
    tool_calls: int
    requests_sent: int  # to the live services in this round. 0 for a bundle
    evidence_kept: list[str]  # read in an earlier round and not read again
    model_usage: dict[str, Any]


# 4. Evidence
class Record(TypedDict):
    id: str
    kind: str
    source: str
    origin: str
    at: str | None
    component: str | None
    text: str
    source_sha256: str
    role: Literal["SUPPORTS", "CONTRADICTS", "CONTEXT"]
    reliability: Literal["HIGH", "MEDIUM", "LOW"]
    missing_fields: list[str]


class SourceRecord(TypedDict):
    source_id: str
    locator: str
    kinds: list[str]
    sha256: str
    emitter: str | None
    lineage: str | None
    status: SourceStatus
    detail: str
    retrieved_at: str | None
    records: int


# 6. Timeline, 8. dependencies. Here ``evidence`` is ONE record ID, not a list
class Event(TypedDict):
    at: str
    kind: str
    component: str | None
    text: str
    evidence: str


Edge = TypedDict("Edge", {"from": str, "to": str, "evidence": str})


# 9. Remediation
class Recommendation(TypedDict):
    kind: Literal["PROPOSED_CHANGE", "PROPOSED_OPERATION", "READ_ONLY_CHECKS"]
    executed: Literal[False]
    action: dict[str, Any] | None
    risk: dict[str, Any]
    impact: dict[str, Any]
    validation: dict[str, Any] | None
    rollback: dict[str, Any] | None


class PlanValidation(TypedDict):
    """What the validation agent said about the plan. ``Finding.verification`` is the check of the diagnosis, and is something else."""

    agent: Literal["VALIDATION_AGENT"]
    question: str
    result: Literal["PASS", "FAIL", "NOT_APPLICABLE"]  # NOT_APPLICABLE: no change is proposed. It is never a pass
    checks: list[dict[str, Any]]
    failures: list[str]
    assumptions: list[str]
    rule: str
    withdrawn: str | None  # the proposal that failed


# 7. Diagnosis
class Finding(TypedDict):
    component: str
    failure_domain: str
    failure_domain_title: str
    mechanism: str | None
    root_cause_status: RootStatus
    root_cause: str
    confidence: Rating
    severity: str
    hypotheses: list[dict[str, Any]]
    causal_chain: list[dict[str, Any]]
    cause_checks: list[dict[str, Any]]
    ruled_out: list[dict[str, Any]]
    competing_causes: list[dict[str, Any]]
    contradicting_evidence: list[dict[str, Any]]
    verification: dict[str, Any]
    recommendation: Recommendation
    plan_validation: NotRequired[PlanValidation]  # missing from packages of earlier versions


class Package(TypedDict):
    schema_version: str
    package_id: str
    package_sha256: str
    case_id: str
    revision: int
    created_at: str
    engine: dict[str, Any]
    input: Input
    signal: list[Signal]
    anomalies: list[Anomaly]
    detection_confidence: Rating
    verdict: Verdict
    verdict_reasons: list[str]
    summary: str
    findings: list[Finding]
    investigation: InvestigationRun
    evidence: list[Record]
    sources: list[SourceRecord]
    timeline: list[Event]
    dependency_graph: list[Edge]
    missing_evidence: list[str]
    approval: dict[str, Any]


# 10. Approval
class Decision(TypedDict):
    case_id: str
    revision: int
    package_sha256: str
    decision: Literal["APPROVED", "REJECTED", "SENT_BACK"]
    reviewer: str
    username: str
    reason: str
    decided_at: str


class DecisionResult(TypedDict):
    """What ``CaseService.decide`` returns. After SENT_BACK exactly one of the last two is set."""

    decision: Decision
    next_package: dict[str, Any] | None
    next_error: str | None


_PACKAGE = TypeAdapter(Package)
_RESULT = TypeAdapter(DecisionResult)


def check(package: dict[str, Any]) -> None:
    """Raise ``pydantic.ValidationError`` if a package does not keep the contract. Nothing is converted or changed."""

    _PACKAGE.validate_python(package, strict=True)


def check_decision(result: dict[str, Any]) -> None:
    _RESULT.validate_python(result, strict=True)


__all__ = ["Action", "Decision", "DecisionResult", "Package", "check", "check_decision"]
