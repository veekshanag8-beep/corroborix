# Approval package: incident-10-376e78a1c1, revision 1

**Package:** PKG-9652AA6275FB  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** HIGH (1.00)  
**Confidence in the cause:** MEDIUM (0.65)  
**Severity:** SEV3 (the alert is marked high)  
**Failure domain:** Infrastructure or configuration change  
**Decision:** PENDING

CHG-1 changed db.connection\_limit on depot\_worker from 40 to 5. As a result, depot\_worker ran out of database connections. db.connection\_limit fell from 40 to 5, but nothing retrieved shows how much was needed. depot\_worker worked before the change and failed after it. Separate problems were also found: invoice\_ingest (framework or application-code defect).

# Incident 1: depot\_worker

## Causal chain

1. **Trigger.** 2027-03-04T13:14:00Z: CHG-1 changed db.connection\_limit on depot\_worker from 40 to 5. (`changes.json#1`)
2. **Mechanism.** 2027-03-04T13:18:00Z: depot\_worker ran out of database connections: depot\_worker: too many connections for role loader (limit 5) (`all.log#3`)
3. **Symptom.** 2027-03-04T13:20:00Z: The alert job\_failed was raised. (`alert.json#1`)
4. **Symptom.** 2027-03-04T13:23:00Z: The alert job\_failed was raised. (`alert.json#2`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 4 min before the first failure. |
| place | PASS | The change was made to depot\_worker itself. |
| compatibility | PASS | A change to 'connection' can lead to this failure. |
| counterfactual | SUPPORTED | db.connection\_limit fell from 40 to 5, but nothing retrieved shows how much was needed. depot\_worker worked before the change and failed after it. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | CHG-1 changed db.connection\_limit on depot\_worker from 40 to 5, and this caused it. | selected | db.connection\_limit fell from 40 to 5, but nothing retrieved shows how much was needed. depot\_worker worked before the change and failed after it. |  (`changes.json#1`, `all.log#3` and 1 more) |  |
| H2 | CHG-2 changed version on invoice\_ingest from 2.9 to 3.0, and this caused it. | rejected | invoice\_ingest has no known link to depot\_worker. This kind of change does not lead to this failure. |  (`changes.json#2`, `all.log#3` and 1 more) |  (`changes.json#2`) |
| H3 | depot\_worker received more work than usual. | unresolved | No measure of incoming work was retrieved. Missing: Request or input volume of depot\_worker. |  |  |

## What is known

**Observed**

- CHG-1 changed db.connection\_limit on depot\_worker from 40 to 5. (`changes.json#1`)
- depot\_worker ran out of database connections: depot\_worker: too many connections for role loader (limit 5) (`all.log#3`)
- The alert job\_failed was raised. (`alert.json#1`)
- The alert job\_failed was raised. (`alert.json#2`)

**Concluded**

- CHG-1 changed db.connection\_limit on depot\_worker from 40 to 5. As a result, depot\_worker ran out of database connections. db.connection\_limit fell from 40 to 5, but nothing retrieved shows how much was needed. depot\_worker worked before the change and failed after it. (`changes.json#1`, `all.log#3`, `alert.json#1` and 1 more)
- A change to 'connection' can lead to this failure. (`changes.json#1`)
- db.connection\_limit fell from 40 to 5, but nothing retrieved shows how much was needed. depot\_worker worked before the change and failed after it. (`changes.json#1`, `all.log#1`, `all.log#3`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.

**Not known**

- Request or input volume of depot\_worker
- behaviour before the change: earlier runs, demand or limits
- a second origin that confirms the failure
- a dependency map

## Changes that do not explain this failure

- CHG-2 changed version on invoice\_ingest from 2.9 to 3.0: invoice\_ingest has no known link to depot\_worker.; This kind of change does not lead to this failure. (`changes.json#2`)

## Recommendation

**Set db.connection\_limit on depot\_worker back from 5 to 40.** (`changes.json#1`, `all.log#1`, `all.log#3`)

- Setting: db.connection\_limit on depot\_worker
- Now: 5
- Proposed: 40
- Basis: 40 is the value recorded before CHG-1.

1. Confirm db.connection\_limit is still 5 on depot\_worker.
2. Change db.connection\_limit to 40 through the normal release process.
3. Check that depot\_worker has picked up the new value.

### Risk: high

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.65).
- Diagnosis stability, high: Without depot-worker, a different cause would be named.
- Reversibility, low: One recorded value changes, and 5 can be put back. (`changes.json#1`)
- Blast radius, medium: No dependency map was retrieved, so the reach is unknown.
- Shared limit, medium: The database's own connection limit is not in the evidence. Check it before raising the pool.

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | low | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | medium | medium | The database's own connection limit is not in the evidence. Check it before raising the pool. |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | unknown | unknown | No dependency map was retrieved. |
| Unintended side effects | low | medium | No later change to it was retrieved. |
| Irreversibility | low | medium | 5 can be put back. |

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 1 failure record(s). (`all.log#3`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: depot\_worker should stop failing this way: db.connection\_limit fell from 40 to 5, but nothing retrieved shows how much was needed. depot\_worker worked before the change and failed after it.
- If not: Requests keep queueing for a connection and time out.
- Components downstream: unknown. The evidence has no dependency map.

### Validation

Before:

- Confirm db.connection\_limit is 5 now.
- Confirm the failure is still happening: connection pool utilisation.
- Compare connections in use with the configured limit, per instance.
- List configuration changes to pool size, instance count and database limits.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| the original error | 1 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: db.connection\_limit = 40. In force until CHG-1.

Roll back if any of these happens:

- the original error: not met (0 occurrences)
- A downstream component starts to fail.

1. Set db.connection\_limit on depot\_worker back to 5.
2. Confirm the running value is 5.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

- Limit of this rollback: It brings the present fault back: Requests keep queueing for a connection and time out.
- Limit of this rollback: It does not repair anything written while the change was live.
- Limit of this rollback: No dependency map was retrieved, so effects elsewhere may go unnoticed.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | ran out of database connections |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 1 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | CHG-1 changed db.connection\_limit on depot\_worker from 40 to 5 |
| failure would not have happened otherwise | 0.10 of 0.20 | db.connection\_limit fell from 40 to 5, but nothing retrieved shows how much was needed. depot\_worker worked before the change and failed after it. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 5 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 13:14:00, first sign at 13:18:00. (`changes.json#1`)
- PASS: the cause is connected to the failure. depot\_worker is depot\_worker itself. (`changes.json#1`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 5 cited record(s) are. A clock may be wrong. (`changes.json#1`, `all.log#3` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.65.

# Incident 2: invoice\_ingest

## Causal chain

1. **Trigger.** 2027-03-04T13:17:00Z: CHG-2 changed version on invoice\_ingest from 2.9 to 3.0. (`changes.json#2`)
2. **Mechanism.** 2027-03-04T13:21:00Z: invoice\_ingest crashed on an unhandled code error: invoice\_ingest: ZeroDivisionError: division by zero in fuel\_surcharge() (`all.log#4`)
3. **Symptom.** 2027-03-04T13:20:00Z: The alert job\_failed was raised. (`alert.json#1`)
4. **Symptom.** 2027-03-04T13:23:00Z: The alert job\_failed was raised. (`alert.json#2`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 4 min before the first failure. |
| place | PASS | The change was made to invoice\_ingest itself. |
| compatibility | PASS | A change to 'version' can lead to this failure. |
| counterfactual | SUPPORTED | invoice\_ingest worked before the change and failed after it. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | CHG-2 changed version on invoice\_ingest from 2.9 to 3.0, and this caused it. | selected | invoice\_ingest worked before the change and failed after it. |  (`changes.json#2`, `all.log#4` and 1 more) |  |
| H2 | CHG-1 changed db.connection\_limit on depot\_worker from 40 to 5, and this caused it. | rejected | depot\_worker has no known link to invoice\_ingest. This kind of change does not lead to this failure. |  (`changes.json#1`, `all.log#4` and 1 more) |  (`changes.json#1`) |
| H3 | invoice\_ingest ran a SQL statement the engine rejected. | less likely | The evidence matches the selected explanation better. |  (`all.log#4`) |  |

## What is known

**Observed**

- CHG-2 changed version on invoice\_ingest from 2.9 to 3.0. (`changes.json#2`)
- invoice\_ingest crashed on an unhandled code error: invoice\_ingest: ZeroDivisionError: division by zero in fuel\_surcharge() (`all.log#4`)
- The alert job\_failed was raised. (`alert.json#1`)
- The alert job\_failed was raised. (`alert.json#2`)

**Concluded**

- CHG-2 changed version on invoice\_ingest from 2.9 to 3.0. As a result, invoice\_ingest crashed on an unhandled code error. invoice\_ingest worked before the change and failed after it. (`changes.json#2`, `all.log#4`, `alert.json#1` and 1 more)
- A change to 'version' can lead to this failure. (`changes.json#2`)
- invoice\_ingest worked before the change and failed after it. (`changes.json#2`, `all.log#2`, `all.log#4`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.

**Not known**

- behaviour before the change: earlier runs, demand or limits
- a second origin that confirms the failure
- a dependency map

## Changes that do not explain this failure

- CHG-1 changed db.connection\_limit on depot\_worker from 40 to 5: depot\_worker has no known link to invoice\_ingest.; This kind of change does not lead to this failure. (`changes.json#1`)

## Recommendation

**Roll back CHG-2 on invoice\_ingest to 2.9.** (`changes.json#2`, `all.log#2`, `all.log#4`)

- Setting: version on invoice\_ingest
- Now: 3.0
- Proposed: 2.9
- Basis: Recorded in the change.

1. Review what CHG-2 changed: Release 3.0
2. Prepare a rollback through the normal release process.
3. Rerun invoice\_ingest on the failed input only after the change is live.

### Risk: medium

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.65).
- Diagnosis stability, low: No single origin decides the answer.
- Reversibility, low: One recorded value changes, and 3.0 can be put back. (`changes.json#2`)
- Blast radius, medium: No dependency map was retrieved, so the reach is unknown.

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | low | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | low | medium | The value was in use before CHG-2. (`changes.json#2`) |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | unknown | unknown | No dependency map was retrieved. |
| Unintended side effects | low | medium | No later change to it was retrieved. |
| Irreversibility | low | medium | 3.0 can be put back. |

### Impact

**Observed.** Measured: each statement cites its records.

- invoice\_ingest: 1 failure record(s). (`all.log#4`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: invoice\_ingest should work as it did before CHG-2.
- If not: The same input keeps crashing the component.
- Components downstream: unknown. The evidence has no dependency map.

### Validation

Before:

- Confirm version is 3.0 now.
- Confirm the failure is still happening: unhandled exceptions.
- Compare the failing function with the last release that worked.
- Reproduce with a masked copy of the failing input.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| the original error | 1 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: version = 2.9. In force until CHG-2.

Roll back if any of these happens:

- the original error: not met (0 occurrences)
- A downstream component starts to fail.

1. Set version on invoice\_ingest back to 3.0.
2. Confirm the running value is 3.0.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

- Limit of this rollback: It brings the present fault back: The same input keeps crashing the component.
- Limit of this rollback: It does not repair anything written while the change was live.
- Limit of this rollback: No dependency map was retrieved, so effects elsewhere may go unnoticed.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | crashed on an unhandled code error |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 1 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | CHG-2 changed version on invoice\_ingest from 2.9 to 3.0 |
| failure would not have happened otherwise | 0.10 of 0.20 | invoice\_ingest worked before the change and failed after it. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 5 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 13:17:00, first sign at 13:21:00. (`changes.json#2`)
- PASS: the cause is connected to the failure. invoice\_ingest is invoice\_ingest itself. (`changes.json#2`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 5 cited record(s) are. A clock may be wrong. (`changes.json#2`, `all.log#4` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.65.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| depot-worker | changes | A different answer would be given: CHG-2 changed version on invoice\_ingest from 2.9 to 3.0. As a result, invoice\_ingest crashed on an unhandled code error. invoice\_ingest worked before the change |
| file:changes.json | abstains | The cause could no longer be established. |

## Missing evidence

- behaviour before the change: earlier runs, demand or limits
- a second origin that confirms the failure
- a dependency map

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 2 record(s); none cited yet. No change to the verdict.
2. Read `all.log`. Did depot\_worker actually fail? 4 record(s), 2 showing failure; 2 now cited (all.log\#3, all.log\#4). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `changes.json`. What set off the failure in depot\_worker? 2 record(s); 2 now cited (changes.json\#1, changes.json\#2). Found what set off the failure.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `2b569e2dbe411e2d02a591ee90f46e735c8e9ee9dee86a04c3321720baf74b47`
- Nothing was executed. Corroborix has no means of changing the investigated system.
