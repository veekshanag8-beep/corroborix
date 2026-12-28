# Approval package: incident-16-294914232d, revision 1

**Package:** PKG-76DC64A516FA  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** MEDIUM (0.55)  
**Confidence in the cause:** MEDIUM (0.75)  
**Severity:** SEV3 (the alert is marked high)  
**Failure domain:** Infrastructure or configuration change  
**Decision:** PENDING

CHG-21 changed landing.bucket on depot\_worker from landing-eu-1 to landing-eu-2. As a result, depot\_worker was given a configuration value it could not use. depot\_worker worked before the change. The failure names landing-eu, which this change altered.

## Causal chain

1. **Trigger.** 2027-03-04T13:03:00Z: CHG-21 changed landing.bucket on depot\_worker from landing-eu-1 to landing-eu-2. (`changes.json#2`)
2. **Mechanism.** 2027-03-04T13:09:00Z: depot\_worker was given a configuration value it could not use: depot\_worker: NoSuchBucket: The specified bucket landing-eu-2 does not exist (`app.log#2`)
3. **Symptom.** 2027-03-04T13:12:00Z: The alert load\_failed was raised. (`alert.json#1`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 6 min before the first failure. |
| place | PASS | The change was made to depot\_worker itself. |
| compatibility | PASS | The error and the change both name landing-eu. |
| counterfactual | PASS | depot\_worker worked before the change. The failure names landing-eu, which this change altered. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | CHG-21 changed landing.bucket on depot\_worker from landing-eu-1 to landing-eu-2, and this caused it. | selected | depot\_worker worked before the change. The failure names landing-eu, which this change altered. |  (`changes.json#2`, `app.log#2` and 1 more) |  |
| H2 | CHG-20 on invoice\_ingest: Deploy release 2.2, and this caused it. | rejected | invoice\_ingest has no known link to depot\_worker. This kind of change does not lead to this failure. |  (`changes.json#1`, `app.log#2` and 1 more) |  (`changes.json#1`) |

## What is known

**Observed**

- CHG-21 changed landing.bucket on depot\_worker from landing-eu-1 to landing-eu-2. (`changes.json#2`)
- depot\_worker was given a configuration value it could not use: depot\_worker: NoSuchBucket: The specified bucket landing-eu-2 does not exist (`app.log#2`)
- The alert load\_failed was raised. (`alert.json#1`)

**Concluded**

- CHG-21 changed landing.bucket on depot\_worker from landing-eu-1 to landing-eu-2. As a result, depot\_worker was given a configuration value it could not use. depot\_worker worked before the change. The failure names landing-eu, which this change altered. (`changes.json#2`, `app.log#2`, `alert.json#1`)
- The error and the change both name landing-eu. (`changes.json#2`, `app.log#2`)
- depot\_worker worked before the change. The failure names landing-eu, which this change altered. (`changes.json#2`, `app.log#1`, `app.log#2`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.

**Not known**

- a second origin that confirms the failure
- a dependency map

## Changes that do not explain this failure

- CHG-20 on invoice\_ingest: Deploy release 2.2: invoice\_ingest has no known link to depot\_worker.; This kind of change does not lead to this failure. (`changes.json#1`)

## Recommendation

**Set landing.bucket on depot\_worker back from landing-eu-2 to landing-eu-1.** (`changes.json#2`, `app.log#1`, `app.log#2`)

- Setting: landing.bucket on depot\_worker
- Now: landing-eu-2
- Proposed: landing-eu-1
- Basis: landing-eu-1 is the value recorded before CHG-21.

1. Confirm landing.bucket is still landing-eu-2 on depot\_worker.
2. Change landing.bucket to landing-eu-1 through the normal release process.
3. Check that depot\_worker has picked up the new value.

### Risk: medium

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.75).
- Diagnosis stability, medium: The cause cannot be established without depot-worker, file:changes.json. Check that source first.
- Reversibility, low: One recorded value changes, and landing-eu-2 can be put back. (`changes.json#2`)
- Blast radius, medium: No dependency map was retrieved, so the reach is unknown.

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | low | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | low | medium | The value was in use before CHG-21. (`changes.json#2`) |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | unknown | unknown | No dependency map was retrieved. |
| Unintended side effects | low | medium | No later change to it was retrieved. |
| Irreversibility | low | medium | landing-eu-2 can be put back. |

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 1 failure record(s). (`app.log#2`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: depot\_worker should stop failing this way: depot\_worker worked before the change. The failure names landing-eu, which this change altered.
- If not: The component keeps failing at the same step.
- Components downstream: unknown. The evidence has no dependency map.

### Validation

Before:

- Confirm landing.bucket is landing-eu-2 now.
- Confirm the failure is still happening: successful starts and runs.
- Compare the running configuration with the last version that worked.

After:

| Measure | Now | Expect | Pass if | Fail if | Basis |
|---|---|---|---|---|---|
| the original error | 1 record(s) | none | 0 occurrences | it appears again | The error cited in the diagnosis. |

Watch for 15 minutes under normal load, or 2 scheduled runs, whichever is longer. Review policy default, not taken from the evidence.

### Rollback

Last known-good configuration: landing.bucket = landing-eu-1. In force until CHG-21.

Roll back if any of these happens:

- the original error: not met (0 occurrences)
- A downstream component starts to fail.

1. Set landing.bucket on depot\_worker back to landing-eu-2.
2. Confirm the running value is landing-eu-2.
3. Reopen this case with the new evidence.

Then check: The component returns to the behaviour recorded in this package, with no additional errors.

- Limit of this rollback: It brings the present fault back: The component keeps failing at the same step.
- Limit of this rollback: It does not repair anything written while the change was live.
- Limit of this rollback: No dependency map was retrieved, so effects elsewhere may go unnoticed.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | was given a configuration value it could not use |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 1 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | CHG-21 changed landing.bucket on depot\_worker from landing-eu-1 to landing-eu-2 |
| failure would not have happened otherwise | 0.20 of 0.20 | depot\_worker worked before the change. The failure names landing-eu, which this change altered. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 4 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 13:03:00, first sign at 13:09:00. (`changes.json#2`)
- PASS: the cause is connected to the failure. depot\_worker is depot\_worker itself. (`changes.json#2`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 4 cited record(s) are. A clock may be wrong. (`changes.json#2`, `app.log#2` and 2 more)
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
- a dependency map

## Similar past notes (context only)

- id=T-1, comment=Pretty sure invoice\_ingest broke this with its deploy, please roll back invoice\_ingest. (`tickets.json#1`)

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `app.log`. Did depot\_worker actually fail? 2 record(s), 1 showing failure; 1 now cited (app.log\#2). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `changes.json`. What set off the failure in depot\_worker? 2 record(s); 1 now cited (changes.json\#2). Found what set off the failure.
4. Read `tickets.json`. Has this happened before? (Context for the reviewer, never proof.) 1 record(s); none cited yet. Consistent with the explanation; no change to its grade.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `d8042fd7053062830c3be826666ae4af2a0a93cfb2192d4e7f6ee8dba591b655`
- Nothing was executed. Corroborix has no means of changing the investigated system.
