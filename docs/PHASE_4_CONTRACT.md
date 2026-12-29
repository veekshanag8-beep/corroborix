# Phase 4 integration contract

**Version 1, 29 December 2026.** Built on the frozen Phase 3 candidate: base `7f2038f148e1050917fa614e8044e448c261d07e`, engine
`13d5c01b4d706e26bb30571980d41e8c6a7c3c4bf78a6233ce03ec181a75e380`.

**The rule.** The two workstreams meet in one place: the **sealed package** that `CaseService` returns and `/review` serves. It already existed. Phase 4 adds one key,
`investigation.actions`. The types are in `backend/corroborix/schemas/package.py`. Neither side makes a second engine, model or store.

## Who produces what

| # | Structure | Where in the package | Type | Made by | Read by |
| --- | --- | --- | --- | --- | --- |
| 1 | Input and detection | `input`, `signal[]`, `anomalies[]`, `detection_confidence`, `verdict` | `Input`, `Signal`, `Anomaly`, `Rating` | `intake/`, `live/monitor.py`, `reasoning/anomalies.py` | Loop, dashboard |
| 2 | Run and status | `investigation.stop`, `.stopped_because`, `.reads_*` | `InvestigationRun`, `Stop` | `agent/loop.py`, `agent/quality.py` | Dashboard, report |
| 3a | **Agent actions (new)** | `investigation.actions[]` | `Action` | `agent/actions.py`, filled by the loop and `approval/package.py` | Dashboard |
| 3b | Tool calls | `investigation.steps[]` | `ToolCall` | `agent/loop.py`, `agent/collector.py` | Dashboard, report |
| 4 | Evidence | `evidence[]`, `sources[]` | `Record`, `SourceRecord` | `intake/`, `approval/package.py` | All |
| 5 | Hypothesis updates | `investigation.hypotheses[]`, `steps[].hypothesis_changes` | `LedgerEntry` | `agent/ledger.py` | Dashboard |
| 6 | Timeline | `timeline[]`, `investigation.timeline_review` | `Event` | `approval/package.py`, `agent/timeline.py` | Dashboard |
| 7 | Diagnosis | `findings[]`, `summary` | `Finding` | `reasoning/assess.py` | Remediation, dashboard |
| 8 | Dependencies | `dependency_graph[]`, `findings[].recommendation.impact`, `investigation.change_history[]` | `Edge` | `topology/graph.py`, `remediation/build.py` | Remediation, dashboard |
| 9 | Remediation | `findings[].recommendation` | `Recommendation` | `remediation/build.py` | Approval, dashboard |
| 10 | Approval | Result of `CaseService.decide`, `CaseView.decisions[]` | `Decision`, `DecisionResult` | `approval/store.py`, by a signed-in person | Dashboard |

## How to call it

```python
service = CaseService(folder)
package = service.investigate_path(path)            # or investigate_upload(data, name), investigate_capture(folder)
result = service.decide(package["case_id"], package["revision"], decision="SENT_BACK", username="...",
                        reason="...", package_sha256=package["package_sha256"], withdraw=["metrics.json"])
```

Over HTTP the routes are those of `api/review.py`. Phase 4 adds and changes none.

## Rules that both sides keep

1. **Additive only.** New keys are allowed. A key named in the types is not removed, renamed or given another type without the other person's agreement. Ignore keys that you do not know.
2. **A sealed package is never edited.** `package_sha256` covers every other key. Show it, do not add to it.
3. **Evidence is cited by ID,** such as `changes.json#2`, and resolves in `evidence[]`. Exceptions: a source ID in `stop.not_read` or in `Action.refs` resolves in `sources[]`.
4. **`Action` rows are written while the code runs.** Nobody adds a row for work that did not happen. The number of rows with `tool_call: true` equals `reads_used`.
   `model_call` is true only if a model chose the source. By default no model is used.
