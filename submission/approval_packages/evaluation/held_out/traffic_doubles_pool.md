# Approval package: incident-10-45f730a3c7, revision 1

**Package:** PKG-DD009400D045  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** MEDIUM (0.55)  
**Confidence in the cause:** LOW (0.40)  
**Severity:** SEV3 (the alert is marked high)  
**Failure domain:** Infrastructure or configuration change  
**Decision:** PENDING

depot\_worker ran out of database connections, but what set this off is not established.

## Abnormal signals, earliest first

| First seen | Component | Signal | Kind | Observed | Normal | Limit | Lasts |
|---|---|---|---|---|---|---|---|
| 2027-03-04T13:11:00Z | depot\_worker | requests\_per\_second | traffic | 260.0 | 102.5 | 153.75 | persistent |
| 2027-03-04T13:11:00Z | depot\_worker | db\_connections\_active | resource use | 40.0 | 17.5 | 26.25 | persistent |

## Causal chain

1. **Mechanism.** 2027-03-04T13:24:00Z: depot\_worker ran out of database connections: depot\_worker: connection pool exhausted, 40 of 40 in use (`api.log#1`)
2. **Symptom.** 2027-03-04T13:25:00Z: The alert errors\_high was raised. (`alert.json#1`)

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | depot\_worker received more work than usual. | unresolved | requests\_per\_second rose from 102.5 to 260. |  (`metrics.json#2`, `metrics.json#5` and 2 more) |  |

## What is known

**Observed**

- depot\_worker ran out of database connections: depot\_worker: connection pool exhausted, 40 of 40 in use (`api.log#1`)
- The alert errors\_high was raised. (`alert.json#1`)

**Concluded**

- depot\_worker ran out of database connections, but what set this off is not established. (`api.log#1`, `alert.json#1`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.

**Not known**

- what changed for depot\_worker before the first failure
- a second origin that confirms the failure
- a dependency map

## Recommendation

No change is recommended. How it failed is known, but not what set it off.

1. Compare connections in use with the configured limit, per instance.
2. List configuration changes to pool size, instance count and database limits.

### Risk: low

- Scope, low: These checks only read.

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 1 failure record(s). (`api.log#1`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: No system changes.
- If not: Requests keep queueing for a connection and time out.
- Components downstream: unknown. The evidence has no dependency map.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | ran out of database connections |
| mechanism seen by a second origin | 0.00 of 0.15 | 1 distinct recorded origin(s) for 1 record(s) |
| trigger fits in time, place and kind | 0.00 of 0.15 | no trigger established |
| failure would not have happened otherwise | 0.00 of 0.20 | no trigger to test |
| trigger seen by a second origin | 0.00 of 0.10 | no trigger established |
| no rival or conflicting evidence | 0.05 of 0.05 | none found |

The score adds up fixed criteria. It is not a probability.

## Evidence check

Result: **warn**. If any check fails, no change is recommended.

- PASS: every citation exists. 2 cited record(s) were retrieved.
- PASS: no claim rests on instructions or old notes. None is cited.
- PASS: cited sources are fingerprinted. Each cited source has a SHA-256 from when it was read.
- PASS: each effect is downstream. No other component is blamed on it.
- PASS: records have a time. Every cited event does.
- WARN: no record is from the future. 2 cited record(s) are. A clock may be wrong. (`api.log#1`, `alert.json#1`)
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
2. Read `api.log`. Did depot\_worker actually fail? 1 record(s), 1 showing failure; 1 now cited (api.log\#1). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `changes.json`. What set off the failure in depot\_worker? 1 record(s); none cited yet. Consistent with the explanation; no change to its grade.
4. Read `metrics.json`. Everything about the failure comes from one origin (depot-worker). Does another agree? 14 record(s); none cited yet. Consistent with the explanation; no change to its grade.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `e92ed8be8453fa18fd609dcae449467005c2a3247d34f4161621eea806d54a34`
- Nothing was executed. Corroborix has no means of changing the investigated system.
