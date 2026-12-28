# Approval package: incident-06-cf200feb65, revision 1

**Package:** PKG-2E3412184930  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** MEDIUM (0.55)  
**Confidence in the cause:** MEDIUM (0.65)  
**Severity:** SEV3 (the alert is marked high)  
**Failure domain:** API failure, rate limit or dependency issue  
**Decision:** PENDING

depot\_worker called an API in a way it no longer accepts: depot\_worker: HTTP 410 Gone: API version v1 was retired, use v2. The API stated that the version or endpoint was retired.

## Causal chain

1. **Trigger.** 2027-03-04T13:12:00Z: The API stated that the version or endpoint was retired. (`client.log#2`)
2. **Mechanism.** 2027-03-04T13:12:00Z: depot\_worker called an API in a way it no longer accepts: depot\_worker: HTTP 410 Gone: API version v1 was retired, use v2 (`client.log#2`)
3. **Symptom.** 2027-03-04T13:13:00Z: The alert fetch\_failed was raised. (`alert.json#1`)

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | The API stated that the version or endpoint was retired. | selected | The evidence states it directly. |  (`client.log#2`) |  |
| H2 | CHG-321 changed log.retention\_days on invoice\_ingest from 7 to 14, and this caused it. | rejected | invoice\_ingest has no known link to depot\_worker. This kind of change does not lead to this failure. Missing: Nothing retrieved shows how the component behaved before the change.. |  (`changes.json#1`, `client.log#2`) |  (`changes.json#1`) |

## What is known

**Observed**

- The API stated that the version or endpoint was retired. (`client.log#2`)
- depot\_worker called an API in a way it no longer accepts: depot\_worker: HTTP 410 Gone: API version v1 was retired, use v2 (`client.log#2`)
- The alert fetch\_failed was raised. (`alert.json#1`)

**Concluded**

- depot\_worker called an API in a way it no longer accepts: depot\_worker: HTTP 410 Gone: API version v1 was retired, use v2. The API stated that the version or endpoint was retired. (`client.log#2`, `alert.json#1`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.

**Not known**

- a second origin that confirms the failure
- a dependency map

## Changes that do not explain this failure

- CHG-321 changed log.retention\_days on invoice\_ingest from 7 to 14: invoice\_ingest has no known link to depot\_worker.; This kind of change does not lead to this failure. (`changes.json#1`)

## Recommendation

**Undo what caused depot\_worker to fail, once its owner confirms it.** (`client.log#2`)

- Basis: No configuration value is proposed: none is in the evidence.

1. Compare the client's API version with the provider's supported versions.

### Risk: medium

- Diagnosis confidence, medium: The diagnosis is graded MEDIUM (0.65).
- Diagnosis stability, medium: The cause cannot be established without depot-worker. Check that source first.
- Reversibility, medium: The step affects data or access, so keep the original until it is validated.
- Blast radius, medium: No dependency map was retrieved, so the reach is unknown.

| What could go wrong | Likelihood | Severity | Why |
|---|---|---|---|
| Service disruption | unknown | low | A restart may be needed. The evidence does not say. |
| Data loss | low | high | The step writes and deletes no data itself. |
| Performance | unknown | medium | No earlier measurement of this step was retrieved. |
| Security | low | medium | No access, credential or network rule changes. |
| Dependency failures | unknown | unknown | No dependency map was retrieved. |
| Unintended side effects | low | medium | Nothing else is touched. |
| Irreversibility | medium | medium | Record the present state first. The evidence does not show how to undo this step. |

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 1 failure record(s). (`client.log#2`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: The failure should stop.
- If not: All calls to this endpoint keep failing.
- Components downstream: unknown. The evidence has no dependency map.

### Validation

Before:

- Confirm the failure is still happening: API client errors.
- Compare the client's API version with the provider's supported versions.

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

- Limit of this rollback: It brings the present fault back: All calls to this endpoint keep failing.
- Limit of this rollback: It does not repair anything written while the change was live.
- Limit of this rollback: No dependency map was retrieved, so effects elsewhere may go unnoticed.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | called an API in a way it no longer accepts |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 1 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | The API stated that the version or endpoint was retired. |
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
3. Read `changes.json`. Could an unread source hold a rival cause or contradict this? 1 record(s); none cited yet. Ruled out 1 other change(s).

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `e7dd007722ebfd70e5f2c823df7626ae0fdf6ffadd427698a5d08e4e89792bf7`
- Nothing was executed. Corroborix has no means of changing the investigated system.