5. **Six parts write actions.** They are deterministic modules of one program, and the dashboard should not call them AI agents: `ORCHESTRATOR`, `EVIDENCE_COLLECTOR`, `HYPOTHESIS_EVALUATOR`,
   `DIAGNOSIS_GENERATOR`, `REMEDIATION_PLANNER`, `TIMELINE_ANALYZER`.
6. **Only `reasoning/` names a cause or a grade.** Remediation and the dashboard repeat them. HIGH for a cause needs `VERIFIED_INDEPENDENT` origins, so expect MEDIUM at most.
7. **`detection_confidence` is about whether something is wrong,** and not about the cause. Label the two apart.
8. **`executed` is always `false`.** An approval is a record. Nothing applies a change.
9. **At most 25 reads per case,** over all rounds.

## Traps

- `timeline[].evidence` and `dependency_graph[].evidence` are **one ID as a string**. Everywhere else `evidence` is a list.
- Two sets of hypothesis IDs: `findings[].hypotheses[]` is the final comparison (`H1`), `investigation.hypotheses[]` the history (`E1`). They do not match by ID.
- `proposed_value` and `current_value` keep the type that the evidence had: `"50"` beside `10`.
- `action` in a recommendation is `null` for `READ_ONLY_CHECKS`. Then read `reason` and `checks[]`.
- All times are UTC. `at` may be `null`.
- An investigation runs to its end before a package exists. There is no "running" state to show.

## Status, errors and sources that gave nothing

**How a run ended,** `stop.code`:

| Code | Say |
| --- | --- |
| `SUFFICIENT`, `ALL_READ`, `NO_USEFUL_ACTION`, `NO_NEW_INFORMATION` | Finished |
| `READ_BUDGET`, `TIME_BUDGET` | Stopped at a limit. `stop.not_read` lists what is left |
| `SOURCES_UNAVAILABLE` | Finished without sources that could have answered. `stop.unavailable` lists them |

**A source that gave nothing is never left out.** It stays in `sources[]` with its status and reason:

| `status` | Meaning |
| --- | --- |
| `unread` | Not opened |
| `empty` | Opened, and it holds no records. This does not show that nothing happened |
| `unreadable`, `unsupported` | Broken, or no reader for it |
| `missing` | Named by the manifest or a live address, and it did not answer |

If a read was tried, its `ToolCall.outcome` is `EMPTY`, `UNUSABLE`, `FAILED` or `REJECTED`, with the reason in `found`.

**No package at all:**

| Raised | HTTP | When |
| --- | --- | --- |
| `IntakeError` | 422 (upload), 502 (live) | The input cannot be investigated |
| `NothingFailing` | 409 | Live investigation asked for, and nothing is wrong |
| `DecisionError` with `code` | `invalid` 422, `unauthenticated` 401, `forbidden` 403, `not_found` 404, `throttled` 429, `altered`, `decided` and `superseded` 409 | The decision was refused |

After `SENT_BACK`, exactly one of `next_package` and `next_error` is set. `next_error` also says when the 25 reads are used up.

## Examples

**All values below are invented to illustrate the shape.** They come from no incident and must not be used as test evidence or shown in a demo.

<!-- example: Action -->
```json
{"id": "A004", "agent": "EVIDENCE_COLLECTOR", "action": "READ_SOURCE", "step": "S02", "status": "DONE", "detail": "READ: 2 record(s).",
 "refs": ["example-changes.json"], "tool_call": true, "model_call": false}
```

<!-- example: ToolCall -->
```json
{"step": 2, "id": "S02", "action": "read", "tool": "read_metrics", "source": "example-metrics.json", "question": "Would it have failed without this change?", "why": "example-metrics.json should hold metrics.",
 "outcome": "UNUSABLE", "found": "Not usable: unreadable. not valid JSON", "evidence": [], "provenance": {"locator": "example-metrics.json", "sha256": "0000", "origins": [], "verified": false},
 "effect": "No change to the verdict.", "records": 0, "planner": "rules"}
```

