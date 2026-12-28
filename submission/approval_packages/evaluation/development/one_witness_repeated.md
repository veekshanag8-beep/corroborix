# Approval package: incident-26-b5f0156759, revision 1

**Package:** PKG-E8E5845BF9B9  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** MEDIUM (0.75)  
**Confidence in the cause:** MEDIUM (0.85)  
**Severity:** SEV3 (the alert is marked high)  
**Failure domain:** Framework or application-code defect  
**Decision:** PENDING

rel-8 on depot\_worker: Rewrite merge\_stop\_times. As a result, depot\_worker crashed on an unhandled code error. depot\_worker worked before the change. The failure names merge\_stop\_times, which this change altered.

## Causal chain

1. **Trigger.** 2027-03-04T12:59:00Z: rel-8 on depot\_worker: Rewrite merge\_stop\_times. (`deployments.json#2`, `commits.json#1`)
2. **Mechanism.** 2027-03-04T13:07:00Z: depot\_worker crashed on an unhandled code error: TypeError: bad operand in merge\_stop\_times (`logs/app.jsonl#2`, `logs/app.jsonl#3`, `logs/app.jsonl#4`, `logs/app.jsonl#5`, `logs/app.jsonl#6` and 1 more)
3. **Symptom.** 2027-03-04T13:12:00Z: The alert job\_failed was raised. (`alert.json#1`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 8 min before the first failure. |
| place | PASS | The change was made to depot\_worker itself. |
| compatibility | PASS | The error and the change both name merge\_stop\_times. |
| counterfactual | PASS | depot\_worker worked before the change. The failure names merge\_stop\_times, which this change altered. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | rel-8 on depot\_worker: Rewrite merge\_stop\_times, and this caused it. | selected | depot\_worker worked before the change. The failure names merge\_stop\_times, which this change altered. |  (`deployments.json#2`, `logs/app.jsonl#2` and 1 more) |  |
| H2 | CHG-321 changed log.retention\_days on tariff\_sync from 7 to 14, and this caused it. | rejected | tariff\_sync has no known link to depot\_worker. This kind of change does not lead to this failure. |  (`deployments.json#1`, `logs/app.jsonl#2` and 1 more) |  (`deployments.json#1`) |

## What is known

**Observed**

- rel-8 on depot\_worker: Rewrite merge\_stop\_times. (`deployments.json#2`, `commits.json#1`)
- depot\_worker crashed on an unhandled code error: TypeError: bad operand in merge\_stop\_times (`logs/app.jsonl#2`, `logs/app.jsonl#3`, `logs/app.jsonl#4` and 3 more)
- The alert job\_failed was raised. (`alert.json#1`)

**Concluded**

- rel-8 on depot\_worker: Rewrite merge\_stop\_times. As a result, depot\_worker crashed on an unhandled code error. depot\_worker worked before the change. The failure names merge\_stop\_times, which this change altered. (`deployments.json#2`, `commits.json#1`, `logs/app.jsonl#2` and 3 more)
- The error and the change both name merge\_stop\_times. (`deployments.json#2`, `logs/app.jsonl#2`)
- depot\_worker worked before the change. The failure names merge\_stop\_times, which this change altered. (`deployments.json#2`, `logs/app.jsonl#1`, `logs/app.jsonl#2`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.

**Not known**

- a second origin that confirms the failure
- a dependency map

## Changes that do not explain this failure

- CHG-321 changed log.retention\_days on tariff\_sync from 7 to 14: tariff\_sync has no known link to depot\_worker.; This kind of change does not lead to this failure. (`deployments.json#1`)

## Recommendation

**Roll back rel-8 on depot\_worker.** (`deployments.json#2`, `logs/app.jsonl#1`, `logs/app.jsonl#2`, `commits.json#1`)

- Basis: The earlier version is not in the evidence.

1. Review what rel-8 changed: Rewrite merge\_stop\_times
2. Prepare a rollback through the normal release process.
3. Rerun depot\_worker on the failed input only after the change is live.

You need to decide:

- Find the last version of depot\_worker that worked before rel-8.

### Risk: high

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.85).
- Diagnosis stability, high: Without file:deployments.json, a different cause would be named.
- Reversibility, medium: A rollback may carry other changes from the same release. (`deployments.json#2`)
- Blast radius, medium: No dependency map was retrieved, so the reach is unknown.

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | low | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | unknown | medium | No earlier measurement of this step was retrieved. |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | unknown | unknown | No dependency map was retrieved. |
| Unintended side effects | medium | medium | A rollback may carry other changes from the same release. (`deployments.json#2`) |
| Irreversibility | medium | medium | Record the present state first. The evidence does not show how to undo this step. |

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 25 failure record(s). (`logs/app.jsonl#2`, `logs/app.jsonl#3`, `logs/app.jsonl#4`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: depot\_worker should work as it did before rel-8.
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
| the original error | 25 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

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

- Limit of this rollback: It brings the present fault back: The same input keeps crashing the component.
- Limit of this rollback: It does not repair anything written while the change was live.
- Limit of this rollback: No dependency map was retrieved, so effects elsewhere may go unnoticed.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 25 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | crashed on an unhandled code error |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 25 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | rel-8 on depot\_worker: Rewrite merge\_stop\_times |
| failure would not have happened otherwise | 0.20 of 0.20 | depot\_worker worked before the change. The failure names merge\_stop\_times, which this change altered. |
| trigger seen by a second origin | 0.10 of 0.10 | 2 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 10 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 12:59:00, first sign at 13:07:00. (`deployments.json#2`)
- PASS: the cause is connected to the failure. depot\_worker is depot\_worker itself. (`deployments.json#2`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 10 cited record(s) are. A clock may be wrong. (`deployments.json#2`, `commits.json#1` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.85.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| depot-worker | abstains | The cause could no longer be established. |
| file:commits.json | unchanged | Same cause and grade. |
| file:deployments.json | changes | A different answer would be given: 77aa01c on depot\_worker: Rewrite merge\_stop\_times. As a result, depot\_worker crashed on an unhandled code error. depot\_worker worked before the change. The fail |

## Missing evidence

- a second origin that confirms the failure
- a dependency map

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `logs/app.jsonl`. Did depot\_worker actually fail? 26 record(s), 25 showing failure; 6 now cited (logs/app.jsonl\#2, logs/app.jsonl\#3, logs/app.jsonl\#4). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `commits.json`. What set off the failure in depot\_worker? 1 record(s); 1 now cited (commits.json\#1). Found what set off the failure.
4. Read `deployments.json`. Could an unread source hold a rival cause or contradict this? 2 record(s); 1 now cited (deployments.json\#2). The leading explanation changed.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `c74d0d7f7dd2b440f1be98f75723d6cedb5ccd1373aaa198d7353fbb335ca1eb`
- Nothing was executed. Corroborix has no means of changing the investigated system.
