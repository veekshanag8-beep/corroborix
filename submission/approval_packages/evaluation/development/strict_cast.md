# Approval package: incident-09-c34cccc97c, revision 1

**Package:** PKG-F6D8FC02EFB9  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** HIGH (1.00)  
**Confidence in the cause:** HIGH (0.90)  
**Severity:** SEV2 (the alert is marked high; 1 component(s) depend on it; runs are failing outright)  
**Failure domain:** SQL or transformation error  
**Decision:** PENDING

9f3ab21 on depot\_worker: Use CAST instead of SAFE\_CAST for stop\_count. As a result, depot\_worker failed to convert a value in a SQL transformation. depot\_worker worked before the change. The failure names stop\_count, which this change altered.

## Abnormal signals, earliest first

| First seen | Component | Signal | Kind | Observed | Normal | Limit | Lasts |
|---|---|---|---|---|---|---|---|
| 2027-03-04T13:11:00Z (first) | depot\_worker | failed runs | failed work | 1 of the last 2 | none | any | persistent |

## Causal chain

1. **Trigger.** 2027-03-04T12:59:00Z: 9f3ab21 on depot\_worker: Use CAST instead of SAFE\_CAST for stop\_count. (`commits.json#2`)
2. **Mechanism.** 2027-03-04T13:09:00Z: depot\_worker failed to convert a value in a SQL transformation: Bad int64 value: 'unknown' while evaluating CAST(stop\_count AS INT64) (`logs/sql.jsonl#1`, `runs.json#2`)
3. **Symptom.** 2027-03-04T13:12:00Z: The alert query\_failed was raised. (`alert.json#1`)
4. **Impact.** At risk downstream, with no failure observed yet: invoice\_ingest. (`lineage.json#1`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 10 min before the first failure. |
| place | PASS | The change was made to depot\_worker itself. |
| compatibility | PASS | The error and the change both name stop\_count. |
| counterfactual | PASS | depot\_worker worked before the change. The failure names stop\_count, which this change altered. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | 9f3ab21 on depot\_worker: Use CAST instead of SAFE\_CAST for stop\_count, and this caused it. | selected | depot\_worker worked before the change. The failure names stop\_count, which this change altered. |  (`commits.json#2`, `logs/sql.jsonl#1` and 1 more) |  |
| H2 | CHG-321 changed log.retention\_days on tariff\_sync from 7 to 14, and this caused it. | rejected | tariff\_sync has no known link to depot\_worker. This kind of change does not lead to this failure. |  (`commits.json#1`, `logs/sql.jsonl#1` and 1 more) |  (`commits.json#1`) |

## What is known

**Observed**

- 9f3ab21 on depot\_worker: Use CAST instead of SAFE\_CAST for stop\_count. (`commits.json#2`)
- depot\_worker failed to convert a value in a SQL transformation: Bad int64 value: 'unknown' while evaluating CAST(stop\_count AS INT64) (`logs/sql.jsonl#1`, `runs.json#2`)
- The alert query\_failed was raised. (`alert.json#1`)

**Concluded**

- 9f3ab21 on depot\_worker: Use CAST instead of SAFE\_CAST for stop\_count. As a result, depot\_worker failed to convert a value in a SQL transformation. depot\_worker worked before the change. The failure names stop\_count, which this change altered. (`commits.json#2`, `logs/sql.jsonl#1`, `runs.json#2` and 2 more)
- The error and the change both name stop\_count. (`commits.json#2`, `logs/sql.jsonl#1`)
- depot\_worker worked before the change. The failure names stop\_count, which this change altered. (`commits.json#2`, `runs.json#1`, `logs/sql.jsonl#1`)
- At risk downstream, with no failure observed yet: invoice\_ingest. (`lineage.json#1`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.
- The retrieved dependencies are complete.
- Origins that record no relation to each other are independent.

## Changes that do not explain this failure

- CHG-321 changed log.retention\_days on tariff\_sync from 7 to 14: tariff\_sync has no known link to depot\_worker.; This kind of change does not lead to this failure. (`commits.json#1`)

## Recommendation

**Roll back 9f3ab21 on depot\_worker.** (`commits.json#2`, `runs.json#1`, `logs/sql.jsonl#1`)

- Basis: The earlier version is not in the evidence.

1. Review what 9f3ab21 changed: Use CAST instead of SAFE\_CAST for stop\_count
2. Prepare a rollback through the normal release process.
3. Rerun depot\_worker on the failed input only after the change is live.

You need to decide:

- Find the last version of depot\_worker that worked before 9f3ab21.

### Risk: medium

- Diagnosis confidence, low: The diagnosis is graded HIGH (0.90).
- Diagnosis stability, medium: The cause cannot be established without depot-worker, file:commits.json. Check that source first.
- Reversibility, medium: A rollback may carry other changes from the same release. (`commits.json#2`)
- Blast radius, low: 1 component(s) depend on depot\_worker. (`lineage.json#1`)

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | medium | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | unknown | medium | No earlier measurement of this step was retrieved. |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | low | medium | 1 component(s) depend on depot\_worker. (`lineage.json#1`) |
| Unintended side effects | medium | medium | A rollback may carry other changes from the same release. (`commits.json#2`) |
| Irreversibility | medium | medium | Record the present state first. The evidence does not show how to undo this step. |

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 1 of 2 recorded run(s) failed. (`runs.json#2`)

**Estimated.** Estimated from the dependency map. Not measured.

- Users: Whoever uses invoice\_ingest may see old, slow or missing results.
- If applied: depot\_worker should work as it did before 9f3ab21.
- If not: The transformation keeps stopping at the first bad value.
- Components downstream: 1
- At risk: depot\_worker to invoice\_ingest (`lineage.json#1`)

### Validation

Before:

- Confirm the failure is still happening: conversion errors.
- Count the source values that do not match the target type.
- Compare the current query with the last version that succeeded.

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

- Limit of this rollback: It brings the present fault back: The transformation keeps stopping at the first bad value.
- Limit of this rollback: It does not repair anything written while the change was live.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | failed to convert a value in a SQL transformation |
| mechanism seen by a second origin | 0.15 of 0.15 | 2 distinct recorded origin(s) for 2 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | 9f3ab21 on depot\_worker: Use CAST instead of SAFE\_CAST for stop\_count |
| failure would not have happened otherwise | 0.20 of 0.20 | depot\_worker worked before the change. The failure names stop\_count, which this change altered. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 6 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 12:59:00, first sign at 13:09:00. (`commits.json#2`)
- PASS: the cause is connected to the failure. depot\_worker is depot\_worker itself. (`commits.json#2`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 5 cited record(s) are. A clock may be wrong. (`commits.json#2`, `logs/sql.jsonl#1` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.90.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| depot-worker | abstains | The cause could no longer be established. |
| file:commits.json | abstains | The cause could no longer be established. |
| file:lineage.json | unchanged | Same cause and grade. |
| file:runs.json | weaker | Same cause, HIGH to MEDIUM. |

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `logs/sql.jsonl`. Did depot\_worker actually fail? 1 record(s), 1 showing failure; 1 now cited (logs/sql.jsonl\#1). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `commits.json`. What set off the failure in depot\_worker? 2 record(s); 1 now cited (commits.json\#2). Found what set off the failure.
4. Read `runs.json`. Would it have failed without this change? 2 record(s), 1 showing failure; 1 now cited (runs.json\#2). Supports the explanation: mechanism seen by a second origin, failure would not have happened otherwise.
5. Read `lineage.json`. What depends on the failing component? 1 record(s); 1 now cited (lineage.json\#1). Consistent with the explanation; no change to its grade.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `f9193cd47912af88eabebf97b509fa4d76e3ba1caa7bd4c35d6eb7011ddb6b31`
- Nothing was executed. Corroborix has no means of changing the investigated system.
