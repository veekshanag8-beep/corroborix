# Approval package: incident-07-117c6d7c6c, revision 1

**Package:** PKG-4BA750F8AE92  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** MEDIUM (0.75)  
**Confidence in the cause:** LOW (0.55)  
**Severity:** SEV3 (the alert is marked high; requests or capacity are affected)  
**Failure domain:** API failure, rate limit or dependency issue  
**Decision:** PENDING

depot\_worker failed because a service it calls was down: depot\_worker: HTTP 503 Service Unavailable from partner api. The called service reported or showed its own failure. This is a suspicion: support is too weak to call it the cause.

## Causal chain

1. **Trigger.** 2027-03-04T13:04:00Z: The called service reported or showed its own failure. (`client.log#2`, `client.log#3`)
2. **Mechanism.** 2027-03-04T13:04:00Z: depot\_worker failed because a service it calls was down: depot\_worker: HTTP 503 Service Unavailable from partner api (`client.log#2`, `client.log#3`)
3. **Symptom.** 2027-03-04T13:07:00Z: The alert fetch\_failed was raised. (`alert.json#1`)

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | The called service reported or showed its own failure. | leading | The evidence states it directly. |  (`client.log#2`, `client.log#3`) |  |
| H2 | CHG-321 changed log.retention\_days on invoice\_ingest from 7 to 14, and this caused it. | rejected | invoice\_ingest has no known link to depot\_worker. This kind of change does not lead to this failure. |  (`changes.json#1`, `client.log#2` and 1 more) |  (`changes.json#1`) |

## What is known

**Observed**

- The called service reported or showed its own failure. (`client.log#2`, `client.log#3`)
- depot\_worker failed because a service it calls was down: depot\_worker: HTTP 503 Service Unavailable from partner api (`client.log#2`, `client.log#3`)
- The alert fetch\_failed was raised. (`alert.json#1`)

**Concluded**

- depot\_worker failed because a service it calls was down: depot\_worker: HTTP 503 Service Unavailable from partner api. The called service reported or showed its own failure. This is a suspicion: support is too weak to call it the cause. (`client.log#2`, `client.log#3`, `alert.json#1`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.

**Not known**

- what changed for depot\_worker before the first failure
- a second origin that confirms the failure
- a dependency map

## Changes that do not explain this failure

- CHG-321 changed log.retention\_days on invoice\_ingest from 7 to 14: invoice\_ingest has no known link to depot\_worker.; This kind of change does not lead to this failure. (`changes.json#1`)

## Recommendation

No change is recommended. How it failed is known, but not what set it off.

1. Check the called service's status and its own logs.
2. Confirm whether other callers are affected.

### Risk: low

- Scope, low: These checks only read.

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 2 failure record(s). (`client.log#2`, `client.log#3`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: No system changes.
- If not: Data from this dependency keeps missing its schedule.
- Components downstream: unknown. The evidence has no dependency map.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 2 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.10 of 0.20 | failed because a service it calls was down |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 2 record(s) |
| trigger fits in time, place and kind | 0.15 of 0.15 | The called service reported or showed its own failure. |
| failure would not have happened otherwise | 0.10 of 0.20 | stated directly by the evidence |
| trigger seen by a second origin | 0.00 of 0.10 | the trigger and mechanism share their evidence |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 3 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 3 cited record(s) are. A clock may be wrong. (`client.log#2`, `client.log#3` and 1 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.55.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| depot-worker | abstains | The cause could no longer be established. |

## Missing evidence

- what changed for depot\_worker before the first failure
- a second origin that confirms the failure
- a dependency map

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `client.log`. Did depot\_worker actually fail? 3 record(s), 2 showing failure; 2 now cited (client.log\#2, client.log\#3). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `changes.json`. Could an unread source hold a rival cause or contradict this? 1 record(s); none cited yet. Ruled out 1 other change(s).

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `e0e72b68dadfdfca4aeda8c84f3474baedd227981f54ff4382fe60d9e2d733d4`
- Nothing was executed. Corroborix has no means of changing the investigated system.
