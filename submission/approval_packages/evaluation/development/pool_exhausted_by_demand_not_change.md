# Approval package: incident-02-46aea12ac6, revision 1

**Package:** PKG-5C67302BFC4F  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** MEDIUM (0.55)  
**Confidence in the cause:** LOW (0.40)  
**Severity:** SEV3 (the alert is marked high)  
**Failure domain:** Infrastructure or configuration change  
**Decision:** PENDING

depot\_worker ran out of database connections, but what set this off is not established.

## Causal chain

1. **Mechanism.** 2027-03-04T13:03:00Z: depot\_worker ran out of database connections: connection pool waiters=190 pool\_max=40 (`logs/app.jsonl#1`, `logs/app.jsonl#2`)
2. **Symptom.** 2027-03-04T13:11:00Z: The alert error\_rate\_high was raised. (`alert.json#1`)

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | CHG-321 changed log.retention\_days on tariff\_sync from 7 to 14, and this caused it. | rejected | tariff\_sync has no known link to depot\_worker. This kind of change does not lead to this failure. Missing: Nothing retrieved shows how the component behaved before the change.. |  (`changes.json#1`, `logs/app.jsonl#1`) |  (`changes.json#1`) |
| H2 | CHG-900 changed db.max\_connections on depot\_worker from 50 to 40, and this caused it. | rejected | Demand of about 230 is above the old limit of 50 as well, so the failure would have happened without this change. |  (`changes.json#2`, `logs/app.jsonl#1`) |  (`changes.json#2`, `logs/app.jsonl#1`) |
| H3 | depot\_worker received more work than usual. | unresolved | No measure of incoming work was retrieved. Missing: Request or input volume of depot\_worker. |  |  |

## What is known

**Observed**

- depot\_worker ran out of database connections: connection pool waiters=190 pool\_max=40 (`logs/app.jsonl#1`, `logs/app.jsonl#2`)
- The alert error\_rate\_high was raised. (`alert.json#1`)

**Concluded**

- depot\_worker ran out of database connections, but what set this off is not established. (`logs/app.jsonl#1`, `logs/app.jsonl#2`, `alert.json#1`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.

**Not known**

- Request or input volume of depot\_worker
- what changed for depot\_worker before the first failure
- a second origin that confirms the failure
- a dependency map

## Changes that do not explain this failure

- CHG-321 changed log.retention\_days on tariff\_sync from 7 to 14: tariff\_sync has no known link to depot\_worker.; This kind of change does not lead to this failure. (`changes.json#1`)
- CHG-900 changed db.max\_connections on depot\_worker from 50 to 40: Demand of about 230 is above the old limit of 50 as well, so the failure would have happened without this change. (`changes.json#2`)

## Recommendation

No change is recommended. How it failed is known, but not what set it off.

1. Compare connections in use with the configured limit, per instance.
2. List configuration changes to pool size, instance count and database limits.

### Risk: low

- Scope, low: These checks only read.

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 2 failure record(s). (`logs/app.jsonl#1`, `logs/app.jsonl#2`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: No system changes.
- If not: Requests keep queueing for a connection and time out.
- Components downstream: unknown. The evidence has no dependency map.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 2 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | ran out of database connections |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 2 record(s) |
| trigger fits in time, place and kind | 0.00 of 0.15 | no trigger established |
| failure would not have happened otherwise | 0.00 of 0.20 | no trigger to test |
| trigger seen by a second origin | 0.00 of 0.10 | no trigger established |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 3 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 3 cited record(s) are. A clock may be wrong. (`logs/app.jsonl#1`, `logs/app.jsonl#2` and 1 more)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.40.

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
2. Read `logs/app.jsonl`. Did depot\_worker actually fail? 2 record(s), 2 showing failure; 2 now cited (logs/app.jsonl\#1, logs/app.jsonl\#2). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `changes.json`. What set off the failure in depot\_worker? 2 record(s); none cited yet. Ruled out 2 other change(s).

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `170a164441c192b791d9e58ecebfcf107e356824c6bf20d0afb0887fbdd7bee6`
- Nothing was executed. Corroborix has no means of changing the investigated system.
