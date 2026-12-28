# Approval package: incident-08-919c23116c, revision 1

**Package:** PKG-C3A32234D0EE  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** MEDIUM (0.55)  
**Confidence in the cause:** LOW (0.55)  
**Severity:** SEV3 (the alert is marked high; requests or capacity are affected)  
**Failure domain:** Infrastructure or configuration change  
**Decision:** PENDING

depot\_worker ran out of storage, but what set this off is not established.

## Causal chain

1. **Mechanism.** 2027-03-04T13:29:00Z: depot\_worker ran out of storage: depot\_worker: could not write to file: No space left on device (`db.log#1`)
2. **Symptom.** 2027-03-04T13:30:00Z: The alert disk\_used\_percent was raised. (`alert.json#1`)

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | depot\_worker received more work than usual. | unresolved | No measure of incoming work was retrieved. Missing: Request or input volume of depot\_worker. |  |  |

## What is known

**Observed**

- depot\_worker ran out of storage: depot\_worker: could not write to file: No space left on device (`db.log#1`)
- The alert disk\_used\_percent was raised. (`alert.json#1`)

**Concluded**

- depot\_worker ran out of storage, but what set this off is not established. (`db.log#1`, `alert.json#1`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.
- The earlier readings show normal behaviour. No longer history was retrieved.
- Origins that record no relation to each other are independent.

**Not known**

- Request or input volume of depot\_worker
- change or deployment history
- what changed for depot\_worker before the first failure
- a dependency map

## Recommendation

No change is recommended. How it failed is known, but not what set it off.

1. Find what grew: data, logs or temporary files.
2. Check retention and cleanup jobs.

### Risk: low

- Scope, low: These checks only read.

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 1 failure record(s). (`db.log#1`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: No system changes.
- If not: Writes keep failing and buffered data may be lost.
- Components downstream: unknown. The evidence has no dependency map.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 1 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | ran out of storage |
| mechanism seen by a second origin | 0.15 of 0.15 | 2 distinct recorded origin(s) for 2 record(s) |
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
- WARN: no record is from the future. 2 cited record(s) are. A clock may be wrong. (`db.log#1`, `alert.json#1`)
- PASS: nothing contradicts it. No contradiction was found.
- PASS: a broken trace is not relied on. No trace was read.
- PASS: the confidence adds up. The criteria sum to 0.55.

## What the answer depends on

Each origin was removed in turn and the diagnosis repeated.

| Without | Result | Detail |
|---|---|---|
| depot-worker | weaker | Same cause, LOW to NONE. |

## Missing evidence

- change or deployment history
- what changed for depot\_worker before the first failure
- a dependency map

## Investigation steps

1. Read `alert.json`. What was reported as abnormal? 1 record(s); none cited yet. No change to the verdict.
2. Read `db.log`. Did depot\_worker actually fail? 1 record(s), 1 showing failure; 1 now cited (db.log\#1). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `metrics.json`. Everything about the failure comes from one origin (depot-worker). Does another agree? 6 record(s); none cited yet. Supports the explanation: mechanism seen by a second origin.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `a3bcf45ebb6978110fa91fe5ccb3b8fc505249d6f40a0eb6d7f26a9f9ebed365`
- Nothing was executed. Corroborix has no means of changing the investigated system.
