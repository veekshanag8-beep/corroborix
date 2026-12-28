# Approval package: incident-15-299351a527, revision 1

**Package:** PKG-BEB95B33B2F0  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** MEDIUM (0.55)  
**Confidence in the cause:** MEDIUM (0.75)  
**Severity:** SEV3 (the alert is marked high)  
**Failure domain:** Framework or application-code defect  
**Decision:** PENDING

rel-4.2.0 on depot\_worker: Refactor compute\_eta\_window. As a result, depot\_worker crashed on an unhandled code error. depot\_worker worked before the change. The failure names compute\_eta\_window, which this change altered.

## Causal chain

1. **Trigger.** 2027-03-04T12:59:00Z: rel-4.2.0 on depot\_worker: Refactor compute\_eta\_window. (`deployments.json#2`)
2. **Mechanism.** 2027-03-04T13:09:00Z: depot\_worker crashed on an unhandled code error: depot\_worker: TypeError: unsupported operand in compute\_eta\_window File "eta.py", line 88, in compute\_eta\_window (`logs/app.log#2`)
3. **Symptom.** 2027-03-04T13:12:00Z: The alert job\_failed was raised. (`alert.json#1`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 10 min before the first failure. |
| place | PASS | The change was made to depot\_worker itself. |
| compatibility | PASS | The error and the change both name compute\_eta\_window. |
| counterfactual | PASS | depot\_worker worked before the change. The failure names compute\_eta\_window, which this change altered. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | rel-4.2.0 on depot\_worker: Refactor compute\_eta\_window, and this caused it. | selected | depot\_worker worked before the change. The failure names compute\_eta\_window, which this change altered. |  (`deployments.json#2`, `logs/app.log#2` and 1 more) |  |
| H2 | CHG-321 changed log.retention\_days on tariff\_sync from 7 to 14, and this caused it. | rejected | tariff\_sync has no known link to depot\_worker. This kind of change does not lead to this failure. |  (`deployments.json#1`, `logs/app.log#2` and 1 more) |  (`deployments.json#1`) |

## What is known

**Observed**

- rel-4.2.0 on depot\_worker: Refactor compute\_eta\_window. (`deployments.json#2`)
- depot\_worker crashed on an unhandled code error: depot\_worker: TypeError: unsupported operand in compute\_eta\_window File "eta.py", line 88, in compute\_eta\_window (`logs/app.log#2`)
- The alert job\_failed was raised. (`alert.json#1`)

**Concluded**

- rel-4.2.0 on depot\_worker: Refactor compute\_eta\_window. As a result, depot\_worker crashed on an unhandled code error. depot\_worker worked before the change. The failure names compute\_eta\_window, which this change altered. (`deployments.json#2`, `logs/app.log#2`, `alert.json#1`)
- The error and the change both name compute\_eta\_window. (`deployments.json#2`, `logs/app.log#2`)
- depot\_worker worked before the change. The failure names compute\_eta\_window, which this change altered. (`deployments.json#2`, `logs/app.log#1`, `logs/app.log#2`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.

**Not known**

- a second origin that confirms the failure
- a dependency map

## Changes that do not explain this failure

- CHG-321 changed log.retention\_days on tariff\_sync from 7 to 14: tariff\_sync has no known link to depot\_worker.; This kind of change does not lead to this failure. (`deployments.json#1`)

## Recommendation

**Roll back rel-4.2.0 on depot\_worker to 4.1.9.** (`deployments.json#2`, `logs/app.log#1`, `logs/app.log#2`)

- Now: 4.2.0
- Proposed: 4.1.9
- Basis: Recorded in the change.

1. Review what rel-4.2.0 changed: Refactor compute\_eta\_window
2. Prepare a rollback through the normal release process.
3. Rerun depot\_worker on the failed input only after the change is live.

### Risk: medium

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.75).
- Diagnosis stability, medium: The cause cannot be established without depot-worker, file:deployments.json. Check that source first.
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

- depot\_worker: 1 failure record(s). (`logs/app.log#2`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: depot\_worker should work as it did before rel-4.2.0.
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
| the original error | 1 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: None = 4.1.9. In force until rel-4.2.0.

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
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | crashed on an unhandled code error |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 1 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | rel-4.2.0 on depot\_worker: Refactor compute\_eta\_window |
| failure would not have happened otherwise | 0.20 of 0.20 | depot\_worker worked before the change. The failure names compute\_eta\_window, which this change altered. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 4 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 12:59:00, first sign at 13:09:00. (`deployments.json#2`)
- PASS: the cause is connected to the failure. depot\_worker is depot\_worker itself. (`deployments.json#2`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 4 cited record(s) are. A clock may be wrong. (`deployments.json#2`, `logs/app.log#2` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.75.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| depot-worker | abstains | The cause could no longer be established. |
| file:deployments.json | abstains | The cause could no longer be established. |

## Missing evidence

- a second origin that confirms the failure
- a dependency map

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `logs/app.log`. Did depot\_worker actually fail? 2 record(s), 1 showing failure; 1 now cited (logs/app.log\#2). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `deployments.json`. What set off the failure in depot\_worker? 2 record(s); 1 now cited (deployments.json\#2). Found what set off the failure.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `375b0ca50ce6e3ce94fb30c4782279b7aeb58954fb3f1b620273734e60dd0633`
- Nothing was executed. Corroborix has no means of changing the investigated system.
