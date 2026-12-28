# Approval package: incident-07-c9c563bae5, revision 1

**Package:** PKG-FC7EB3F832B0  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** HIGH (1.00)  
**Confidence in the cause:** MEDIUM (0.80)  
**Severity:** SEV3 (the alert is marked high; runs are failing outright)  
**Failure domain:** Framework or application-code defect  
**Decision:** PENDING

REL-9.2 changed version on depot\_worker from 9.1 to 9.2. As a result, depot\_worker crashed on an unhandled code error. depot\_worker worked before the change and failed after it.

## Abnormal signals, earliest first

| First seen | Component | Signal | Kind | Observed | Normal | Limit | Lasts |
|---|---|---|---|---|---|---|---|
| 2027-03-04T13:07:00Z (first) | depot\_worker | failed runs | failed work | 1 of the last 2 | none | any | persistent |

## Causal chain

1. **Trigger.** 2027-03-04T13:00:00Z: REL-9.2 changed version on depot\_worker from 9.1 to 9.2. (`releases.json#1`)
2. **Mechanism.** 2027-03-04T13:05:00Z: depot\_worker crashed on an unhandled code error: depot\_worker: TypeError: 'NoneType' object is not subscriptable at rates.py:88 (`stderr.log#2`, `runs.json#2`)
3. **Symptom.** 2027-03-04T13:08:00Z: The alert job\_failed was raised. (`alert.json#1`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 5 min before the first failure. |
| place | PASS | The change was made to depot\_worker itself. |
| compatibility | PASS | A change to 'version' can lead to this failure. |
| counterfactual | SUPPORTED | depot\_worker worked before the change and failed after it. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | REL-9.2 changed version on depot\_worker from 9.1 to 9.2, and this caused it. | selected | depot\_worker worked before the change and failed after it. |  (`releases.json#1`, `stderr.log#2` and 1 more) |  |

## What is known

**Observed**

- REL-9.2 changed version on depot\_worker from 9.1 to 9.2. (`releases.json#1`)
- depot\_worker crashed on an unhandled code error: depot\_worker: TypeError: 'NoneType' object is not subscriptable at rates.py:88 (`stderr.log#2`, `runs.json#2`)
- The alert job\_failed was raised. (`alert.json#1`)

**Concluded**

- REL-9.2 changed version on depot\_worker from 9.1 to 9.2. As a result, depot\_worker crashed on an unhandled code error. depot\_worker worked before the change and failed after it. (`releases.json#1`, `stderr.log#2`, `runs.json#2` and 1 more)
- A change to 'version' can lead to this failure. (`releases.json#1`)
- depot\_worker worked before the change and failed after it. (`releases.json#1`, `stderr.log#1`, `stderr.log#2`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.
- Origins that record no relation to each other are independent.

**Not known**

- behaviour before the change: earlier runs, demand or limits
- a dependency map

## Recommendation

**Roll back REL-9.2 on depot\_worker to 9.1.** (`releases.json#1`, `stderr.log#1`, `stderr.log#2`)

- Setting: version on depot\_worker
- Now: 9.2
- Proposed: 9.1
- Basis: Recorded in the change.

1. Review what REL-9.2 changed: Release 9.2: refactor rates lookup
2. Prepare a rollback through the normal release process.
3. Rerun depot\_worker on the failed input only after the change is live.

### Risk: high

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.80).
- Diagnosis stability, high: Without depot-worker, a different cause would be named.
- Reversibility, low: One recorded value changes, and 9.2 can be put back. (`releases.json#1`)
- Blast radius, medium: No dependency map was retrieved, so the reach is unknown.

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | low | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | low | medium | The value was in use before REL-9.2. (`releases.json#1`) |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | unknown | unknown | No dependency map was retrieved. |
| Unintended side effects | low | medium | No later change to it was retrieved. |
| Irreversibility | low | medium | 9.2 can be put back. |

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 1 of 2 recorded run(s) failed. (`runs.json#2`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: depot\_worker should work as it did before REL-9.2.
- If not: The same input keeps crashing the component.
- Components downstream: unknown. The evidence has no dependency map.

### Validation

Before:

- Confirm version is 9.2 now.
- Confirm the failure is still happening: unhandled exceptions.
- Compare the failing function with the last release that worked.
- Reproduce with a masked copy of the failing input.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| runs of depot\_worker | 1 of 2 recorded runs failed | success | the next 2 runs succeed | a run fails | Run history was used in the diagnosis. |
| the original error | 1 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: version = 9.1. In force until REL-9.2.

Roll back if any of these happens:

- runs of depot\_worker: not met (the next 2 runs succeed)
- the original error: not met (0 occurrences)
- A downstream component starts to fail.

1. Set version on depot\_worker back to 9.2.
2. Confirm the running value is 9.2.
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
| mechanism seen by a second origin | 0.15 of 0.15 | 2 distinct recorded origin(s) for 2 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | REL-9.2 changed version on depot\_worker from 9.1 to 9.2 |
| failure would not have happened otherwise | 0.10 of 0.20 | depot\_worker worked before the change and failed after it. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 5 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 13:00:00, first sign at 13:05:00. (`releases.json#1`)
- PASS: the cause is connected to the failure. depot\_worker is depot\_worker itself. (`releases.json#1`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 5 cited record(s) are. A clock may be wrong. (`releases.json#1`, `stderr.log#2` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.80.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| depot-worker | changes | A different answer would be given: depot\_worker is failing: run\_id=2, job=depot\_worker, started\_at=2027-03-04T13:04:00Z, ended\_at=2027-03-04T13:07:00Z, status=FAILED. REL-9.2 changed version on d |
| file:releases.json | abstains | The cause could no longer be established. |
| file:runs.json | unchanged | Same cause and grade. |

## Missing evidence

- behaviour before the change: earlier runs, demand or limits
- a dependency map

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `stderr.log`. Did depot\_worker actually fail? 2 record(s), 1 showing failure; 1 now cited (stderr.log\#2). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `releases.json`. What set off the failure in depot\_worker? 1 record(s); 1 now cited (releases.json\#1). Found what set off the failure.
4. Read `runs.json`. Would it have failed without this change? 2 record(s), 1 showing failure; 1 now cited (runs.json\#2). Supports the explanation: mechanism seen by a second origin.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `8c04c2b107bba74ca98c57dacc8712ccafcbe9b8d728cc319a25d1e1a93ea328`
- Nothing was executed. Corroborix has no means of changing the investigated system.
