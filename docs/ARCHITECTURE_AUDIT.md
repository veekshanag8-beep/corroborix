# Architecture audit

Audited: commit `678de8b`, 27 December 2026, before any of the changes listed here. Each weakness was
found in the code and then reproduced by running it. Scores and what was fixed are in
[EVALUATION.md](EVALUATION.md).

## How it works today

```mermaid
flowchart LR
  M["live/monitor.py<br/>polls with GET"] --> C["intake/live.py<br/>asks one address at a time,<br/>freezes each answer"]
  F["Folder, ZIP, JSON"] --> I
  C --> I["intake/<br/>parse, mask, flag"]
  I --> L["agent/loop.py<br/>asks the weakest question,<br/>reads one source"]
  L --> A["reasoning/assess.py<br/>verdict, cause, grade"]
  A --> L
  A --> R["remediation/build.py"]
  R --> P["approval/package.py<br/>SHA-256"]
  P --> S[("approval/store.py<br/>append-only")]
  S --> H["Human decision"]
```

There are two engines. The Level 1 engine (`detection`, `investigation`, `diagnosis`, `fragility`) reads
Prometheus with fixed thresholds. The Level 2 engine (the path above) does not use it. This audit covers
the Level 2 engine, which serves both levels in the demonstration.

## What already works, and must not break

| Strength | Where | Checked by |
| --- | --- | --- |
| Four tests for every suspected change | `reasoning/causal.py` | `test_causal_timing.py`, evaluation |
| Independent origins, and removal of each one in turn | `independence.py`, `reasoning/stability.py` | `test_history_and_independence.py` |
| Says "not established" when it is not | `reasoning/assess.py` | evaluation: no wrong cause in 162 incidents |
| Detects slowdowns while every run succeeds | `live/monitor.py` | `test_metric_monitor.py` |
| Only GET requests, closed list of addresses | `gateway/http_readonly.py` | `test_corroborix_only_ever_sends_get` |
| A decision is tied to one package hash, once | `approval/store.py` | `test_review_api.py` |

**A correction to our own brief.** It said that detection relies on failed executions. That was true of
earlier versions. Since `678de8b` the monitor also opens a case when a metric stays out of its normal range.
The remaining detection faults are W1 to W4.

## Weaknesses

Priority: **A** breaks a requirement or gives a wrong answer, **B** weakens one, **C** is polish.

### W1. A short blip hides the real cause (A)
1. **Now:** `facts._analyse` sets the onset to the first abnormal reading in the whole history.
2. **Limitation:** one blip, then a change, then a lasting slowdown: the onset is the blip, so the guilty change is ruled out with "The change came 35 s after the first failure". Reproduced.
3. **Why it matters:** wrong root cause, and "earliest observable deviation" is wrong.
4. **Solution:** the incident starts at the current unbroken run of abnormal readings. Earlier blips are kept and reported as transient.
5. **Files:** `reasoning/facts.py`.
6. **Expected:** correct cause after a blip.
7. **Risk:** a metric that flaps gets a late onset. Runs separated by one normal reading are therefore joined.

### W2. Failures that come and go are never detected (A)
1. **Now:** `intake/live.failing_services` counts consecutive failed runs up to the latest.
2. **Limitation:** a service that fails every second run never reaches two in a row, so no case opens.
3. **Why:** "increased error rate without total failure" and "intermittent network failure" are required.
4. **Solution:** also open a case when at least 3 of the last 10 runs failed.
5. **Files:** `intake/live.py`, `live/monitor.py`, `examples/platform.yaml`.
6. **Expected:** intermittent faults open one case.
7. **Risk:** a repaired fault leaves failed runs in the window, so the window must start after the last recovery.

### W3. One missed answer opens a case (A)
1. **Now:** a service that does not answer one GET is confirmed as down at once.
2. **Limitation:** one lost request is a false alarm. The request is not retried.
3. **Why:** transient faults must be told from persistent ones.
4. **Solution:** retry a failed read once, and need two silent polls in a row.
5. **Files:** `intake/live.py`, `live/monitor.py`.
6. **Expected:** fewer false alarms.
7. **Risk:** a real outage is found one poll (2 s) later.

