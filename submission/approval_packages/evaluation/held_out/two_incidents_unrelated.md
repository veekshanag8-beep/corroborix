# Approval package: incident-14-75b7ffb3de, revision 1

**Package:** PKG-C0F0A3AFD341  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** HIGH (1.00)  
**Confidence in the cause:** MEDIUM (0.65)  
**Severity:** SEV3 (the alert is marked high)  
**Failure domain:** Authentication, permissions or connectivity  
**Decision:** PENDING

GR-1 on depot\_worker: Revoke usage on schema finance. As a result, depot\_worker lost a permission it needs. depot\_worker worked before the change and failed after it. Separate problems were also found: invoice\_ingest (api failure, rate limit or dependency issue).

# Incident 1: depot\_worker

## Causal chain

1. **Trigger.** 2027-03-04T13:11:00Z: GR-1 on depot\_worker: Revoke usage on schema finance. (`changes.json#1`)
2. **Mechanism.** 2027-03-04T13:14:00Z: depot\_worker lost a permission it needs: depot\_worker: permission denied for schema finance (`events.log#3`)
3. **Symptom.** 2027-03-04T13:15:00Z: The alert load\_failed was raised. (`alert.json#1`)
4. **Symptom.** 2027-03-04T13:17:00Z: The alert sync\_failed was raised. (`alert.json#2`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 3 min before the first failure. |
| place | PASS | The change was made to depot\_worker itself. |
| compatibility | PASS | A change to 'grant' can lead to this failure. |
| counterfactual | SUPPORTED | depot\_worker worked before the change and failed after it. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | GR-1 on depot\_worker: Revoke usage on schema finance, and this caused it. | selected | depot\_worker worked before the change and failed after it. |  (`changes.json#1`, `events.log#3` and 1 more) |  |
| H2 | CF-2 changed http.concurrency on invoice\_ingest from 2 to 30, and this caused it. | rejected | invoice\_ingest has no known link to depot\_worker. This kind of change does not lead to this failure. |  (`changes.json#2`, `events.log#3` and 1 more) |  (`changes.json#2`) |

## What is known

**Observed**

- GR-1 on depot\_worker: Revoke usage on schema finance. (`changes.json#1`)
- depot\_worker lost a permission it needs: depot\_worker: permission denied for schema finance (`events.log#3`)
- The alert load\_failed was raised. (`alert.json#1`)
- The alert sync\_failed was raised. (`alert.json#2`)

**Concluded**

- GR-1 on depot\_worker: Revoke usage on schema finance. As a result, depot\_worker lost a permission it needs. depot\_worker worked before the change and failed after it. (`changes.json#1`, `events.log#3`, `alert.json#1` and 1 more)
- A change to 'grant' can lead to this failure. (`changes.json#1`)
- depot\_worker worked before the change and failed after it. (`changes.json#1`, `events.log#1`, `events.log#3`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.

**Not known**

- behaviour before the change: earlier runs, demand or limits
- a second origin that confirms the failure
- a dependency map

## Changes that do not explain this failure

- CF-2 changed http.concurrency on invoice\_ingest from 2 to 30: invoice\_ingest has no known link to depot\_worker.; This kind of change does not lead to this failure. (`changes.json#2`)

## Recommendation

**Restore the access that GR-1 removed from depot\_worker.** (`changes.json#1`, `events.log#1`, `events.log#3`)

- Basis: The earlier version is not in the evidence.

1. Review what GR-1 changed: Revoke usage on schema finance
2. Restore the access that GR-1 removed from depot\_worker.
3. Rerun depot\_worker on the failed input only after the change is live.

You need to decide:

- Find the last version of depot\_worker that worked before GR-1.

### Risk: high

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.65).
- Diagnosis stability, high: Without depot-worker, a different cause would be named.
- Reversibility, medium: A rollback may carry other changes from the same release. (`changes.json#1`)
- Security, medium: Access is being widened or replaced. Confirm that the removal was not deliberate.
- Blast radius, medium: No dependency map was retrieved, so the reach is unknown.

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | low | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | unknown | medium | No earlier measurement of this step was retrieved. |
| Security | medium | high | Access is widened or replaced. Confirm that removing it was not deliberate. (`changes.json#1`) |
| Dependency failures | unknown | unknown | No dependency map was retrieved. |
| Unintended side effects | medium | medium | A rollback may carry other changes from the same release. (`changes.json#1`) |
| Irreversibility | medium | medium | Record the present state first. The evidence does not show how to undo this step. |

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 1 failure record(s). (`events.log#3`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: depot\_worker should work as it did before GR-1.
- If not: Every operation needing this permission keeps failing.
- Components downstream: unknown. The evidence has no dependency map.

### Validation

Before:

- Confirm the failure is still happening: permission-denied errors.
- Compare the identity's current roles with those at the last successful run.
- Check access audit logs for removals.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| the original error | 1 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: The last working configuration is not in the evidence. Find it before you start.

Roll back if any of these happens:

- the original error: not met (0 occurrences)
- A downstream component starts to fail.

1. Record the current version or state before starting.
2. Restore that version if a condition above is met.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

- Limit of this rollback: It brings the present fault back: Every operation needing this permission keeps failing.
- Limit of this rollback: It does not repair anything written while the change was live.
- Limit of this rollback: No dependency map was retrieved, so effects elsewhere may go unnoticed.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | lost a permission it needs |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 1 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | GR-1 on depot\_worker: Revoke usage on schema finance |
| failure would not have happened otherwise | 0.10 of 0.20 | depot\_worker worked before the change and failed after it. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 5 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 13:11:00, first sign at 13:14:00. (`changes.json#1`)
- PASS: the cause is connected to the failure. depot\_worker is depot\_worker itself. (`changes.json#1`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 5 cited record(s) are. A clock may be wrong. (`changes.json#1`, `events.log#3` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.65.

# Incident 2: invoice\_ingest

## Causal chain

1. **Trigger.** 2027-03-04T13:12:00Z: CF-2 changed http.concurrency on invoice\_ingest from 2 to 30. (`changes.json#2`)
2. **Mechanism.** 2027-03-04T13:16:00Z: invoice\_ingest was rate limited by a service it calls: invoice\_ingest: HTTP 429 Too Many Requests (`events.log#4`)
3. **Symptom.** 2027-03-04T13:15:00Z: The alert load\_failed was raised. (`alert.json#1`)
4. **Symptom.** 2027-03-04T13:17:00Z: The alert sync\_failed was raised. (`alert.json#2`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 4 min before the first failure. |
| place | PASS | The change was made to invoice\_ingest itself. |
| compatibility | PASS | A change to 'concurren' can lead to this failure. |
| counterfactual | SUPPORTED | invoice\_ingest worked before the change and failed after it. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | CF-2 changed http.concurrency on invoice\_ingest from 2 to 30, and this caused it. | selected | invoice\_ingest worked before the change and failed after it. |  (`changes.json#2`, `events.log#4` and 1 more) |  |
| H2 | GR-1 on depot\_worker: Revoke usage on schema finance, and this caused it. | rejected | depot\_worker has no known link to invoice\_ingest. This kind of change does not lead to this failure. |  (`changes.json#1`, `events.log#4` and 1 more) |  (`changes.json#1`) |
| H3 | invoice\_ingest received more work than usual. | unresolved | No measure of incoming work was retrieved. Missing: Request or input volume of invoice\_ingest. |  |  |

## What is known

**Observed**

- CF-2 changed http.concurrency on invoice\_ingest from 2 to 30. (`changes.json#2`)
- invoice\_ingest was rate limited by a service it calls: invoice\_ingest: HTTP 429 Too Many Requests (`events.log#4`)
- The alert load\_failed was raised. (`alert.json#1`)
- The alert sync\_failed was raised. (`alert.json#2`)

**Concluded**

- CF-2 changed http.concurrency on invoice\_ingest from 2 to 30. As a result, invoice\_ingest was rate limited by a service it calls. invoice\_ingest worked before the change and failed after it. (`changes.json#2`, `events.log#4`, `alert.json#1` and 1 more)
- A change to 'concurren' can lead to this failure. (`changes.json#2`)
- invoice\_ingest worked before the change and failed after it. (`changes.json#2`, `events.log#2`, `events.log#4`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.

**Not known**

- Request or input volume of invoice\_ingest
- behaviour before the change: earlier runs, demand or limits
- a second origin that confirms the failure
- a dependency map

## Changes that do not explain this failure

- GR-1 on depot\_worker: Revoke usage on schema finance: depot\_worker has no known link to invoice\_ingest.; This kind of change does not lead to this failure. (`changes.json#1`)

## Recommendation

**Set http.concurrency on invoice\_ingest back from 30 to 2.** (`changes.json#2`, `events.log#2`, `events.log#4`)

- Setting: http.concurrency on invoice\_ingest
- Now: 30
- Proposed: 2
- Basis: 2 is the value recorded before CF-2.

1. Confirm http.concurrency is still 30 on invoice\_ingest.
2. Change http.concurrency to 2 through the normal release process.
3. Check that invoice\_ingest has picked up the new value.

### Risk: medium

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.65).
- Diagnosis stability, low: No single origin decides the answer.
- Reversibility, low: One recorded value changes, and 30 can be put back. (`changes.json#2`)
- Blast radius, medium: No dependency map was retrieved, so the reach is unknown.

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | low | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | low | medium | The value was in use before CF-2. (`changes.json#2`) |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | unknown | unknown | No dependency map was retrieved. |
| Unintended side effects | low | medium | No later change to it was retrieved. |
| Irreversibility | low | medium | 30 can be put back. |

### Impact

**Observed.** Measured: each statement cites its records.

- invoice\_ingest: 1 failure record(s). (`events.log#4`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: invoice\_ingest should stop failing this way: invoice\_ingest worked before the change and failed after it.
- If not: Extraction stays incomplete or late.
- Components downstream: unknown. The evidence has no dependency map.

### Validation

Before:

- Confirm http.concurrency is 30 now.
- Confirm the failure is still happening: rate-limit responses.
- Compare request rate with the documented limit.
- Check retry behaviour for amplification.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| the original error | 1 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: http.concurrency = 2. In force until CF-2.

Roll back if any of these happens:

- the original error: not met (0 occurrences)
- A downstream component starts to fail.

1. Set http.concurrency on invoice\_ingest back to 30.
2. Confirm the running value is 30.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

- Limit of this rollback: It brings the present fault back: Extraction stays incomplete or late.
- Limit of this rollback: It does not repair anything written while the change was live.
- Limit of this rollback: No dependency map was retrieved, so effects elsewhere may go unnoticed.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | was rate limited by a service it calls |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 1 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | CF-2 changed http.concurrency on invoice\_ingest from 2 to 30 |
| failure would not have happened otherwise | 0.10 of 0.20 | invoice\_ingest worked before the change and failed after it. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 5 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 13:12:00, first sign at 13:16:00. (`changes.json#2`)
- PASS: the cause is connected to the failure. invoice\_ingest is invoice\_ingest itself. (`changes.json#2`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 5 cited record(s) are. A clock may be wrong. (`changes.json#2`, `events.log#4` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.65.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| depot-worker | changes | A different answer would be given: CF-2 changed http.concurrency on invoice\_ingest from 2 to 30. As a result, invoice\_ingest was rate limited by a service it calls. invoice\_ingest worked before t |
| file:changes.json | abstains | The cause could no longer be established. |

## Missing evidence

- behaviour before the change: earlier runs, demand or limits
- a second origin that confirms the failure
- a dependency map

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 2 record(s); none cited yet. No change to the verdict.
2. Read `events.log`. Did depot\_worker actually fail? 4 record(s), 2 showing failure; 2 now cited (events.log\#3, events.log\#4). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `changes.json`. What set off the failure in depot\_worker? 2 record(s); 2 now cited (changes.json\#1, changes.json\#2). Found what set off the failure.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `0e39dad0c7a43045ce2fa80f62bbbd73547121827ddbd414a0981a26408c9771`
- Nothing was executed. Corroborix has no means of changing the investigated system.
