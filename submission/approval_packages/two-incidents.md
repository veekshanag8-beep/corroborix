# Approval package: two-incidents-67fb568fa7, revision 1

**Package:** PKG-20FE9D9D7533  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** HIGH (1.00)  
**Confidence in the cause:** MEDIUM (0.90)  
**Severity:** SEV3 (the alert is marked high; runs are failing outright)  
**Failure domain:** Authentication, permissions or connectivity  
**Decision:** PENDING

CHG-11 on depot\_worker: Revoked role on yard\_mart. As a result, depot\_worker lost a permission it needs. depot\_worker worked before the change. The failure names yard\_mart, which this change altered. Separate problems were also found: invoice\_ingest (framework or application-code defect).

## Abnormal signals, earliest first

| First seen | Component | Signal | Kind | Observed | Normal | Limit | Lasts |
|---|---|---|---|---|---|---|---|
| 2027-03-04T13:08:00Z (first) | invoice\_ingest | failed runs | failed work | 1 of the last 2 | none | any | persistent |
| 2027-03-04T13:09:00Z | depot\_worker | failed runs | failed work | 1 of the last 2 | none | any | persistent |

# Incident 1: depot\_worker

## Causal chain

1. **Trigger.** 2027-03-04T12:59:00Z: CHG-11 on depot\_worker: Revoked role on yard\_mart. (`changes.json#1`)
2. **Mechanism.** 2027-03-04T13:07:00Z: depot\_worker lost a permission it needs: permission denied: missing role on dataset yard\_mart (`logs/all.jsonl#1`, `runs.json#2`)
3. **Symptom.** 2027-03-04T13:12:00Z: The alert load\_failed was raised. (`alert.json#1`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 8 min before the first failure. |
| place | PASS | The change was made to depot\_worker itself. |
| compatibility | PASS | The error and the change both name yard\_mart. |
| counterfactual | PASS | depot\_worker worked before the change. The failure names yard\_mart, which this change altered. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | CHG-11 on depot\_worker: Revoked role on yard\_mart, and this caused it. | selected | depot\_worker worked before the change. The failure names yard\_mart, which this change altered. |  (`changes.json#1`, `logs/all.jsonl#1` and 1 more) |  |
| H2 | CHG-12 on invoice\_ingest: Release 3.0: rewrite build\_label, and this caused it. | rejected | invoice\_ingest has no known link to depot\_worker. This kind of change does not lead to this failure. |  (`changes.json#2`, `logs/all.jsonl#1` and 1 more) |  (`changes.json#2`) |

## What is known

**Observed**

- CHG-11 on depot\_worker: Revoked role on yard\_mart. (`changes.json#1`)
- depot\_worker lost a permission it needs: permission denied: missing role on dataset yard\_mart (`logs/all.jsonl#1`, `runs.json#2`)
- The alert load\_failed was raised. (`alert.json#1`)

**Concluded**

- CHG-11 on depot\_worker: Revoked role on yard\_mart. As a result, depot\_worker lost a permission it needs. depot\_worker worked before the change. The failure names yard\_mart, which this change altered. (`changes.json#1`, `logs/all.jsonl#1`, `runs.json#2` and 1 more)
- The error and the change both name yard\_mart. (`changes.json#1`, `logs/all.jsonl#1`)
- depot\_worker worked before the change. The failure names yard\_mart, which this change altered. (`changes.json#1`, `runs.json#1`, `logs/all.jsonl#1`)

**Taken for granted**

- Clocks of different sources agree to within 5 minutes. A smaller gap between two sources does not prove an order.
- Origins that record no relation to each other are independent.

**Not known**

- a dependency map

## Changes that do not explain this failure

- CHG-12 on invoice\_ingest: Release 3.0: rewrite build\_label: invoice\_ingest has no known link to depot\_worker.; This kind of change does not lead to this failure. (`changes.json#2`)

## Recommendation

**Restore the access that CHG-11 removed from depot\_worker.** (`changes.json#1`, `runs.json#1`, `logs/all.jsonl#1`)

- Basis: The earlier version is not in the evidence.

1. Review what CHG-11 changed: Revoked role on yard\_mart
2. Restore the access that CHG-11 removed from depot\_worker.
3. Rerun depot\_worker on the failed input only after the change is live.

You need to decide:

- Find the last version of depot\_worker that worked before CHG-11.

### Risk: medium

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.90).
- Diagnosis stability, medium: The cause cannot be established without depot-worker, file:changes.json. Check that source first.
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

