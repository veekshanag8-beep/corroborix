# Approval package: incident-11-2196bd12a4, revision 1

**Package:** PKG-998586575D2C  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** MEDIUM (0.55)  
**Confidence in the cause:** MEDIUM (0.75)  
**Severity:** SEV3 (the alert is marked high)  
**Failure domain:** SQL or transformation error  
**Decision:** PENDING

CHG-90 on invoice\_ingest: Drop table stg\_lane\_costs. As a result, depot\_worker ran a SQL statement the engine rejected. depot\_worker worked before the change. The failure names stg\_lane\_costs, which this change altered.

## Causal chain

1. **Trigger.** 2027-03-04T13:10:00Z: CHG-90 on invoice\_ingest: Drop table stg\_lane\_costs. (`changes.json#1`)
2. **Mechanism.** 2027-03-04T13:16:00Z: depot\_worker ran a SQL statement the engine rejected: depot\_worker: relation "stg\_lane\_costs" does not exist (`sql.log#2`)
3. **Symptom.** 2027-03-04T13:17:00Z: The alert refresh\_failed was raised. (`alert.json#1`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 6 min before the first failure. |
| place | PASS | invoice\_ingest feeds depot\_worker. |
| compatibility | PASS | The error and the change both name stg\_lane\_costs. |
| counterfactual | PASS | depot\_worker worked before the change. The failure names stg\_lane\_costs, which this change altered. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | CHG-90 on invoice\_ingest: Drop table stg\_lane\_costs, and this caused it. | selected | depot\_worker worked before the change. The failure names stg\_lane\_costs, which this change altered. |  (`changes.json#1`, `sql.log#2` and 2 more) |  |

## What is known

**Observed**

- CHG-90 on invoice\_ingest: Drop table stg\_lane\_costs. (`changes.json#1`)
- depot\_worker ran a SQL statement the engine rejected: depot\_worker: relation "stg\_lane\_costs" does not exist (`sql.log#2`)
- The alert refresh\_failed was raised. (`alert.json#1`)

**Concluded**

- CHG-90 on invoice\_ingest: Drop table stg\_lane\_costs. As a result, depot\_worker ran a SQL statement the engine rejected. depot\_worker worked before the change. The failure names stg\_lane\_costs, which this change altered. (`changes.json#1`, `sql.log#2`, `alert.json#1`)
- The error and the change both name stg\_lane\_costs. (`changes.json#1`, `sql.log#2`)
- depot\_worker worked before the change. The failure names stg\_lane\_costs, which this change altered. (`changes.json#1`, `sql.log#1`, `sql.log#2`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.
- The retrieved dependencies are complete.

**Not known**

- a second origin that confirms the failure

## Recommendation

**Roll back CHG-90 on invoice\_ingest.** (`changes.json#1`, `sql.log#1`, `sql.log#2`)

- Basis: The earlier version is not in the evidence.

1. Review what CHG-90 changed: Drop table stg\_lane\_costs
2. Prepare a rollback through the normal release process.
3. Rerun depot\_worker on the failed input only after the change is live.

You need to decide:

- Find the last version of invoice\_ingest that worked before CHG-90.

### Risk: medium

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.75).
- Diagnosis stability, medium: The cause cannot be established without depot-worker, file:changes.json. Check that source first.
- Reversibility, medium: A rollback may carry other changes from the same release. (`changes.json#1`)
- Blast radius, low: 0 component(s) depend on depot\_worker.

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | low | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | unknown | medium | No earlier measurement of this step was retrieved. |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | low | low | 0 component(s) depend on depot\_worker. (`dependencies.json#1`) |
| Unintended side effects | medium | medium | A rollback may carry other changes from the same release. (`changes.json#1`) |
| Irreversibility | medium | medium | Record the present state first. The evidence does not show how to undo this step. |

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 1 failure record(s). (`sql.log#2`)

**Estimated.** Estimated from the dependency map. Not measured.

- Users: The evidence does not say who uses this.
- If applied: depot\_worker should work as it did before CHG-90.
- If not: The output table is not refreshed.
- Components downstream: 0

### Validation

Before:

- Confirm the failure is still happening: failed queries.
- Validate the query with a dry run.
- Compare it with the last version that succeeded.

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

- Limit of this rollback: It brings the present fault back: The output table is not refreshed.
- Limit of this rollback: It does not repair anything written while the change was live.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | ran a SQL statement the engine rejected |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 1 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | CHG-90 on invoice\_ingest: Drop table stg\_lane\_costs |
| failure would not have happened otherwise | 0.20 of 0.20 | depot\_worker worked before the change. The failure names stg\_lane\_costs, which this change altered. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 5 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 13:10:00, first sign at 13:16:00. (`changes.json#1`)
- PASS: the cause is connected to the failure. invoice\_ingest feeds depot\_worker. (`dependencies.json#1`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 4 cited record(s) are. A clock may be wrong. (`changes.json#1`, `sql.log#2` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.75.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| depot-worker | abstains | The cause could no longer be established. |
| file:changes.json | abstains | The cause could no longer be established. |

## Missing evidence

- a second origin that confirms the failure

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `sql.log`. Did depot\_worker actually fail? 2 record(s), 1 showing failure; 1 now cited (sql.log\#2). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `changes.json`. What set off the failure in depot\_worker? 1 record(s); none cited yet. Ruled out 1 other change(s).
4. Read `dependencies.json`. What does depot\_worker depend on? 1 record(s); none cited yet. Found what set off the failure.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `d60a8cb82b7abe0a8fc72f60fa8e1d7d78d1f899d22ed1baa40bfe4d8c3f42ce`
- Nothing was executed. Corroborix has no means of changing the investigated system.
