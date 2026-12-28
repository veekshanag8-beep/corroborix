# Approval package: incident-05-9320a57de2, revision 1

**Package:** PKG-9633E30AFEE1  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** MEDIUM (0.55)  
**Confidence in the cause:** MEDIUM (0.65)  
**Severity:** SEV3 (the alert is marked high)  
**Failure domain:** Authentication, permissions or connectivity  
**Decision:** PENDING

depot\_worker used a credential that no longer works: depot\_worker: SSL: CERTIFICATE\_VERIFY\_FAILED certificate has expired (not after 2027-03-04T13:07:00Z). The evidence states that the credential itself expired or was rejected.

## Causal chain

1. **Trigger.** 2027-03-04T13:09:00Z: The evidence states that the credential itself expired or was rejected. (`client.log#2`)
2. **Mechanism.** 2027-03-04T13:09:00Z: depot\_worker used a credential that no longer works: depot\_worker: SSL: CERTIFICATE\_VERIFY\_FAILED certificate has expired (not after 2027-03-04T13:07:00Z) (`client.log#2`)
3. **Symptom.** 2027-03-04T13:10:00Z: The alert sync\_failed was raised. (`alert.json#1`)

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | The evidence states that the credential itself expired or was rejected. | selected | The evidence states it directly. |  (`client.log#2`) |  |

## What is known

**Observed**

- The evidence states that the credential itself expired or was rejected. (`client.log#2`)
- depot\_worker used a credential that no longer works: depot\_worker: SSL: CERTIFICATE\_VERIFY\_FAILED certificate has expired (not after 2027-03-04T13:07:00Z) (`client.log#2`)
- The alert sync\_failed was raised. (`alert.json#1`)

**Concluded**

- depot\_worker used a credential that no longer works: depot\_worker: SSL: CERTIFICATE\_VERIFY\_FAILED certificate has expired (not after 2027-03-04T13:07:00Z). The evidence states that the credential itself expired or was rejected. (`client.log#2`, `alert.json#1`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.

**Not known**

- a second origin that confirms the failure
- a dependency map

## Recommendation

**Issue a new credential for depot\_worker and retire the one that is rejected.** (`client.log#2`)

- Basis: No configuration value is proposed: none is in the evidence.

1. Confirm which credential the component uses.
2. Issue a replacement through the secret manager.
3. Restart or reload the component.

### Risk: medium

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.65).
- Diagnosis stability, medium: The cause cannot be established without depot-worker. Check that source first.
- Reversibility, medium: The step affects data or access, so keep the original until it is validated.
- Security, medium: Access is being widened or replaced. Confirm that the removal was not deliberate.
- Blast radius, medium: No dependency map was retrieved, so the reach is unknown.

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | low | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | unknown | medium | No earlier measurement of this step was retrieved. |
| Security | medium | high | Access is widened or replaced. Confirm that removing it was not deliberate. (`client.log#2`) |
| Dependency failures | unknown | unknown | No dependency map was retrieved. |
| Unintended side effects | low | medium | Nothing else is touched. |
| Irreversibility | medium | medium | Record the present state first. The evidence does not show how to undo this step. |

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 1 failure record(s). (`client.log#2`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: The component can sign in again.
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
| trigger fits in time, place and kind | 0.15 of 0.15 | The evidence states that the credential itself expired or was rejected. |
| failure would not have happened otherwise | 0.10 of 0.20 | stated directly by the evidence |
| trigger seen by a second origin | 0.00 of 0.10 | the trigger and mechanism share their evidence |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 2 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 2 cited record(s) are. A clock may be wrong. (`client.log#2`, `alert.json#1`)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.65.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| depot-worker | abstains | The cause could no longer be established. |

## Missing evidence

- a second origin that confirms the failure
- a dependency map

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `client.log`. Did depot\_worker actually fail? 2 record(s), 1 showing failure; 1 now cited (client.log\#2). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `changes.json`. Could an unread source hold a rival cause or contradict this? 1 record(s); none cited yet. Consistent with the explanation; no change to its grade.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `da88471039f156b76f72c99aba8dac8830050fa599ba2adf35b7035453f8f209`
- Nothing was executed. Corroborix has no means of changing the investigated system.