<!-- example: SourceRecord -->
```json
{"source_id": "example-metrics.json", "locator": "example-metrics.json", "kinds": ["metric"], "sha256": "0000", "emitter": null, "lineage": null, "status": "unreadable",
 "detail": "not valid JSON", "retrieved_at": null, "records": 0}
```

<!-- example: Record -->
```json
{"id": "example-changes.json#1", "kind": "change", "source": "example-changes.json", "origin": "example-tracker", "at": "2030-01-01T10:00:00Z", "component": "example-api",
 "text": "Lower the example limit", "source_sha256": "0000", "role": "SUPPORTS", "reliability": "HIGH", "missing_fields": []}
```

<!-- example: Stop -->
```json
{"code": "READ_BUDGET", "reason": "The read budget of 20 was used up.", "open_questions": ["Did example-api actually fail?"], "set_aside": [], "not_read": ["example-logs-21.json"],
 "unavailable": ["example-metrics.json"], "copies_skipped": []}
```

<!-- example: LedgerEntry -->
```json
{"id": "E1", "finding": "example-api", "statement": "EX-1 changed example.limit on example-api from 9 to 3, and this caused it.", "component": "example-api", "status": "UNRESOLVED",
 "reason": "Nothing shows that it was enough.", "supporting_evidence": ["example-changes.json#1"], "contradicting_evidence": [], "missing": ["a measurement from before and after it"],
 "history": [{"step": 2, "status": "UNRESOLVED", "reason": "Nothing shows that it was enough."}]}
```

<!-- example: Event -->
```json
{"at": "2030-01-01T10:00:00Z", "kind": "change", "component": "example-api", "text": "Lower the example limit", "evidence": "example-changes.json#1"}
```

<!-- example: Edge -->
```json
{"from": "example-feed", "to": "example-api", "evidence": "example-edges.json#1"}
```

<!-- example: Recommendation -->
```json
{"kind": "READ_ONLY_CHECKS", "executed": false, "action": null, "reason": "A change is suspected, but the evidence does not show how it caused the failure.",
 "checks": ["Compare example.limit with the demand."], "risk": {"level": "LOW", "factors": [], "areas": []}, "impact": {"blast_radius": 0, "dependency_map": "not in the evidence"},
 "validation": null, "rollback": null}
```

<!-- example: Decision -->
```json
{"case_id": "example-0000000000", "revision": 1, "package_sha256": "0000", "decision": "APPROVED", "reviewer": "Example Person", "username": "example",
 "reason": "Checked the change record", "decided_at": "2030-01-01T11:00:00Z"}
```

## Added after version 1

Only additions. A reader of version 1 still works.

| Key | Meaning |
| --- | --- |
| `steps[].tool` | Which kind of evidence was asked for: `read_logs`, `read_runs`, `read_changes` and so on. There is one operation, reading, and this names what it was used for |
| `steps[].provenance.via` | `file`, or `GET <address>` when a request was sent to a live service |
| `steps[].provenance.requests` | Requests sent for this step: 1, or 2 when the first got no answer. 0 for a file of the case |
| `investigation.requests_sent` | Their sum. `tests/unit/test_live_retrieval.py` compares it with what the server itself recorded |
| `investigation.evidence_kept` | Of a live case that was sent back: sources of earlier rounds, taken from their frozen answers. They are no new reads and cost no budget |
| `findings[].plan_validation` | The validation agent's check of the recommendation, its criteria and its rollback: `PASS`, `FAIL` or `NOT_APPLICABLE` (no change is proposed, which is never a pass). Not to be confused with `verification`, the check of the diagnosis. Missing from older packages |
| action `VALIDATE_PLAN` | The agent `VALIDATION_AGENT` ran, after `RECOMMEND` and before the seal. `FAILED` if the plan failed |
| action `KEEP_SOURCE` | One of these was loaded. It is not a tool call |
