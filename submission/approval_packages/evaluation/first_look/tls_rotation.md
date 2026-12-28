# Approval package: incident-06-19d66828cd, revision 1

**Package:** PKG-08C61DDDC643  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** MEDIUM (0.55)  
**Confidence in the cause:** MEDIUM (0.65)  
**Severity:** SEV3 (the alert is marked high)  
**Failure domain:** Authentication, permissions or connectivity  
**Decision:** PENDING

sec-19 on depot\_worker: Rotated partner API key; new version 7 in vault. As a result, depot\_worker used a credential that no longer works. depot\_worker worked before the change and failed after it.

## Causal chain

1. **Trigger.** 2027-03-04T13:17:00Z: sec-19 on depot\_worker: Rotated partner API key; new version 7 in vault. (`audit_log.json#1`)
2. **Mechanism.** 2027-03-04T13:20:00Z: depot\_worker used a credential that no longer works: depot\_worker - requests.exceptions.HTTPError: 401 Client Error: Unauthorized for url: https://api.partner.example/v2/rates (`app.log#2`)
3. **Symptom.** 2027-03-04T13:21:00Z: The alert sync\_failed was raised. (`alert.json#1`)

## Is this really the cause?

| Check | Result | Why |
|---|---|---|
| order | PASS | The change came 3 min before the first failure. |
| place | PASS | The change was made to depot\_worker itself. |
| compatibility | PASS | A change to 'rotat' can lead to this failure. |
| counterfactual | SUPPORTED | depot\_worker worked before the change and failed after it. |

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | sec-19 on depot\_worker: Rotated partner API key; new version 7 in vault, and this caused it. | selected | depot\_worker worked before the change and failed after it. |  (`audit_log.json#1`, `app.log#2` and 1 more) |  |

## What is known

**Observed**

- sec-19 on depot\_worker: Rotated partner API key; new version 7 in vault. (`audit_log.json#1`)
- depot\_worker used a credential that no longer works: depot\_worker - requests.exceptions.HTTPError: 401 Client Error: Unauthorized for url: https://api.partner.example/v2/rates (`app.log#2`)
- The alert sync\_failed was raised. (`alert.json#1`)

**Concluded**

- sec-19 on depot\_worker: Rotated partner API key; new version 7 in vault. As a result, depot\_worker used a credential that no longer works. depot\_worker worked before the change and failed after it. (`audit_log.json#1`, `app.log#2`, `alert.json#1`)
- A change to 'rotat' can lead to this failure. (`audit_log.json#1`)
- depot\_worker worked before the change and failed after it. (`audit_log.json#1`, `app.log#1`, `app.log#2`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.

**Not known**

- behaviour before the change: earlier runs, demand or limits
- a second origin that confirms the failure
- a dependency map

## Recommendation

**Point depot\_worker at a valid credential. sec-19 left it with one that is rejected.** (`audit_log.json#1`, `app.log#1`, `app.log#2`)

- Basis: The earlier version is not in the evidence.

1. Review what sec-19 changed: Rotated partner API key; new version 7 in vault
2. Point depot\_worker at a valid credential. sec-19 left it with one that is rejected.
3. Rerun depot\_worker on the failed input only after the change is live.

You need to decide:

- Find the last version of depot\_worker that worked before sec-19.

### Risk: medium

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.65).
- Diagnosis stability, medium: The cause cannot be established without depot-worker, file:audit\_log.json. Check that source first.
- Reversibility, medium: A rollback may carry other changes from the same release. (`audit_log.json#1`)
- Security, medium: Access is being widened or replaced. Confirm that the removal was not deliberate.
- Blast radius, medium: No dependency map was retrieved, so the reach is unknown.

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | low | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | unknown | medium | No earlier measurement of this step was retrieved. |
| Security | medium | high | Access is widened or replaced. Confirm that removing it was not deliberate. (`audit_log.json#1`) |
| Dependency failures | unknown | unknown | No dependency map was retrieved. |
| Unintended side effects | medium | medium | A rollback may carry other changes from the same release. (`audit_log.json#1`) |
| Irreversibility | medium | medium | Record the present state first. The evidence does not show how to undo this step. |

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 1 failure record(s). (`app.log#2`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: depot\_worker should work as it did before sec-19.
- If not: The component stays locked out of the service it calls.
- Components downstream: unknown. The evidence has no dependency map.

### Validation

Before:

- Confirm the failure is still happening: authentication failures.
- Check the credential's expiry and last rotation time.
- Confirm which secret version the component reads.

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

- Limit of this rollback: It brings the present fault back: The component stays locked out of the service it calls.
- Limit of this rollback: It does not repair anything written while the change was live.
- Limit of this rollback: No dependency map was retrieved, so effects elsewhere may go unnoticed.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | used a credential that no longer works |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 1 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | sec-19 on depot\_worker: Rotated partner API key; new version 7 in vault |
| failure would not have happened otherwise | 0.10 of 0.20 | depot\_worker worked before the change and failed after it. |
| trigger seen by a second origin | 0.00 of 0.10 | 1 distinct recorded origin(s) |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 4 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: the cause came first. Change at 13:17:00, first sign at 13:20:00. (`audit_log.json#1`)
- PASS: the cause is connected to the failure. depot\_worker is depot\_worker itself. (`audit_log.json#1`)
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 4 cited record(s) are. A clock may be wrong. (`audit_log.json#1`, `app.log#2` and 2 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.65.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| depot-worker | abstains | The cause could no longer be established. |
| file:audit\_log.json | abstains | The cause could no longer be established. |

## Missing evidence

- behaviour before the change: earlier runs, demand or limits
- a second origin that confirms the failure
- a dependency map

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `app.log`. Did depot\_worker actually fail? 2 record(s), 1 showing failure; 1 now cited (app.log\#2). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `audit\_log.json`. What set off the failure in depot\_worker? 1 record(s); 1 now cited (audit\_log.json\#1). Found what set off the failure.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `e9eb43e1d3d5c620680b4f636477cec142d37a62f159dd99c0f67481292e9c5f`
- Nothing was executed. Corroborix has no means of changing the investigated system.
