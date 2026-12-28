# Approval package: incident-09-0d12ef2cd3, revision 1

**Package:** PKG-3CBDA58958CC  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** MEDIUM (0.55)  
**Confidence in the cause:** MEDIUM (0.75)  
**Severity:** SEV3 (the alert is marked high)  
**Failure domain:** Framework or application-code defect  
**Decision:** PENDING

img-20270304 on depot\_worker: Rebuild image; markupsafe 2.0.1 -\> 2.1.1. As a result, depot\_worker ran with an incompatible library or framework version. depot\_worker worked before the change. The failure names markupsafe, which this change altered.

## Causal chain

1. **Trigger.** 2027-03-04T12:59:00Z: img-20270304 on depot\_worker: Rebuild image; markupsafe 2.0.1 -\> 2.1.1. (`releases.json#1`)
2. **Mechanism.** 2027-03-04T13:05:00Z: depot\_worker ran with an incompatible library or framework version: depot\_worker: Traceback (most recent call last): File "/app/main.py", line 3, in \<module\> ImportError: cannot import name 'soft\_unicode' from 'markupsafe' (`stderr.log#2`)
3. **Symptom.** 2027-03-04T13:06:00Z: The alert crashloop was raised. (`alert.json#1`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 6 min before the first failure. |
| place | PASS | The change was made to depot\_worker itself. |
| compatibility | PASS | The error and the change both name markupsafe. |
| counterfactual | PASS | depot\_worker worked before the change. The failure names markupsafe, which this change altered. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | img-20270304 on depot\_worker: Rebuild image; markupsafe 2.0.1 -\> 2.1.1, and this caused it. | selected | depot\_worker worked before the change. The failure names markupsafe, which this change altered. |  (`releases.json#1`, `stderr.log#2` and 1 more) |  |

## What is known

**Observed**

- img-20270304 on depot\_worker: Rebuild image; markupsafe 2.0.1 -\> 2.1.1. (`releases.json#1`)
- depot\_worker ran with an incompatible library or framework version: depot\_worker: Traceback (most recent call last): File "/app/main.py", line 3, in \<module\> ImportError: cannot import name 'soft\_unicode' from 'markupsafe' (`stderr.log#2`)
- The alert crashloop was raised. (`alert.json#1`)

**Concluded**

- img-20270304 on depot\_worker: Rebuild image; markupsafe 2.0.1 -\> 2.1.1. As a result, depot\_worker ran with an incompatible library or framework version. depot\_worker worked before the change. The failure names markupsafe, which this change altered. (`releases.json#1`, `stderr.log#2`, `alert.json#1`)
- The error and the change both name markupsafe. (`releases.json#1`, `stderr.log#2`)
- depot\_worker worked before the change. The failure names markupsafe, which this change altered. (`releases.json#1`, `stderr.log#1`, `stderr.log#2`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.

**Not known**

- a second origin that confirms the failure
- a dependency map

## Recommendation

**Roll back img-20270304 on depot\_worker.** (`releases.json#1`, `stderr.log#1`, `stderr.log#2`)

- Basis: The earlier version is not in the evidence.

1. Review what img-20270304 changed: Rebuild image; markupsafe 2.0.1 -\> 2.1.1
2. Prepare a rollback through the normal release process.
3. Rerun depot\_worker on the failed input only after the change is live.

You need to decide:

- Find the last version of depot\_worker that worked before img-20270304.

### Risk: medium

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.75).
- Diagnosis stability, medium: The cause cannot be established without depot-worker, file:releases.json. Check that source first.
- Reversibility, medium: A rollback may carry other changes from the same release. (`releases.json#1`)
- Blast radius, medium: No dependency map was retrieved, so the reach is unknown.

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | low | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | unknown | medium | No earlier measurement of this step was retrieved. |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | unknown | unknown | No dependency map was retrieved. |
| Unintended side effects | medium | medium | A rollback may carry other changes from the same release. (`releases.json#1`) |
| Irreversibility | medium | medium | Record the present state first. The evidence does not show how to undo this step. |

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 1 failure record(s). (`stderr.log#2`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: depot\_worker should work as it did before img-20270304.
- If not: The component cannot start or fails on the same call.
- Components downstream: unknown. The evidence has no dependency map.

### Validation

Before:

- Confirm the failure is still happening: failed starts.
- Compare installed package versions with the last working build.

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

- Limit of this rollback: It brings the present fault back: The component cannot start or fails on the same call.
- Limit of this rollback: It does not repair anything written while the change was live.
- Limit of this rollback: No dependency map was retrieved, so effects elsewhere may go unnoticed.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | ran with an incompatible library or framework version |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 1 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | img-20270304 on depot\_worker: Rebuild image; markupsafe 2.0.1 -\> 2.1.1 |
| failure would not have happened otherwise | 0.20 of 0.20 | depot\_worker worked before the change. The failure names markupsafe, which this change altered. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 4 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 12:59:00, first sign at 13:05:00. (`releases.json#1`)
- PASS: the cause is connected to the failure. depot\_worker is depot\_worker itself. (`releases.json#1`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 4 cited record(s) are. A clock may be wrong. (`releases.json#1`, `stderr.log#2` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.75.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| depot-worker | abstains | The cause could no longer be established. |
| file:releases.json | abstains | The cause could no longer be established. |

## Missing evidence

- a second origin that confirms the failure
- a dependency map

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `stderr.log`. Did depot\_worker actually fail? 2 record(s), 1 showing failure; 1 now cited (stderr.log\#2). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `releases.json`. What set off the failure in depot\_worker? 1 record(s); 1 now cited (releases.json\#1). Found what set off the failure.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `4e546f488908ab8b068bef2554b0c756bf942affd942125e202cb310d0eece27`
- Nothing was executed. Corroborix has no means of changing the investigated system.