- depot\_worker: 1 of 2 recorded run(s) failed. (`runs.json#2`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: depot\_worker should work as it did before CHG-11.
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
| runs of depot\_worker | 1 of 2 recorded runs failed | success | the next 2 runs succeed | a run fails | Run history was used in the diagnosis. |
| the original error | 1 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: The last working configuration is not in the evidence. Find it before you start.

Roll back if any of these happens:

- runs of depot\_worker: not met (the next 2 runs succeed)
- the original error: not met (0 occurrences)
- A downstream component starts to fail.

1. Record the current version or state before starting.
2. Restore that version if a condition above is met.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

- Limit of this rollback: It brings the present fault back: Every operation needing this permission keeps failing.
- Limit of this rollback: It does not repair anything written while the change was live.
- Limit of this rollback: No dependency map was retrieved, so effects elsewhere may go unnoticed.

## Check of the plan

Result: **pass**. If any check fails, the proposed change is withdrawn, and the package cannot be approved. This is separate from the evidence check, which is about the diagnosis.

- PASS: the plan is complete. It has an action, validation criteria and a rollback, and nothing was executed.
- PASS: every cited record was retrieved. 4 cited record(s) exist.
- PASS: the proposed values come from the evidence. No value is proposed.
- PASS: criterion 'runs of depot\_worker'. Passes if the next 2 runs succeed. This was not so in the incident, and is so in normal operation. (`runs.json#2`)
- PASS: criterion 'the original error'. Passes if 0 occurrences. This was not so in the incident, and is so in normal operation. (`logs/all.jsonl#1`)
- PASS: the criteria can tell success from failure. At least one was violated during the incident.
- PASS: the procedure is complete. It says what to confirm first, for how long to watch, and that every measure must pass.
- PASS: the rollback restores the right state. It goes back to the state recorded just before the change.
- PASS: the rollback conditions agree with the criteria. Each is a criterion that was not met, or a new failure downstream.
- Assumed: runs of depot\_worker: 2 runs is a review policy, not taken from the evidence.
- Assumed: Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer: Review policy default, not taken from the evidence.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | lost a permission it needs |
| mechanism seen by a second origin | 0.15 of 0.15 | 2 distinct recorded origin(s) for 2 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | CHG-11 on depot\_worker: Revoked role on yard\_mart |
| failure would not have happened otherwise | 0.20 of 0.20 | depot\_worker worked before the change. The failure names yard\_mart, which this change altered. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 5 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 12:59:00, first sign at 13:07:00. (`changes.json#1`)
- PASS: the cause is connected to the failure. depot\_worker is depot\_worker itself. (`changes.json#1`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 5 cited record(s) are. A clock may be wrong. (`changes.json#1`, `logs/all.jsonl#1` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.90.

# Incident 2: invoice\_ingest

## Causal chain

1. **Trigger.** 2027-03-04T12:58:00Z: CHG-12 on invoice\_ingest: Release 3.0: rewrite build\_label. (`changes.json#2`)
2. **Mechanism.** 2027-03-04T13:06:00Z: invoice\_ingest crashed on an unhandled code error: NullPointerException in build\_label (`logs/all.jsonl#2`, `runs.json#4`)
3. **Symptom.** 2027-03-04T13:12:00Z: The alert load\_failed was raised. (`alert.json#1`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 8 min before the first failure. |
| place | PASS | The change was made to invoice\_ingest itself. |
| compatibility | PASS | The error and the change both name build\_label. |
| counterfactual | PASS | invoice\_ingest worked before the change. The failure names build\_label, which this change altered. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | CHG-12 on invoice\_ingest: Release 3.0: rewrite build\_label, and this caused it. | selected | invoice\_ingest worked before the change. The failure names build\_label, which this change altered. |  (`changes.json#2`, `logs/all.jsonl#2` and 1 more) |  |
| H2 | CHG-11 on depot\_worker: Revoked role on yard\_mart, and this caused it. | rejected | depot\_worker has no known link to invoice\_ingest. This kind of change does not lead to this failure. |  (`changes.json#1`, `logs/all.jsonl#2` and 1 more) |  (`changes.json#1`) |

## What is known

**Observed**

- CHG-12 on invoice\_ingest: Release 3.0: rewrite build\_label. (`changes.json#2`)
- invoice\_ingest crashed on an unhandled code error: NullPointerException in build\_label (`logs/all.jsonl#2`, `runs.json#4`)
- The alert load\_failed was raised. (`alert.json#1`)

**Concluded**

- CHG-12 on invoice\_ingest: Release 3.0: rewrite build\_label. As a result, invoice\_ingest crashed on an unhandled code error. invoice\_ingest worked before the change. The failure names build\_label, which this change altered. (`changes.json#2`, `logs/all.jsonl#2`, `runs.json#4` and 1 more)
- The error and the change both name build\_label. (`changes.json#2`, `logs/all.jsonl#2`)
- invoice\_ingest worked before the change. The failure names build\_label, which this change altered. (`changes.json#2`, `runs.json#3`, `logs/all.jsonl#2`)

**Taken for granted**

- Clocks of different sources agree to within 5 minutes. A smaller gap between two sources does not prove an order.
- Origins that record no relation to each other are independent.

**Not known**

- a dependency map

## Changes that do not explain this failure

- CHG-11 on depot\_worker: Revoked role on yard\_mart: depot\_worker has no known link to invoice\_ingest.; This kind of change does not lead to this failure. (`changes.json#1`)

## Recommendation

**Roll back CHG-12 on invoice\_ingest.** (`changes.json#2`, `runs.json#3`, `logs/all.jsonl#2`)

- Basis: The earlier version is not in the evidence.

1. Review what CHG-12 changed: Release 3.0: rewrite build\_label
2. Prepare a rollback through the normal release process.
3. Rerun invoice\_ingest on the failed input only after the change is live.

You need to decide:

- Find the last version of invoice\_ingest that worked before CHG-12.

### Risk: medium

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.90).
- Diagnosis stability, low: No single origin decides the answer.
- Reversibility, medium: A rollback may carry other changes from the same release. (`changes.json#2`)
- Blast radius, medium: No dependency map was retrieved, so the reach is unknown.

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | low | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | unknown | medium | No earlier measurement of this step was retrieved. |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | unknown | unknown | No dependency map was retrieved. |
| Unintended side effects | medium | medium | A rollback may carry other changes from the same release. (`changes.json#2`) |
| Irreversibility | medium | medium | Record the present state first. The evidence does not show how to undo this step. |

### Impact

**Observed.** Measured: each statement cites its records.

- invoice\_ingest: 1 of 2 recorded run(s) failed. (`runs.json#4`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: invoice\_ingest should work as it did before CHG-12.
- If not: The same input keeps crashing the component.
- Components downstream: unknown. The evidence has no dependency map.

### Validation

Before:

- Confirm the failure is still happening: unhandled exceptions.
- Compare the failing function with the last release that worked.
- Reproduce with a masked copy of the failing input.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| runs of invoice\_ingest | 1 of 2 recorded runs failed | success | the next 2 runs succeed | a run fails | Run history was used in the diagnosis. |
| the original error | 1 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: The last working configuration is not in the evidence. Find it before you start.

Roll back if any of these happens:

- runs of invoice\_ingest: not met (the next 2 runs succeed)
- the original error: not met (0 occurrences)
- A downstream component starts to fail.

1. Record the current version or state before starting.
2. Restore that version if a condition above is met.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

- Limit of this rollback: It brings the present fault back: The same input keeps crashing the component.
- Limit of this rollback: It does not repair anything written while the change was live.
- Limit of this rollback: No dependency map was retrieved, so effects elsewhere may go unnoticed.

## Check of the plan

Result: **pass**. If any check fails, the proposed change is withdrawn, and the package cannot be approved. This is separate from the evidence check, which is about the diagnosis.

- PASS: the plan is complete. It has an action, validation criteria and a rollback, and nothing was executed.
- PASS: every cited record was retrieved. 4 cited record(s) exist.
- PASS: the proposed values come from the evidence. No value is proposed.
- PASS: criterion 'runs of invoice\_ingest'. Passes if the next 2 runs succeed. This was not so in the incident, and is so in normal operation. (`runs.json#4`)
- PASS: criterion 'the original error'. Passes if 0 occurrences. This was not so in the incident, and is so in normal operation. (`logs/all.jsonl#2`)
- PASS: the criteria can tell success from failure. At least one was violated during the incident.
- PASS: the procedure is complete. It says what to confirm first, for how long to watch, and that every measure must pass.
- PASS: the rollback restores the right state. It goes back to the state recorded just before the change.
- PASS: the rollback conditions agree with the criteria. Each is a criterion that was not met, or a new failure downstream.
- Assumed: runs of invoice\_ingest: 2 runs is a review policy, not taken from the evidence.
- Assumed: Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer: Review policy default, not taken from the evidence.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | crashed on an unhandled code error |
| mechanism seen by a second origin | 0.15 of 0.15 | 2 distinct recorded origin(s) for 2 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | CHG-12 on invoice\_ingest: Release 3.0: rewrite build\_label |
| failure would not have happened otherwise | 0.20 of 0.20 | invoice\_ingest worked before the change. The failure names build\_label, which this change altered. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 5 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 12:58:00, first sign at 13:06:00. (`changes.json#2`)
- PASS: the cause is connected to the failure. invoice\_ingest is invoice\_ingest itself. (`changes.json#2`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 5 cited record(s) are. A clock may be wrong. (`changes.json#2`, `logs/all.jsonl#2` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.90.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| depot-worker | abstains | The cause could no longer be established. |
| file:changes.json | abstains | The cause could no longer be established. |
| file:runs.json | unchanged | Same cause and grade. |

## Missing evidence

- a dependency map

## Investigation steps

Adaptive selection over a frozen evidence capture. Everything was captured before the first step. The loop chose which of it to read, and fetched nothing new from the investigated system.

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `logs/all.jsonl`. Did depot\_worker actually fail? 2 record(s), 2 showing failure; 2 now cited (logs/all.jsonl\#1, logs/all.jsonl\#2). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `changes.json`. What set off the failure in depot\_worker? 2 record(s); 2 now cited (changes.json\#1, changes.json\#2). Found what set off the failure.
4. Read `runs.json`. Would it have failed without this change? 4 record(s), 2 showing failure; 2 now cited (runs.json\#2, runs.json\#4). Supports the explanation: mechanism seen by a second origin, failure would not have happened otherwise.

Every readable source was read. Reads: 4 in this round, 4 of at most 25 for the whole case.

### How the explanations changed

- For depot\_worker: Something not in the evidence set off the failure of depot\_worker. Unresolved (step 2), then withdrawn (step 3).
- For invoice\_ingest: Something not in the evidence set off the failure of invoice\_ingest. Unresolved (step 2), then withdrawn (step 3).
- For depot\_worker: CHG-11 on depot\_worker: Revoked role on yard\_mart, and this caused it. Selected (step 3).
- For depot\_worker: CHG-12 on invoice\_ingest: Release 3.0: rewrite build\_label, and this caused it. Rejected (step 3).
- For invoice\_ingest: CHG-12 on invoice\_ingest: Release 3.0: rewrite build\_label, and this caused it. Selected (step 3).
- For invoice\_ingest: CHG-11 on depot\_worker: Revoked role on yard\_mart, and this caused it. Rejected (step 3).

### Still open

- Only one origin records the change. Did it really take effect?
- The diagnosis rests on depot-worker, file:changes.json. Does anything else agree?

### Doubts about the times

- 4 event(s) follow another so closely, by another clock, that their order is not known.

### Known limitations

- Held at MEDIUM. HIGH needs two origins that are VERIFIED\_INDEPENDENT. Two origins were recorded here, but whether they are independent is not verified, and a relation that is UNKNOWN or only declared does not count.
- The change history behind the named cause is not complete, see change\_history. A change that no record shows cannot be ruled out.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `23f19cb3d65c6c004e77ad17b4351016562ddb95426f84b82a88945798714464`
- Nothing was executed. Corroborix has no means of changing the investigated system.