### W4. The package does not say why a signal is abnormal (B)
1. **Now:** the baseline, margin and direction are calculated and then dropped. A second, unrelated fault waits until the first is repaired.
2. **Limitation:** a reviewer cannot see metric, value, baseline, threshold and time together.
3. **Why:** the brief asks for exactly those fields, and for grouping by evidence.
4. **Solution:** an anomaly record per metric with class, observed value, baseline, threshold, first deviation, persistence and reason. Open a second case for a service that the open case does not reach.
5. **Files:** `reasoning/facts.py`, new `reasoning/anomalies.py`, `live/monitor.py`, `approval/package.py`.
6. **Expected:** every detection explained.
7. **Risk:** a cascade read as two faults. Services downstream of the open case are therefore never new.

### W5. Traces are read as flat records (A)
1. **Now:** `DependencyGraph.build` uses a trace only if it has a `caller` or `parent_service` field. Parent span IDs are ignored.
2. **Limitation:** a trace that shows a database going from 100 to 900 ms gives `INSUFFICIENT_EVIDENCE` and an empty graph. Reproduced, both as OpenTelemetry JSON and as flat spans.
3. **Why:** Level 1 asks to investigate components and dependencies. This is the largest gap against TracePilot.
4. **Solution:** a span model. Build the call tree, derive the dependency graph from it, and measure each operation's *own* time (its duration without its children). Only the service where the time is really spent then looks slow; its callers do not. Find the deepest failing span and the critical path. Report missing parents, never guess them.
5. **Files:** new `reasoning/traces.py`, `intake/parse.py`, `topology/graph.py`, `reasoning/assess.py`.
6. **Expected:** origin told apart from symptom, with span evidence.
7. **Risk:** small durations are noisy, so an operation needs six or more spans and a floor of 10 ms.

### W6. The demo platform has no traces and no gradual fault (A)
1. **Now:** stages publish logs, runs, metrics and settings, and every fault is sudden.
2. **Limitation:** the live demonstration cannot show W5 or "detected before the first failure".
3. **Why:** the live demo must show the whole workflow.
4. **Solution:** stages pass on a `traceparent` header and publish spans. Pricing looks up rates in a rates database whose lookups slow down as a table grows once its index is dropped, until they hit a timeout.
5. **Files:** `platform_demo/stages.py`, `service.py`, `control.py`, `start.py`.
6. **Expected:** detection minutes before the first failed run.
7. **Risk:** the query time is a model (a delay), so it must be labelled as simulated.

### W7. Only changes are compared as hypotheses (B)
1. **Now:** changes are tested and ruled out, but "passed down from upstream" and "demand grew" are not shown as hypotheses. The package does not separate facts from inferences.
2. **Limitation:** when no change exists there is nothing to compare.
3. **Why:** two or more hypotheses with evidence for and against are required.
4. **Solution:** a hypothesis table built from what the engine really tested, with support, contradiction, missing evidence and a reason. Facts, inferences, assumptions and unknowns are listed apart.
5. **Files:** new `reasoning/hypotheses.py`, `approval/package.py`.
6. **Expected:** the reasoning is visible and checkable.
7. **Risk:** listing hypotheses that were not tested. Only tested ones may appear.

### W8. Evidence records are thin, and nothing rechecks them (B)
1. **Now:** an evidence record has text, time, origin and source hash.
2. **Limitation:** no role (for or against), span, observed value or baseline. Nothing confirms that each citation exists and fits the claimed order.
3. **Why:** evidence must be verifiable.
4. **Solution:** add those fields, and a verification step that must pass before a change may be proposed.
5. **Files:** new `reasoning/verify.py`, `approval/package.py`.
6. **Expected:** an unsupported claim cannot reach a reviewer as a recommendation.
7. **Risk:** false blocks. The check is limited to facts that can be decided exactly.

### W9. One confidence value for two questions (B)
1. **Now:** one fixed rubric grades the diagnosis.
2. **Limitation:** "are we sure something is wrong?" and "are we sure why?" are mixed. Old data is not visible.
3. **Why:** the brief asks for both, and for freshness.
4. **Solution:** a separate detection confidence with its own factors. The diagnosis rubric keeps its weights, because the evaluation was measured with them.
5. **Files:** `reasoning/anomalies.py`, `approval/package.py`.
6. **Expected:** "HIGH that it is broken, LOW on why" can be said.
7. **Risk:** two numbers may confuse, so each is labelled with its question.

