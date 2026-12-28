# Approval package: incident-19-7af2b5a6d4, revision 1

**Package:** PKG-BA847D7DDE63  
**Verdict:** confirmed incident  
**Confidence that something is wrong:** MEDIUM (0.55)  
**Confidence in the cause:** LOW (0.40)  
**Severity:** SEV3 (the alert is marked high)  
**Failure domain:** Infrastructure or configuration change  
**Decision:** PENDING

depot\_worker ran out of storage, but what set this off is not established.

## Causal chain

1. **Mechanism.** 2027-03-04T13:27:00Z: depot\_worker ran out of storage: depot\_worker: write failed: No space left on device (`db.log#2`)
2. **Symptom.** 2027-03-04T13:28:00Z: The alert writes\_failing was raised. (`alert.json#1`)

## Explanations compared

| | Explanation | Result | Why | For | Against |
|---|---|---|---|---|---|
| H1 | VOL-3 changed disk.size\_gb on depot\_worker from 500 to 50, and this caused it. | rejected | Demand of about 50 GB still fits the new limit of 50 GB, so this change does not explain the exhaustion. |  (`changes.json#1`, `db.log#2`) |  (`metrics.json#5`) |
| H2 | CHG-321 changed log.retention\_days on invoice\_ingest from 7 to 14, and this caused it. | rejected | invoice\_ingest has no known link to depot\_worker. |  (`changes.json#2`, `db.log#2` and 1 more) |  (`changes.json#2`) |
| H3 | depot\_worker received more work than usual. | unresolved | No measure of incoming work was retrieved. Missing: Request or input volume of depot\_worker. |  |  |

## What is known

**Observed**

- depot\_worker ran out of storage: depot\_worker: write failed: No space left on device (`db.log#2`)
- The alert writes\_failing was raised. (`alert.json#1`)

**Concluded**

- depot\_worker ran out of storage, but what set this off is not established. (`db.log#2`, `alert.json#1`)

**Taken for granted**

- Clocks of different sources agree. The order of events depends on it.

**Not known**

- Request or input volume of depot\_worker
- what changed for depot\_worker before the first failure
- a second origin that confirms the failure
- a dependency map

## Changes that do not explain this failure

- VOL-3 changed disk.size\_gb on depot\_worker from 500 to 50: Demand of about 50 GB still fits the new limit of 50 GB, so this change does not explain the exhaustion. (`changes.json#1`)
- CHG-321 changed log.retention\_days on invoice\_ingest from 7 to 14: invoice\_ingest has no known link to depot\_worker. (`changes.json#2`)

## Recommendation

No change is recommended. How it failed is known, but not what set it off.

1. Find what grew: data, logs or temporary files.
2. Check retention and cleanup jobs.

### Risk: low

- Scope, low: These checks only read.

### Impact

**Observed.** Measured: each statement cites its records.

- depot\_worker: 1 failure record(s). (`db.log#2`)

**Estimated.** No dependency map was retrieved, so the reach is unknown.

- Users: The evidence does not say who uses this.
- If applied: No system changes.
- If not: Writes keep failing and buffered data may be lost.
- Components downstream: unknown. The evidence has no dependency map.

## How the confidence was scored

| Criterion | Points | Reason |
|---|---|---|
| failure observed | 0.15 of 0.15 | 1 failure record(s) and 0 abnormal metric(s) |
| mechanism identified | 0.20 of 0.20 | ran out of storage |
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
- WARN: no record is from the future. 2 cited record(s) are. A clock may be wrong. (`db.log#2`, `alert.json#1`)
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
2. Read `db.log`. Did depot\_worker actually fail? 2 record(s), 1 showing failure; 1 now cited (db.log\#2). Verdict moved from INSUFFICIENT\_EVIDENCE to CONFIRMED\_INCIDENT.
3. Read `changes.json`. What set off the failure in depot\_worker? 2 record(s); 1 now cited (changes.json\#1). Found what set off the failure.
4. Read `metrics.json`. Would it have failed without this change? 6 record(s); none cited yet. The leading explanation changed.

Every readable source was read.

## Record

- Masked values: none found
- Model used: none (0 calls, 0 tokens)
- Package SHA-256: `6b889c244fef947c1e845250114c37ff4af3b98a0e36f2d1f1c9c02164531c2a`
- Nothing was executed. Corroborix has no means of changing the investigated system.