### W10. Anyone can approve under any name (A)
1. **Now:** the reviewer's name is a text field. One optional shared token guards every write.
2. **Limitation:** we approved a package as "The Chief Administrator" with no proof. Reproduced.
3. **Why:** approval is a core Level 2 requirement, and identity must be real.
4. **Solution:** accounts with scrypt password hashes, server-side sessions, and roles read from the server's own records. The name in the decision comes from the session, never from the request.
5. **Files:** new `approval/accounts.py`, `approval/store.py`, `api/review.py`, `casework.py`, `cli.py`, dashboard.
6. **Expected:** spoofed names and roles are refused.
7. **Risk:** lock-out on first start. The first start creates one approver and prints its password once.

### W11. No audit history beyond decisions (B)
1. **Now:** decisions are append-only and hash-chained. Refused attempts, sign-ins and new packages leave no record.
2. **Limitation:** an attack on the gate is invisible.
3. **Why:** audit logging is required.
4. **Solution:** an append-only, hash-chained event log with a read-only page.
5. **Files:** `approval/store.py`, `api/review.py`, dashboard.
6. **Expected:** every attempt can be reviewed.
7. **Risk:** passwords in logs. Only names and outcomes are recorded.

### W12. The same evidence twice replaces an approved package (B)
1. **Now:** investigating identical evidence again always adds a revision, which supersedes the approved one.
2. **Limitation:** not idempotent. A second upload silently cancels an approval. Reproduced.
3. **Why:** duplicate events must be harmless.
4. **Solution:** same evidence, engine and settings return the existing package.
5. **Files:** `casework.py`.
6. **Expected:** repeats change nothing.
7. **Risk:** hiding a changed engine, so the engine version is part of the comparison.

### W13. Risk, impact and rollback are uneven (B)
1. **Now:** risk covers confidence, stability, reversibility, security, reach and shared limits.
2. **Limitation:** no likelihood or severity. Data loss, disruption and performance are missing. Observed and estimated impact share one block. Validation has no current value or failure limit.
3. **Why:** the brief names each of them.
4. **Solution:** seven fixed risk areas, each with likelihood, severity and reason, or "the evidence does not say". Observed and estimated impact are separate. Validation gives current value, target, window, pass and fail. Rollback gives the known-good value and its limits.
5. **Files:** `remediation/build.py`, `approval/render.py`, dashboard.
6. **Expected:** a complete Level 2 package.
7. **Risk:** invented detail. Nothing may be stated that is not in the evidence or marked as policy.

### W14. A broken file gives a verdict (C)
1. **Now:** an upload that is not valid JSON returns `INSUFFICIENT_EVIDENCE`. Reproduced.
2. **Limitation:** it looks like an investigated incident.
3. **Why:** malformed input must be handled clearly.
4. **Solution:** refuse a single unreadable file with a reason. A folder with some bad files still works, and lists them.
5. **Files:** `intake/bundle.py`.
6. **Expected:** clear errors.
7. **Risk:** none known.

### W15. The dashboard opens on an empty Level 1 page (A)
1. **Now:** `/` shows the Level 1 overview, which says "Unavailable" in the normal demo.
2. **Limitation:** the first thing a judge sees looks broken.
3. **Why:** demonstration quality.
4. **Solution:** open on the cases.
5. **Files:** `frontend/src/App.tsx`, `components/layout/nav.ts`.
6. **Expected:** the live state and cases are the first page.
7. **Risk:** old links to the overview, which moves to `/overview`.

## Reviewed and deliberately left alone

- **Machine-learned detection.** A median baseline with robust deviation can be explained in one sentence and gives the same answer each time. Nothing in our tests needs more.
- **Six separate model calls.** The six responsibilities exist as code stages. Only the choice of what to read next can use a model, and it is optional.
- **Merging the two engines.** It would risk both, two days before the deadline.
- **Many machines, many tenants.** It is one process with SQLite. We say so.

## Order of work

W1 to W4, then W5 and W6, then W7 to W9, then W13, then W10 to W12, then W14 and W15. After each phase: all
tests, the labelled evaluation (no new wrong cause allowed), and the GET-only test.
